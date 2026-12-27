// Claude Code 가 도구를 쓰기 직전에 부르는 문지기 (PreToolUse 훅).
// 무슨 도구를 쓰려는지 자비스 서버에 보내고, 서버(=화면에서 누른 허락/거절)의 답을 그대로 돌려줌.
// 서버에 물어볼 수 없으면 무조건 거절.
let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', d => input += d);
process.stdin.on('end', async () => {
  const answer = (ok, reason) => process.stdout.write(JSON.stringify({
    hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: ok ? 'allow' : 'deny', permissionDecisionReason: reason || '' },
  }));
  try {
    const r = await fetch(process.env.JARVIS_GATE_URL, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Gate': process.env.JARVIS_GATE_KEY || '' }, body: input });
    if (!r.ok) return answer(false, '자비스가 거절했어요');
    const j = await r.json();
    answer(j.ok === true, j.reason);
  } catch { answer(false, '자비스에 연결할 수 없어서 거절했어요'); }
});
