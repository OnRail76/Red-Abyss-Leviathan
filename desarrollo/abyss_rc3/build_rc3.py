"""RC3: exact approved 2560px maps, preserve RC2 program except route/anchors/capsule cadence.
Usage: python build_rc3.py --base RC2.tap --maps DIRECTORY --out RC3.tap
"""
import argparse,struct,functools,operator,json
from pathlib import Path
import numpy as np
from PIL import Image
W=lambda n:struct.pack('<H',n)
def parse(raw):
 out=[];p=0
 while p<len(raw):
  n=int.from_bytes(raw[p:p+2],'little');v=raw[p+2:p+2+n];assert len(v)==n and functools.reduce(operator.xor,v,0)==0;out.append((v[0],bytearray(v[1:-1])));p+=n+2
 assert p==len(raw);return out
def block(f,d):
 v=bytes([f])+d;return W(len(v)+1)+v+bytes([functools.reduce(operator.xor,v,0)])
def decode(bank,k):
 p=struct.unpack_from('<H',bank,2*k)[0]-0xc000;out=bytearray();assert 256<=p<16384
 while len(out)<160:
  t=bank[p];p+=1;n=(t&127)+1
  if t&128:out.extend([bank[p]]*n);p+=1
  else:out.extend(bank[p:p+n]);p+=n
 assert len(out)==160;return bytes(out),p
def encode(col):
 s=bytes(col);out=bytearray();i=0
 while i<len(s):
  j=i+1
  while j<len(s) and s[j]==s[i] and j-i<128:j+=1
  if j-i>=3:out.extend((0x80+j-i-1,s[i]));i=j;continue
  j=i
  while j<len(s) and j-i<128:
   if j+2<len(s) and s[j]==s[j+1]==s[j+2]:break
   j+=1
  out.append(j-i-1);out.extend(s[i:j]);i=j
 return bytes(out)
def optimal(col):
 s=bytes(col);n=len(s);cost=[10000]*(n+1);cost[n]=0;choice=[None]*n
 for i in range(n-1,-1,-1):
  for l in range(1,min(128,n-i)+1):
   c=1+l+cost[i+l]
   if c<cost[i]:cost[i]=c;choice[i]=(False,l)
  for l in range(1,min(128,n-i)+1):
   if s[i+l-1]!=s[i]:break
   c=2+cost[i+l]
   if c<cost[i]:cost[i]=c;choice[i]=(True,l)
 out=bytearray();i=0
 while i<n:
  rep,l=choice[i];out.append((128 if rep else 0)+l-1);out.extend(s[i:i+1] if rep else s[i:i+l]);i+=l
 return bytes(out)
def pack(cols,enc=encode):
 data=bytearray(256)
 for i in range(128):
  data[2*i:2*i+2]=W(0xc000+len(data));data.extend(enc(cols[:,i]))
 return data
RANGES=[[(0,512),(1104,1808),(2640,3264),(4208,5120)],[(0,896),(1280,2176),(4224,5120)],[(0,896),(1664,2560),(4224,5120)]]
def patch_at(b,addr,old,new,base=0x8000):
 p=addr-base;assert b[p:p+len(old)]==old,(hex(addr),b[p:p+len(old)].hex(),old.hex());assert len(new)==len(old);b[p:p+len(old)]=new
def main():
 p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--maps',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();raw=a.base.read_bytes();bs=parse(raw);assert len(bs)==32;original=parse(raw);report=[]
 for stage,j in enumerate([4,13,22],1):
  c=bs[j][1];im=Image.open(a.maps/f'F{stage}_MAPA_2560_1BIT.png').convert('1');assert im.size==(2560,160);bits=np.asarray(im,dtype=np.uint8);active=np.packbits(bits,axis=1);
  bankreport=[]
  for k in range(5):
   d=bs[j+4+k][1];oldend=max(decode(d,i)[1] for i in range(128));limit=next((x for x in range(oldend,len(d)) if d[x]),len(d));cols=np.pad(active[:,k*64:(k+1)*64],((0,0),(0,64)));new=pack(cols)
   if len(new)>limit:new=pack(cols,optimal)
   assert len(new)<=limit,(stage,k,len(new),limit)
   # clear only old map region; preserve all sprites, pointers and loader after protected limit.
   d[:limit]=new+bytes(limit-len(new));assert all(decode(d,i)[0]==bytes(cols[:,i]) for i in range(128));assert d[limit:]==original[j+4+k][1][limit:]
   bankreport.append({'bank':[0,1,3,4,6][k],'map_bytes':len(new),'protected_tail_from':hex(0xc000+limit)})
  # Five banks of 64 active columns instead of 128. Existing end-of-bank/phase code intact.
  patch_at(c,0x81e0,bytes.fromhex('fe80'),bytes.fromhex('fe40'))
  # Keep original anchors only where the whole sprite lies outside transition overlaps.
  anchors=[struct.unpack_from('<HBB',c,0x8de+4*k) for k in range(15)];retained=[];pos=0;rs=RANGES[stage-1]
  for k,(l,r) in enumerate(rs):
   if k:pos-=64
   for x,y,o in anchors:
    if l+(64 if k else 0)<=x and x+24<=r-(64 if k<len(rs)-1 else 0):retained.append((x-l+pos,y,o))
   pos+=r-l
  assert pos==2560 and len(retained)==6
  # Final terrain inspection: refine retained placements and add one in the longest gap.
  retained=[[(331,94,0),(624,28,0),(913,59,0),(1286,19,0),(1585,30,1),(1951,104,0),(2288,45,1)],
            [(292,90,0),(603,30,1),(910,90,0),(1199,28,1),(1497,92,0),(1940,29,1),(2242,86,0)],
            [(325,112,0),(663,35,1),(904,107,0),(1167,23,1),(1506,106,0),(1913,33,1),(2209,117,0)]][stage-1]
  assert all(256<=x<2560-24 and 0<=y<=136 and o in (0,1) for x,y,o in retained)
  for k,row in enumerate(retained+[(65535,0,0)]*(15-len(retained))):struct.pack_into('<HBB',c,0x8de+4*k,*row)
  # update scanner count and index math together; flags remain allocated for 15.
  patch_at(c,0x888c,b'\x0f',bytes([len(retained)]));patch_at(c,0x88c2,b'\x0f',bytes([len(retained)]))
  # Two original V capsule triggers at x=256/1280 become four at x=256/768/1280/1792.
  patch_at(bs[j+1][1],0x6f5c,bytes.fromhex('e603'),bytes.fromhex('e601'),0x6000)
  report.append({'phase':stage,'map_width':2560,'scroll_pixels':2304,'anchors':retained,'capsule_x':[256,768,1280,1792],'banks':bankreport})
 newraw=b''.join(block(f,d) for f,d in bs);assert parse(newraw)==bs
 assert [len(d) for f,d in bs]==[len(d) for f,d in original];assert bs[-1]==original[-1]
 a.out.write_bytes(newraw);a.out.with_suffix('.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));print('TAP',len(newraw),'bytes, blocks',len(bs),'final SCR unchanged')
if __name__=='__main__':main()
