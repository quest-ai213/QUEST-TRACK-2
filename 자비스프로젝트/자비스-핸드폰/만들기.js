// 데스크톱 자비스(../자비스/jarvis.html)에서 핸드폰용 index.html 을 만듭니다.
// jarvis.html 을 고친 뒤에는 이 폴더에서  node 만들기.js  를 한 번 돌리면 핸드폰 버전에도 반영돼요.
const fs = require('fs'), path = require('path');
const read = p => fs.readFileSync(path.join(__dirname, p), 'utf8').replace(/\r\n/g, '\n');
let s = read('../자비스/jarvis.html');

// 바꿀 곳을 못 찾으면 멈춤 (jarvis.html 이 달라졌다는 뜻)
function swap(from, to) {
  const n = s.split(from).length - 1;
  if (n !== 1) throw new Error(`바꿀 곳이 ${n}군데예요: ${from.slice(0, 60)}`);
  s = s.replace(from, () => to);
}

// ---------- 머리 ----------
swap('<title>J.A.R.V.I.S. · 라이브 배경화면</title>', `<title>자비스 · 핸드폰</title>
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="theme-color" content="#010814">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icon.svg">`);
swap('</style>', read('phone.css') + '</style>');

// ---------- 버튼과 시작 화면 ----------
swap('<div id="help"></div>', `<div id="help"></div>
<div id="pbar">
 <div class="row acts"><button id="p-suit">슈트 입기</button><button id="p-fly">날기</button><button id="p-helm" hidden>헬멧 벗기</button><button id="p-arms" hidden>갈고리</button><button id="p-beam" hidden>유니빔</button><button id="p-roar" hidden>포효</button><button id="p-mic">🎤 말하기</button></div>
 <div class="row modes"><button data-m="iron">아이언맨</button><button data-m="spider">스파이더</button><button data-m="doom">닥터 둠</button><button data-m="thanos">타노스</button><button data-m="hulk">헐크</button></div>
</div>
<div id="pstart"><h1>J.A.R.V.I.S.</h1>
 <p>카메라를 켜고 내 모습에 슈트를 입어요.<br>핸드폰을 세워 두고 <b>얼굴과 어깨</b>가 보이게 해 주세요.<br>영상은 핸드폰 밖으로 나가지 않아요.</p>
 <button id="p-go">시작하기</button><p id="p-note">카메라 사용을 물어보면 허용해 주세요.</p></div>`);

// ---------- PC 서버가 필요한 것은 빼기 ----------
swap(`const TOKEN='__TOKEN__';`, `const TOKEN='',PHONE=true;`);
swap(`const bg=new Image();bg.src='/bg.png';`, `const bg=new Image();`);
swap(`const report=s=>fetch('/log',{method:'POST',headers:{'X-Jarvis-Token':TOKEN},body:JSON.stringify({text:s})}).catch(()=>{});`, `const report=()=>{};`);
swap(`h.img.src='/heroes/'+h.file+'.jpg'`, `h.img.src='../자비스/heroes/'+h.file+'.jpg'`);
swap(`async function pollSys(){`, `async function pollSys(){return;`);
swap(`const events=new EventSource('/events');`, `const events={};`);
swap(`async function quit(){`, `async function quit(){return;`);
{ // 서버에 묻는 부분: 모드 바꾸기만 여기서 하고, 나머지는 안내
  const a = s.indexOf('  const ac=new AbortController(),to=setTimeout'), b = s.indexOf(`  if(r.action==='voice_en'`, a);
  if (a < 0 || b < 0) throw new Error('command() 의 서버 요청 부분을 못 찾았어요');
  s = s.slice(0, a) + `  const m=[['suit_spider',/스파이|거미\\s*인간|캐런|spider/i],['suit_iron',/아이언|토니|iron/i],['suit_doom',/둠|doom/i],['suit_thanos',/타노스|thanos/i],['suit_hulk',/헐크|hulk/i]].find(x=>x[1].test(text));
  if(/영어로/.test(text))r={say:'이제 영어로 말할게요.',en:'Speaking English now.',action:'voice_en'};
  else if(/한국어|우리말/.test(text))r={say:'이제 한국어로 말할게요.',en:'Switching to Korean.',action:'voice_ko'};
  else if(m)r={say:'모드를 바꿨어요.',en:'Mode changed.',action:m[0]};
  else r={say:'핸드폰에서는 그건 못 해요. 슈트, 날아, 1인칭처럼 말해 보세요.',en:'That one only works on the computer.',action:'none'};
` + s.slice(b);
}

// ---------- 카메라 · 마이크 ----------
swap(`getUserMedia({video:{width:640,height:480}})`, `getUserMedia({video:{facingMode:'user',width:{ideal:640},height:{ideal:480}}})`);
swap(`try{const mic=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});startMic(mic)}catch(e){report('mic:fail '+e.name)}`, ``);   // 마이크는 말하기 버튼이 혼자 씀

// ---------- 화면: 언제나 카메라를 전체에 깔기 ----------
swap(`const lookOf=s=>looks[s]||(looks[s]=localStorage.getItem('jarvis-look-'+s)==='ar'?'ar':'teal');`, `const lookOf=()=>'ar';`);
swap(`const mirrored=()=>isHolo()&&!isTeal()&&mirrorOn&&selfie.style.display!=='none'&&video.readyState>=2&&selfie.width>0;`, `const mirrored=()=>video.readyState>=2&&selfie.width>0;`);
swap(`function draw(now){`, `function draw(now){return drawPhone(now);`);
swap(`dpr=Math.min(devicePixelRatio||1,1.5)`, `dpr=Math.min(devicePixelRatio||1,1.25)`);
swap(`const INSET=((+new URLSearchParams(location.search).get('bottom'))||0)/devicePixelRatio,`, `const INSET=112,`);   // 아래 버튼 줄만큼 비움
swap(`const MINI_N=11;`, `const MINI_N=0;`);   // 떠다니는 코어는 없음
swap(`function grabTarget(h,taken){`, `function grabTarget(h,taken){return null;`);
swap(`let boot=TEST&&!/[?&]boot/.test(location.search)?null:{t:0};`, `let boot=null;`);

// ---------- 안내 글 (키보드 대신 버튼) ----------
swap(`(flyPov?'얼굴 앞 손짓(I) = 내 모습':lost?'몸이 안 보여요 · "1인칭"(I)으로 바꿀 수 있어요':'얼굴 앞 손짓(I) = 1인칭')+' · "착륙"(F)'`,
  `(flyPov?'얼굴 앞 손짓 = 내 모습':'얼굴 앞 손짓 = 1인칭')`);

// ---------- 세로 화면에서 1인칭·비행 계기를 크게 ----------
swap(`u=Math.min(W/1600,(H-INSET)/900),HH=H-INSET,t=now/1000;`, `u=uiU(),HH=H-INSET,t=now/1000;`);
swap(`u=Math.min(W/1600,HH/900),vw=selfie.width||640`, `u=uiU(),vw=selfie.width||640`);
{ // 비행 제목: 오른쪽 위 시점 버튼 아래로 내리고, 안내는 짧게
  const a = s.indexOf(`q.fillText((spider?'KAREN · 웹 스윙 · '`), b = s.indexOf('{const left=cl01(1-flyT/FLY_SEC)', a);
  if (a < 0 || b < 0) throw new Error('비행 제목 부분을 못 찾았어요');
  s = s.slice(0, a) + `q.font='600 13px "Segoe UI","Malgun Gothic"';q.fillText((spider?'KAREN · 웹 스윙':'J.A.R.V.I.S. · 비행 중')+(pov?' · 1인칭':''),W/2,74);q.globalAlpha=flyP*.7;q.font='600 11px "Segoe UI","Malgun Gothic"';q.fillText('고개로 방향 조절 · 손짓 = '+(flyPov?'내 모습':'1인칭'),W/2,92);
 ` + s.slice(b).replace('34*u+22+22*u', '100');
}

// ---------- 시작 ----------
swap(`requestAnimationFrame(loop);startSpeech();startVision();`, `requestAnimationFrame(loop);\n` + read('phone.js') + `//`);

fs.writeFileSync(path.join(__dirname, 'index.html'), s);
console.log(`index.html 을 만들었어요 (${Math.round(Buffer.byteLength(s) / 1024)} KB)`);
