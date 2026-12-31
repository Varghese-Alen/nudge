// The how-to stories. Put <ul class="stories" data-from="folder/with/the/videos/"></ul> on the page, then load stories.css and this file.
{
const line=d=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`
// file, short name, picture, what the story shows (for people who cannot see it)
const LIST=[
['01-pair','Pair','<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>','Hold the dial for 10 seconds. All lights blink, you have 2 minutes. Choose your Nudge in the app. Type the 6 numbers. Paired, only this phone can connect.'],
['02-start-a-ride','Ride','<path d="M6 21v-8a4 4 0 0 1 4-4h10M15 4l5 5-5 5"/>','Press Choose in Google Maps. Open a place and press Share. Choose Nudge. Scooter or Bicycle, then Start. Nudge shows your next turn.'],
['03-the-dial','Dial','<circle cx="12" cy="14" r="7"/><path d="M12 7v4M5 5.5a10.5 10.5 0 0 1 14 0M19 2v3.5h-3.5"/>','Turn the dial to change the screen. The arrow is always first.'],
['04-light','Light','<circle cx="12" cy="12" r="4"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8"/>','In the dark, the light comes on. Press the dial: Off, Low, High. Or choose the light in the app. Auto: on in the dark, off by day.'],
['05-choose-your-screens','Choose','<path d="M3 7h9M18 7h3M3 17h3M12 17h9"/><circle cx="15" cy="7" r="3"/><circle cx="9" cy="17" r="3"/>','Open Dial in the app. Add a screen. Drag to change the order. Remove what you do not need. First screen: Arrow or Road ahead. A press can also change the screen.'],
['06-the-screens','Screens','<rect x="3" y="7" width="11" height="14" rx="2.5"/><path d="M7.500 3H17a4 4 0 0 1 4 4v10"/>','Arrow: your next turn. Map: your whole way. Trip: next turns and arrival. Speed: how fast you go. Compass: straight to your place. A close turn always comes first.'],
['07-road-signs','Signs','<path d="M12 3.500 22 20.500H2zM12 10v4.500M12 17.500v.01"/>','Not allowed there? The app asks first. Small signs on the map, big signs about 1 km before. Only on roads we have checked.'],
['08-calls-and-warnings','Alerts','<path d="M6 16.500V11a6 6 0 0 1 12 0v5.500l1.500 1.500h-15zM10 21h4M12 5V3"/>','Incoming call. Outgoing call. Slow traffic on your way. Phone battery at 15% or less. Choose your alerts.'],
['09-on-the-way','Route','<circle cx="5.500" cy="18.500" r="2.500"/><circle cx="18.500" cy="5.500" r="2.500"/><path d="M8 18.500h7a3.500 3.500 0 0 0 0-7H9a3 3 0 0 1 0-6h7"/>','Missed a turn? A new way comes. Phone lost: check Bluetooth. It connects again by itself. Arrived.'],
['10-off-and-on','Off, on','<path d="M12 2.500v9M6.700 6.500a8 8 0 1 0 10.600 0"/>','Add your name, phone and emoji. Hold the dial until all lights are on. Off, your card stays on the screen. Press the dial: on again. The phone connects by itself. You can also turn it off in the app.'],
['11-your-nudge','Name','<path d="M4 20l1-4.500L16.500 4a2.100 2.100 0 0 1 3 0l.5.500a2.100 2.100 0 0 1 0 3L8.500 19zM14.500 6l3.500 3.500"/>','Give it a name, up to 12 letters. Disconnect, and connect again. Reset erases everything. A second Nudge? Pair another.'],
['12-more-to-come','Later','<circle cx="12" cy="12" r="9.500"/><path d="M12 6.500V12l3.500 2.500"/>','Coming later. Group ride: see your friends. Adam is far behind. Service road and flyover. No GPS.']]
const ICON={close:line('<path d="M5 5l14 14M19 5 5 19"/>'),pause:line('<path d="M8.500 5v14M15.500 5v14"/>'),play:line('<path d="M7 4.500v15l12-7.500z" fill="currentColor"/>'),quiet:line('<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500zM16 9.500l5 5M21 9.500l-5 5"/>'),loud:line('<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500zM15.500 9a4.200 4.200 0 0 1 0 6M18.500 6a8.400 8.400 0 0 1 0 12"/>'),back:line('<path d="M15 5l-7 7 7 7"/>'),next:line('<path d="M9 5l7 7-7 7"/>')}
let sound=false // off at first; stays as chosen while the page is open

for(const row of document.querySelectorAll('ul.stories')){
 const from=row.dataset.from||'',url=i=>from+LIST[i][0]+'.mp4',cover=i=>from+LIST[i][0]+'.jpg'
 row.setAttribute('role','list')
 row.innerHTML=LIST.map(([,name,icon])=>`<li><button type="button" aria-haspopup="dialog"><i>${line(icon)}</i>${name}</button></li>`).join('')
 const covers=[...row.querySelectorAll('button')]
 let box,frame,tapes,bars,say,sorry,at=-1,video,paused=false,held=false,tick=0,stuck=0

 const build=()=>{
  box=document.createElement('dialog');box.className='story';box.setAttribute('aria-label','How to use Nudge');box.tabIndex=-1
  box.innerHTML=`<p class="say" aria-live="polite"></p><div class="frame"><div class="clip"><video playsinline muted preload="none"></video><video playsinline muted preload="none"></video><div class="wait"></div><p class="sorry" hidden>This video does not load</p></div>
<button type="button" class="turn back" aria-label="Back">${ICON.back}</button><button type="button" class="turn next" aria-label="Next">${ICON.next}</button>
<div class="bars" aria-hidden="true">${LIST.map(()=>'<b></b>').join('')}</div><div class="tools"><button type="button" class="stop"></button><button type="button" class="ear"></button><button type="button" class="shut" aria-label="Close">${ICON.close}</button></div></div>`
  document.body.append(box)
  const $=q=>box.querySelector(q)
  frame=$('.frame');tapes=[...box.querySelectorAll('video')];bars=[...box.querySelectorAll('.bars b')];say=$('.say');sorry=$('.sorry')
  for(const v of tapes){v.disablePictureInPicture=true;v.onended=()=>v===video&&(seen(),go(1));v.onerror=()=>{if(v===video&&v.getAttribute('src'))sorry.hidden=false};v.onplaying=()=>{if(v===video)sorry.hidden=true}}
  $('.shut').onclick=()=>leave();$('.stop').onclick=()=>pause(!paused);$('.ear').onclick=()=>loud(!sound)
  // a click with detail 0 comes from the keyboard or a screen reader; fingers and the mouse are handled below
  $('.back').onclick=e=>{if(!e.detail||wide())go(-1)};$('.next').onclick=e=>{if(!e.detail||wide())go(1)}
  box.addEventListener('close',()=>{if(!box.open)shut()});box.addEventListener('cancel',e=>{e.preventDefault();leave()});box.addEventListener('click',e=>{if(e.target===box)leave()})
  box.addEventListener('keydown',key);hands()
  document.addEventListener('visibilitychange',()=>{if(box.open)document.hidden?video.pause():run()})
 }
 const wide=()=>getComputedStyle(box.querySelector('.turn svg')).display!=='none'
 const label=(q,icon,text)=>{const b=box.querySelector(q);b.innerHTML=ICON[icon];b.setAttribute('aria-label',text);b.title=text}
 const seen=()=>{covers[at].parentNode.classList.add('seen');covers[at].setAttribute('aria-label',LIST[at][1]+', watched')}

 const load=(v,i)=>{if(+v.dataset.i===i&&v.getAttribute('src')&&!v.error)return;v.dataset.i=i;v.poster=cover(i);v.preload='auto';v.src=url(i)}
 const empty=v=>{v.pause();v.removeAttribute('src');v.removeAttribute('poster');delete v.dataset.i;v.load()}
 const run=()=>{if(paused||held||document.hidden)return;video.muted=!sound;const v=video,p=v.play();p&&p.catch(e=>{if(e.name!=='NotAllowedError'||v!==video)return;if(sound){loud(false)}else pause(true)})}
 const pause=on=>{paused=on;on?video.pause():run();label('.stop',on?'play':'pause',on?'Play':'Pause')}
 const loud=on=>{sound=on;label('.ear',on?'loud':'quiet',on?'Sound off':'Sound on');for(const v of tapes)v.muted=!on
  if(on){const other=tapes.find(v=>v!==video);if(other.getAttribute('src')){other.muted=true;const p=other.play();p&&p.then(()=>{if(other!==video){other.pause();other.currentTime=0}}).catch(()=>{})}}run()}  // iPhones allow sound only in a video that a tap has started
 const show=(i,way)=>{at=i;let v=tapes.find(v=>+v.dataset.i===i&&v.getAttribute('src'));if(!v){v=tapes.find(v=>v!==video)||tapes[0];load(v,i)}
  if(video&&video!==v)video.pause();video=v;for(const q of tapes){q.classList.toggle('on',q===v);q.classList.remove('in')}
  if(way){v.style.setProperty('--from',way);void v.offsetWidth;v.classList.add('in')}
  sorry.hidden=!v.error;if(v.currentTime)v.currentTime=0;held=false;box.classList.remove('held');pause(false);say.textContent=`${LIST[i][1]}, ${i+1} of ${LIST.length}. ${LIST[i][3]}`
  bars.forEach((b,k)=>b.style.setProperty('--f',k<i?1:0))
  const ahead=()=>{if(video===v&&box.open&&i+1<LIST.length)load(tapes.find(q=>q!==v),i+1)};v.readyState>3?ahead():v.addEventListener('canplaythrough',ahead,{once:true})}
 const go=by=>{const i=at+by;if(i<0){video.currentTime=0;run()}else if(i>=LIST.length)leave();else show(i,by)}
 const open=i=>{if(!box)build();paused=held=false;document.documentElement.style.overflow='hidden';box.showModal();box.focus();label('.ear',sound?'loud':'quiet',sound?'Sound off':'Sound on');show(i,0);stuck=0;cancelAnimationFrame(tick);watch()}
 const leave=()=>{box.close();shut()}
 const shut=()=>{if(!video)return;cancelAnimationFrame(tick);tapes.forEach(empty);video=null;frame.style.cssText='';document.documentElement.style.overflow='';const c=covers[at];c.focus({preventScroll:true});c.scrollIntoView({block:'nearest',inline:'nearest'})}
 const watch=()=>{const f=video.duration?video.currentTime/video.duration:0;bars[at].style.setProperty('--f',f);if(f>.9)seen();stuck=video.readyState<3&&!video.paused&&!video.error?stuck+1:0;box.classList.toggle('slow',stuck>25);tick=requestAnimationFrame(watch)}

 const key=e=>{if(e.ctrlKey||e.metaKey||e.altKey)return;const k=e.key
  if(k==='ArrowRight'||k==='ArrowLeft'){e.preventDefault();go(k==='ArrowRight'?1:-1)}
  else if(k===' '&&(!e.target.closest('button'))){e.preventDefault();if(!e.repeat)pause(!paused)}
  else if(k==='m'||k==='M')loud(!sound)
  else if(k==='Escape'){e.preventDefault();leave()}}
 // tap the right or left side, swipe sideways, swipe down to close, hold to pause
 const hands=()=>{let id=null,x,y,t0,timer,way=''
  const hold=on=>{held=on;box.classList.toggle('held',on);on?video.pause():run()}
  const done=()=>{clearTimeout(timer);id=null;frame.style.transition='transform .18s';frame.style.transform=''}
  frame.addEventListener('contextmenu',e=>e.preventDefault());frame.addEventListener('mousedown',e=>{if(!e.target.closest('.tools'))e.preventDefault()}) // keeps the focus, so space still pauses
  frame.addEventListener('pointerdown',e=>{if(id!==null||e.button||e.target.closest('.tools')||wide()&&e.target.closest('.turn'))return;id=e.pointerId;x=e.clientX;y=e.clientY;t0=e.timeStamp;way='';frame.setPointerCapture(id);frame.style.animation='none';frame.style.transition='none';timer=setTimeout(()=>{if(!way)hold(true)},260)})
  frame.addEventListener('pointermove',e=>{if(e.pointerId!==id)return;const a=e.clientX-x,b=e.clientY-y;if(!way&&Math.hypot(a,b)>12){if(held)hold(false);way=Math.abs(a)>Math.abs(b)?'side':'down';clearTimeout(timer)}
   if(way==='side')frame.style.transform=`translateX(${a*.35}px)`;else if(way==='down')frame.style.transform=`translateY(${Math.max(0,b)}px) scale(${1-Math.min(.15,Math.max(0,b)/1800)})`})
  frame.addEventListener('pointerup',e=>{if(e.pointerId!==id)return;const a=e.clientX-x,b=e.clientY-y,r=frame.getBoundingClientRect(),fast=e.timeStamp-t0<250;done()
   if(held)return hold(false);if(way==='side'){if(Math.abs(a)>(fast?30:60))go(a<0?1:-1)}else if(way==='down'){if(b>(fast?50:110))leave()}else go(e.clientX-r.left<r.width/3?-1:1)})
  frame.addEventListener('pointercancel',e=>{if(e.pointerId===id){done();if(held)hold(false)}})}
 covers.forEach((c,i)=>c.onclick=()=>open(i))
}
}
