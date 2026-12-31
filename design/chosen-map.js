// The map the rider chose, drawn from the real roads, rivers and towns in real-trip.js: 240 by 400 dots, one colour.
// chosenMap(metres ridden, km/h) gives 96,000 dots. A design, not in the device software. Time and traffic are made up.
window.chosenMap=(gone=0,kmh=36)=>{
const P='#dfe2d8',K='#000',F=(s,w)=>`${w} ${s}px Inter, Arial, sans-serif`,cv=document.createElement('canvas');cv.width=240;cv.height=400;
const c=cv.getContext('2d',{willReadFrequently:true});c.fillStyle=K;c.fillRect(0,0,240,400);
const disc=(p,r,col)=>{c.fillStyle=col;c.beginPath();c.arc(...p,r,0,7);c.fill()},box=(x,y,w,h,r,col)=>{c.fillStyle=col;c.beginPath();c.roundRect(x,y,w,h,r);c.fill()};
const line=(l,w,col,d)=>{c.save();c.lineCap=d?'butt':'round';c.lineJoin='round';c.strokeStyle=col;c.lineWidth=w;if(d)c.setLineDash(d);c.beginPath();l.forEach(q=>c.lineTo(...q));c.stroke();c.restore()};
const left=Math.max(1,TRIP.total-gone),me=TRIP.at(gone),end=TRIP.at(TRIP.total),two=gone<200;
// the way ahead is up, in 16 steps
const h=Math.round(TRIP.dir(me,TRIP.at(gone+Math.max(300,left*.25)))/(Math.PI/8))*Math.PI/8,C=Math.cos(h),S=Math.sin(h),turn=q=>[q[0]*C-q[1]*S,-(q[0]*S+q[1]*C)];
const way=[me,...TRIP.pts.slice(Math.floor(gone/10)+1).filter((_,i)=>left<3000||i%5===0),end].map(turn),all=two?way.concat(TRIP.other.map(turn)):way;
const X=all.map(q=>q[0]),Y=all.map(q=>q[1]),x0=Math.min(...X),x1=Math.max(...X),y0=Math.min(...Y),y1=Math.max(...Y),k=Math.min(.3,176/(x1-x0+1),164/(y1-y0+1));
const px=q=>[122+(q[0]-(x0+x1)/2)*k,148+(q[1]-(y0+y1)/2)*k],map=l=>l.map(q=>px(turn(q))),go=way.map(px),A=px(turn(me)),B=px(turn(end));
c.save();c.beginPath();c.rect(0,0,240,262);c.clip();
TRIP.rivers.map(map).forEach(l=>{line(l,10,P);line(l,7,K);line(l,2,P,[1.5,4])});
TRIP.roads.map(map).forEach(l=>line(l,1.6,P,[2,4]));if(two)line(map(TRIP.other),5,P,[3,3]);
line(go,17,K);line(go,10,P);disc(B,11,K);disc(B,8,P);disc(B,3.5,K);disc(A,18,K);[[15,P],[12,K],[8,P],[4,K]].forEach(q=>disc(A,...q)); // you: a double ring
c.restore();
// names go where they cover nothing
const lines=two?[go,map(TRIP.other)]:[go],used=[[0,0,70,70],[158,0,240,27],[A[0]-17,A[1]-17,A[0]+17,A[1]+17],[B[0]-10,B[1]-10,B[0]+10,B[1]+10]],free=(x,y,w,H,g=0)=>x>=4&&x+w<=237&&y>=4&&y+H<=261&&!used.some(u=>x<u[2]+g&&x+w>u[0]-g&&y<u[3]+g&&y+H>u[1]-g)&&!lines.some(l=>l.some((q,i)=>{if(!i)return false;const p=l[i-1];for(let t=0;t<=1;t+=.25){const a=p[0]+(q[0]-p[0])*t,b=p[1]+(q[1]-p[1])*t;if(a>x-6&&a<x+w+6&&b>y-6&&b<y+H+6)return true}return false}));
TRIP.places.forEach(({n,p,at},i)=>{const o=px(turn(p)),big=i<2,z=big?20:17;if(o[0]<6||o[0]>234||o[1]<6||o[1]>250||(at<gone-300&&i!==0&&i!==2&&i!==3)||(i===1&&gone>300)||(two&&i>3))return;
  c.font=F(z,600);const w=c.measureText(n).width,H=z*.95,r=i===1?21:big?14:9;
  for(const[x,y]of[[o[0]+r,o[1]-H/2],[o[0]-r-w,o[1]-H/2],[o[0]-w/2,o[1]-r-H],[o[0]-w/2,o[1]+r],[o[0]-w*.8,o[1]-r-H],[o[0]-w*.2,o[1]-r-H],[o[0]-w*.8,o[1]+r],[o[0]-w*.2,o[1]+r],[o[0]+r,o[1]-H-4],[o[0]+r,o[1]+4],[o[0]-r-w,o[1]-H-4],[o[0]-r-w,o[1]+4]]){if(!free(x,y,w,H))continue;
    used.push([x,y,x+w,y+H]);if(!big){disc(o,6,K);disc(o,4.5,P);disc(o,2,K)}c.lineJoin='round';c.lineWidth=6;c.strokeStyle=K;c.strokeText(n,x,y+H*.82);c.fillStyle=P;c.fillText(n,x,y+H*.82);break}});
if(TRIP.next(gone).i<3&&left>1500){c.font=F(18,600);const w=c.measureText('TK Road').width+20;let ok=0;for(const f of[.45,.3,.6,.2,.75]){for(const s of[-1,1]){const q=go[Math.floor(go.length*f)],x=s<0?q[0]-17-w:q[0]+17,y=q[1]-15;if(ok||!free(x,y,w,30))continue;ok=1;box(x,y,w,30,12,P);const e=s<0?x+w-1:x+1;c.beginPath();c.moveTo(e,q[1]-7);c.lineTo(e-s*9,q[1]);c.lineTo(e,q[1]+7);c.fill();c.fillStyle=K;c.fillText('TK Road',x+10,y+21.5)}}}
// north is the triangle on the ring; the arrow in the middle is you
const tri=(l,col)=>{c.fillStyle=col;c.beginPath();l.forEach(q=>c.lineTo(...q));c.fill()};c.save();c.translate(37,37);disc([0,0],30,K);c.strokeStyle=P;c.lineWidth=3;c.beginPath();c.arc(0,0,21,0,7);c.stroke();tri([[0,-9],[7,8],[0,4],[-7,8]],P);c.rotate(-h);tri([[-11,-16],[0,-32],[11,-16]],K);tri([[-7.5,-17.5],[0,-29],[7.5,-17.5]],P);c.restore();
const clock=m=>`${(Math.floor(m/60)+11)%12+1}:${String(Math.floor(m)%60).padStart(2,'0')}`,min=Math.max(1,Math.round(left/kmh*.06)),arrive=1113+Math.round(TRIP.total/kmh*.06),far=d=>d>=1000?(d/1000).toFixed(1)+' km':Math.round(d/10)*10+' m';
c.font=F(22,600);c.fillStyle=P;c.textAlign='right';c.lineWidth=6;c.strokeStyle=K;c.strokeText(clock(arrive-min),228,24);c.fillText(clock(arrive-min),228,24);c.textAlign='left';
box(6,264,228,96,24,P);c.fillStyle=K;c.font=F(33,700);c.fillText(min+' min',20,300);c.font=F(20,600);c.fillText(clock(arrive),20,325);c.fillText(far(left),88,325);c.font=F(18,500);c.fillText('Traffic is light',20,349);
const t=TRIP.next(gone);c.fillStyle=P;c.font=F(19,600);c.textAlign='center';c.fillText(two?'2 routes':{right:'Right in ',slight:'Keep right in ',left:'Left in ',end:'Arrive in '}[t.m]+far(t.d),120,380);
const d=c.getImageData(0,0,240,400).data,o=new Uint8Array(96000);for(let i=0;i<96000;i++)o[i]=d[i*4]>110;return o};
