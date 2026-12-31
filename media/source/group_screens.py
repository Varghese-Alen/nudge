"""Draws the group ride screens of the film: two for Nudge, the rest for the phone.   python group_screens.py <work folder>
It uses the drawing code of ../howto (screens.js, app.js, video.js). Group ride is a plan, not built. The code picture is only a pattern: nothing can scan it."""
import base64
import http.server
import json
import os
import pathlib
import re
import subprocess
import sys
import threading

here = pathlib.Path(__file__).resolve().parent
howto, root = here.parent / 'howto', here.parent.parent
work = pathlib.Path(sys.argv[1]).resolve()
out = here / 'screens'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
src = (howto / 'make_video.py').read_text(encoding='utf-8')
q = dict(here=howto, root=root, mode='sheet', only=[], json=json, re=re, base64=base64)
part = src[src.index('def roads()'):src.index("PAGE = '''")]
if 'leopard' not in part:                          # signs are not used here, but the route list may hold newer kinds
    part = part.replace("fuel view'.split(), (", "fuel view leopard'.split(), (").replace('16, 17)', '16, 17, 8)')
exec(part, q)
video = (howto / 'video.js').read_text(encoding='utf-8')
video = video[:video.index('// ---------- the script')]

DRAW = r'''
const send=(n,c)=>fetch('/file/'+n,{method:'POST',body:c.toDataURL('image/png').split(',')[1]});
// ---- Nudge: the group map of video.js, closer, at another place of the same road. riders: tag and metres ahead of you
function around(me,now,k,riders,far){const o=TOWN.at(me),f=TOWN.at(me+60),h=Math.round(Math.atan2(f[0]-o[0],f[1]-o[1])/(Math.PI/8))*Math.PI/8,C=Math.cos(h)*k,S=Math.sin(h)*k,at=d=>{const p=TOWN.at(me+d),x=p[0]-o[0],y=p[1]-o[1];return[120+x*C-y*S,172-x*S-y*C]};
 const st=8/k;for(let d=-st*1.1;d>-300;d-=st){const a=at(d+st/2),b=at(d);if(b[1]>258)break;line(a,b,3,W)}for(let d=2;d<=600;d+=2){const b=at(d);if(b[1]<-8||b[0]<-8||b[0]>248)break;line(at(d-2),b,10,W)}
 const rider=(t,x,y)=>{dot(x,y,25,B);dot(x,y,22,W);dot(x,y,20,B);x=rnd(x);y=rnd(y);for(let j=-20,n=0;j<=20;j+=4,n++)for(let i=-20+n%2*2;i<=20;i+=4)if(Math.hypot(i,j)<=18)rect(x+i,y+j,2,2,W);for(let a=-3;a<4;a++)for(let b=-3;b<4;b++)put(t,x+a,y+9+b,0,B,true);put(t,x,y+9,0,W,true)};
 riders.forEach(([t,d])=>rider(t,...at(d)));if(far){const x=rnd(at(-24)[0]);rider('07',x,218);tri3(x-11,245,x+11,245,x,258,W);put(far,x+32,228,0,W)}
 dot(37,37,30,B);ringMe(120,172);compass(37,37,(rnd(-h/(2*Math.PI)*256)+256)%256);rect(150,0,90,34,B);put(clock(now),228-widthOf(clock(now),0),27,0,W);rrect(6,264,228,96,24,W);
 if(far){text('Adam',20,308,200,1,B);label(far+' behind',20,336,204,B)}else{const d=riders.map(r=>r[1]);text('4 riders',20,296,200,1,B);label('Front '+Math.max(...d)+' m',20,324,204,B);label('Back '+-Math.min(...d)+' m',20,350,204,B)}
 const t=TOWN.turns.find(q=>q.d>me+400);arrow(t.a,0,onGrid(t.a,20,.17),376,.17,W);put(dist(t.d-me),54,385,0,W)}
function nudge(n,f){const b=screen(f),c=lay(240,400),x=c.getContext('2d'),d=x.createImageData(240,400);for(let i=0;i<96000;i++)d.data.set(b[i]?[223,226,216,255]:[6,6,5,255],i*4);x.putImageData(d,0,0);return send(n,c)}
// ---- the phone
function phone(n,f){const c=lay(PW*3,PH*3);g=c.getContext('2d');g.scale(3,3);f();return send(n,c)}
// a pattern of dots and rings, not a working code
function code(x,y,z){const N=19,u=z/N;let r=7;const rand=()=>(r=(r*16807)%2147483647)/2147483647;bx(x-14,y-14,z+28,z+28,18,'#fff');
 const ring=(a,b)=>{g.fillStyle=INK;g.beginPath();g.arc(a,b,u*3,0,7);g.fill();g.fillStyle='#fff';g.beginPath();g.arc(a,b,u*2.05,0,7);g.fill();g.fillStyle=INK;g.beginPath();g.arc(a,b,u*1.15,0,7);g.fill()};
 for(let j=0;j<N;j++)for(let i=0;i<N;i++){const k=rand();if((i<7&&j<7)||(i>N-8&&j<7)||(i<7&&j>N-8)||Math.hypot(i-9,j-9)<3.6||k<.5)continue;g.fillStyle=INK;g.beginPath();g.arc(x+(i+.5)*u,y+(j+.5)*u,u*.43,0,7);g.fill()}
 ring(x+3*u,y+3*u);ring(x+z-3*u,y+3*u);ring(x+3*u,y+z-3*u);const s=u*5/95;g.save();g.translate(x+z/2-25*s,y+z/2-47.5*s);g.scale(s,s);bx(1,1,48,93,10,null,INK,5);g.fillStyle=INK;g.beginPath();g.arc(25,76,9,0,7);g.fill();g.restore()}
function status(c){tx('6:40',26,22,14,600,c);bx(300,11,22,11,3,null,c,1.4);g.fillStyle=c;g.fillRect(302,13,14,7);g.fillRect(323,14,2,5)}
const WHO=[['','You'],['A1','Anna'],['AR','Arun'],['07','Adam']];
function invite(k){g.fillStyle=BACK;g.fillRect(0,0,PW,PH);let y=head('Group')+2;bx(18,y,314,318,18,CARD);code(56,y+38,238);y+=334;bx(18,y,314,(k+1)*63,18,CARD);
 WHO.slice(0,k+1).forEach(([t,n],i)=>{const Y=y+i*63;if(i){g.fillStyle=SOFT;g.fillRect(18,Y,314,1)}g.strokeStyle=INK;g.beginPath();g.arc(56,Y+31.5,21,0,7);g.lineWidth=2.5;g.stroke();if(!i){g.fillStyle=INK;g.beginPath();g.arc(56,Y+31.5,11,0,7);g.fill()}else tx(t,56,Y+37,16,700,INK,'center');tx(n,92,Y+37.5,17,700);if(i)tx('Joined',314,Y+37,15,400,MUTE,'right')});status(INK)}
function scan(){g.fillStyle='#26282a';g.fillRect(0,0,PW,PH);tx('Scan',175,BAR+62,26,700,'#fff','center');bx(40,205,270,330,22,BACK);code(82,250,186);
 g.strokeStyle='#fff';g.lineWidth=6;g.lineCap='round';for(const[a,b]of[[1,1],[-1,1],[1,-1],[-1,-1]]){const X=175-a*148,Y=343-b*148;g.beginPath();g.moveTo(X+a*44,Y);g.lineTo(X,Y);g.lineTo(X,Y+b*44);g.stroke()}status('#fff')}
function joined(t){g.fillStyle=BACK;g.fillRect(0,0,PW,PH);g.strokeStyle=INK;g.lineWidth=7;g.beginPath();g.arc(175,300,78,0,7);g.stroke();tx(t,175,323,64,700,INK,'center');tx('Joined',175,440,34,700,INK,'center');status(INK)}
(async()=>{await document.fonts.load('700 20px Inter');await document.fonts.load('400 20px Inter');await document.fonts.load('600 20px Inter');bicycle=true;
 await nudge('group.png',()=>around(1900,405,1.9,[['A1',46],['AR',23],['07',-22]]));
 await nudge('group-far.png',()=>around(8400,431,1.9,[['A1',46],['AR',23]],'1.2 km'));
 for(let i=0;i<4;i++)await phone('phone-invite'+i+'.png',()=>invite(i));await phone('phone-scan.png',scan);for(const t of['A1','AR','07'])await phone('phone-'+t+'.png',()=>joined(t));
 await fetch('/end',{method:'POST'})})().catch(e=>fetch('/log',{method:'POST',body:String(e.stack)}));
'''
PAGE = '''<!doctype html><meta charset=utf-8><style>@font-face{font-family:Inter;src:url(/Inter.woff2);font-weight:100 900}</style><body><canvas id=c width=1920 height=1080></canvas><script>onerror=(m,s,l)=>fetch('/log',{method:'POST',body:m+' '+s+' '+l})</script>
<script src=/data.js></script><script src=/screens.js></script><script src=/app.js></script><script src=/draw.js></script>'''
JS = 'text/javascript; charset=utf-8'
GET = {'/': (PAGE.encode(), 'text/html; charset=utf-8'), '/data.js': (q['fonts']().encode(), JS), '/screens.js': ((howto / 'screens.js').read_bytes(), JS), '/app.js': ((howto / 'app.js').read_bytes(), JS),
       '/draw.js': ((video + DRAW).encode(), JS), '/Inter.woff2': ((root / 'manual/Inter.woff2').read_bytes(), 'font/woff2')}
done = threading.Event()


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, b, t='text/plain'):
        self.send_response(200)
        self.send_header('Content-Type', t)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.reply(*GET.get(self.path, (b'', 'text/plain')))

    def do_POST(self):
        b = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if self.path.startswith('/file/'):
            (out / os.path.basename(self.path)).write_bytes(base64.b64decode(b))
        elif self.path == '/log':
            print(b.decode())
            done.set()
        else:
            done.set()
        self.reply(b'ok')


work.mkdir(parents=True, exist_ok=True)
out.mkdir(exist_ok=True)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
p = subprocess.Popen([EDGE, '--headless=new', '--no-first-run', '--disable-extensions', '--force-color-profile=srgb', '--user-data-dir=' + str(work / 'edge'), 'http://127.0.0.1:%d/' % srv.server_port], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('drawn' if done.wait(60) else 'no answer')
subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True)
