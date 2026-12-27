// 자비스 → Claude Code 연결. 오르카에서처럼: 읽기는 바로, 고치기·명령 실행은 화면에서 허락받고 함.
//  · 작업 폴더(작업실) 밖의 파일은 읽지도 고치지도 못함
//  · 이 컴퓨터에 로그인된 Claude Code 를 그대로 씀 (API 키를 파일에 적지 않음)
//  · 모든 도구 사용은 claude-gate.js 를 거침. 거치지 못하면 Claude Code 가 스스로 거절함
const { spawn } = require('child_process');
const crypto = require('crypto');
const path = require('path');
const fs = require('fs');

const RULES = `너는 "자비스" 배경화면에서 말로 부탁받아 일하는 Claude 다. 사용자는 화면 앞에서 말하고, 네 대답은 소리 내어 읽힌다.
- 마지막 대답은 한국어로 3문장 안에서 짧게. 마크다운, 표, 코드 블록 없이.
- 파일을 읽고·찾고·줄 수를 세는 일은 Read·Glob·Grep 으로 해라 (허락 없이 바로 된다). 명령 실행은 꼭 필요할 때만.
- 작업 폴더의 CLAUDE.md 규칙을 지켜라. 파일 지우기·이름 바꾸기·프로그램 설치·GitHub 올리기는 부탁에 분명히 들어 있을 때만 해라.
- 고치기와 명령 실행은 사용자가 화면에서 허락해야 된다. 거절되면 그 부탁에서는 다른 방법으로 돌아가지 말고 멈추고 그렇다고 말해라. 새로 부탁받으면 평소처럼 다시 시도해서 허락을 구해라.
- 전화번호·주소·학교 이름·비밀번호·API 키는 파일에 적지 마라.`;
const TOOLS = 'Read,Glob,Grep,Edit,Write,Bash,PowerShell,WebSearch,WebFetch';
const LOCKED = ['claude-gate.js', 'claude-bridge.js'];   // 문지기 자신은 허락을 받아도 못 고침

// 도구 사용 요청을 보고 'allow'(바로) · 'ask'(허락받기) · 'deny'(안 됨) 중 하나를 고름
function judge(tool, input = {}, workspace) {
  const full = p => path.resolve(workspace, String(p));
  const inside = p => {
    let f = full(p);
    try {   // 바로가기(링크)로 밖을 가리키는 것도 막음
      let have = f; const rest = [];
      while (!fs.existsSync(have) && path.dirname(have) !== have) { rest.unshift(path.basename(have)); have = path.dirname(have); }
      f = path.join(fs.realpathSync.native(have), ...rest);
    } catch { return false; }
    let ws = workspace; try { ws = fs.realpathSync.native(workspace); } catch {}
    const rel = path.relative(ws, f);
    return rel === '' || (rel !== '..' && !rel.startsWith('..' + path.sep) && !path.isAbsolute(rel));
  };
  const inPattern = p => !p || (!String(p).includes('..') && (!path.isAbsolute(String(p)) || inside(p)));
  if (tool === 'Read') return input.file_path && inside(input.file_path) ? 'allow' : 'deny';
  if (tool === 'Glob' || tool === 'Grep') return inside(input.path || '.') && inPattern(tool === 'Glob' ? input.pattern : input.glob) ? 'allow' : 'deny';
  if (tool === 'WebSearch') return 'allow';
  if (tool === 'Edit' || tool === 'Write') {
    if (!input.file_path || !inside(input.file_path)) return 'deny';
    const parts = path.relative(workspace, full(input.file_path)).toLowerCase().split(/[\\/]/).map(s => s.replace(/[. ]+$/, ''));
    if (parts.includes('.git') || parts.includes('.claude') || LOCKED.includes(parts[parts.length - 1])) return 'deny';
    return 'ask';
  }
  if (tool === 'Bash' || tool === 'PowerShell') return String(input.command || '').length > 4000 ? 'deny' : 'ask';   // 화면에 다 못 보여 줄 만큼 긴 명령은 안 함
  if (tool === 'WebFetch') return 'ask';
  return 'deny';
}

const clip = (s, n) => { s = String(s ?? '').replace(/\r\n/g, '\n').replace(/[\u0000-\u0008\u000b-\u001f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, '·');   // 글자 순서를 속이는 안 보이는 글자는 점으로
 return s.length > n ? s.slice(0, n) + ' …(뒤 ' + (s.length - n) + '자 더 있음)' : s; };
function describe(tool, input, workspace) {   // 화면에 보여 줄 설명
  const rel = p => path.relative(workspace, path.resolve(workspace, String(p || ''))) || '.';
  switch (tool) {
    case 'Read': return { title: '읽기', detail: rel(input.file_path) };
    case 'Glob': return { title: '파일 찾기', detail: clip(input.pattern, 120) };
    case 'Grep': return { title: '내용 검색', detail: clip(input.pattern, 120) };
    case 'WebSearch': return { title: '웹 검색', detail: clip(input.query, 160) };
    case 'WebFetch': return { title: '웹 페이지 열기', detail: clip(input.url, 300) };
    case 'Edit': return { title: '파일 고치기 · ' + rel(input.file_path), detail: '- ' + clip(input.old_string, 2000) + '\n+ ' + clip(input.new_string, 2000) };
    case 'Write': return { title: '파일 쓰기(통째로) · ' + rel(input.file_path), detail: clip(input.content, 4000) };
    case 'Bash': case 'PowerShell': return { title: '명령 실행 (' + tool + ')', detail: clip(input.command, 4000) };
    default: return { title: tool, detail: '' };
  }
}

function makeBridge({ workspace, gateUrl, broadcast, log = () => {}, command = 'claude', model = 'sonnet', askMs = 90000, jobMs = 360000, onDone = () => {} }) {
  const key = crypto.randomBytes(24).toString('hex');   // 문지기만 아는 열쇠
  const gatePath = path.join(__dirname, 'claude-gate.js').replace(/\\/g, '/');
  const settings = JSON.stringify({ hooks: { PreToolUse: [{ matcher: '*', hooks: [{ type: 'command', command: `node "${gatePath}"`, timeout: Math.ceil(askMs / 1000) + 30 }] }] } });
  let job = null, last = { id: '', at: 0 }, seq = 0;
  const tell = msg => broadcast({ claude: msg });

  function finish(j, ok, text) {
    if (job !== j) return;
    job = null;
    clearTimeout(j.timer);
    for (const a of j.asks.values()) a.done(false, '작업이 끝났어요');
    tell({ kind: 'done', ok, text: clip(text, 1200) });
    log('claude: ' + (ok ? 'done' : 'failed'));   // 기록에는 내용 없이 성공/실패만
    onDone(j.task, text, ok);
  }
  function stop(why = '멈췄어요.') {
    const j = job; if (!j) return false;
    finish(j, false, why);
    if (process.platform === 'win32' && j.child.pid) spawn('taskkill', ['/PID', String(j.child.pid), '/T', '/F'], { windowsHide: true }).on('error', () => {});
    else j.child.kill();
    return true;
  }

  function start(task) {
    if (job) return false;
    const args = ['-p', '--output-format', 'stream-json', '--verbose', '--model', model, '--tools', TOOLS, '--strict-mcp-config',
      '--permission-mode', 'manual', '--permission-prompts', 'none', '--setting-sources', 'project', '--settings', settings, '--append-system-prompt', RULES];
    if (last.id && Date.now() - last.at < 600000) args.push('--resume', last.id);   // 10분 안의 다음 부탁은 이어서
    const env = { ...process.env, JARVIS_GATE_URL: gateUrl, JARVIS_GATE_KEY: key };
    delete env.JARVIS_LAUNCHER_TOKEN;
    const child = spawn(command, args, { cwd: workspace, env, windowsHide: true });
    const j = { id: ++seq, task, child, asks: new Map(), text: '', err: '', buf: '' };
    job = j;
    j.timer = setTimeout(() => stop('시간이 너무 오래 걸려서 멈췄어요.'), jobMs);
    tell({ kind: 'start', task: clip(task, 200) });
    log('claude: start');
    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');
    child.stdout.on('data', d => {
      j.buf += d;
      let n;
      while ((n = j.buf.indexOf('\n')) >= 0) {
        const line = j.buf.slice(0, n).trim(); j.buf = j.buf.slice(n + 1);
        let m; try { m = JSON.parse(line); } catch { if (line) j.err += line + '\n'; continue; }
        if (m.type === 'system' && m.subtype === 'init' && m.session_id) j.session = m.session_id;
        else if (m.type === 'assistant') { for (const c of m.message?.content || []) if (c.type === 'text' && c.text.trim()) j.text = c.text.trim(); }
        else if (m.type === 'result') {
          const ok = !m.is_error && m.subtype === 'success';
          last = ok && j.session && !j.denied ? { id: j.session, at: Date.now() } : { id: '', at: 0 };   // 거절이 있었던 대화는 이어받지 않음
          j.result = { ok, text: String(m.result || j.text || '') };
        }
      }
    });
    child.stderr.on('data', d => { j.err = (j.err + d).slice(-2000); });
    child.on('error', () => finish(j, false, 'Claude Code 를 실행할 수 없어요. 설치돼 있는지 확인해 주세요.'));
    child.on('close', () => {
      const r = j.result, raw = (r && !r.ok ? r.text : '') + '\n' + j.err + j.buf;
      const why = /on hold|restricted/i.test(raw) ? 'Claude 계정이 정지(on hold) 상태라서 쓸 수 없어요. claude.ai 에서 계정 상태를 확인해 주세요.'
        : /log ?in|authenticat|credential|sign.?in|API key/i.test(raw) ? 'Claude 로그인이 필요해요. 터미널에서 claude 를 켜고 /login 해 주세요.'
        : /usage limit|rate limit|quota/i.test(raw) ? 'Claude 사용량 한도에 걸렸어요. 잠시 뒤에 다시 해 주세요.'
        : 'Claude 가 일을 끝내지 못했어요.';
      finish(j, !!(r && r.ok), r && r.ok ? r.text : why);
    });
    child.stdin.on('error', () => {});
    child.stdin.end(task);
    return true;
  }

  // 문지기(claude-gate.js)가 부름: { ok, reason } 을 돌려줌
  function gate(secret, body) {
    const no = reason => Promise.resolve({ ok: false, reason });
    const a = Buffer.from(String(secret || '')), b = Buffer.from(key);
    if (a.length !== b.length || !crypto.timingSafeEqual(a, b) || !job) return no('알 수 없는 요청');
    const j = job, tool = String(body.tool_name || ''), input = body.tool_input || {};
    const verdict = judge(tool, input, workspace), d = describe(tool, input, workspace);
    if (verdict === 'deny') { tell({ kind: 'step', text: '✕ 막음: ' + d.title + ' ' + clip(d.detail, 80) }); return no('작업 폴더 밖이거나 허용되지 않은 일이에요'); }
    if (verdict === 'allow') { tell({ kind: 'step', text: d.title + ' · ' + clip(d.detail, 80) }); return Promise.resolve({ ok: true }); }
    return new Promise(resolve => {
      const id = j.id + '-' + (++seq);
      const done = (ok, reason) => {
        if (!j.asks.delete(id)) return;
        clearTimeout(timer);
        if (!ok) j.denied = true;
        tell({ kind: 'asked', id, ok });
        tell({ kind: 'step', text: (ok ? '✓ 허락함: ' : '✕ 거절함: ') + d.title });
        resolve({ ok, reason: ok ? '' : reason || '사용자가 거절했어요' });
      };
      const timer = setTimeout(() => done(false, '대답이 없어서 거절했어요'), askMs);
      j.asks.set(id, { done, ...d });
      tell({ kind: 'ask', id, title: d.title, detail: d.detail, sec: Math.round(askMs / 1000) });
    });
  }
  function decide(id, ok) { const a = job && job.asks.get(String(id)); if (!a) return false; a.done(ok === true); return true; }

  return { start, stop, gate, decide, busy: () => !!job };
}

module.exports = { makeBridge, judge, describe };
