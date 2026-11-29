from pathlib import Path
import struct, functools, operator, sys
xor=lambda d:functools.reduce(operator.xor,d,0)
W=lambda x:struct.pack('<H',x)
def parse(raw):
    p=0; blocks=[]
    while p<len(raw):
        n=struct.unpack_from('<H',raw,p)[0]; v=raw[p+2:p+2+n]
        assert len(v)==n and xor(v)==0
        blocks.append((v[0],bytearray(v[1:-1]))); p+=n+2
    assert p==len(raw) and len(blocks)==32
    return blocks
def encode(bs):
    out=bytearray()
    for flag,data in bs:
        v=bytes([flag])+data; out+=W(len(v)+1)+v+bytes([xor(v)])
    return bytes(out)
def coord(y,col):return 0x4000+((y&192)<<5)+((y&7)<<8)+((y&56)<<2)+col
src=Path(sys.argv[1]);dst=Path(sys.argv[2]); raw=src.read_bytes(); bs=parse(raw); before=parse(raw)
for i,j in enumerate((4,13,22)):
    code=bs[j][1]; start=0xec9; msg=[b'FASE 2: BRECHA TERMICA',b'FASE 3: ZONA CREPUSCULAR',b'OPERACION CONCLUIDA'][i]; prompt=b'PULSA FUEGO Y PLAY'
    s=code[start:0xf4b]; assert msg+b'\0'+prompt+b'\0' in s
    sites=[]
    for p in range(len(s)-5):
        if s[p]==0x11 and s[p+3:p+6]==bytes.fromhex('cd b7 9c'):sites.append(start+p+1)
    assert len(sites)==2
    for p,text,y,old in zip(sites,(msg,prompt),(72,96),(0x4800+(32-len(msg))//2,0x4843)):
        assert code[p:p+2]==W(old)
        addr=coord(y,(32-len(text))//2); code[p:p+2]=W(addr)
        print(f'{text.decode():24} y={y:3} col={(32-len(text))//2:2} ${old:04X} -> ${addr:04X}')
    assert sum(a!=b for a,b in zip(code,before[j][1]))==2
assert all(bs[j]==before[j] for j in range(len(bs)) if j not in (4,13,22))
out=encode(bs);assert len(out)==len(raw) and parse(out)==bs
assert bs[-1]==before[-1];dst.write_bytes(out)
print('32 checksums OK; only six screen-coordinate bytes changed in payloads.')
