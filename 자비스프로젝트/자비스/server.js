// 자비스 라이브 배경화면 · 로컬 서버 (내 컴퓨터 안에서만 동작: 127.0.0.1)
// 하는 일: 화면(jarvis.html) 보여주기, 음성 명령 실행, 모르는 말은 Claude(claude -p)에게 물어보기,
//          배경화면 창 켜고 끄기 (바탕화면 층에 붙이는 일은 '자비스 시작.pyw' 가 함)
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const os = require('os');
const { spawn, execFile } = require('child_process');
const { makeBridge } = require('./claude-bridge');

const PORT = Number(process.env.JARVIS_PORT) || 7777;            // (시험할 때만 다른 번호)
const TOKEN = crypto.randomBytes(16).toString('hex');           // 화면(페이지)만 아는 열쇠
const LAUNCHER = process.env.JARVIS_LAUNCHER_TOKEN || '';        // 런처만 아는 열쇠
const BG = path.join(__dirname, '..', 'AI-홀로그램-배경화면.png');
const PAGE = path.join(__dirname, 'jarvis.html');
const PROFILE = path.join(__dirname, '.edge-profile');
const LOG = process.env.JARVIS_LOG || path.join(__dirname, 'jarvis.log');   // 화면 상태 기록 (음성 인식이 켜졌는지·오류 등. 말한 내용은 없음). .gitignore 에 있어서 저장소에는 안 올라감
function logLine(s) {
  try {
    if (fs.existsSync(LOG) && fs.statSync(LOG).size > 300000) fs.writeFileSync(LOG, fs.readFileSync(LOG, 'utf8').slice(-150000));   // 너무 커지면 뒤쪽 절반만 남김
    fs.appendFileSync(LOG, new Date().toLocaleString('sv-SE') + ' ' + s + '\n');
  } catch {}
}
const parentPid = Number(process.argv[2]) || 0;                  // 런처가 꺼지면 서버도 같이 꺼짐

let browser = null;          // 배경화면을 그리는 엔진 (엣지 엔진을 창 없이 씀)
let pendingPower = null;     // 'shutdown' | 'restart'
let paused = false;          // 바탕화면이 가려져 있으면 그림·카메라 쉬기
const clients = new Set();   // 화면과 연결된 실시간 알림 통로
const history = [];          // 최근 대화 몇 개 (Claude 에게 맥락으로 줌)

// ---------- 배경화면 엔진 켜고 끄기 ----------
function findBrowser() {
  return [
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
  ].find(p => fs.existsSync(p));
}
function launch(bottom) {
  if (browser) return browser.pid;
  const exe = findBrowser();
  if (!exe) return 0;
  paused = false;
  browser = spawn(exe, [
    `--app=http://127.0.0.1:${PORT}/?bottom=${bottom}`,
    `--user-data-dir=${PROFILE}`,
    '--no-first-run', '--no-default-browser-check',
    '--window-position=-32000,-32000', '--window-size=1280,720',   // 화면 밖에서 켜서 창이 보이지 않게 → 런처가 바탕화면에 붙임
    '--use-fake-ui-for-media-stream',                              // 카메라·마이크 허락 창 자동 통과
    '--autoplay-policy=no-user-gesture-required',
    '--disable-features=CalculateNativeWinOcclusion',              // 바탕화면 층에 있어도 멈추지 않게
    '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding', '--disable-background-timer-throttling',
    '--disable-extensions', '--hide-crash-restore-bubble',
  ], { stdio: 'ignore' });
  const me = browser;
  me.on('exit', () => { if (browser === me) browser = null; });
  me.on('error', e => { logLine('[서버 오류] 엔진 실행 실패 ' + e.code); if (browser === me) browser = null; });   // 이 처리가 없으면 서버가 통째로 꺼짐
  return me.pid;
}
function kill() { if (browser) execFile('taskkill', ['/PID', String(browser.pid), '/T', '/F'], () => {}); }
function closeSoon(tell = true) {            // 화면이 스스로 닫히게 하고, 3초 안에 안 닫히면 강제로
  const me = browser;
  if (!me) return;
  me.closing = true;
  if (tell) broadcast({ exit: true });
  setTimeout(() => { if (browser && browser === me) kill(); }, 3000);
}
async function waitFree() {                  // 닫히는 중인 엔진이 완전히 꺼질 때까지 기다림 (바로 다시 당겼을 때)
  for (let i = 0; i < 50 && browser && browser.closing; i++) await new Promise(r => setTimeout(r, 100));
}
function broadcast(msg) { const s = `data: ${JSON.stringify(msg)}\n\n`; for (const c of clients) c.write(s); }

// ---------- 실제 명령 실행 (허락된 것만) ----------
const APPS = {
  notepad: ['notepad.exe', []],
  calc: ['calc.exe', []],
  explorer: ['explorer.exe', []],
  settings: ['explorer.exe', ['ms-settings:']],
};
function run(action, target) {
  switch (action) {
    case 'shutdown': pendingPower = 'shutdown'; execFile('shutdown', ['/s', '/t', '10']); break;
    case 'restart':  pendingPower = 'restart';  execFile('shutdown', ['/r', '/t', '10']); break;
    case 'cancel':   pendingPower = null;       execFile('shutdown', ['/a'], () => {}); break;
    case 'lock':     execFile('rundll32.exe', ['user32.dll,LockWorkStation']); break;
    case 'open_app': if (APPS[target]) execFile(APPS[target][0], APPS[target][1], () => {}); break;
    case 'open_url':
      try { const u = new URL(target); if (u.protocol === 'https:') execFile('explorer.exe', [u.href], () => {}); } catch {}
      break;
    // exit · voice_en · voice_ko 는 화면 쪽에서 처리
  }
}

// ---------- 자주 쓰는 말은 바로 처리 (빠름). say = 한국어 자막, en = 영어 음성 ----------
function quick(text) {
  const t = text.replace(/\s+/g, '').toLowerCase();
  const now = new Date(), h = now.getHours(), m = now.getMinutes();
  if (/(취소|캔슬|그만꺼|끄지마|멈춰)/.test(t) && pendingPower)
    return { say: '알겠습니다. 전원 작업을 취소했습니다.', en: 'Very well, sir. Cancelled.', action: 'cancel' };
  if (/(월페이퍼|배경화면|벽지|자비스모드).*(종료|꺼|끄|닫|내려)/.test(t) || /^(종료|꺼줘|잘가|퇴근)$/.test(t))
    return { say: '배경화면을 종료합니다. 필요하시면 언제든 다시 불러주세요.', en: "Shutting down the display, sir. I'll be here if you need me.", action: 'exit' };
  if (/(재시작|다시시작|재부팅|리부트)/.test(t))
    return { say: '10초 후에 컴퓨터를 다시 시작합니다. 멈추려면 "자비스 취소"라고 말씀하세요.', en: 'Restarting in ten seconds, sir. Say Jarvis, cancel, to abort.', action: 'restart' };
  if (/(컴퓨터|전원|피시|pc|시스템).*(꺼|끄|종료|오프)/.test(t))
    return { say: '10초 후에 전원을 끕니다. 멈추려면 "자비스 취소"라고 말씀하세요.', en: 'Powering down in ten seconds, sir. Say Jarvis, cancel, to abort.', action: 'shutdown' };
  if (/(화면|컴퓨터|피시).*(잠가|잠금|잠궈)/.test(t)) return { say: '화면을 잠급니다.', en: 'Locking the workstation, sir.', action: 'lock' };
  if (/(스파이더맨|스파이디|스파이더)/.test(t))
    return { say: '헤이 스파이디! 캐런이에요.', en: 'Hey Spidey! Karen here.', action: 'suit_spider' };
  if (/(닥터\s*둠|둠\s*모드|doom)/.test(t))
    return { say: '둠이 왔다. 세 개의 지구가 충돌하고 있다.', en: 'Doom has arrived. Three Earths are colliding.', action: 'suit_doom' };
  if (/(헐크|hulk)/.test(t))
    return { say: '헐크 모드. 화나게 하지 마.', en: 'Hulk mode. Do not make me angry.', action: 'suit_hulk' };
  if (/(아이언맨|자비스모드|토니)/.test(t))
    return { say: '아이언맨 모드입니다. 다시 오신 걸 환영합니다, 주인님.', en: 'Welcome back, sir. Iron Man protocol engaged.', action: 'suit_iron' };
  if (/(핑거스냅|손가락튕|스냅)/.test(t))
    return { say: '건틀렛 에너지 감지. 절반이 사라집니다.', en: 'Gauntlet energy detected, sir. Half of everything is fading.', action: 'snap' };
  if (/(타노스|건틀렛|thanos)/.test(t))
    return { say: '나는 필연적인 존재다.', en: 'I am inevitable.', action: 'suit_thanos' };
  if (/(영어로|영국)/.test(t) && /(말|대답|얘기|해)/.test(t))
    return { say: '이제 영화처럼 영어로 말씀드리고, 화면에는 한국어 자막을 띄워 드릴게요.', en: 'Very well, sir. English it is.', action: 'voice_en' };
  if (/(한국어로|한국말로|우리말로)/.test(t)) return { say: '네, 이제 한국어로 말씀드릴게요.', en: '', action: 'voice_ko' };
  if (/메모장/.test(t)) return { say: '메모장을 엽니다.', en: 'Opening Notepad, sir.', action: 'open_app', target: 'notepad' };
  if (/계산기/.test(t)) return { say: '계산기를 엽니다.', en: 'Calculator, coming right up.', action: 'open_app', target: 'calc' };
  if (/(파일탐색기|탐색기|내폴더)/.test(t)) return { say: '파일 탐색기를 엽니다.', en: 'Opening File Explorer, sir.', action: 'open_app', target: 'explorer' };
  if (/^설정(열어|켜)/.test(t)) return { say: '설정을 엽니다.', en: 'Opening Settings, sir.', action: 'open_app', target: 'settings' };
  if (/몇시/.test(t))
    return { say: `지금은 ${h < 12 ? '오전' : '오후'} ${h % 12 || 12}시 ${m}분입니다.`,
             en: `It's ${h % 12 || 12}:${String(m).padStart(2, '0')} ${h < 12 ? 'a.m.' : 'p.m.'}, sir.`, action: 'none' };
  if (/(며칠|날짜|무슨요일)/.test(t))
    return { say: `오늘은 ${now.getMonth() + 1}월 ${now.getDate()}일 ${'일월화수목금토'[now.getDay()]}요일입니다.`,
             en: `Today is ${now.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}, sir.`, action: 'none' };
  return null;
}

// ---------- 그 밖의 말은 Claude 에게 ----------
const SYSTEM = `너는 영화 속 AI 집사처럼 차분하고 품위 있으며 살짝 위트 있는 음성 비서 "자비스"다.
사용자는 한국어로 말한다. 네 대답은 영국식 영어 음성으로 읽히고, 화면에는 한국어 자막이 나간다.
반드시 JSON 한 줄만 출력해라. 다른 글자, 마크다운, 코드블록 금지.
형식: {"en":"영국 집사 말투의 자연스러운 영어 1~2문장, 사용자를 sir 라고 부름","say":"en 과 같은 뜻의 한국어 자막, 이모지·특수기호 없이","action":"<아래 중 하나>","target":"<필요할 때만>"}
action 목록:
- none : 대화만
- shutdown : 컴퓨터 끄기 / restart : 재시작 / cancel : 끄기·재시작 취소 / lock : 화면 잠금
- exit : 자비스 배경화면 종료
- suit_iron : 아이언맨 모드 / suit_spider : 스파이더맨 모드 (이때 en 은 "Hey Spidey!") / suit_doom : 닥터 둠 모드 / suit_thanos : 타노스 모드 / suit_hulk : 헐크 모드 / snap : 타노스 핑거 스냅 연출
- open_app : target 은 notepad, calc, explorer, settings 중 하나
- open_url : target 은 https 주소 (예: 유튜브 검색은 https://www.youtube.com/results?search_query=검색어)
목록에 없는 일(파일 삭제, 프로그램 설치 등)은 할 수 없다고 정중히 말하고 action 은 none.
한국어 자막에서는 사용자를 가끔 "주인님"이라고 부른다.`;

// 스파이더맨 모드에서는 캐런(스파이더맨 슈트의 AI)이 대답
const SYSTEM_KAREN = SYSTEM
  .replace('너는 영화 속 AI 집사처럼 차분하고 품위 있으며 살짝 위트 있는 음성 비서 "자비스"다.', '너는 스파이더맨 슈트에 들어 있는 다정하고 밝은 AI "캐런"이다. 사용자를 친구처럼 응원한다.')
  .replace('영국식 영어 음성으로', '미국식 영어 여자 음성으로')
  .replace('영국 집사 말투의 자연스러운 영어 1~2문장, 사용자를 sir 라고 부름', '밝고 다정한 미국식 영어 1~2문장, 사용자를 Spidey 라고 부름')
  .replace('사용자를 가끔 "주인님"이라고 부른다.', '사용자를 가끔 "스파이디"라고 부른다.');

function askClaude(text, karen = false) {
  return new Promise(resolve => {
    const convo = history.slice(-6).map(h => `${h.who}: ${h.text}`).join('\n');
    const prompt = (convo ? `최근 대화:\n${convo}\n\n` : '') + `사용자: ${text}`;
    let out = '', done = false;
    const child = spawn('claude', ['-p', '--model', 'haiku', '--tools', '', '--strict-mcp-config',
      '--no-session-persistence', '--system-prompt', karen ? SYSTEM_KAREN : SYSTEM], { cwd: __dirname, windowsHide: true });
    const finish = r => { if (!done) { done = true; resolve(r); } };
    const timer = setTimeout(() => { child.kill(); finish({ say: '죄송합니다. 응답이 너무 늦어지고 있습니다.', en: 'My apologies, sir. That is taking longer than expected.', action: 'none' }); }, 30000);
    child.stdout.on('data', d => out += d);
    child.on('error', () => { clearTimeout(timer); finish({ say: 'Claude 에 연결할 수 없습니다.', en: 'I cannot reach Claude at the moment, sir.', action: 'none' }); });
    child.on('close', () => {
      clearTimeout(timer);
      const m = out.match(/\{[\s\S]*\}/);
      try { finish(JSON.parse(m[0])); }
      catch { finish({ say: out.trim().slice(0, 200) || '잘 못 알아들었습니다.', en: '', action: 'none' }); }
    });
    child.stdin.on('error', () => {});   // claude 가 입력을 다 읽기 전에 끝나도 서버가 꺼지지 않게 (예전엔 'write EOF' 오류로 서버가 꺼질 수 있었음)
    child.stdin.end(prompt);
  });
}

// ---------- "자비스, 클로드한테 …" : 오르카처럼 일을 맡김 (읽기는 바로, 고치기·명령은 화면에서 허락) ----------
const bridge = makeBridge({
  workspace: path.resolve(__dirname, '..', '..'),   // 작업실 폴더 안에서만
  gateUrl: `http://127.0.0.1:${PORT}/gate`,
  broadcast, log: logLine,
  onDone: (task, text, ok) => { history.push({ who: '사용자', text: task.slice(0, 200) }, { who: 'Claude', text: (ok ? '' : '(실패) ') + String(text).slice(0, 300) }); while (history.length > 12) history.shift(); },
});
const CLAUDE_WORD = /(클\s*로\s*드(?!(가|는|란|랑|를|의|라는|라고)(\s|\?|$))|클라우드\s*(한테|에게)|claude)/i;   // "클로드가 뭐야?" 처럼 클로드에 대해 묻는 말은 맡기지 않고 그냥 대답
function claudeCommand(said) {
  // 부르는 말("자비스", "클로드한테")만 빼고 나머지는 앞뒤 모두 남김. 조사는 붙여 쓴 것만 뺌 ("클로드 아이언맨…"의 '아'를 자르지 않게)
  const task = said.replace(/(클\s*로\s*드|클라우드|claude)(\s*(한테서|한테|에게서|에게)|\s*(보고|야|아)(?=[\s,.!?]|$))?/i, ' ')
    .replace(/^[\s,.!?:]*((자비스|캐런|jarvis|karen)(?=[\s,.!?:]|$)[\s,.!?:]*)?/i, '').replace(/\s+/g, ' ').trim();
  if (/^(작업\s*)?(그만|중지|멈춰|취소|스톱|stop)(\s*해)?(\s*줘)?[.!]?$/i.test(task))
    return bridge.stop() ? { say: '클로드 작업을 멈췄어요.', en: 'Claude has been stopped, sir.' } : { say: '지금 클로드가 하는 일은 없어요.', en: 'Claude is not busy, sir.' };
  if (task.length < 2) return { say: '클로드에게 무엇을 맡길까요? "클로드한테 무엇 해 줘"라고 말씀해 주세요.', en: 'What shall I ask Claude to do, sir?' };
  return bridge.start(task) ? { say: '클로드에게 맡겼어요. 화면을 봐 주세요.', en: "I've handed that to Claude, sir." } : { say: '클로드가 아직 작업 중이에요. 끝난 뒤에 말씀해 주세요.', en: 'Claude is still working, sir.' };
}

// ---------- HTTP ----------
function send(res, code, type, body) { res.writeHead(code, { 'Content-Type': type, 'Cache-Control': 'no-store' }); res.end(body); }
const json = (res, obj) => send(res, 200, 'application/json', JSON.stringify(obj));
function readJson(req, max = 1e5) {
  return new Promise(r => { let b = ''; req.setEncoding('utf8'); req.on('data', d => { b += d; if (b.length > max) req.destroy(); }); req.on('end', () => { try { r(JSON.parse(b)); } catch { r({}); } }); });
}
const ALLOWED = new Set(['none', 'shutdown', 'restart', 'cancel', 'lock', 'exit', 'open_app', 'open_url', 'voice_en', 'voice_ko', 'suit_iron', 'suit_spider', 'suit_doom', 'suit_thanos', 'suit_hulk', 'snap']);

// 요청 하나에서 오류가 나도 서버 전체가 꺼지지 않게 (예전에는 주소가 '//' 인 요청 하나에 서버가 꺼졌음)
const server = http.createServer((req, res) => {
  handle(req, res).catch(e => {
    logLine('[서버 오류] ' + String(e && e.message || e).slice(0, 200));
    try { if (!res.headersSent) send(res, 500, 'text/plain', 'error'); else res.end(); } catch {}
  });
});
// 화면의 계기판에 보여 줄 컴퓨터 상태 (숫자만. 이름·경로 같은 것은 안 보냄)
let cpuPrev = null;
function sysStats() {
  const sum = os.cpus().reduce((a, c) => { const t = c.times; a.idle += t.idle; a.all += t.user + t.nice + t.sys + t.idle + t.irq; return a; }, { idle: 0, all: 0 });
  const d = cpuPrev ? sum.all - cpuPrev.all : 0, cpu = d > 0 ? Math.round(100 * (1 - (sum.idle - cpuPrev.idle) / d)) : null;
  cpuPrev = sum;
  let disk = null;
  try { const f = fs.statfsSync(__dirname); disk = { total: f.blocks * f.bsize, free: f.bavail * f.bsize }; } catch {}
  return { cpu, cores: os.cpus().length, mem: { total: os.totalmem(), free: os.freemem() }, disk, up: Math.round(os.uptime()) };
}
async function handle(req, res) {
  let url, q;
  try { ({ pathname: url, searchParams: q } = new URL(req.url, 'http://x')); } catch { return send(res, 400, 'text/plain', 'bad url'); }
  // 주소창에 이 컴퓨터(127.0.0.1)로 적힌 요청만 받음 (다른 웹사이트가 이름을 속여 자비스를 부르는 것을 막음)
  if (![`127.0.0.1:${PORT}`, `localhost:${PORT}`].includes(String(req.headers.host || ''))) return send(res, 403, 'text/plain', 'no');
  if (req.method === 'GET' && url === '/') return send(res, 200, 'text/html; charset=utf-8', fs.readFileSync(PAGE, 'utf8').replace('__TOKEN__', TOKEN));
  if (req.method === 'GET' && url === '/bg.png') return send(res, 200, 'image/png', fs.readFileSync(BG));
  const hero = req.method === 'GET' && url.match(/^\/heroes\/([a-z-]+\.jpg)$/);   // 핑거 스냅 배우 사진 (heroes 폴더 안의 것만)
  if (hero) { const f = path.join(__dirname, 'heroes', hero[1]); return fs.existsSync(f) ? send(res, 200, 'image/jpeg', fs.readFileSync(f)) : send(res, 404, 'text/plain', 'no'); }
  if (req.method === 'GET' && url === '/status') return json(res, { running: !!browser, pid: browser ? browser.pid : 0, paused });
  if (req.method === 'GET' && url === '/events') {           // 화면에 '잠깐 쉬어' / '닫아' 를 바로 알려 주는 통로
    res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store', Connection: 'keep-alive' });
    res.write(`data: ${JSON.stringify({ pause: paused })}\n\n`);
    clients.add(res); req.on('close', () => clients.delete(res)); res.on('error', () => clients.delete(res));
    return;
  }

  if (req.method === 'GET' && url === '/sys') return req.headers['x-jarvis-token'] === TOKEN ? json(res, sysStats()) : send(res, 403, 'text/plain', 'no');

  // 런처만 부를 수 있는 것
  if (['/launch', '/pause', '/close', '/suit'].includes(url)) {
    if (!LAUNCHER || req.headers['x-launcher-token'] !== LAUNCHER) return send(res, 403, 'text/plain', 'no');
    if (url === '/launch') { await waitFree(); const pid = browser && browser.closing ? 0 : launch(Math.max(0, Math.min(400, Number(q.get('bottom')) || 0))); return json(res, { ok: !!pid, pid }); }
    if (url === '/pause') { paused = q.get('on') === '1'; broadcast({ pause: paused }); return json(res, { paused }); }
    if (url === '/close') { bridge.stop(); closeSoon(); return json(res, { ok: true }); }
    if (url === '/suit') { const m = q.get('m'); if (['iron', 'spider', 'doom', 'thanos', 'hulk', 'snap'].includes(m)) broadcast({ suit: m }); return json(res, { ok: true }); }
  }

  // Claude 의 문지기만 부를 수 있는 것 (비밀 열쇠로 확인)
  if (req.method === 'POST' && url === '/gate') return json(res, await bridge.gate(req.headers['x-gate'], await readJson(req, 3e6)));

  // 화면(페이지)만 부를 수 있는 것
  if (req.method === 'POST' && req.headers['x-jarvis-token'] !== TOKEN) return send(res, 403, 'text/plain', 'no');
  if (req.method === 'POST' && url === '/log') { const { text = '' } = await readJson(req); const t = String(text).slice(0, 200); console.log('[화면]', t); logLine('[화면] ' + t); return json(res, { ok: true }); }
  if (req.method === 'POST' && url === '/approve') { const { id = '', ok = false } = await readJson(req); return json(res, { ok: bridge.decide(id, ok === true) }); }
  if (req.method === 'POST' && url === '/claude-stop') return json(res, { ok: bridge.stop() });
  if (req.method === 'POST' && url === '/exit') { bridge.stop(); closeSoon(false); return json(res, { ok: true }); }
  if (req.method === 'POST' && url === '/ask') {
    const { text = '', mode = '' } = await readJson(req);
    const said = String(text).slice(0, 300), karen = mode === 'spider';   // 스파이더맨 모드면 캐런이 대답
    if (CLAUDE_WORD.test(said)) {
      const c = claudeCommand(said);
      if (karen) { c.say = c.say.replace(/자비스/g, '캐런'); c.en = c.en.replace(/\bsir\b/gi, 'Spidey'); }
      return json(res, { ...c, action: 'none' });
    }
    const r = quick(said) || await askClaude(said, karen);
    if (!ALLOWED.has(r.action)) r.action = 'none';
    r.say = String(r.say || '').slice(0, 300);
    r.en = String(r.en || '').slice(0, 300);
    if (karen) { r.say = r.say.replace(/주인님/g, '스파이디').replace(/자비스/g, '캐런'); r.en = r.en.replace(/\bsir\b/gi, 'Spidey').replace(/jarvis/gi, 'Karen'); }
    history.push({ who: '사용자', text: said }, { who: karen ? '캐런' : '자비스', text: r.say });
    while (history.length > 12) history.shift();
    run(r.action, r.target);
    console.log(`[${new Date().toLocaleTimeString()}] "${said}" -> ${r.action} / ${r.en} / ${r.say}`);
    return json(res, r);
  }
  send(res, 404, 'text/plain', 'not found');
}
process.on('unhandledRejection', e => logLine('[서버 오류] ' + String(e && e.message || e).slice(0, 200)));   // 혹시 놓친 오류도 기록만 하고 계속
process.on('uncaughtException', e => logLine('[서버 오류] ' + String(e && e.stack || e).replace(/\s*\n\s*/g, ' | ').replace(/[A-Z]:\\[^:()]*\\/gi, '').slice(0, 300)));   // 서버가 꺼지면 배경화면도 같이 꺼지므로, 기록만 하고 계속 (한 줄로, 폴더 경로는 빼고)

server.on('error', e => { console.log('이미 서버가 켜져 있어요:', e.code); process.exit(0); });
server.listen(PORT, '127.0.0.1', () => console.log(`자비스 서버 http://127.0.0.1:${PORT}`));

if (parentPid) setInterval(() => { try { process.kill(parentPid, 0); } catch { bridge.stop(); kill(); process.exit(0); } }, 3000);
