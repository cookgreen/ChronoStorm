"""Bounded LZO1X block decoder for installations without a native library.

Decodes the standard LZO1X command stream; input is a raw block, not a
container. Strict expected output length and end marker checks.
"""
def decode_lzo1x(data,size):
    if not 0<=size<=8*1024*1024: raise ValueError('Invalid LZO output size')
    pos=0
    out=bytearray()
    def take():
        nonlocal pos
        if pos>=len(data): raise ValueError('Truncated LZO command')
        value=data[pos];pos+=1
        return value
    def word():
        lo=take();return lo|(take()<<8)
    def extended(n):
        if n: return n
        total=0
        while True:
            v=take()
            if v: return total+v
            total+=255
            if total>size: raise ValueError('LZO length overflow')
    def literal(n):
        nonlocal pos
        if pos+n>len(data) or len(out)+n>size: raise ValueError('LZO literal overflow')
        out.extend(data[pos:pos+n]);pos+=n
    def repeat(distance,n):
        if not 0<distance<=len(out) or len(out)+n>size:
            raise ValueError('Invalid LZO match')
        for _ in range(n): out.append(out[-distance])
    if not data: raise ValueError('Empty LZO block')
    # States describe the preceding literal run: 0, 1..3, or >=4.
    state=0
    command=take()
    if command>17:
        n=command-17
        literal(n);state=4 if n>=4 else n
        command=take()
    while True:
        c=command
        if c<16:
            if state==0:
                n=c+3 if c else 18+extended(0)
                literal(n);state=4
                command=take();continue
            d=1+(c>>2)+(take()<<2)
            if state==4: d+=2048
            repeat(d,3 if state==4 else 2)
            trail=c&3
        elif c>=64:
            d=1+((c>>2)&7)+(take()<<3)
            repeat(d,(c>>5)+1)
            trail=c&3
        elif c>=32:
            n=c&31
            if not n: n=31+extended(0)
            w=word()
            repeat(1+(w>>2),n+2)
            trail=w&3
        else:
            n=c&7
            if not n: n=7+extended(0)
            w=word()
            d=((c&8)<<11)+(w>>2)
            if d==0:
                if c!=17 or w!=0 or pos!=len(data) or len(out)!=size:
                    raise ValueError('Invalid LZO terminator or output size')
                return bytes(out)
            repeat(16384+d,n+2)
            trail=w&3
        literal(trail);state=trail
        command=take()
