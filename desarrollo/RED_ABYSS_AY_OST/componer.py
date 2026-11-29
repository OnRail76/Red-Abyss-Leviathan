import numpy as np, wave, struct, json, subprocess
from pathlib import Path
from scipy.signal import butter,sosfilt
ROOT=Path(__file__).resolve().parent
CLOCK=1773450; RATE=44100; TICK=50; N=RATE//TICK
# Original melodies, relative to root (semitones). None = rest; each slot 1/16 note.
# Harmony entries (bass offset, chord quality), 8-bar cycle repeated with new lead phrases.
TRACKS=[
 dict(id='01',name='Bajo_el_hielo',bpm=108,root=38,style='ice',harm=[(0,'m'),(0,'m'),(-2,'M'),(-2,'M'),(-4,'M'),(-4,'M'),(-5,'m'),(-5,'M')],
      motifs=[[12,None,None,19,None,17,None,None,15,None,14,None,12,None,None,None],[12,None,15,None,17,None,None,19,None,None,17,None,14,None,None,None],[10,None,None,17,None,15,None,None,14,None,12,None,10,None,None,None],[14,None,17,None,19,None,None,None,17,None,15,None,14,None,None,None],[8,None,None,15,None,14,None,None,12,None,10,None,8,None,None,None],[12,None,15,None,17,None,None,None,15,None,12,None,10,None,None,None],[7,None,None,14,None,15,None,None,12,None,10,None,7,None,None,None],[11,None,14,None,17,None,None,None,14,None,11,None,9,None,None,None]]),
 dict(id='02',name='Brecha_termica',bpm=112,root=40,style='industrial',harm=[(0,'m'),(0,'m'),(1,'M'),(0,'m'),(-3,'M'),(-3,'M'),(-2,'m'),(-1,'dim')],
      motifs=[[12,None,12,None,19,None,None,18,17,None,15,None,12,None,10,None],[12,None,None,15,12,None,19,None,18,None,15,None,12,None,None,None],[13,None,13,None,20,None,None,19,17,None,16,None,13,None,11,None],[12,None,None,15,19,None,17,None,15,None,12,None,10,None,None,None],[9,None,9,None,16,None,None,15,14,None,12,None,9,None,None,None],[12,None,None,16,19,None,16,None,15,None,12,None,9,None,None,None],[10,None,10,None,17,None,None,18,17,None,14,None,10,None,None,None],[11,None,14,None,17,None,20,None,17,None,14,None,11,None,10,None]]),
 dict(id='03',name='Zona_crepuscular',bpm=102,root=36,style='abyss',harm=[(0,'m'),(0,'m'),(3,'M'),(1,'m'),(-4,'M'),(-4,'M'),(-3,'m'),(-1,'dim')],
      motifs=[[19,None,None,None,18,None,None,None,15,None,None,14,None,None,None,None],[12,None,None,None,15,None,None,None,19,None,None,None,18,None,None,None],[15,None,None,None,22,None,None,None,19,None,None,17,None,None,None,None],[13,None,None,None,20,None,None,None,18,None,None,None,16,None,None,None],[20,None,None,None,19,None,None,None,15,None,None,12,None,None,None,None],[8,None,None,None,12,None,None,None,15,None,None,None,19,None,None,None],[9,None,None,None,16,None,None,None,18,None,None,15,None,None,None,None],[11,None,None,None,17,None,None,None,20,None,None,None,14,None,None,None]]),
 dict(id='04',name='Danmaku',bpm=144,root=38,style='boss',harm=[(0,'m'),(0,'m'),(1,'M'),(1,'M'),(-4,'M'),(-2,'M'),(-5,'m'),(-1,'dim')],
      motifs=[[12,19,None,12,15,None,17,None,19,17,None,15,12,None,10,None],[12,None,19,17,15,None,19,None,24,None,19,17,15,None,12,None],[13,20,None,13,16,None,18,None,20,18,None,16,13,None,11,None],[13,None,20,18,16,None,20,None,25,None,20,18,16,None,13,None],[8,15,None,8,12,None,15,None,20,19,None,15,12,None,8,None],[10,17,None,10,14,None,17,None,22,20,None,17,14,None,10,None],[7,14,None,7,10,None,14,None,19,17,None,14,10,None,7,None],[11,17,None,11,14,None,20,None,23,20,None,17,14,None,11,None]])]

def period(n):return max(1,min(4095,round(CLOCK/(16*440*2**((n-69)/12)))))
def events(d):
    # 32 bars. Sections A, B, A', C; end on turnaround into initial motif.
    style=d['style']; root=d['root']; bpm=d['bpm']; rows=[]; compact=bytearray()
    for bar in range(32):
        idx=bar%8; sec=bar//8; off,quality=d['harm'][idx]; third=3 if quality!='M' else 4; fifth=6 if quality=='dim' else 7
        bass={
            'ice':[0,None,0,12,0,None,7,None,0,None,0,12,0,None,7,None],
            'industrial':[0,0,None,0,12,None,0,7,0,0,None,0,12,None,6,7],
            'abyss':[0,None,None,7,0,None,None,12,0,None,None,7,0,None,None,third],
            'boss':[0,0,12,0,7,0,12,0,0,0,12,0,7,0,12,7]
        }[style]
        for step in range(16):
            b=bass[step]; lead=d['motifs'][idx][step]; sustain=False
            if sec==1:
                # Contrasting arpeggio section, lower register and alternating rests.
                chord=[12,12+third,12+fifth,24]
                lead=off+chord[(step//2+idx)%4] if step%2==0 else None
                if style=='abyss' and step%4==2: lead=None
            elif sec==2:
                if lead is not None and (idx in (1,3,5) and step in (0,4,8)):lead+=12
                if lead is None and step in (7,15) and style!='abyss':lead=off+12+fifth
            elif sec==3:
                if lead is not None and step in (4,8,12):lead+= 5 if style=='abyss' else 0
                if lead is None and step in (3,11) and style in ('ice','boss'):lead=off+12+third
            # Longer melodic notes in calm passages; explicit gaps for effects.
            if lead is None and step>0 and style in ('ice','abyss') and d['motifs'][idx][step-1] is not None and sec!=1:
                lead=d['motifs'][idx][step-1]; sustain=True
            # Slightly vary bass turnaround on last 16th.
            if step==15 and idx==7:b=7 if style!='abyss' else None
            bnote=None if b is None else root+off+b
            lnote=None if lead is None else root+12+lead
            t0=round((bar*16+step)*60/bpm/4*50); t1=round((bar*16+step+1)*60/bpm/4*50)
            n=t1-t0
            compact.extend((n,255 if bnote is None else bnote,255 if lnote is None else lnote,(1 if sustain else 0)|(2 if step%4==0 else 0)))
            for j in range(n):
                # AY volume envelopes: no full-volume sustained notes. Staccato bass; lead articulation.
                ba=0 if bnote is None else (12 if j==0 else 11 if j<3 else 10 if j<n-2 else 8 if j<n-1 else 0)
                if style=='abyss' and bnote is not None:ba=11 if j<2 else 10 if j<n-1 else 8
                lv=0 if lnote is None else (10 if j==0 and not sustain else 9 if j<max(2,n-2) else 8 if j<n-1 or sustain else 0)
                if style=='boss' and lnote is not None:lv=11 if j<2 else 10 if j<n-1 else 0
                bp=period(bnote) if bnote is not None else 1
                lp=period(lnote) if lnote is not None else 1
                # one-tick downward attack on bass downbeats (electronic kick-like accent, no noise).
                if bnote is not None and step%4==0 and j==0:bp=period(bnote+7)
                rows.append((bp,lp,ba,lv))
    return rows, bytes(compact)

def expand_compact(blob,style):
    out=[]
    for n,b,l,flags in struct.iter_unpack('BBBB',blob):
        sustain=bool(flags&1); accent=bool(flags&2)
        for j in range(n):
            ba=0 if b==255 else (12 if j==0 else 11 if j<3 else 10 if j<n-2 else 8 if j<n-1 else 0)
            if style=='abyss' and b!=255:ba=11 if j<2 else 10 if j<n-1 else 8
            lv=0 if l==255 else (10 if j==0 and not sustain else 9 if j<max(2,n-2) else 8 if j<n-1 or sustain else 0)
            if style=='boss' and l!=255:lv=11 if j<2 else 10 if j<n-1 else 0
            bp=period(b+7 if accent and j==0 else b) if b!=255 else 1
            lp=period(l) if l!=255 else 1
            out.append((bp,lp,ba,lv))
    return out

def encode(rows):
    # Independent channel event streams, one event = duration ticks, 12-bit period, volume.
    # Rest uses period 1 and vol 0. Zero duration marks loop end.
    streams=[]
    for ci in range(2):
        out=bytearray(); last=None; count=0
        for row in rows:
            val=(row[ci],row[ci+2]);val=(1,0) if val[1]==0 else val
            if val!=last or count==255:
                if count:out+=struct.pack('<BHB',count,*last)
                last=val; count=0
            count+=1
        if count:out+=struct.pack('<BHB',count,*last)
        out.append(0);streams.append(bytes(out))
    return streams

def decode(blob):
    result=[];i=0
    while blob[i]:
        dur,p,v=struct.unpack_from('<BHB',blob,i);i+=4;result.extend([(p,v)]*dur)
    assert i==len(blob)-1
    return result

def render(rows):
    # Tone-only AY approximation: hardware period + logarithmic 16-step DAC.
    # Bandlimited square via harmonics, continuous phase, no studio effects.
    levels=np.array([0,0.009994,0.014450,0.021057,0.030701,0.045548,0.064499,0.107362,0.126589,0.204989,0.292210,0.372838,0.492530,0.635324,0.805584,1.0])
    out=np.zeros(len(rows)*N,dtype=np.float32); phase=[0.,0.]; t=np.arange(N)/RATE
    for i,row in enumerate(rows):
        dest=out[i*N:(i+1)*N]
        for ch in range(2):
            p=row[ch]; v=row[ch+2]; f=CLOCK/(16*p)
            if v:
                ang=2*np.pi*(phase[ch]+t*f); s=np.zeros(N)
                for h in range(1,min(31,int(18000/f))+1,2):s+=np.sin(ang*h)/h
                dest+=s*(4/np.pi)*levels[v]*.68
            phase[ch]=(phase[ch]+N*f/RATE)%1
    out=sosfilt(butter(2,[35,11000],btype='bandpass',fs=RATE,output='sos'),out)
    # Fixed output gain for all themes; short preview boundary fade only.
    out*=.75
    fade=int(.006*RATE);out[:fade]*=np.linspace(0,1,fade);out[-fade:]*=np.linspace(1,0,fade)
    assert np.max(np.abs(out))<1
    return np.int16(out*32767)

if __name__=='__main__':
    meta=[]
    for d in TRACKS:
        rows,compact=events(d); streams=encode(rows); prefix=d['id']+'_'+d['name']
        assert expand_compact(compact,d['style'])==rows
        (ROOT/f'{prefix}_NOTAS.bin').write_bytes(compact)
        for ch,b in enumerate(streams):
            decoded=decode(b);assert len(decoded)==len(rows)
            assert all(v==r[ch+2] and (v==0 or p==r[ch]) for (p,v),r in zip(decoded,rows))
            (ROOT/f'{prefix}_AY_{"AB"[ch]}.bin').write_bytes(b)
        # Raw frames: R0,R1,R2,R3,R8,R9 in that order. No writes to C or noise mixer.
        raw=bytes(x for pa,pb,va,vb in rows for x in (pa&255,pa>>8,pb&255,pb>>8,va,vb))
        (ROOT/f'{prefix}_50HZ.bin').write_bytes(raw)
        wav=ROOT/f'{prefix}.wav'; audio=render(rows)
        with wave.open(str(wav),'wb') as w:w.setparams((1,2,RATE,0,'NONE','not compressed'));w.writeframes(audio.tobytes())
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav),'-codec:a','libmp3lame','-q:a','2','-metadata',f'title={d["name"].replace("_"," ")}','-metadata','album=RED ABYSS LEVIATHAN - AY demos',str(ROOT/f'{prefix}.mp3')],check=True)
        wav.unlink()
        meta.append(dict(tema=prefix,bpm=d['bpm'],ticks=len(rows),seconds=len(rows)/50,bytes_notas=len(compact),bytes_streams=sum(map(len,streams)),peak=float(np.max(np.abs(audio.astype(float)))/32768)))
        print(meta[-1],flush=True)
    (ROOT/'TEMAS.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
