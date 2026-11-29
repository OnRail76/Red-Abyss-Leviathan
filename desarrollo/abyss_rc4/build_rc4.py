from pathlib import Path
import struct,functools,operator,json,re,math
ROOT=Path(__file__).resolve().parent.parent; OUT=ROOT/'abyss_rc4';OUT.mkdir(exist_ok=True)
W=lambda x:struct.pack('<H',x)
def parse(raw):
 out=[];p=0
 while p<len(raw):
  n=int.from_bytes(raw[p:p+2],'little');v=raw[p+2:p+2+n];assert len(v)==n and functools.reduce(operator.xor,v,0)==0;out.append((v[0],bytearray(v[1:-1])));p+=n+2
 assert p==len(raw);return out
def block(f,d):
 v=bytes([f])+d;return W(len(v)+1)+v+bytes([functools.reduce(operator.xor,v,0)])
class A:
 def __init__(self,a):self.a=a;self.b=bytearray();self.l={};self.f=[]
 @property
 def pc(self):return self.a+len(self.b)
 def e(self,*v):self.b.extend(x&255 for x in v)
 def lab(self,k):self.l[k]=self.pc
 def op(self,o,n):
  self.e(o)
  if isinstance(n,str):self.f.append((len(self.b),n));self.e(0,0)
  else:self.b.extend(W(n))
 def word(self,n):
  if isinstance(n,str):self.f.append((len(self.b),n));self.e(0,0)
  else:self.b.extend(W(n))
 def call(self,n):self.op(0xcd,n)
 def jp(self,n,o=0xc3):self.op(o,n)
 def ld(self,x):self.op(0x3a,x)
 def st(self,x):self.op(0x32,x)
 def set(self,x,n):self.e(0x3e,n);self.st(x)
 def hl(self,x):self.op(0x21,x)
 def ldh(self,x):self.op(0x2a,x)
 def sth(self,x):self.op(0x22,x)
 def done(self):
  for i,k in self.f:self.b[i:i+2]=W(self.l[k])
  return bytes(self.b)
# Fixed state: last actual paging byte, mixer mode, event request, current effect priority.
PAGE=0xbab0; MODE=0xbab1; PENDING=0xbab2; PRIORITY=0xbab3; LATCH=0xbab4; START=0xdd00
# Event numbers in priority order (same-priority cues ordered deterministically).
FX_ORDER=[2,1,3,4,7,6,8,9,5,10,11,12]
# Fixed resident code. Page shadow is published before OUT; interruption in that tiny window
# restores the desired new page, after which the original OUT repeats harmlessly.
f=A(0xba00)
f.lab('page');f.e(0xc5,0x47);f.ld(0x837c);f.e(0xb0,0xf6,0x10);f.st(PAGE);f.op(1,0x7ffd);f.e(0xed,0x79,0xc1,0xc9)
f.lab('tick');f.ld(MODE);f.e(0xb7,0xc8);f.ld(PAGE);f.e(0xf5,0xe6,0x18,0xf6,4);f.op(1,0x7ffd);f.e(0xed,0x79);f.call(START);f.e(0xf1);f.op(1,0x7ffd);f.e(0xed,0x79,0xc9)
f.lab('reset');f.e(0xaf);[f.st(x) for x in (MODE,PENDING,PRIORITY,LATCH)];f.jp('mute')
f.lab('start');f.set(MODE,1);f.e(0xaf);f.st(PENDING);f.st(PRIORITY);f.jp(0x853d)
f.lab('end');f.set(MODE,2);f.e(0xaf);f.st(PRIORITY);f.ld(0x8f5f);f.e(0xfe,2,0x3e,12);f.jp('endq',0xc2);f.e(0x3e,11);f.lab('endq');f.st(PENDING);f.e(0xc9)
f.lab('mute');
for reg in (8,9,10):f.e(0x3e,reg,0x1e,0);f.call(0x5b16)
f.e(0xc9)
f.lab('clearfx');f.e(0xf3,0xaf);f.st(PENDING);f.st(PRIORITY);f.e(0x3e,10,0x1e,0);f.call(0x5b16);f.e(0xfb,0xc9)
f.lab('request');f.e(0xf5,0xc5,0x47,0xfe,6);f.jp('notcapsule',0xc2);f.e(0xaf);f.st(LATCH);f.lab('notcapsule');f.ld(PENDING);f.e(0xb8);f.jp('requestend',0xd2);f.e(0x78);f.st(PENDING);f.lab('requestend');f.e(0xc1,0xf1,0xc9)
f.lab('request_pop');f.call('request');f.e(0xf1,0xc9)
fixed=f.done();print('fixed',len(fixed),{k:hex(v) for k,v in f.l.items()});assert f.pc<=PAGE
# Existing SFX entry points retained; repurpose old mixer code in bank5.
r=A(0x5b4b)
for name,id in [('hit',3),('boss',10),('capsule',6),('ray',7),('warning',8),('laser',5)]:
 r.lab(name);r.e(0x3e,id);r.jp(f.l['request'])
# Spawn schedule exactly six positions spaced 384 pixels apart (192,576,...2112).
r.lab('spawn');r.ldh(0x8f8f)
for k,x in enumerate([192,576,960,1344,1728,2112]):
 r.op(0x11,x);r.e(0xe5,0xb7,0xed,0x52,0xe1);r.jp('spawn_yes',0xca)
r.jp(0x6fce);r.lab('spawn_yes');r.jp(0x6f63)
# Collection: 500/750 actual IRQ ticks; existing elapsed-IRQ timer remains.
r.lab('collect');r.ld(0x8f88);r.e(0xb7);r.hl(500);r.jp('duration',0xca);r.hl(750);r.lab('duration');r.sth(0x8ffa);r.call(r.l['capsule']);r.jp(0x6fce)
resident=r.done();print('resident',len(resident),hex(r.pc));assert r.pc<=0x5bcd
# Fixed extra routines in the obsolete alarm table (IM2 vector BABA untouched).
x=A(0xbabd)
x.lab('laser_once');x.ld(LATCH);x.e(0xb7);x.jp('laser_ret',0xc2);x.ld(PENDING);x.e(0xfe,6);x.jp('laser_ret',0xd2);x.ld(PRIORITY);x.e(0xfe,6);x.jp('laser_ret',0xd2);x.set(LATCH,1);x.call(r.l['laser']);x.lab('laser_ret');x.ld(0x8f68);x.e(0xc9)
x.lab('ray_begin');x.set(0x8fa4,1);x.jp(r.l['ray'])
x.lab('load_mute');x.e(0xe1);x.op(0x31,0x57f0);x.e(0xe5);x.call(f.l['reset']);x.e(0xc9)
extra=x.done();assert x.pc<=0xbb00
# Legacy entry stubs 5b24, 5b2b, 5b37, 5b3e. Preserve registers.
def event(n):return bytes([0xf5,0x3e,n,0xcd])+W(f.l['request'])+bytes([0xf1,0xc9])
# 5b24..2a only 7 bytes: use JP to common stubs in 5b??, use A clobber just as old.
def evjump(n):return bytes([0xf5,0x3e,n,0xc3])+W(f.l['request_pop'])
# Compact music data: duration in low nibble; flags in upper nibble; two MIDI notes.
# Runtime envelopes use exact approved score rules (with -1 volume to match mix demo).
OST=ROOT/'RED_ABYSS_AY_OST'; SFX=ROOT/'RED_ABYSS_SFX_AY'; files=sorted(OST.glob('*_NOTAS.bin')); meta=json.loads((SFX/'BANCO_SFX.json').read_text()); rawfx=(SFX/'BANCO_SFX.bin').read_bytes()
def music_bank(stage):
 a=A(START)
 a.lab('tick');a.ld(MODE);a.e(0xfe,1);a.jp('no_music',0xc2)
 # Select score by boss state; reset position on transition or initial start.
 a.ld(0x8f68);a.e(0xb7,0x3e,1);a.jp('track',0xca);a.e(0x3e,2);a.lab('track');a.e(0x47);a.ld('trackstate');a.e(0xb8);a.jp('same',0xca);a.e(0x78);a.st('trackstate');a.hl('stage_notes');a.e(0xfe,1);a.jp('ptrinit',0xca);a.hl('boss_notes');a.lab('ptrinit');a.sth('ptr');a.e(0xaf);a.st('remaining');a.lab('same')
 a.ld('remaining');a.e(0xb7);a.jp('frame',0xc2)
 a.ldh('ptr');a.e(0x7e,0xb7);a.jp('loadnote',0xc2);a.ld('trackstate');a.e(0xfe,1);a.hl('stage_notes');a.jp('loadnote',0xca);a.hl('boss_notes');a.lab('loadnote');a.e(0x7e,0x23,0x47,0xe6,15);a.st('remaining');a.e(0x78,0xe6,0xf0);a.st('flags');a.e(0x7e,0x23);a.st('notea');a.e(0x7e,0x23);a.st('noteb');a.sth('ptr');a.e(0xaf);a.st('age')
 a.lab('frame')
 # Bass period and volume. Accent transposes first tick up seven semitones.
 a.ld('notea');a.e(0xfe,255);a.jp('bass_silent',0xca);a.e(0x47);a.ld('age');a.e(0xb7);a.jp('bass_pitch',0xc2);a.ld('flags');a.e(0xe6,0x20);a.jp('bass_pitch',0xca);a.e(0x78,0xc6,7,0x47);a.lab('bass_pitch');a.e(0x78,0x1e,0);a.call('pitch')
 a.ld('trackstate');a.e(0xfe,2);a.jp('bass_regular',0xca)
 if stage==3:
  a.ld('age');a.e(0xfe,2,0x3e,10);a.jp('bass_vol',0xda);a.ld('remaining');a.e(0xfe,1,0x3e,7);a.jp('bass_vol',0xca);a.e(0x3e,9);a.jp('bass_vol')
 a.lab('bass_regular');a.ld('age');a.e(0xb7,0x3e,11);a.jp('bass_vol',0xca);a.ld('age');a.e(0xfe,3,0x3e,10);a.jp('bass_vol',0xda);a.ld('remaining');a.e(0xfe,1,0x3e,0);a.jp('bass_vol',0xca);a.ld('remaining');a.e(0xfe,2,0x3e,7);a.jp('bass_vol',0xca);a.e(0x3e,9);a.jp('bass_vol');a.lab('bass_silent');a.e(0xaf);a.lab('bass_vol');a.e(0x5f,0x3e,8);a.call(0x5b16)
 # Lead volume (legato flag; boss envelope distinct).
 a.ld('noteb');a.e(0xfe,255);a.jp('lead_silent',0xca);a.e(0x1e,2);a.call('pitch');a.ld('trackstate');a.e(0xfe,2);a.jp('lead_normal',0xc2);a.ld('age');a.e(0xfe,2,0x3e,10);a.jp('lead_vol',0xda);a.ld('remaining');a.e(0xfe,1,0x3e,0);a.jp('lead_vol',0xca);a.e(0x3e,9);a.jp('lead_vol');a.lab('lead_normal');a.ld('age');a.e(0xb7);a.jp('lead_tail',0xc2);a.ld('flags');a.e(0xe6,0x10,0x3e,9);a.jp('lead_vol',0xca);a.lab('lead_tail');a.ld('remaining');a.e(0xfe,3,0x3e,8);a.jp('lead_vol',0xd2);a.ld('remaining');a.e(0xfe,2,0x3e,7);a.jp('lead_vol',0xca);a.ld('flags');a.e(0xe6,0x10,0x3e,7);a.jp('lead_vol',0xc2);a.lab('lead_silent');a.e(0xaf);a.lab('lead_vol');a.e(0x5f,0x3e,9);a.call(0x5b16)
 a.ld('age');a.e(0x3c);a.st('age');a.ld('remaining');a.e(0x3d);a.st('remaining');a.jp('effects')
 a.lab('no_music');a.e(0xaf);a.st('trackstate');a.e(0x3e,8,0x1e,0);a.call(0x5b16);a.e(0x3e,9,0x1e,0);a.call(0x5b16)
 # Effect arbitration. Pending requests preempt only equal/lower priority.
 a.lab('effects');a.ld(PENDING);a.e(0x47,0xaf);a.st(PENDING);a.e(0x78,0xb7);a.jp('playfx',0xca);a.e(0x4f);a.ld(PRIORITY);a.e(0xb8);a.jp('playfx',0xd2) # equal priority ignored to let short sound finish
 a.e(0x78);a.st(PRIORITY);a.e(0x3d,0x87,0x6f,0x26,0);a.op(0x11,'fxtable');a.e(0x19,0x5e,0x23,0x56,0xeb);a.sth('fxptr')
 a.lab('playfx');a.ld(PRIORITY);a.e(0xb7);a.jp('silentfx',0xca);a.ldh('fxptr');a.e(0x7e,0xb7);a.jp('endfx',0xca)
 for reg in (4,5,10,6):a.e(0x5e,0x23,0x3e,reg);a.call(0x5b16)
 a.sth('fxptr');a.ld(PRIORITY);a.e(0x6f,0x26,0);a.op(0x11,'modes');a.e(0x19,0x5e,0x3e,7);a.jp(0x5b16)
 a.lab('endfx');a.e(0xaf);a.st(PRIORITY);a.lab('silentfx');a.e(0x3e,10,0x1e,0);a.call(0x5b16);a.e(0x3e,7,0x1e,0x38);a.jp(0x5b16)
 # A=MIDI note, E=fine register. Fixed AY write preserves BC, uses A and E.
 a.lab('pitch');a.e(0x43,0x87,0x6f,0x26,0);a.op(0x11,'periods');a.e(0x19,0x78,0x5e,0x23);a.call(0x5b16);a.e(0x78,0x3c,0x5e);a.jp(0x5b16)
 for k in ['trackstate','remaining','flags','notea','noteb','age']:a.lab(k);a.e(0)
 for k in ['ptr','fxptr']:a.lab(k);a.word(0)
 a.lab('periods')
 for n in range(128):a.word(min(4095,max(1,round(1773450/(16*440*2**((n-69)/12))))))
 a.lab('fxtable')
 for i in FX_ORDER:a.word('fx'+str(i))
 a.lab('modes');a.e(0x38,*[0x38 if meta[i-1]['mode']=='T' else 0x18 for i in FX_ORDER])
 for i in FX_ORDER:
  a.lab('fx'+str(i));m=meta[i-1];a.e(*rawfx[m['offset']:m['offset']+m['bytes']])
 for k,src in [('stage_notes',files[stage-1]),('boss_notes',files[3])]:
  a.lab(k)
  for dur,n1,n2,fl in struct.iter_unpack('BBBB',src.read_bytes()):a.e(dur|(fl<<4),n1,n2)
  a.e(0)
 v=a.done();print('audio',stage,len(v),hex(a.pc));return v,a.l

def patch(buf,base,addr,data,old=None):
 off=addr-base
 if old is not None:assert buf[off:off+len(old)]==old,(hex(addr),buf[off:off+len(old)].hex(),old.hex())
 buf[off:off+len(data)]=data
basepath=ROOT/'abyss_rc3/RED_ABYSS_LEVIATHAN_RC3_MULTICARGA.tap';bs=parse(basepath.read_bytes());before=parse(basepath.read_bytes());report=[]
for stage,j in enumerate((4,13,22),1):
 c=bs[j][1];d=bs[j+1][1];bank=bs[j+7][1];v,labels=music_bank(stage);off=START-0xc000;assert not any(bank[off:off+len(v)]),(stage,hex(START+next(i for i,x in enumerate(bank[off:off+len(v)]) if x)));bank[off:off+len(v)]=v
 patch(c,0x8000,0xba00,fixed+bytes(PAGE-0xba00-len(fixed))+bytes(5));
 # old alarm table no longer needed, but preserve IM2 vector at BABA.
 patch(c,0x8000,0xbabd,extra)
 patch(c,0x8000,0x828a,b'\xc3'+W(f.l['page'])+bytes(12));
 patch(c,0x8000,0xbebb,b'\xcd'+W(f.l['tick']),bytes.fromhex('cd7c5b'))
 patch(c,0x8000,0x8076,b'\xcd'+W(f.l['start']),bytes.fromhex('cd3d85'))
 patch(c,0x8000,0xa010,b'\xcd'+W(f.l['reset'])+b'\xc9\0\0',bytes.fromhex('3e0132f58fc9'))
 for addr,n in [(0x5b24,2),(0x5b2b,4),(0x5b37,9),(0x5b3e,1)]:patch(c,0x8000,addr+0x4500,evjump(n))
 patch(c,0x8000,0x5b4b+0x4500,resident)
 # Legacy tick no longer called; avoid overwriting resident stubs with additional hooks.
 patch(c,0x8000,0xbec5,b'\xc3'+W(f.l['clearfx']))
 patch(c,0x8000,0xb968,b'\xcd'+W(r.l['warning'])+b'\0\0\0',bytes.fromhex('21bdba22f68f'))
 patch(c,0x8000,0x8722,b'\xc3'+W(f.l['end']),bytes.fromhex('01fdff'))
 patch(c,0x8000,0x9e5c,b'\xcd'+W(r.l['hit']),bytes.fromhex('cd2b5b'))
 patch(c,0x8000,0x9e6f,b'\xcd'+W(r.l['boss']),bytes.fromhex('cd375b'))
 patch(d,0x6000,0x6f52,b'\xc3'+W(r.l['spawn'])+bytes(14),bytes.fromhex('3a8f8fb7c2ce6f3a908fe601fe01c2ce6f'))
 patch(d,0x6000,0x6fbb,b'\xc3'+W(r.l['collect'])+bytes(12),bytes.fromhex('212c0122fa8f21697222f68fc3ce6f'))
 patch(d,0x6000,0x6fde,b'\xcd'+W(x.l['laser_once']),bytes.fromhex('3a688f'))
 # Mute the chip immediately after confirmation, before ROM tape I/O.
 loaderbank=bs[j+8 if stage<3 else j+6][1];lo=0x3d00 if stage<3 else 0x2900; sig=bytes.fromhex('f331f057ed56');at=loaderbank.index(sig,lo,lo+512);loaderbank[at+1:at+4]=b'\xcd'+W(x.l['load_mute'])
 if stage==3:
  patch(c,0x8000,0xa4a4,b'\xcd'+W(x.l['ray_begin'])+b'\0\0',bytes.fromhex('3e0132a48f'))
  # The 30-byte string overlaps the next routine by its missing NUL. Remove redundant leading inverted exclamation glyph, preserve full text and add NUL.
  patch(c,0x8000,0xa478,b'HERALDO DEL ABISMO SE ACERCA!\0',bytes.fromhex('7f')+b'HERALDO DEL ABISMO SE ACERCA!')
  patch(c,0x8000,0xa4b6,b'\xc3'+W(0x5fbb)) if False else None
 # Initial mixer mode must be reset in phase start; bank 4 score data pristine on load.
 # Verify unchanged blocks and maps; final is untouched.
 report.append({'phase':stage,'audio_bank':4,'audio_start':hex(START),'audio_end':hex(START+len(v)),'capsules':[192,576,960,1344,1728,2112],'normal_ticks':500,'hardcore_ticks':750,'labels':{k:hex(x) for k,x in labels.items()}})
raw=b''.join(block(f,d) for f,d in bs);assert parse(raw)==bs;assert bs[-1]==before[-1];assert [len(x[1]) for x in bs]==[len(x[1]) for x in before];p=OUT/'RED_ABYSS_LEVIATHAN_RC4_MULTICARGA.tap';p.write_bytes(raw);(OUT/'BUILD.json').write_text(json.dumps(report,indent=2));print(p,len(raw))
