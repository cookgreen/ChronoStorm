/* Optional experiment: no runtime dependency or Windows DLL bundled. */
#include <stdint.h>
#include <stddef.h>
#if defined(_WIN32)
__declspec(dllexport)
#endif
void replay_commands(uint8_t *pixels,uint8_t *depth,const uint32_t *commands,size_t count) {
    for(size_t i=0;i<count;i++){
        uint32_t w=commands[i],a=w&65535u; uint8_t z=w>>24,c=w>>16;
        if(z<=depth[a])continue;
        pixels[a]=c;depth[a]=z;
        if(a<65535u){pixels[a+1]=c;depth[a+1]=z;}
    }
}
