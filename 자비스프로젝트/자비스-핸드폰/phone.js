// ───── 핸드폰 버전 (만들기.js 가 jarvis.html 안에 끼워 넣음) ─────
// 화면 = 카메라(거울) 전체 + 그 위에 효과. 조작은 아래 버튼·말하기 버튼·손짓
function drawPhone(now){
 const t=(now-start)/1000;micLevel(t);
 shake*=.9;parX=parY=0;TX=OX+(Math.random()-.5)*shake;TY=OY+(Math.random()-.5)*shake;
 c.setTransform(1,0,0,1,0,0);c.globalCompositeOperation='source-over';c.globalAlpha=1;
 if(mirrored()){const [sx,sy,sw,sh]=mirRect();c.drawImage(selfie,sx,sy,sw,sh,0,0,cv.width,cv.height)}   // 슈트를 입으면 이 그림에 입혀져 있음
 else{c.fillStyle='#010814';c.fillRect(0,0,cv.width,cv.height)}
 c.setTransform(S*dpr,0,0,S*dpr,TX*dpr,TY*dpr);c.globalCompositeOperation='lighter';
 if(gloveP()<1)for(const h of hands)for(const p of h.pts)dot(p[0],p[1],7,.55);   // 손을 알아봤다는 표시
 drawParticles();
 if(flash>0){c.setTransform(1,0,0,1,0,0);c.globalCompositeOperation='lighter';c.globalAlpha=flash*.8;c.fillStyle=flashCol;c.fillRect(0,0,cv.width,cv.height);flash*=.86;if(flash<.01)flash=0}
 c.globalCompositeOperation='source-over';c.globalAlpha=1;
 fc.setTransform(1,0,0,1,0,0);fc.clearRect(0,0,fxc.width,fxc.height);fc.setTransform(S*dpr,0,0,S*dpr,TX*dpr,TY*dpr);
 if(suit==='hulk'&&suitKind==='hulk'&&suitP>.55)for(const h of hands){drawSkinHand(h,['#93d45c','#4f8a2e','#21420f'],'#102606');smashCheck(h,now)}
 if(suit==='thanos'&&suitKind==='thanos'&&suitP>.6)for(const h of hands)drawSkinHand(h,['#b98ae0','#7d4ea8','#41235c'],'#1f0f30');
 drawCracks(now);
 {const gp=gloveP();if(gp>0)for(const h of hands)drawIronGlove(h,t,gp)}
 drawWebs(now);fc.globalAlpha=1;fc.globalCompositeOperation='source-over';
}

function uiU(){return H>W?W/790:Math.min(W/1600,(H-INSET)/900)*1.35}   // 1인칭·비행 계기 크기

// ---------- 버튼 ----------
const $p=id=>document.getElementById(id),pstart=$p('pstart');
const P={suit:$p('p-suit'),fly:$p('p-fly'),helm:$p('p-helm'),arms:$p('p-arms'),beam:$p('p-beam'),roar:$p('p-roar'),mic:$p('p-mic')};
const modeBtns=[...document.querySelectorAll('#pbar .modes button')];
const beastMode=()=>suit==='thanos'||suit==='hulk';
for(const b of modeBtns)b.addEventListener('click',()=>{audio().resume();setSuit(b.dataset.m,true)});
P.suit.addEventListener('click',()=>{audio().resume();setSuitOn(!suitOn)});
P.fly.addEventListener('click',()=>{audio().resume();setFly(!(flyOn||flyPend))});
P.helm.addEventListener('click',()=>{audio().resume();helmToggle()});
P.arms.addEventListener('click',()=>{audio().resume();setArms(!armsOn)});
P.beam.addEventListener('click',()=>{audio().resume();uniBeam()});
P.roar.addEventListener('click',()=>{audio().resume();roar()});
let lostBodyAt=0;
function phoneUI(){
 const full=suitOn&&suitKind===suit&&suitP>=1,flyable=suit==='iron'||suit==='spider',set=(b,show,text)=>{b.hidden=!show;if(show&&b.textContent!==text)b.textContent=text};
 for(const b of modeBtns)b.classList.toggle('on',b.dataset.m===suit);
 set(P.suit,true,suitOn?(beastMode()?'변신 풀기':'슈트 벗기'):(beastMode()?'변신':'슈트 입기'));
 set(P.fly,flyable,flyOn||flyPend?'착륙':suit==='spider'?'거미줄 스윙':'날기');
 set(P.helm,flyable&&full,(suit==='spider'?'마스크':'헬멧')+(helmShownOff()?' 쓰기':' 벗기'));
 set(P.arms,suit==='spider'&&suitOn,armsOn?'갈고리 접기':'갈고리');
 set(P.beam,suit==='iron'&&full,'유니빔');
 set(P.roar,suit==='hulk','포효');
 // 슈트를 입는 중인데 몸이 안 보이면 알려 줌
 const now=performance.now();
 if(suitOn&&suitP<1&&!body&&video.readyState>=2){if(!lostBodyAt)lostBodyAt=now;else if(now-lostBodyAt>1500)setStatus('얼굴과 어깨가 보이게 조금 떨어져 주세요',true)}
 else if(lostBodyAt){lostBodyAt=0;idleStatus()}
}
setInterval(phoneUI,200);

// ---------- 말하기 버튼 (누르고 한 번 말하기. 계속 듣기는 핸드폰에서 띵 소리가 반복돼서 안 씀) ----------
const PSR=window.SpeechRecognition||window.webkitSpeechRecognition;
let pr=null;
if(!PSR)P.mic.hidden=true;
P.mic.addEventListener('click',()=>{
 audio().resume();
 if(pr){pr.abort();return}
 if(busy)return;
 speechSynthesis.cancel();speaking=false;
 const r=pr=new PSR();r.lang='ko-KR';r.interimResults=true;r.maxAlternatives=1;
 P.mic.classList.add('on');setStatus('듣고 있어요…',true);
 r.onresult=e=>{const x=e.results[e.results.length-1],tx=((x[0]&&x[0].transcript)||'').trim();if(!tx)return;showHeard(tx,true);
  if(x.isFinal){const m=tx.match(WAKE),rest=(m?tx.slice(m.index+m[0].length):tx).replace(/^[\s,.?!~]+/,'').trim();if(rest)command(rest)}};
 r.onerror=e=>setReply(e.error==='not-allowed'||e.error==='service-not-allowed'?'마이크를 허락해 주세요.':e.error==='network'?'음성 인식은 인터넷이 필요해요.':'잘 못 들었어요. 다시 눌러 주세요.','');
 r.onend=()=>{pr=null;P.mic.classList.remove('on');if(!busy)idleStatus()};
 try{r.start()}catch{pr=null;P.mic.classList.remove('on')}});

// ---------- 시작: 첫 터치가 있어야 소리·카메라를 켤 수 있음 ----------
let wake=null,started=false;
const keepAwake=()=>navigator.wakeLock?.request('screen').then(w=>wake=w).catch(()=>{});
function phoneBegin(){
 if(started)return;
 if(!navigator.mediaDevices?.getUserMedia){$p('p-note').textContent='이 주소에서는 카메라를 쓸 수 없어요. https 로 시작하는 주소에서 열어 주세요.';return}
 started=true;pstart.hidden=true;
 audio().resume();try{speechSynthesis.speak(new SpeechSynthesisUtterance(' '));pickVoice()}catch{}
 keepAwake();startVision();
}
$p('p-go').addEventListener('click',phoneBegin);
document.addEventListener('visibilitychange',()=>{if(!started)return;setPaused(document.hidden);if(!document.hidden)keepAwake()});
phoneUI();
