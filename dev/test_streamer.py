# Runs the game's own code with Streamer Mode put in (Unicorn). Usage: python3 test_streamer.py <Epitaph.exe> <folder>
# The folder holds checkouts of the plugins FlashMail (its dev/test_mail.py is the emulator used here) NotificationSounds and AddOnsMenu; all is run without them and in both orders.
import sys,struct,re,random,itertools
from os.path import dirname,abspath,join
h=dirname(abspath(__file__)); tools=sys.argv[2] if len(sys.argv)>2 else join(h,'../..')
sys.argv=[sys.argv[0],sys.argv[1],join(tools,'NotificationSounds')]; sys.path.insert(0,join(tools,'FlashMail/dev'))
import test_mail as t
from test_mail import *; h=dirname(abspath(__file__))
def part(name,src,gen):
    src,gen=(open(f).read() for f in (src,gen))
    g=gen[gen.index(f'byte[] {name} ='):]; b=bytearray(int(x,16) for x in re.findall(r'0x([0-9A-F]{2})\b',g[:g.index('];')]))
    T=[int(x,0) for x in re.findall(r'0x[0-9A-F]+|\b0\b',src[src.index(f'long[] {name}Table'):].split('];')[0].split('=')[1])]
    P=[(int(a),int(x,16)) for a,x in re.findall(r'\((\d+), 0x([0-9A-F]+)\)',src[src.index(f'{name}Places ='):].split('];')[0])]
    e=gen[gen.index(f'{name}Expected ='):]; e=e[:e.index('\n    ];')]
    E=[(0x1406C2EA0+(-1 if m[1] else 1)*int(m[2],16),bytes(int(x,16) for x in re.findall(r'0x([0-9A-F]{2})\b',m[3]))) for m in re.finditer(r'\((-?)0x([0-9A-F]+),\s*\[(.*?)\]\)',e,re.S)]
    return b,T,P,E
S_=part('Streamer',join(h,'../StreamerMode/Streamer.cs'),join(h,'../StreamerMode/Code.cs')); A_=part('Menu',join(tools,'AddOnsMenu/AddOnsMenu/Menu.cs'),join(tools,'AddOnsMenu/AddOnsMenu/Code.cs')); assert (len(A_[1]),len(A_[2]),len(A_[3]),len(S_[1]),len(S_[2]),len(S_[3]))==(20,6,17,18,12,15)
AN,MN=0x70000000,0x71000000                                                                  # our notes
WHERE={'F':(FM,NOTES,CAVE),'N':(NS,NNOTES,NCAVE),'A':(A_,MN,CAVE+0x50000),'S':(S_,AN,CAVE+0x60000)}
def emulator(mode):
    u=Uc(UC_ARCH_X86,UC_MODE_64); u.mem_map(0x140000000,0x4200000)
    for v,r,n in ((0x1000,0x400,0x1544000),(0x1545000,0x1544400,0x2b3ce00),(0x4082000,0x4081200,0x53400)): u.mem_write(0x140000000+v,d[r:r+n])
    for a in (NOTES,CAVE,HEAP,MENU,STK,OUT,AN,MN): u.mem_map(a,0x100000)
    for m in mode:
        (b,T,P,E),notes,cave=WHERE[m]
        for a,x in E: assert bytes(u.mem_read(a,len(x)))==x,('changed by another addon',m,hex(a))
        b=bytearray(b); k=len(P); off=struct.unpack('<%dI'%(k+1),b[:4*k+4])
        for i,a in enumerate(T): struct.pack_into('<Q',b,off[k]+8*i,a or notes)
        assert len(b)<=4096; u.mem_write(cave,bytes(b))
        for k,a in P:
            op=0xE8 if u.mem_read(a,1)[0]==0xE8 else 0xE9
            assert (a+(op==0xE8))//8==(a+4)//8
            u.mem_write(a,bytes([op])+struct.pack('<i',cave+off[k]-(a+5)))
    for a,v in ((0x141545990,0x140000100),(0x141545998,0x140000200),(0x1415451C8,0x140000400),(0x141545310,0x140000500),(0x141545360,0x140000500)): u.mem_write(a,struct.pack('<Q',v))
    who=[None]; u.hook_add(UC_HOOK_CODE,lambda *a:who[0].hook(*a),begin=0x140000000,end=0x1441fffff); return u,who
t.emulator=emulator
class H(G):
    def __init__(s,mode=None):
        G.__init__(s,t.MODE if mode is None else mode); s.w(MENU+0x51D6,0); s.u.mem_write(AN,bytes(0x20000)); s.glyphs=[]
    def hook(s,u,a,n,_):
        if a==0x1406379C0 and a not in s.stop:
            s.glyphs.append((s.reg('RCX'),s.reg('RDX'),bytes(u.mem_read(s.reg('R8'),s.reg('R9'))),[s.arg(4+i) for i in range(6)])); s.ret(1)
        elif a==0x140794BA0 and a not in s.stop:                                        # the lines of a message; its first 8 bytes say how many here
            o,e=s.reg('RCX'),s.reg('RDX'); k=s.q(e); p=s.alloc(16*k); s.put(p,b''.join(struct.pack('<QQ',e,i) for i in range(k))); s.q(o,k); s.q(o+8,p); s.q(o+16,k); s.ret(o)
        else: G.hook(s,u,a,n,_)
    def go(s,start,stop,flags=None,**r):
        regs={x:0x2200+i for i,x in enumerate(('RAX','RBX','RCX','RDX','RSI','RDI','R8','R9','R10','R11','R12','R13','R14','R15'))}; regs.update(RSP=STK+0x30000,RBP=STK+0x40000); regs.update(r)
        for x,v in regs.items(): s.reg(x,v)
        s.stop=set(stop); s.at=None; s.u.emu_start(start,0,count=9000000); assert s.at in s.stop,hex(s.reg('RIP'))
        return {x:s.reg(x) for x in regs}
    def put(s,a,b): s.u.mem_write(a,b); return a
NTH=0x140717EB0; n=0
def eq(a,b):
    global n
    n+=1; assert a==b,(a,b)
CHARS='abcXYZ019 _-.:[]()\u3042\u30a2\u6f22'
def names_in(g,ns,me='Izik'):
    """Spreads names over the game's lists"""
    x=OUT+0x20000; k=0
    def w(a,z):
        nonlocal x
        z=z.encode(); g.put(x,z); g.q(a+8,x); g.q(a+16,len(z)); g.q(a,len(z)); x+=len(z)+3
    w(MENU+0x2770,me); g.q(MENU+0xE58,-1); parts=[ns[i::7] for i in range(7)]
    for (p,c,size),part in zip(((0xC80,0xC88,0xA8),(0xCB0,0xCB8,0xB0),(0xCC8,0xCD0,0xA8),(0xCE0,0xCE8,0xA8),(0xE60,0xE68,0xA8),(0x15A0,0x15A8,0x38)),parts):
        a=OUT+0x40000+k*0x8000; k+=1; g.q(MENU+p,a); g.q(MENU+c,len(part))
        for i,z in enumerate(part): w(a+i*size,z)
    g.q(MENU+0xE58,8); a=OUT+0x80000; cap=max(8,len(parts[6])+3); first=cap-2; g.q(MENU+0x6d8,cap); g.q(MENU+0x6e0,a); g.q(MENU+0x6e8,first); g.q(MENU+0x6f0,len(parts[6]))
    for i,z in enumerate(parts[6]): w(a+(first+i)%cap*0x48,z)
def frame(g):
    r=g.go(0x1406B4660,(0x1406B4665,),RCX=MENU)
    for i,x in enumerate(('RAX','RBX','RCX','RDX','RSI','RDI','R8','R9')):
        if x!='RAX': eq(r[x],MENU if x=='RCX' else 0x2200+i)
    eq((r['RSP'],g.q(r['RSP']),g.q(r['RSP']+8),g.q(r['RSP']+16)),(STK+0x30000-24,0x2200+12,0x2200+13,STK+0x40000))
def text(g,z):
    a=g.put(OUT+0xA0000,z); g.glyphs=[]; sp=STK+0x30000
    for i in range(6): g.q(sp+0x20+8*i,0x900+i)
    r=g.go(0x14063C9F3,(0x14063C9F8,),RCX=1,RDX=2,R8=a,R9=len(z)); eq(r['RSP'],sp); eq([r[x] for x in ('RBX','RSI','RDI','R12','R13','R14','R15','RBP')],[0x2201,0x2204,0x2205,0x220a,0x220b,0x220c,0x220d,STK+0x40000])
    (c,f,out,rest),=g.glyphs; eq((c,f,rest),(1,2,[0x900+i for i in range(6)])); eq(bytes(g.u.mem_read(a,len(z))),z); return out
def small(g,z,whole=False):
    a=g.put(OUT+0xA0000,z); sp=STK+0x30000                                         # from the call on, as the chat box does
    opt=g.put(OUT+0xB0000,bytes(0x40)); g.put(opt+0x2a,b'\1'); g.q(sp+0x20,a); g.q(sp+0x28,len(z)); g.q(sp+0x30,0x80); g.q(sp+0x38,opt); g.q(sp+0x40,0xf1); out=[]; g.stop=set()
    for i in range(6,10): g.u.reg_write(R['XMM%d'%i],i)
    regs={x:0x2200+i for i,x in enumerate(('RBX','RSI','RDI','R12','R13','R14','R15','RBP'))}; at=0x1406F65D3
    for x,v in regs.items(): g.reg(x,v)
    g.reg('RSP',sp); g.reg('RCX',11); g.reg('RDX',12)
    while True:
        g.stop={0x1407E78D0,0x1407DFF80,0x1407E92E0,0x14060C9D0,0x1406F65D8}; g.at=None; g.u.emu_start(at,0,count=2000000); assert g.at,hex(g.reg('RIP'))
        if g.at==0x1406F65D8: break
        assert g.reg('RCX')!=0
        if g.at==0x1407E78D0: eq(g.reg('RDX'),12); out.append(bytes(g.u.mem_read(g.arg(4),g.arg(5))))
        g.ret(); at=g.reg('RIP')
    eq({x:g.reg(x) for x in regs},regs); eq(g.reg('RSP'),sp); eq([g.u.reg_read(R['XMM%d'%i]) for i in range(6,10)],[6,7,8,9]); eq(bytes(g.u.mem_read(a,len(z))),z); return b''.join(out)
al=lambda c:c.isascii() and c.isalnum()
def shorts(ns,me):
    return {w[:8] for m in ns if m!=me and m.split() for w in (m.strip(' ').split(' ')[0],m.strip(' ').split(' ')[-1])}
def want(z,ns,me):
    o='';i=0; sh=[w for w in shorts(ns,me) if z.startswith(w+':')]
    while i<len(z):
        b=''
        for m in ns+[me]:
            if len(m.encode())>len(b.encode()) and z.startswith(m,i) and not(i and al(z[i-1]) and al(m[0])) and not(z[i+len(m):] and al(z[i+len(m)]) and al(m[-1])) and (len(m.encode())>1 or z==m): b=m
        if i==0 and sh and len(max(sh,key=len).encode())>len(b.encode()): b=max(sh,key=len)
        if not b: o+=z[i]; i+=1
        else: o+=b if b==me else ''.join('*' if c.isascii() else '**' for c in b); i+=len(b)
    return o
def streamer():
    rnd=random.Random(4)
    g=H(); names_in(g,['Friend','Pip','\u3042\u3044','Pip Rose','A']); g.i(AN,1); frame(g); eq(g.i(AN+8)>=5,True)
    for z,w in (('Friend','******'),('Friend: hi Pip!','******: hi ***!'),('Friendly Pipit','Friendly Pipit'),('Pip Rose and Izik','******** and Izik'),('\u3042\u3044','****'),('A','*'),('A dog','A dog'),('',''),('nothing','nothing'),('friend','friend')): eq(text(g,z.encode()).decode(),w)
    g=H(); names_in(g,['bluebird','SilverGardens','Pip Rose']); g.i(AN,1); frame(g)
    for z,w in (('bluebird:no','********:no'),('SilverGardens:Awww! ok!','*************:Awww! ok!'),('SilverGa: hi bluebird','********: hi ********'),('Pip:x','***:x'),('Rose: x','****: x'),('the SilverGa: x','the SilverGa: x'),('Pip is here','Pip is here')): eq(small(g,z.encode()).decode(),w)
    crowd=['bluebird','SilverGardens','Pip Rose','Sil','r1','r2','r3','bluebird','Pip Thorn','SilverGardens']    # names_in makes the 2nd and 9th friends; one of them is also nearby
    for names in (1,2):                                                                                     # 2: friends may show
        g=H(); g.i(AN,names); names_in(g,crowd); frame(g); frame(g)
        for z,w in (('SilverGardens: hi bluebird','SilverGardens: hi ********'),('SilverGa: hi Sil','SilverGa: hi ***'),('Pip Thorn, Pip Rose','Pip Thorn, ********'),('Pip: x','***: x'),('Thorn: Izik','Thorn: Izik')):
            if names==1: w=want(z,crowd,'Izik')
            eq((text(g,z.encode()).decode(),small(g,z.encode()).decode()),(w,w))
        g.q(MENU+0xCB8,0); g.q(MENU+0xCD0,0); frame(g); eq(text(g,b'SilverGardens'),b'*************')      # not a friend any more
    z=b'x bluebird '*700; eq(small(g,z),z.replace(b'bluebird',b'********'))
    g.i(AN,0); eq((text(g,b'bluebird'),small(g,b'bluebird')),(b'bluebird',)*2)                                                          # off
    g=H(); names_in(g,['Friend']); frame(g); eq(g.i(AN+8),0)
    for _ in range(60):
        ns=[]
        while len(ns)<rnd.randint(1,30):
            z=''.join(rnd.choice(CHARS) for _ in range(rnd.randint(1,5))).strip()
            if z and z!='Izik' and z not in ns: ns.append(z)
        me=rnd.choice(['Izik','ab','X']); ns=[x for x in ns if x!=me]; g=H(); g.i(AN,1); names_in(g,ns,me); frame(g); frame(g); eq(g.i(AN+8)>=len(ns),True)
        for _ in range(25):
            z=''.join(rnd.choice([rnd.choice(CHARS),rnd.choice(CHARS),rnd.choice(ns),me]) for _ in range(rnd.randint(0,25))); eq(text(g,z.encode()).decode(),want(z,ns,me)); eq(small(g,z.encode()).decode(),re.sub('[^ -~]','?',want(z,ns,me)))   # the small font has no Japanese
    g=H(); g.i(AN,1); names_in(g,['Friend']); frame(g); z=b'x Friend '*3000; eq(text(g,z),z.replace(b'Friend',b'******')); z=z[:2997]; eq(text(g,z),z.replace(b'Friend',b'******'))   # long texts
    for i in range(12): names_in(g,['N%dx%d'%(i,j) for j in range(120)]); frame(g)                             # full: starts over
    assert g.i(AN+8)<=1024; frame(g); eq(text(g,b'N11x7 N11x119'),b'***** *******')
    g=H(); g.i(AN,1); g.q(MENU+0x6d8,0); frame(g); eq(g.i(AN+8),0)                                      # before the login: nothing there
    for hide,typing,logged in itertools.product((0,1),(0,1),(0,1)):
        g=H(); g.i(AN+4,hide); g.b(MENU+0x5346,logged); g.q(MENU+0x17E0,5 if typing else -1); g.b(MENU+0x82c,1)
        g.u.reg_write(R['XMM6'],0x3f000000); r=g.go(0x1406F2B75,(0x1406F2B8F,0x1406F2B9B),RSI=MENU); eq(g.at,0x1406F2B9B if not logged or hide and not typing else 0x1406F2B8F); eq([r[x] for x in ('RBX','RCX','RDX','RSI','RDI','R8','R9','R10','R11','R12','RSP')],[0x2201,0x2202,0x2203,MENU,0x2205,0x2206,0x2207,0x2208,0x2209,0x220a,STK+0x30000])
        g.q(MENU+0x6f0,3); r=g.go(0x1406F5B94,(0x1406F5BA0,0x1406F5BD2),RDX=MENU); eq((g.at,r['RCX'],r['RAX'],r['RDX'],r['RSI'],r['RSP']),(0x1406F5BD2 if hide else 0x1406F5BA0,3,0x2200,MENU,0x2204,STK+0x30000))
        [g.q(STK+0x406E0+8*i,v) for i,v in enumerate((0,0x2206,0x2207))]; r=g.go(0x1406D85AA,(0x1406D85D6,0x1406D85DC),RSI=MENU); eq((g.at,r['RSI'],r['RSP']),(0x1406D85DC if hide else 0x1406D85D6,MENU,STK+0x30000)); hide or eq((r['RCX'],r['RDX'],r['R8'],r['R9']),(MENU+0x1680,0x2205,0x2206,0x2207))
def party():
    """Only party chat: which messages the chat box counts, draws, steps over and wakes up for"""
    rnd=random.Random(7); C=MENU+0x650; g=H()
    def call(a,**r):
        g.q(STK+0x30008,0x140000F00); r['RSP']=STK+0x30008; keep={x:g.reg(x) for x in ('RBX','RSI','RDI','R12','R13','R14','R15')}
        x=g.go(a,(0x140000F00,),**r); eq({k:x[k] for k in keep},{'RBX':0x2201,'RSI':0x2204,'RDI':0x2205,'R12':0x220a,'R13':0x220b,'R14':0x220c,'R15':0x220d}); eq(x['RSP'],STK+0x30010); return x
    for turn in range(400):
        only,tab,world,mute=turn%4%3,rnd.randint(0,4),rnd.randint(0,1),rnd.randint(0,1); note=(0,1,2,2)[turn%4]; g.heap=HEAP; g.live={}
        g.i(AN+4,note); g.b(C+0xF1,tab); g.b(C+0xBE,world); g.b(C+0xF0,mute)
        cap=rnd.randint(1,24); n_=rnd.randint(0,cap); head=rnd.randrange(cap); L=OUT+0x40000; msgs=[]
        for i in range(n_):
            kind,ch,fl,lines=rnd.choice((0,0,1,2,4)),rnd.randint(0,3),rnd.random()<.2,rnd.randint(1,3); msgs.append((kind,ch,fl,lines)); a=L+(head+i)%cap*0x48
            g.put(a,b'\x99'*0x48); g.q(a,lines); g.b(a+0x46,kind); g.b(a+0x35,ch); g.b(a+0x34,fl)
        for o,v in ((0x88,cap),(0x90,L),(0x98,head),(0xA0,n_)): g.q(C+o,v)
        def shown(m):
            kind,ch,fl,_=m
            if note==2 and kind!=4 and ch!=1: return False
            if mute and fl: return False
            if kind==4: return tab==4
            if ch==3: return True
            return tab<4 and (ch!=2 or world==1) and tab in (0,ch+1)
        want=[(i,L+(head+i)%cap*0x48,j) for i,m in enumerate(msgs) if shown(m) for j in range(m[3])]
        eq(call(0x140795630,RCX=C)['RAX'],len(want)); eq(g.live,{})
        top=min(n_,cap-head); state=OUT+0x90000; got=[]
        def start():
            g.put(state,bytes(0x100)); [g.q(state+8*i,v) for i,v in enumerate((L+head*0x48,L+(head+top)*0x48,L,L+(n_-top)*0x48,0,C,C))]
        start()
        while True:
            call(0x1407168A0,RCX=OUT+0x91000,RDX=state)
            if not g.q(OUT+0x91000): break
            got.append((g.q(OUT+0x91008),g.q(OUT+0x91010),g.q(OUT+0x91018)))
        eq(got,want)
        for k in {0,1,len(want)//2,max(0,len(want)-1),len(want),len(want)+3}:                      # the k-th line
            start(); call(NTH,RCX=OUT+0x91000,RDX=state,R8=k); eq(g.q(OUT+0x91000)!=0,k<len(want))
            if k<len(want): eq((g.q(OUT+0x91008),g.q(OUT+0x91010),g.q(OUT+0x91018)),want[k])
        for i,m in enumerate(msgs[:6]):
            a=L+(head+i)%cap*0x48; X=OUT+0x92000; g.q(X,X+0x40); g.q(X+0x40,X+0x80); g.q(X+0x80,C); g.q(X+0x60,X+0xC0); g.q(X+0xC0,i); g.q(X+0x58,X+0x80); g.q(STK+0x30008,0x140000F00)
            x=g.go(0x1407B51E0,(0x140000F00,0x140794BA0),RSP=STK+0x30008,RCX=X,RDX=a); eq(g.at==0x140794BA0,shown(m)); eq((x['RDX'],0) if shown(m) else (x['RAX'],g.q(X+0xC0)),(a,0) if shown(m) else (0,i+1))
            if n_: x=g.go(0x140796CFF,(0x140796DA7,0x140796E47),RSI=C,R14=i+1); eq((g.at==0x140796DA7,x['RSI'],x['RSP']),(shown(m),C,STK+0x30000))
        for ch in range(4):
            g.b(OUT+0x93000,ch); g.b(C+0x1D2,1); g.b(C+0x1C6,world); x=g.go(0x140797C29,(0x140797C6E,0x140797C80),RSI=C,RDI=OUT+0x93000)
            eq(g.at==0x140797C6E,shown((0,ch,0,0)) if tab<4 else ch==3 and note!=2); eq((x['RSI'],x['RDI'],x['RSP']),(C,OUT+0x93000,STK+0x30000))
            g.b(OUT+0x940A0,ch); [g.q(STK+0x406E0+8*i,v) for i,v in enumerate((0,0x2206,0x2207))]; x=g.go(0x1406D85AA,(0x1406D85D6,0x1406D85DC),RSI=MENU,R14=OUT+0x94000); eq((g.at==0x1406D85D6,x['R14'],x['RSI'],x['RSP']),(note==0 or note==2 and ch==1,OUT+0x94000,MENU,STK+0x30000))
            if g.at==0x1406D85D6: eq((x['RCX'],x['RDX'],x['R8'],x['R9']),(MENU+0x1680,0x2205,0x2206,0x2207))
    g.i(AN+4,2)                                                                                      # the box itself and typing stay
    g.b(MENU+0x5346,1); g.b(MENU+0x82c,1); g.q(MENU+0x17E0,-1); g.u.reg_write(R['XMM6'],0x3f000000); g.go(0x1406F2B75,(0x1406F2B8F,0x1406F2B9B),RSI=MENU); eq(g.at,0x1406F2B8F); g.q(MENU+0x6f0,3); eq((g.go(0x1406F5B94,(0x1406F5BA0,0x1406F5BD2),RDX=MENU)['RCX'],g.at),(3,0x1406F5BA0))
for m in ((),('S',),('F','N','S','A'),('S','A','N','F')):
    t.MODE=m; n=0
    if m: streamer(); party()
    print('+'.join(m),n,'checks passed',flush=True)
