"""The screens of the film again, six times as fine, for close-ups.   python fine_screens.py <work folder> <folder with the Inter ttf files>
The real screen has 240 x 400 dots; near the camera their steps are larger than a dot of the film. The same drawing code
(../howto/screens.js, a line by line copy of the firmware) runs here with smooth circles, lines and letters.
screens/inputs.json holds what the firmware read. At the end every picture is compared with the real one, dot by dot."""
import io
import json
import os
import pathlib
import sys

from PIL import Image, ImageChops

here = pathlib.Path(__file__).resolve().parent
code = (here / 'group_screens.py').read_text(encoding='utf-8')
fonts = pathlib.Path(sys.argv[2])
K = 6
FINE = r'''
const FINER=%d,big=document.createElement('canvas');big.width=240*FINER;big.height=400*FINER;const ink=big.getContext('2d'),INKS=['rgb(6,6,5)','rgb(223,226,216)'];
const inkOf=c=>{ink.fillStyle=ink.strokeStyle=INKS[c]};
function circle(x,y,r,c){inkOf(c);ink.beginPath();ink.arc(x+.5,y+.5,r+.5,0,7);ink.fill()}
function rect(x,y,w,h,c){inkOf(c);ink.fillRect(x,y,w,h)}
function rrect(x,y,w,h,r,c){x=T(x);y=T(y);w=T(w);h=T(h);inkOf(c);ink.beginPath();ink.roundRect(x,y,w,h,Math.min(T(r)+.5,w/2,h/2));ink.fill()}
function tri3(a,b,c,d,e,f,k){inkOf(k);ink.beginPath();ink.moveTo(a+.5,b+.5);ink.lineTo(c+.5,d+.5);ink.lineTo(e+.5,f+.5);ink.closePath();ink.fill();ink.lineWidth=.8;ink.lineJoin='round';ink.stroke()}
function line(a,b,w,c){inkOf(c);ink.lineWidth=w;ink.lineCap='round';ink.beginPath();ink.moveTo(a[0]+.5,a[1]+.5);ink.lineTo(b[0]+.5,b[1]+.5);ink.stroke()}
const FACES=['700 24px I','700 35px I','700 47px D','700 70px D','700 94px D','500 24px I'];
function put(t,x,y,z,c,centre){const[b,w]=bounds(t,z);x=T(x-b-(centre?T(w/2):0));y=T(y);inkOf(c);ink.font=FACES[z];ink.textBaseline='alphabetic';for(const ch of t){const g=fonts[z].g[ch.charCodeAt(0)-32];if(!g)continue;ink.fillText(ch,x,y);x+=g[3]}}
function nudge(n,f){ink.setTransform(FINER,0,0,FINER,0,0);ink.fillStyle=INKS[0];ink.fillRect(0,0,240,400);f();return send(n,big)}
''' % K
RUN = r'''
(async()=>{for(const f of new Set(FACES))await document.fonts.load(f);bicycle=true;ride={bike:true,speed:15};const I=INPUTS;
 await nudge('01-turn.png',()=>drawTurn(I.n1));await nudge('03-now.png',()=>drawTurn(I.n3));await nudge('15-map.png',()=>drawMap(I.m15,I.m15t,I.n1));
 await nudge('20-next.png',()=>drawTurn(I.n20));await nudge('21-map.png',()=>drawMap(I.m21,I.m21t,I.n20));await nudge('22-trip.png',()=>drawTrip(I.n20));
'''
a, b = code.index('(async()=>{'), code.index(" for(let i=0;i<4;i++)await phone(")
lines = code[a:b].split('\n')
group = '\n'.join(x for x in lines if "await nudge('group" in x)
c = code.index("function nudge(n,f)")
d = code.index('\n', c)
e = code.index(" await fetch('/end'")
code = code[:c] + code[d + 1:a] + 'const INPUTS=' + json.dumps(json.loads((here / 'screens/inputs.json').read_text())) + ';\n' + FINE + RUN + group + '\n' + code[e:]
code = code.replace("out = here / 'screens'", "out = here / 'screens/fine'")
code = code.replace("(howto / 'screens.js').read_bytes()", "SOFT").replace('GET = {', '''SOFT = (howto / 'screens.js').read_text(encoding='utf-8')
assert 'const dot=(x,y,r,c)=>circle(rnd(x),rnd(y),rnd(r),c);' in SOFT
SOFT = SOFT.replace('const dot=(x,y,r,c)=>circle(rnd(x),rnd(y),rnd(r),c);', 'const dot=(x,y,r,c)=>circle(x,y,r,c);').replace('k<=8;k++){const t=k/8', 'k<=32;k++){const t=k/32').encode()
GET = {''', 1)
code = code.replace("'/Inter.woff2': (", "'/b.ttf': ((fonts / 'Inter-Bold.ttf').read_bytes(), 'font/ttf'), '/m.ttf': ((fonts / 'Inter-Medium.ttf').read_bytes(), 'font/ttf'), '/d.ttf': ((fonts / 'InterDisplay-Bold.ttf').read_bytes(), 'font/ttf'), '/Inter.woff2': (", 1)
code = code.replace('font-weight:100 900}</style>', 'font-weight:100 900}@font-face{font-family:I;src:url(/b.ttf);font-weight:700}@font-face{font-family:I;src:url(/m.ttf);font-weight:500}@font-face{font-family:D;src:url(/d.ttf);font-weight:700}</style>', 1)
exec(compile(code, str(here / 'group_screens.py'), 'exec'), dict(__file__=str(here / 'group_screens.py'), __name__='fine', fonts=fonts))
for f in ('01-turn', '03-now', '15-map', '20-next', '21-map', '22-trip', 'group', 'group-far'):
    p = here / 'screens/fine' / (f + '.png')
    fine = Image.open(p).convert('RGB')
    fine.save(p)
    s = fine.convert('L').resize((240, 400), Image.BOX).point(lambda v: 255*(v > 110))
    r = Image.open(here / 'screens' / (f + '.png')).convert('L').point(lambda v: 255*(v > 110))
    print(f, fine.size, 'dots that differ', sum(ImageChops.difference(s, r).histogram()[128:]), 'of 96000')
