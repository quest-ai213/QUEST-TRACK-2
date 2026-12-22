// 연습 게임: 닌자 개구리로 딸기 모으기
// 좌표는 400×240 (타일 16px, 25칸 × 15칸), 화면에는 3배로 그린다

const SCALE = 3;
const COLS = 25;
const ROWS = 15;
const WIDTH = COLS * TILE_SIZE;
const HEIGHT = ROWS * TILE_SIZE;

// # 흙땅   - 아래에서 뚫고 올라갈 수 있는 발판   S 딸기   P 시작 자리
const LEVEL = [
  ".........................",
  ".........................",
  ".........................",
  "...........S.S...........",
  "..........-----..........",
  ".........................",
  ".....S.S..........S.S....",
  "....-----.......-----....",
  ".........................",
  ".S.........S.S.........S.",
  "----......-----......----",
  ".........................",
  "..P...##......S...##.....",
  "#########################",
  "#########################",
];

const SPEED = 130; // 좌우 빠르기
const GRAVITY = 900;
const JUMP = 320; // 점프 힘
const DOUBLE_JUMP = 280;
const MAX_FALL = 420;

const keys = { left: false, right: false };
let player;
let berries;
let time;

function reset() {
  berries = [];
  time = 0;
  LEVEL.forEach((line, row) => {
    [...line].forEach((ch, col) => {
      const x = col * TILE_SIZE;
      const y = row * TILE_SIZE;
      if (ch === "S") berries.push({ x: x + 2, y, w: 13, h: 16, taken: false });
      if (ch === "P") {
        // x, y, w, h 는 몸통 판정 상자 (그림은 32×32)
        player = { x: x, y: y + TILE_SIZE - 24, w: 18, h: 24, vx: 0, vy: 0,
          onGround: true, canDouble: true, doubled: false, left: false,
          coyote: 0, wantJump: 0 };
      }
    });
  });
}

function tileAt(col, row) {
  if (col < 0 || col >= COLS || row >= ROWS) return "#"; // 화면 옆과 아래는 벽
  if (row < 0) return ".";
  return LEVEL[row][col];
}

// 상자가 겹치는 칸들
function cellsUnder(b) {
  const cells = [];
  for (let row = Math.floor(b.y / TILE_SIZE); row <= Math.floor((b.y + b.h - 0.001) / TILE_SIZE); row++) {
    for (let col = Math.floor(b.x / TILE_SIZE); col <= Math.floor((b.x + b.w - 0.001) / TILE_SIZE); col++) {
      cells.push([col, row, tileAt(col, row)]);
    }
  }
  return cells;
}

function pressJump() {
  player.wantJump = 0.1; // 착지 직전에 눌러도 받아 준다
}

function update(dt) {
  const p = player;
  p.vx = (keys.right ? SPEED : 0) - (keys.left ? SPEED : 0);
  if (p.vx) p.left = p.vx < 0;

  p.coyote = p.onGround ? 0.08 : p.coyote - dt; // 발판 끝에서 살짝 늦게 눌러도 점프
  if (p.wantJump > 0) {
    if (p.coyote > 0) {
      p.vy = -JUMP;
      p.coyote = 0;
      p.wantJump = 0;
      playSound("jump");
    } else if (p.canDouble) {
      p.vy = -DOUBLE_JUMP;
      p.canDouble = false;
      p.doubled = true;
      p.wantJump = 0;
      playSound("jump");
    }
    p.wantJump -= dt;
  }

  // 좌우 이동
  p.x += p.vx * dt;
  for (const [col, , t] of cellsUnder(p)) {
    if (t !== "#") continue;
    if (p.vx > 0) p.x = col * TILE_SIZE - p.w;
    else if (p.vx < 0) p.x = (col + 1) * TILE_SIZE;
  }

  // 위아래 이동
  const oldBottom = p.y + p.h;
  p.vy = Math.min(p.vy + GRAVITY * dt, MAX_FALL);
  p.y += p.vy * dt;
  p.onGround = false;
  if (p.y < 8) { // 화면 천장: 그림 머리가 잘리지 않는 높이
    p.y = 8;
    p.vy = 0;
  }
  for (const [, row, t] of cellsUnder(p)) {
    const top = row * TILE_SIZE;
    if (p.vy > 0 && (t === "#" || (t === "-" && oldBottom <= top + 0.001))) {
      p.y = top - p.h;
      p.vy = 0;
      p.onGround = true;
      p.canDouble = true;
      p.doubled = false;
    } else if (p.vy < 0 && t === "#") {
      p.y = top + TILE_SIZE;
      p.vy = 0;
    }
  }

  // 딸기 줍기
  for (const b of berries) {
    if (!b.taken && p.x < b.x + b.w && p.x + p.w > b.x && p.y < b.y + b.h && p.y + p.h > b.y) {
      b.taken = true;
      playSound("coin");
    }
  }
}

// ---------- 그리기 ----------

function drawTiles(ctx) {
  for (let row = 0; row < ROWS; row++) {
    for (let col = 0; col < COLS; col++) {
      const t = LEVEL[row][col];
      let sx, sy;
      if (t === "#") {
        // 풀 흙 3×3 조각(타일셋 96,0)에서 이웃을 보고 모서리를 고른다
        sx = 96 + (tileAt(col - 1, row) !== "#" ? 0 : tileAt(col + 1, row) !== "#" ? 2 : 1) * 16;
        sy = (tileAt(col, row - 1) !== "#" ? 0 : tileAt(col, row + 1) !== "#" ? 2 : 1) * 16;
      } else if (t === "-") {
        // 나무 발판 (타일셋 272,16): 왼쪽, 가운데, 오른쪽
        sx = 272 + (tileAt(col - 1, row) !== "-" ? 0 : tileAt(col + 1, row) !== "-" ? 2 : 1) * 16;
        sy = 16;
      } else continue;
      ctx.drawImage(images.terrain, sx, sy, 16, 16, col * TILE_SIZE, row * TILE_SIZE, 16, 16);
    }
  }
}

function frogAnim() {
  const p = player;
  if (!p.onGround) {
    if (p.vy > 0) return "fall";
    return p.doubled ? "doubleJump" : "jump";
  }
  return p.vx ? "run" : "idle";
}

function draw(ctx) {
  ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
  ctx.imageSmoothingEnabled = false; // 픽셀 아트가 흐려지지 않게

  // 배경은 천천히 아래로 흐른다
  const shift = (time * 12) % 64;
  for (let y = -64; y < HEIGHT; y += 64) {
    for (let x = 0; x < WIDTH; x += 64) ctx.drawImage(images.background, x, y + shift);
  }

  drawTiles(ctx);
  for (const b of berries) {
    if (!b.taken) drawAnim(ctx, "strawberry", time, b.x, b.y, 1);
  }
  const p = player;
  drawAnim(ctx, frogAnim(), time, Math.round(p.x - 7), Math.round(p.y - 8), 1, p.left);

  const got = berries.filter((b) => b.taken).length;
  ctx.font = "bold 11px sans-serif";
  ctx.textAlign = "left";
  ctx.fillStyle = "#1d1f2b";
  ctx.fillText("딸기 " + got + " / " + berries.length, 8, 14);

  if (got === berries.length) {
    ctx.fillStyle = "rgba(29, 31, 43, 0.75)";
    ctx.fillRect(0, 80, WIDTH, 70);
    ctx.fillStyle = "#fff";
    ctx.textAlign = "center";
    ctx.font = "bold 20px sans-serif";
    ctx.fillText("딸기를 다 모았어!", WIDTH / 2, 112);
    ctx.font = "11px sans-serif";
    ctx.fillText("R 키를 누르면 다시 시작", WIDTH / 2, 136);
  }
}

// ---------- 시작 ----------

function startMusic() {
  if (sounds.music.paused && !musicOff) sounds.music.play().catch(() => {});
}
let musicOff = false;

function setupKeys() {
  addEventListener("keydown", (e) => {
    if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Space"].includes(e.code)) e.preventDefault();
    if (e.code === "ArrowLeft") keys.left = true;
    if (e.code === "ArrowRight") keys.right = true;
    if (!e.repeat) {
      if (e.code === "Space") pressJump();
      if (e.code === "KeyR") reset();
      if (e.code === "KeyM") {
        musicOff = !musicOff;
        if (musicOff) sounds.music.pause();
      }
    }
    startMusic(); // 브라우저는 키를 한 번 눌러야 소리를 허락한다
  });
  addEventListener("keyup", (e) => {
    if (e.code === "ArrowLeft") keys.left = false;
    if (e.code === "ArrowRight") keys.right = false;
  });
  addEventListener("blur", () => { keys.left = keys.right = false; });
}

async function start() {
  const canvas = document.getElementById("game");
  const ctx = canvas.getContext("2d");
  const status = document.getElementById("status");
  const { failed } = await preload();
  if (failed.length) {
    status.textContent = "못 불러온 파일: " + failed.join(", ");
    return;
  }
  status.textContent = "← → 이동 · 스페이스 점프(공중에서 한 번 더) · R 다시 시작 · M 음악 끄기/켜기";
  reset();
  setupKeys();

  const STEP = 1 / 120;
  let last = performance.now();
  let pending = 0;
  function frame(now) {
    pending += Math.min((now - last) / 1000, 0.1);
    last = now;
    while (pending >= STEP) {
      update(STEP);
      time += STEP;
      pending -= STEP;
    }
    draw(ctx);
    requestAnimationFrame(frame);
  }
  draw(ctx);
  requestAnimationFrame(frame);
}

start();
