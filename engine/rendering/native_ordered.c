/* OpenCRS ordered-buffer acceleration. Original implementation of the
 * existing Python reference semantics; no game data embedded. */
#include <stdint.h>
#include <stddef.h>
#include <limits.h>
#include <string.h>
#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif
EXPORT int ordered_abi(void) { return 4; }

static int32_t read_i32(const uint8_t *p) {
    uint32_t u=(uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
    return u<=INT32_MAX?(int32_t)u:(int32_t)((int64_t)u-4294967296LL);
}

/* Offsets are byte offsets into a dense stream of (z, index, normal).
 * Preserve RawSection.events' forward terminal skip and reverse order. */
EXPORT int ordered_decode(const uint8_t *body,size_t len,size_t starts,size_t ends,size_t data,
                         uint32_t cols,uint32_t nz,int reverse,uint32_t *offsets,
                         uint8_t *out,size_t capacity) {
    if (!cols || !nz || nz>255 || starts>len || ends>len || data>len ||
        cols>(len-starts)/4 || cols>(len-ends)/4) return -1;
    size_t used=0;
    for(uint32_t i=0;i<cols;i++) {
        offsets[i]=(uint32_t)used;
        int32_t a=read_i32(body+starts+4u*i),b=read_i32(body+ends+4u*i);
        if(a==-1 && b==-1)continue;
        if(a<0 || b<a || (size_t)b>=len-data)return -1;
        const uint8_t *span=body+data+(size_t)a;
        int64_t end=(int64_t)b-a,pos=reverse?end:0;
        uint32_t z=0;
#define READ_BYTE(v) do { if(pos<0 || pos>end)return -1; (v)=span[pos]; pos+=reverse?-1:1; } while(0)
        while(z<nz) {
            uint8_t skip,count,a0,b0,duplicate;
            if(!reverse) {
                READ_BYTE(skip);z+=skip;
                if(z>nz)return -1;
                if(z==nz && pos>end)break;
            }
            READ_BYTE(count);
            if(z+count>nz)return -1;
            for(uint32_t j=0;j<count;j++) {
                READ_BYTE(a0);READ_BYTE(b0);
                if(capacity-used<3)return -1;
                out[used++]=(uint8_t)(z+j);
                out[used++]=reverse?b0:a0;
                out[used++]=reverse?a0:b0;
            }
            z+=count;READ_BYTE(duplicate);(void)duplicate;
            if(reverse) {READ_BYTE(skip);z+=skip;if(z>nz)return -1;}
        }
#undef READ_BYTE
        if(z!=nz)return -1;
    }
    offsets[cols]=(uint32_t)used;
    return 0;
}

/* p = nx,ny,nz, ox,oy,oz, Xxyz,Yxyz,Zxyz, base,dx,dy.
 * Integer projection follows the exact 8.8 arithmetic, not a new float model. */
EXPORT int ordered_project(const uint8_t *vox,size_t len,const uint32_t *offsets,
                           const int64_t *p,const uint8_t *pages,const uint8_t *vpl,
                           uint32_t npage,uint32_t *out,size_t capacity) {
    int64_t nx=p[0],ny=p[1],nz=p[2];
    if(nx<1 || nx>255 || ny<1 || ny>255 || nz<1 || nz>255 || npage<1 || npage>32)return -1;
    uint32_t cols=(uint32_t)(nx*ny);
    if(offsets[0] || offsets[cols]!=len || len%3)return -1;
    for(int i=0;i<256;i++)if(pages[i]>=npage)return -1;
    size_t n=0;
    for(int64_t y=0;y<ny;y++)for(int64_t x=0;x<nx;x++){
        int64_t col=p[15]+x*p[16]+y*p[17];
        if(col<0 || col>=cols)return -1;
        uint32_t lo=offsets[col],hi=offsets[col+1];
        if(lo>hi || hi>len || (hi-lo)%3)return -1;
        int64_t cx=p[3]+x*p[6]+y*p[9],cy=p[4]+x*p[7]+y*p[10],cz=p[5]+x*p[8]+y*p[11];
        for(uint32_t i=lo;i<hi;i+=3){
            uint8_t z=vox[i],c=vox[i+1],normal=vox[i+2];
            if(z>=nz || n>=capacity)return -1;
            uint16_t px=(uint16_t)(cx+z*p[12]),py=(uint16_t)(cy+z*p[13]),pz=(uint16_t)(cz+z*p[14]);
            uint32_t address=(py&0xff00u)|(px>>8),shade=vpl[(uint32_t)pages[normal]*256u+c];
            out[n++]=address|(shade<<16)|((uint32_t)(pz>>8)<<24);
        }
    }
    return n==capacity?0:-1;
}
EXPORT void ordered_replay(uint8_t *pixels,uint8_t *depth,const uint32_t *commands,size_t count) {
    for(size_t i=0;i<count;i++){
        uint32_t w=commands[i],a=w&65535u;uint8_t z=(uint8_t)(w>>24),c=(uint8_t)(w>>16);
        if(z<=depth[a])continue;
        pixels[a]=c;depth[a]=z;
        if(a<65535u){pixels[a+1]=c;depth[a+1]=z;}
    }
}
EXPORT int ordered_compact(const uint8_t *pixels,uint8_t *out) {
    int n=0;
    for(uint32_t a=0;a<65536u;a++){
        uint8_t c=pixels[a];if(!c)continue;
        if(!(a%256) || a%256==255 || a/256==0 || a/256==255)return -1;
        out[n++]=(uint8_t)a;out[n++]=(uint8_t)(a>>8);out[n++]=c;
    }
    return n;
}
/* Exact composition of ordered candidate streams. Row marks include zero
 * erasures and unconditional neighbor stores, even across a row boundary. */
static void replay_rows(uint8_t *pixels,uint8_t *depth,uint8_t *rows,
                        const uint32_t *const *streams,const size_t *counts,size_t count) {
    for(size_t j=0;j<count;j++){
        const uint32_t *commands=streams[j];
        for(size_t i=0;i<counts[j];i++){
            uint32_t w=commands[i],a=w&65535u;uint8_t z=(uint8_t)(w>>24),c=(uint8_t)(w>>16);
            if(z<=depth[a])continue;
            pixels[a]=c;depth[a]=z;rows[a>>8]=1;
            if(a<65535u){++a;pixels[a]=c;depth[a]=z;rows[a>>8]=1;}
        }
    }
}
/* Hull is always first against empty buffers. Cache its complete final
 * (index, depth) state, including zero-color depth and edge pixels.
 * This is not independent surface compositing: attachments still replay
 * against the shared initialized depth and can erase or overwrite it. */
EXPORT int ordered_snapshot(const uint32_t *const *streams,const size_t *counts,size_t count,
                            uint8_t *out,size_t capacity) {
    uint8_t pixels[65536]={0},depth[65536]={0},rows[256]={0};
    replay_rows(pixels,depth,rows,streams,counts,count);
    size_t n=0;
    for(uint32_t y=0;y<256;y++){
        if(!rows[y])continue;
        for(uint32_t x=0;x<256;x++){
            uint32_t a=(y<<8)|x;uint8_t z=depth[a];
            if(!z)continue;
            if(capacity-n<4)return -1;
            out[n++]=(uint8_t)x;out[n++]=(uint8_t)y;out[n++]=pixels[a];out[n++]=z;
        }
    }
    return (int)n;
}
EXPORT int ordered_merge(const uint8_t *base,size_t baselen,const uint32_t *const *streams,
                         const size_t *counts,size_t count,uint8_t *out,size_t capacity) {
    if(baselen%4)return -1;
    uint8_t pixels[65536]={0},depth[65536]={0},rows[256]={0};
    for(size_t i=0;i<baselen;i+=4){
        uint32_t a=(uint32_t)base[i]|((uint32_t)base[i+1]<<8);
        pixels[a]=base[i+2];depth[a]=base[i+3];rows[a>>8]=1;
    }
    replay_rows(pixels,depth,rows,streams,counts,count);
    size_t n=0;
    for(uint32_t y=0;y<256;y++){
        if(!rows[y])continue;
        for(uint32_t x=0;x<256;x++){
            uint32_t a=(y<<8)|x;
            if((x&7u)==0){uint64_t block;memcpy(&block,pixels+a,8);if(!block){x+=7;continue;}}
            uint8_t c=pixels[a];
            if(!c)continue;
            if(!x || x==255 || !y || y==255 || capacity-n<3)return -1;
            out[n++]=(uint8_t)x;out[n++]=(uint8_t)y;out[n++]=c;
        }
    }
    return (int)n;
}
/* RGBA output in explicit byte order. Shadow precedes opaque body. */
EXPORT int ordered_rgba(const uint8_t *body,size_t blen,const uint8_t *shadow,size_t slen,
                       const uint8_t *palette,uint8_t *rgba,int32_t w,int32_t h,int32_t ox,int32_t oy) {
    if(w<=0 || h<=0 || blen%3 || slen%2)return -1;
    for(int pass=0;pass<2;pass++){
        const uint8_t *s=pass?body:shadow;
        size_t len=pass?blen:slen,step=pass?3:2;
        for(size_t i=0;i<len;i+=step){
            uint32_t a=(uint32_t)s[i]|((uint32_t)s[i+1]<<8);
            int64_t x=(int64_t)(a%256)+ox-128,y=(int64_t)(a/256)+oy-128;
            if(x<0 || y<0 || x>=w || y>=h)return -1;
            uint8_t *dst=rgba+4*((size_t)y*(size_t)w+(size_t)x);
            if(pass){const uint8_t *rgb=palette+3u*s[i+2];dst[0]=rgb[0];dst[1]=rgb[1];dst[2]=rgb[2];dst[3]=255;}
            else{dst[0]=dst[1]=dst[2]=0;dst[3]=128;}
        }
    }
    return 0;
}


/* Independent prepared poses. All buffers are allocated and retained by the
 * caller; only this job's outputs are written. No SDL or global mutable state.
 * Each batch can safely run concurrently with unrelated batches. */
typedef struct {
    const uint8_t *base;
    size_t baselen;
    const uint32_t *const *streams;
    const size_t *counts;
    size_t count;
    uint8_t *body;
    size_t capacity;
    const uint8_t *shadow;
    size_t slen;
    const uint8_t *palette;
    uint8_t *rgba;
    int32_t w,h,ox,oy,merge,result;
} OrderedJob;

EXPORT void ordered_render_jobs(OrderedJob *jobs,size_t count) {
    for(size_t i=0;i<count;i++){
        OrderedJob *j=jobs+i;
        int n;
        if(j->merge)n=ordered_merge(j->base,j->baselen,j->streams,j->counts,j->count,j->body,j->capacity);
        else n=j->capacity<=INT_MAX?(int)j->capacity:-1;
        if(n<=0 || ordered_rgba(j->body,(size_t)n,j->shadow,j->slen,j->palette,j->rgba,j->w,j->h,j->ox,j->oy)){
            j->result=-1;continue;
        }
        j->result=n;
    }
}
