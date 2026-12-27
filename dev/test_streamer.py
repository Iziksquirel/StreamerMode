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
    P=[(int(a),int(x,16)) for a,x in re.findall(r'\((\d), 0x([0-9A-F]+)\)',src[src.index(f'{name}Places ='):].split('];')[0])]
    e=gen[gen.index(f'{name}Expected ='):]; e=e[:e.index('\n    ];')]
    E=[(0x1406AF8F0+(-1 if m[1] else 1)*int(m[2],16),bytes(int(x,16) for x in re.findall(r'0x([0-9A-F]{2})\b',m[3]))) for m in re.finditer(r'\((-?)0x([0-9A-F]+),\s*\[(.*?)\]\)',e,re.S)]
    return b,T,P,E
S_=part('Streamer',join(h,'../StreamerMode/Streamer.cs'),join(h,'../StreamerMode/Code.cs')); A_=part('Menu',join(tools,'AddOnsMenu/AddOnsMenu/Menu.cs'),join(tools,'AddOnsMenu/AddOnsMenu/Code.cs')); assert (len(A_[1]),len(A_[2]),len(A_[3]),len(S_[1]),len(S_[2]),len(S_[3]))==(20,6,17,9,6,8)
AN,MN=0x70000000,0x71000000                                                                  # our notes
WHERE={'F':(FM,NOTES,CAVE),'N':(NS,NNOTES,NCAVE),'A':(A_,MN,CAVE+0x50000),'S':(S_,AN,CAVE+0x60000)}
def emulator(mode):
    u=Uc(UC_ARCH_X86,UC_MODE_64); u.mem_map(0x140000000,0x4000000)
    for v,r,n in ((0x1000,0x400,0x1520a00),(0x1522000,0x1520e00,0x2778800),(0x3c9b000,0x3c99600,0x53400)): u.mem_write(0x140000000+v,d[r:r+n])
    for a in (NOTES,CAVE,HEAP,MENU,STK,OUT,AN,MN): u.mem_map(a,0x100000)
    for m in mode:
        (b,T,P,E),notes,cave=WHERE[m]
        for a,x in E: assert bytes(u.mem_read(a,len(x)))==x,('changed by another addon',m,hex(a))
        b=bytearray(b); k=6 if m in 'AS' else len(P); off=struct.unpack('<%dI'%(k+1),b[:4*k+4])
        for i,a in enumerate(T): struct.pack_into('<Q',b,off[k]+8*i,a or notes)
        assert len(b)<=4096; u.mem_write(cave,bytes(b))
        for k,a in P:
            op=0xE8 if u.mem_read(a,1)[0]==0xE8 else 0xE9
            assert (a+(op==0xE8))//8==(a+4)//8
            u.mem_write(a,bytes([op])+struct.pack('<i',cave+off[k]-(a+5)))
    for a,v in ((0x141522958,0x140000100),(0x141522960,0x140000200),(0x141522190,0x140000400),(0x1415222D8,0x140000500),(0x141522338,0x140000500)): u.mem_write(a,struct.pack('<Q',v))
    who=[None]; u.hook_add(UC_HOOK_CODE,lambda *a:who[0].hook(*a),begin=0x140000000,end=0x143ffffff); return u,who
t.emulator=emulator
class H(G):
    def __init__(s,mode=None):
        G.__init__(s,t.MODE if mode is None else mode); s.w(MENU+0x51D6,0); s.u.mem_write(AN,bytes(0x20000)); s.glyphs=[]
    def hook(s,u,a,n,_):
        if a==0x140631BF0 and a not in s.stop:
            s.glyphs.append((s.reg('RCX'),s.reg('RDX'),bytes(u.mem_read(s.reg('R8'),s.reg('R9'))),[s.arg(4+i) for i in range(6)])); s.ret(1)
        else: G.hook(s,u,a,n,_)
    def go(s,start,stop,flags=None,**r):
        regs={x:0x2200+i for i,x in enumerate(('RAX','RBX','RCX','RDX','RSI','RDI','R8','R9','R10','R11','R12','R13','R14','R15'))}; regs.update(RSP=STK+0x30000,RBP=STK+0x40000); regs.update(r)
        for x,v in regs.items(): s.reg(x,v)
        s.stop=set(stop); s.at=None; s.u.emu_start(start,0,count=9000000); assert s.at in s.stop,hex(s.reg('RIP'))
        return {x:s.reg(x) for x in regs}
    def put(s,a,b): s.u.mem_write(a,b); return a
n=0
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
    r=g.go(0x1406A10D0,(0x1406A10D5,),RCX=MENU)
    for i,x in enumerate(('RAX','RBX','RCX','RDX','RSI','RDI','R8','R9')):
        if x!='RAX': eq(r[x],MENU if x=='RCX' else 0x2200+i)
    eq((r['RSP'],g.q(r['RSP']),g.q(r['RSP']+8),g.q(r['RSP']+16)),(STK+0x30000-24,0x2200+12,0x2200+13,STK+0x40000))
def text(g,z):
    a=g.put(OUT+0xA0000,z); g.glyphs=[]; sp=STK+0x30000
    for i in range(6): g.q(sp+0x20+8*i,0x900+i)
    r=g.go(0x1405FAC73,(0x1405FAC78,),RCX=1,RDX=2,R8=a,R9=len(z)); eq(r['RSP'],sp); eq([r[x] for x in ('RBX','RSI','RDI','R12','R13','R14','R15','RBP')],[0x2201,0x2204,0x2205,0x220a,0x220b,0x220c,0x220d,STK+0x40000])
    (c,f,out,rest),=g.glyphs; eq((c,f,rest),(1,2,[0x900+i for i in range(6)])); eq(bytes(g.u.mem_read(a,len(z))),z); return out
def small(g,z,whole=False):
    a=g.put(OUT+0xA0000,z); sp=STK+0x30000                                         # from the call on, as the chat box does
    opt=g.put(OUT+0xB0000,bytes(0x40)); g.put(opt+0x2a,b'\1'); g.q(sp+0x20,a); g.q(sp+0x28,len(z)); g.q(sp+0x30,0x80); g.q(sp+0x38,opt); g.q(sp+0x40,0xf1); out=[]; g.stop=set()
    for i in range(6,10): g.u.reg_write(R['XMM%d'%i],i)
    regs={x:0x2200+i for i,x in enumerate(('RBX','RSI','RDI','R12','R13','R14','R15','RBP'))}; at=0x1406E4173
    for x,v in regs.items(): g.reg(x,v)
    g.reg('RSP',sp); g.reg('RCX',11); g.reg('RDX',12)
    while True:
        g.stop={0x140790180,0x1407876E0,0x140791B90,0x1405F9210,0x1406E4178}; g.at=None; g.u.emu_start(at,0,count=2000000); assert g.at,hex(g.reg('RIP'))
        if g.at==0x1406E4178: break
        assert g.reg('RCX')!=0
        if g.at==0x140790180: eq(g.reg('RDX'),12); out.append(bytes(g.u.mem_read(g.arg(4),g.arg(5))))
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
        r=g.go(0x1406E0703,(0x1406E0719,0x1406E0725),R12=MENU); eq(g.at,0x1406E0725 if not logged or hide and not typing else 0x1406E0719); eq([r[x] for x in ('RBX','RCX','RDX','RSI','RDI','R8','R9','R10','R11','R12','RSP')],[0x2201,0x2202,0x2203,0x2204,0x2205,0x2206,0x2207,0x2208,0x2209,MENU,STK+0x30000])
        g.q(MENU+0x6f0,3); r=g.go(0x1406E3719,(0x1406E3725,0x1406E378E),R8=MENU); eq((g.at,r['RCX'],r['RAX'],r['RDX'],r['R8']),(0x1406E378E,0,0x2200,0x2203,MENU) if hide else (0x1406E3725,3,0x2200,0x2203,MENU))
        r=g.go(0x1406C4371,(0x1406C437F,0x1406C4385),RSI=MENU); eq((g.at,r['RSI'],r['RSP']),(0x1406C4385 if hide else 0x1406C437F,MENU,STK+0x30000)); hide or eq((r['RCX'],r['RDX'],r['R8'],r['R9']),(MENU+0x1680,STK+0x41170,0x2206,0x2207))
for m in (('S',),('F','N','S','A'),('S','A','N','F')):
    t.MODE=m; n=0; streamer(); print('+'.join(m),n,'checks passed',flush=True)
