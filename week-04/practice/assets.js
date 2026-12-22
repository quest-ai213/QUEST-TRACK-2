// Torch Drop 에셋 불러오기 (모두 CC0, 출처 표기 필요 없음)

const TILE_SIZE = 16; // 지형 타일 한 칸

const IMAGE_FILES = {
  background: "blue-pattern-background.png",
  terrain: "terrain-tileset.png",
  frogIdle: "ninja-frog_idle.png",
  frogRun: "ninja-frog_run.png",
  frogJump: "ninja-frog_jump.png",
  frogDoubleJump: "ninja-frog_double-jump.png",
  frogFall: "ninja-frog_fall.png",
  frogWallJump: "ninja-frog_wall-jump.png",
  frogHit: "ninja-frog_hit.png",
  strawberry: "strawberry_spin.png",
};

const SOUND_FILES = {
  jump: "jump.wav",
  coin: "coin.wav",
  music: "stage-1.ogg",
};

// 애니메이션: 프레임이 가로 한 줄. 개구리는 32×32, 딸기는 13×16 (fw×fh)
const ANIMS = {
  idle: { image: "frogIdle", frames: 11, fps: 20, loop: true },
  run: { image: "frogRun", frames: 12, fps: 20, loop: true },
  jump: { image: "frogJump", frames: 1, fps: 20, loop: true },
  doubleJump: { image: "frogDoubleJump", frames: 6, fps: 20, loop: true },
  fall: { image: "frogFall", frames: 1, fps: 10, loop: true },
  wallJump: { image: "frogWallJump", frames: 5, fps: 20, loop: true },
  hit: { image: "frogHit", frames: 7, fps: 20, loop: false },
  strawberry: { image: "strawberry", frames: 17, fps: 12, loop: true, fw: 13, fh: 16 },
};

const images = {};
const sounds = {};

function loadImage(key, file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve();
    img.onerror = () => reject(file);
    img.src = "assets/images/" + file;
    images[key] = img;
  });
}

function loadSound(key, file) {
  return new Promise((resolve, reject) => {
    const audio = new Audio();
    audio.oncanplaythrough = () => resolve();
    audio.onerror = () => reject(file);
    audio.preload = "auto";
    audio.src = "assets/sounds/" + file;
    sounds[key] = audio;
  });
}

// 전부 불러온 뒤, 못 불러온 파일 이름 목록을 돌려준다
async function preload() {
  const jobs = [
    ...Object.entries(IMAGE_FILES).map(([k, f]) => loadImage(k, f)),
    ...Object.entries(SOUND_FILES).map(([k, f]) => loadSound(k, f)),
  ];
  const results = await Promise.allSettled(jobs);
  if (sounds.music) sounds.music.loop = true; // 배경음악 반복
  return {
    total: jobs.length,
    failed: results.filter((r) => r.status === "rejected").map((r) => r.reason),
  };
}

// name 애니메이션을 시작한 지 seconds 초 지난 모습으로 그린다
function drawAnim(ctx, name, seconds, x, y, scale, flip) {
  const a = ANIMS[name];
  let frame = Math.floor(seconds * a.fps);
  frame = a.loop ? frame % a.frames : Math.min(frame, a.frames - 1);
  const fw = a.fw || 32;
  const fh = a.fh || 32;
  ctx.save();
  ctx.translate(flip ? x + fw * scale : x, y);
  if (flip) ctx.scale(-1, 1); // 왼쪽을 볼 때 좌우 뒤집기
  ctx.drawImage(images[a.image], frame * fw, 0, fw, fh, 0, 0, fw * scale, fh * scale);
  ctx.restore();
}

// 효과음은 복사해서 틀어야 연달아 겹쳐 난다
function playSound(key) {
  sounds[key].cloneNode().play().catch(() => {});
}
