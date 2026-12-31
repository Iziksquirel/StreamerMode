# Usage: python3 -I build.py <Epitaph.exe>. Compiles streamer.c and entry.s, and writes ../StreamerMode/Code.cs.
import struct,subprocess,sys
from os.path import dirname,abspath,join
here=dirname(abspath(__file__)); d=open(sys.argv[1],'rb').read()
run=lambda *a:subprocess.check_call(a,cwd=here)
run('gcc','-c','-Os','-mabi=ms','-mgeneral-regs-only','-ffreestanding','-fPIC','-fvisibility=hidden','-fno-stack-protector','-mno-red-zone','-fno-asynchronous-unwind-tables',
    '-fno-tree-loop-distribute-patterns','-fcf-protection=none','-Wall','-Wextra','-Werror','streamer.c','-o','/tmp/sc.o')
run('gcc','-c','entry.s','-o','/tmp/se.o')
run('ld','-z','noexecstack','--no-warn-rwx-segments','-T','streamer.ld','/tmp/se.o','/tmp/sc.o','-o','/tmp/sm.elf'); run('objcopy','-O','binary','/tmp/sm.elf','/tmp/sm.bin')
streamer=open('/tmp/sm.bin','rb').read(); assert len(streamer)<=4096
rd=lambda a,n:d[a-0x140001000+0x400:][:n]                     # all addresses are in the code section, client 0.1.825a
BASE=0x1406C2EA0
# What the blocks rely on. None of these overlaps a place that the other addons change.
S=[('every text',0x14063C9B5,67),('text to glyphs',0x1406379C0,52),('all windows',0x1406B4660,27),('chat window',0x1406F2B6C,38),('chat log',0x1406F5B7D,110),
   ('new bubble',0x1406D85AA,55),('small text',0x1407E99C5,102),('name in the chat box',0x1406F61A3,54),
   ('chat message',0x1406D83F1,8),('next line',0x1407914A0,215),('count lines',0x1407B4EC0,157),('step over lines',0x1407B5010,152),('step over lines 2',0x1407B51E0,153),
   ('message arrived',0x140796CFF,182),('chat box fades in',0x140797C29,95)]
hx=lambda x:', '.join(f'0x{c:02X}' for c in x)
rows=lambda x,p,n=24:(',\n'+p).join(hx(x[i:i+n]) for i in range(0,len(x),n))
def part(name,what,b,sites): return '''    /// <summary>%s. Starts with the offsets of its parts and of the table of game addresses.</summary>
    public static readonly byte[] %s =
    [
        %s
    ];

    /// <summary>What the game's code must look like for it, by distance from the function that lists a menu's entries.</summary>
    public static readonly (long At, byte[] Code)[] %sExpected =
    [
%s
    ];
'''%(what,name,rows(b,' '*8),name,'\n'.join(f'        // {k}\n        ({"-" if a<BASE else ""}0x{abs(a-BASE):X},\n        [\n            {rows(rd(a,n)," "*12)}\n        ]),' for k,a,n in sites))
open(join(here,'../StreamerMode/Code.cs'),'w').write('namespace StreamerMode;\n\n// Written by dev/build.py from dev/streamer.c and dev/entry.s. Do not edit.\ninternal static class Code\n{\n'
    +part('Streamer','Streamer Mode',streamer,S)+'}\n')
print(len(streamer),struct.unpack('<13I',streamer[:52]))
