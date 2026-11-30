"""Read Westwood localized string tables (CSF)."""
import struct

def parse_csf(data):
    pos=0
    def take(n):
        nonlocal pos
        if n<0 or pos+n>len(data): raise ValueError('Truncated CSF')
        result=data[pos:pos+n];pos+=n
        return result
    def number(): return struct.unpack('<I',take(4))[0]
    if take(4)!=b' FSC': raise ValueError('Invalid CSF signature')
    version,count,strings,_,language=struct.unpack('<5I',take(20))
    if count>100000 or strings>200000: raise ValueError('CSF count overflow')
    result={}
    for _ in range(count):
        if take(4)!=b' LBL': raise ValueError('Invalid CSF label')
        pairs=number()
        if pairs>1000: raise ValueError('CSF pair overflow')
        label=take(number()).decode('ascii',errors='replace').casefold()
        for i in range(pairs):
            magic=take(4)
            if magic not in (b' RTS',b'WRTS'): raise ValueError('Invalid CSF string')
            value=bytes(b^255 for b in take(number()*2)).decode('utf-16-le',errors='replace')
            if i==0: result[label]=value
            if magic==b'WRTS': take(number())
    return result
