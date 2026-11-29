"""Original AY effects for Red Abyss. Python 3 + NumPy/SciPy/ffmpeg.
Run: python generar_sfx.py --ost ../RED_ABYSS_AY_OST --tap ../abyss_rc3/RED_ABYSS_LEVIATHAN_RC3_MULTICARGA.tap
"""
from pathlib import Path
import argparse, json, struct, wave, subprocess, zipfile
import numpy as np
from scipy.signal import butter,sosfilt
ROOT=Path(__file__).resolve().parent
CLOCK=1773450; RATE=44100; N=882
LEVEL=np.array([0,.009994,.014450,.021057,.030701,.045548,.064499,.107362,.126589,.204989,.292210,.372838,.492530,.635324,.805584,1.])
# Each tick: tone period, amplitude, noise period. All effects use channel C in the demo.
# mode T=tone only, TN=tone AND noise, N=noise only. No shared noise on A/B.
def sweep(a,b,vol,n0=1,n1=1):
 return [(round(p)+(round(p)%256==0),v,round(n)) for p,v,n in zip(np.geomspace(a,b,len(vol)),vol,np.linspace(n0,n1,len(vol)))]
def note(m):return round(CLOCK/(16*440*2**((m-69)/12)))
def melody(notes,vols):return [(note(n),v,1) for n,v in zip(notes,vols)]
FX=[
 ('01','Disparo_propio','T',3,[(120,12,1),(181,10,1),(245,6,1),(324,3,1)]),
 ('02','Disparo_enemigo','T',2,[(340,10,1),(286,9,1),(223,7,1),(178,4,1)]),
 ('03','Impacto','TN',4,[(208,12,5),(370,9,9),(520,5,13)]),
 ('04','Explosion','TN',5,sweep(260,990,[14,14,13,12,11,10,9,8,7,6,4,2],7,24)),
 ('05','Muerte','TN',8,sweep(310,1800,[15,15,14,14,13,13,12,12,11,11,10,10,9,9,8,8,7,7,6,5,4,3,2,1],9,31)),
 ('06','Capsula_V','T',6,melody([62,62,69,69,74,74,77,77,81,81],[11,10,12,11,13,11,12,10,8,4])),
 ('07','Vector_laser','T',5,[(560,11,1),(375,12,1),(246,13,1),(175,12,1),(213,10,1),(280,8,1),(370,5,1),(495,3,1)]),
 ('08','Rayo_abisal','TN',6,[(191,13,7),(460,12,10),(232,11,7),(588,10,14),(315,9,15),(730,7,19),(940,4,22)]),
 ('09','Alarma_jefe','T',7,[(340,11,1)]*6+[(510,10,1)]*5+[(510,0,1)]*4+[(340,11,1)]*6+[(510,9,1)]*5+[(510,5,1)]*2),
 ('10','Explosion_jefe','TN',9,sweep(260,2000,[15,15,14,15,14,13,14,13,12,13,12,11,11,10,10,9,9,8,8,7,7,6,6,5,5,4,4,3,3,2,2,1],7,31)),
 ('11','Victoria','T',9,melody([62]*5+[65]*5+[69]*5+[74]*9+[77]*5+[81]*11,[12,12,11,10,8]*3+[13,13,12,12,11,10,9,8,7]+[12,11,10,9,7]+[13,13,12,11,10,9,8,7,5,3,1])),
 ('12','Game_over','T',9,melody([62]*6+[58]*6+[53]*6+[50]*10,[12,11,10,9,8,6]*3+[11,10,9,8,7,6,5,4,2,1]))]
# AY noise: 17-bit LFSR; tone square and noise gated before DAC. Approximation at audio sample resolution.
lfsr=0x1ffff; noise_bits=np.empty(2000000,dtype=np.float32)
for i in range(len(noise_bits)):
 noise_bits[i]=lfsr&1; lfsr=(lfsr>>1)|(((lfsr^(lfsr>>3))&1)<<16)

def render(music, events, ticks):
 # music rows R0,R1,R2,R3,R8,R9; effects events (tick, name, mode, frames, priority).
 table={}; active=None; idx=0; phases=np.zeros(3); nptr=0.; out=np.zeros(ticks*N,dtype=np.float32); t=np.arange(N)/RATE
 for start,mode,frames,priority in events:table.setdefault(start,[]).append((mode,frames,priority))
 for i in range(ticks):
  for candidate in table.get(i,[]):
   if active is None or candidate[2]>=active[2]:active=candidate;idx=0
  vals=[(1,0,'T',1),(1,0,'T',1),(1,0,'T',1)]
  if music is not None:
   a,b,c,d,e,f=music[i%len(music)]; vals[:2]=[(a+256*b,max(0,int(e)-1),'T',1),(c+256*d,max(0,int(f)-1),'T',1)]
  if active:
   mode,frames,pri=active;p,v,n=frames[idx];vals[2]=(p,v,mode,n);idx+=1
   if idx==len(frames):active=None
  dest=out[i*N:(i+1)*N]
  for j,(p,v,mode,n) in enumerate(vals):
   f=CLOCK/(16*max(1,p)); ang=2*np.pi*(phases[j]+t*f)
   if v:
    if mode=='T':
     s=np.zeros(N)
     for h in range(1,min(31,int(16000/f))+1,2):s+=np.sin(ang*h)/h
     s*=2/np.pi # AC component of unipolar square
    else:
     nf=CLOCK/(16*n); noise=noise_bits[(np.floor(nptr+t*nf).astype(np.int64))%len(noise_bits)]
     s=noise if mode=='N' else noise*(np.sin(ang)>=0)
     nptr=(nptr+N*nf/RATE)%len(noise_bits)
    dest+=s*LEVEL[v]
   phases[j]=(phases[j]+N*f/RATE)%1
 out=sosfilt(butter(2,[35,9500],btype='bandpass',fs=RATE,output='sos'),out)*.70
 return out

def export(path,x):
 peak=float(np.max(np.abs(x))); assert peak<1,(path,peak)
 wav=path.with_suffix('.wav');data=np.int16(x*32767)
 with wave.open(str(wav),'wb') as w:w.setparams((1,2,RATE,0,'NONE','not compressed'));w.writeframes(data.tobytes())
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav),'-codec:a','libmp3lame','-q:a','2',str(path)],check=True);wav.unlink()
 return peak

def old_effects(tap):
 raw=tap.read_bytes();p=0;blocks=[]
 while p<len(raw):
  n=int.from_bytes(raw[p:p+2],'little');blocks.append(raw[p+3:p+1+n]);p+=n+2
 out=[]
 for off,count,mode in [(0x3a00,4,'T'),(0x3a11,4,'T'),(0x3a22,12,'TN'),(0x3a53,24,'TN'),(0x3abd,16,'T')]:
  chunk=blocks[4][off:off+4*count+1];assert chunk[-1]==0
  assert all(blocks[i][off:off+len(chunk)]==chunk for i in (13,22))
  out.append((mode,list(struct.iter_unpack('<HBB',chunk[:-1]))))
 return out

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--ost',type=Path,required=True);ap.add_argument('--tap',type=Path,required=True);a=ap.parse_args()
 assets=ROOT/'BIN';assets.mkdir(exist_ok=True);mp=ROOT/'MP3';mp.mkdir(exist_ok=True); bank=bytearray();meta=[];asm=['; RED ABYSS — original effects at 50 Hz','; mode flag: 0=tonal, 1=tone+noise, 2=noise','; tables only: integrate with existing AY IRQ mixer.']; catalog=[]
 for id,name,mode,pri,frames in FX:
  assert all(1<=p<=4095 and p%256 and 0<=v<=15 and 1<=n<=31 for p,v,n in frames)
  b=b''.join(struct.pack('<HBB',*r) for r in frames)+b'\0';(assets/f'{id}_{name}.bin').write_bytes(b)
  meta.append(dict(id=id,name=name,mode=mode,priority=pri,offset=len(bank),bytes=len(b),ticks=len(frames),ms=20*len(frames)))
  bank.extend(b);asm.append(f'abyss_sfx_{name.lower()}:');asm.extend('    db '+','.join(map(str,(p&255,p>>8,v,n))) for p,v,n in frames);asm.append('    db 0')
  x=render(None,[(8,mode,frames,pri),(65,mode,frames,pri)],125);export(mp/f'{id}_{name}.mp3',x);catalog.append(x)
 export(ROOT/'01_CATALOGO_EFECTOS.mp3',np.concatenate(catalog))
 (ROOT/'BANCO_SFX.bin').write_bytes(bank);(ROOT/'BANCO_SFX.asm').write_text('\n'.join(asm)+'\n');(ROOT/'BANCO_SFX.json').write_text(json.dumps(meta,indent=2));
 # Exact old sequence data from the three RC3 kernels; alternate old/new, repeated three times.
 old=old_effects(a.tap); comps=[]
 for (mode,frames),new in zip(old,[FX[0],FX[1],FX[3],FX[4],FX[8]]):
  for _ in range(2):comps.append(render(None,[(7,mode,frames,3),(80,new[2],new[4],new[3])],155))
 export(ROOT/'02_COMPARATIVA_RC3_NUEVOS.mp3',np.concatenate(comps))
 # 12 seconds per phase/boss; effects with natural gaps. Effects retain priority and cannot cut explosions.
 mix=[];starts=[(24,0),(39,0),(54,0),(80,1),(96,2),(110,3),(140,0),(155,0),(180,5),(220,6),(275,0),(290,1),(310,3),(348,7),(380,0),(410,4),(455,0),(500,3),(540,0)]
 for j,track in enumerate(sorted(a.ost.glob('*_50HZ.bin'))):
  rows=np.frombuffer(track.read_bytes(),dtype=np.uint8).reshape(-1,6).astype(int);events=[]
  timeline=starts if j!=3 else [(5,8),(80,0),(95,0),(110,1),(130,2),(155,0),(177,1),(200,0),(225,2),(250,6),(280,1),(310,0),(345,3),(380,0),(415,9),(480,10)]
  for st,k in timeline:
   _,_,mode,pri,frames=FX[k];events.append((st,mode,frames,pri))
  x=render(rows,events,600);export(ROOT/f'03_MEZCLA_{j+1:02}.mp3',x);mix.append(x);mix.append(np.zeros(N*30))
 assert len(mix)==8
 export(ROOT/'03_DEMO_MUSICA_Y_EFECTOS.mp3',np.concatenate(mix))
 print('BANK',len(bank),'bytes',len(FX),'effects; verified exact RC3 tables in all 3 kernels')
 print('Catalog:',len(np.concatenate(catalog))/RATE,'s; mix:',len(np.concatenate(mix))/RATE,'s')
if __name__=='__main__':main()
