/* ── BonkYank – frontend game logic ─────────────────────────────── */
'use strict';

// ── State ─────────────────────────────────────────────────────────
const state = {
  mode:       'idle',
  image:      null,
  hammerImg:  null,   // URL of custom hammer (or null for emoji)
  loveCount:  0,
  bonkCount:  0,
};

// ── DOM refs ──────────────────────────────────────────────────────
const uploadSec       = document.getElementById('upload-section');
const gameSec         = document.getElementById('game-section');
const arenaWrap       = document.getElementById('arena-wrap');
const targetImg       = document.getElementById('target-img');
const brushCanvas     = document.getElementById('brush-canvas');
const ctx             = brushCanvas.getContext('2d');
const modeBadge       = document.getElementById('mode-badge');
const btnLove         = document.getElementById('btn-love');
const btnHammer       = document.getElementById('btn-hammer');
const btnClear        = document.getElementById('btn-clear');
const statLove        = document.getElementById('stat-love');
const statBonk        = document.getElementById('stat-bonk');
const eventLog        = document.getElementById('event-log');

// Upload (initial)
const initDropZone    = document.getElementById('init-drop-zone');
const initFileInput   = document.getElementById('init-file-input');

// Upload tab + drawer
const uploadTab       = document.getElementById('upload-tab');
const uploadDrawer    = document.getElementById('upload-drawer');
const drawerOverlay   = document.getElementById('drawer-overlay');
const closeDrawerBtn  = document.getElementById('close-drawer');
const drawerDropZone  = document.getElementById('drawer-drop-zone');
const drawerFileInput = document.getElementById('drawer-file-input');

// Analytics tab + drawer
const analyticsTab    = document.getElementById('analytics-tab');
const analyticsDrawer = document.getElementById('analytics-drawer');
const closeAnalyticsBtn = document.getElementById('close-analytics');

// Hammer upload
const hammerDropZone  = document.getElementById('hammer-drop-zone');
const hammerFileInput = document.getElementById('hammer-file-input');
const hammerPreviewWrap = document.getElementById('hammer-img-preview');
const hammerPreviewImg  = document.getElementById('hammer-preview-img');

let trendChart = null;

// ── Funny expressions ─────────────────────────────────────────────

const LOVE_LINES = [
  "KYAAA!! 😍😍",
  "MY HEART EXPLODED!! 💓💓",
  "OHHHH STOPPPP!! 🙈💕",
  "I'M BLUSHING SO HARD!! 😳",
  "TOO CUTE, I DIED!! 💀❤️",
  "SENPAI NOTICED ME!! ✨💝",
  "I CANNOT EVEN RN!! 🤯",
  "SQUEEEEEEE!! 🐷💞",
  "LITERAL HEART EYES!! 👀❤️",
  "COMPLETELY MELTING!! 🫠🌸",
  "WHERE AM I?! 💫❤️",
  "WEDDING BELLS!! 💒🔔",
  "MY KOKORO!! 💝",
  "AAAAAAA!! 😭❤️",
  "SOMEONE HOLD ME!! 🫂💕",
  "I'M NOT CRYING.. I'M CRYING!! 😭💘",
  "TOO WHOLESOME FOR THIS WORLD!! 🌍❤️",
];

const HAMMER_LINES = [
  "B  O  N  K !! 🤕💫",
  "OW OW OW OW!! 😵",
  "NOT THE FACE!! 😤💥",
  "MY LAST BRAINCELL!! 🧠💀",
  "THE ABSOLUTE DISRESPECT!! 😡",
  "STARS EVERYWHERE!! ⭐⭐⭐",
  "THONKKKKKK!! 💥",
  "WHO ALLOWED THIS?! 😤",
  "CONCUSSION #47!! 💀",
  "CALL 911!! 🚑",
  "I FELT THAT!! 😵‍💫",
  "YOWWWCH!! 😖",
  "MY POOR SKULL!! 💀",
  "NOT AGAIN!! 😭💥",
  "SEND HELP!! 📞",
  "I SEE THE LIGHT!! 👼",
  "MOM?? IS THAT YOU?! 👼💀",
];

// ── Initial upload wiring ─────────────────────────────────────────

bindDropZone(initDropZone, initFileInput, uploadFile);

// ── Drawer open / close (upload) ──────────────────────────────────

function openDrawer() {
  closeAnalytics();
  uploadDrawer.classList.add('open');
  drawerOverlay.classList.remove('hidden');
}
function closeDrawer() {
  uploadDrawer.classList.remove('open');
  drawerOverlay.classList.add('hidden');
}

uploadTab.addEventListener('click', openDrawer);
closeDrawerBtn.addEventListener('click', closeDrawer);
drawerOverlay.addEventListener('click', () => { closeDrawer(); closeAnalytics(); });

// ── Analytics open / close ─────────────────────────────────────────

function openAnalytics() {
  closeDrawer();
  analyticsDrawer.classList.add('open');
  drawerOverlay.classList.remove('hidden');
  refreshTrends();   // always pull fresh data when panel opens
}
function closeAnalytics() {
  analyticsDrawer.classList.remove('open');
  // only hide overlay if upload drawer is also closed
  if (!uploadDrawer.classList.contains('open')) {
    drawerOverlay.classList.add('hidden');
  }
}

analyticsTab.addEventListener('click', openAnalytics);
closeAnalyticsBtn.addEventListener('click', closeAnalytics);

// ── Drawer upload (change photo) ──────────────────────────────────

bindDropZone(drawerDropZone, drawerFileInput, file => {
  closeDrawer();
  uploadFile(file);
});

// ── Hammer upload ─────────────────────────────────────────────────

bindDropZone(hammerDropZone, hammerFileInput, uploadHammer);

async function uploadHammer(file) {
  const fd = new FormData();
  fd.append('file', file);
  const res = await fetch('/upload-hammer', { method: 'POST', body: fd });
  if (!res.ok) { alert('Hammer upload failed'); return; }
  const data = await res.json();
  state.hammerImg = data.url;
  hammerPreviewImg.src = data.url;
  hammerPreviewWrap.classList.remove('hidden');
  document.getElementById('hammer-zone-icon').textContent = '✅';
  document.getElementById('hammer-zone-label').textContent = 'Hammer loaded!';
}

// ── Core upload + image load ──────────────────────────────────────

async function uploadFile(file) {
  const fd = new FormData();
  fd.append('file', file);
  const res = await fetch('/upload', { method: 'POST', body: fd });
  if (!res.ok) { alert('Upload failed'); return; }
  const data = await res.json();
  state.image = data.filename;
  loadImage(data.url);
}

function loadImage(url) {
  targetImg.src = url;
  targetImg.onload = () => {
    resizeCanvas();
    uploadSec.classList.add('hidden');
    gameSec.classList.remove('hidden');
    uploadTab.classList.remove('hidden');
    setMode('idle');
    refreshTrends();
  };
}

// ── Canvas resize ─────────────────────────────────────────────────

function resizeCanvas() {
  brushCanvas.width  = arenaWrap.offsetWidth;
  brushCanvas.height = arenaWrap.offsetHeight;
}
window.addEventListener('resize', resizeCanvas);

// ── Mode ──────────────────────────────────────────────────────────

btnLove.addEventListener('click',   () => setMode(state.mode === 'love'   ? 'idle' : 'love'));
btnHammer.addEventListener('click', () => setMode(state.mode === 'hammer' ? 'idle' : 'hammer'));

function setMode(mode) {
  state.mode = mode;
  arenaWrap.classList.remove('mode-love', 'mode-hammer');
  if (mode !== 'idle') arenaWrap.classList.add(`mode-${mode}`);
  modeBadge.className = `mode-badge ${mode}`;
  const labels = {
    idle:   'Select a mode below',
    love:   '❤️ Love Mode – click the photo!',
    hammer: '🔨 Bonk Mode – click to bonk!',
  };
  modeBadge.textContent = labels[mode];
}

// ── Arena click ───────────────────────────────────────────────────

arenaWrap.addEventListener('click', e => {
  if (state.mode === 'idle') return;
  const rect = arenaWrap.getBoundingClientRect();
  const x = e.clientX - rect.left;
  const y = e.clientY - rect.top;
  if (state.mode === 'love')   doLove(x, y);
  if (state.mode === 'hammer') doHammer(x, y);
});

// ── LOVE action ───────────────────────────────────────────────────

const HEARTS = ['❤️','💖','💗','💓','💞','💝','💕','🌸','💫'];

function doLove(x, y) {
  state.loveCount++;
  statLove.textContent = state.loveCount;

  // Burst of hearts
  const n = 5 + Math.floor(Math.random() * 5);
  for (let i = 0; i < n; i++) {
    setTimeout(() => spawnFloater(
      x + (Math.random() - .5) * 70,
      y + (Math.random() - .5) * 35,
      HEARTS[Math.floor(Math.random() * HEARTS.length)],
      'floating-heart'
    ), i * 70);
  }

  // Pink love blush on canvas
  paintLoveSplat(x, y);

  // Hilarious speech bubble
  showExpression('love', x, y);

  sendEvent('love', x, y);
  addLogItem('love', '❤️');
}

// ── HAMMER action ─────────────────────────────────────────────────

const IMPACT_ICONS = ['💥','💢','⚡','✨','🌟','☄️','🔥'];

function doHammer(x, y) {
  state.bonkCount++;
  statBonk.textContent = state.bonkCount;

  // Giant cartoony hammer slam
  spawnBigHammer(x, y);

  // Screen shake
  shakeArena();

  // Red flash
  flashCrack();

  // Burst impact stars
  spawnImpactStars(x, y);

  // Draw bruise on canvas
  paintBruise(x, y);

  // Draw brush splat on top of bruise
  paintBonkSplat(x, y);

  // Hilarious speech bubble
  showExpression('hammer', x, y);

  sendEvent('hammer', x, y);
  addLogItem('hammer', '🔨');
}

// ── Funny expression bubble ───────────────────────────────────────

function showExpression(type, x, y) {
  const lines = type === 'love' ? LOVE_LINES : HAMMER_LINES;
  const text  = lines[Math.floor(Math.random() * lines.length)];

  const el = document.createElement('div');
  el.className = `expr-bubble ${type}-expr`;
  el.textContent = text;

  // Position: slightly offset from click so it doesn't cover the action
  const offsetX = (Math.random() - .5) * 80;
  el.style.left = `${x + offsetX}px`;
  el.style.top  = `${y}px`;

  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ── Big cartoony hammer spawn ─────────────────────────────────────

function spawnBigHammer(x, y) {
  const el = document.createElement('div');
  el.className = 'hammer-cartoon';

  if (state.hammerImg) {
    el.classList.add('img-hammer');
    const img = document.createElement('img');
    img.src = state.hammerImg;
    img.alt = 'BONK';
    el.appendChild(img);
  } else {
    el.classList.add('emoji-hammer');
    el.textContent = '🔨';
  }

  el.style.left = `${x}px`;
  el.style.top  = `${y}px`;
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ── Impact stars scatter ──────────────────────────────────────────

function spawnImpactStars(x, y) {
  const count = 5 + Math.floor(Math.random() * 4);
  for (let i = 0; i < count; i++) {
    const angle = (i / count) * Math.PI * 2 + Math.random() * .5;
    const dist  = 50 + Math.random() * 90;
    const dx    = Math.cos(angle) * dist;
    const dy    = Math.sin(angle) * dist;
    const icon  = IMPACT_ICONS[Math.floor(Math.random() * IMPACT_ICONS.length)];

    setTimeout(() => {
      const el = document.createElement('span');
      el.className = 'impact-star';
      el.textContent = icon;
      el.style.left = `${x}px`;
      el.style.top  = `${y}px`;
      el.style.setProperty('--dx', `${dx - 16}px`);
      el.style.setProperty('--dy', `${dy - 16}px`);
      arenaWrap.appendChild(el);
      el.addEventListener('animationend', () => el.remove());
    }, i * 40);
  }
}

// ── Screen shake ──────────────────────────────────────────────────

function shakeArena() {
  arenaWrap.classList.remove('shake');
  void arenaWrap.offsetWidth;  // force reflow to restart animation
  arenaWrap.classList.add('shake');
  arenaWrap.addEventListener('animationend', () => arenaWrap.classList.remove('shake'), { once: true });
}

// ── Crack flash ───────────────────────────────────────────────────

function flashCrack() {
  const el = document.createElement('div');
  el.className = 'crack-flash';
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ── Generic floating element ──────────────────────────────────────

function spawnFloater(x, y, text, cls) {
  const el = document.createElement('span');
  el.className = cls;
  el.textContent = text;
  el.style.left = `${x}px`;
  el.style.top  = `${y}px`;
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ── Canvas: love splat ────────────────────────────────────────────

function paintLoveSplat(x, y) {
  const colors = ['rgba(255,107,157,', 'rgba(255,142,83,', 'rgba(255,210,120,'];
  const c = colors[Math.floor(Math.random() * colors.length)];
  for (let i = 0; i < 7; i++) {
    ctx.beginPath();
    ctx.arc(
      x + (Math.random() - .5) * 36,
      y + (Math.random() - .5) * 36,
      7 + Math.random() * 18, 0, Math.PI * 2
    );
    ctx.fillStyle = c + (0.1 + Math.random() * .1) + ')';
    ctx.fill();
  }
  drawCanvasHeart(x, y, 16);
}

function drawCanvasHeart(cx, cy, size) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(size / 10, size / 10);
  ctx.beginPath();
  ctx.moveTo(0, -2);
  ctx.bezierCurveTo(5, -8,  10, -2,  0,  6);
  ctx.bezierCurveTo(-10, -2, -5, -8,  0, -2);
  ctx.fillStyle = `rgba(255,107,157,${0.22 + Math.random() * .12})`;
  ctx.fill();
  ctx.restore();
}

// ── Canvas: BRUISE ────────────────────────────────────────────────

function paintBruise(x, y) {
  const size = 28 + Math.random() * 22;
  const ox   = (Math.random() - .5) * 12;
  const oy   = (Math.random() - .5) * 12;
  const cx   = x + ox, cy = y + oy;

  // Outer inflammation halo (yellow-green tinge)
  const outerG = ctx.createRadialGradient(cx, cy, 0, cx, cy, size * 1.6);
  outerG.addColorStop(0,   'rgba(90,40,130,0)');
  outerG.addColorStop(0.5, 'rgba(100,60,150,.14)');
  outerG.addColorStop(1,   'rgba(140,120,30,.06)');
  ctx.beginPath();
  ctx.ellipse(cx, cy, size * 1.5, size * 1.1, Math.random() * .8, 0, Math.PI * 2);
  ctx.fillStyle = outerG;
  ctx.fill();

  // Mid purple-blue layer
  const midG = ctx.createRadialGradient(cx, cy, 0, cx, cy, size);
  midG.addColorStop(0,   'rgba(50,15,110,.6)');
  midG.addColorStop(0.55,'rgba(70,25,130,.42)');
  midG.addColorStop(1,   'rgba(110,60,180,0)');
  ctx.beginPath();
  ctx.ellipse(cx, cy, size, size * .75, Math.random() * .8, 0, Math.PI * 2);
  ctx.fillStyle = midG;
  ctx.fill();

  // Dark angry core
  const coreG = ctx.createRadialGradient(cx, cy, 0, cx, cy, size * .5);
  coreG.addColorStop(0,   'rgba(15,0,55,.75)');
  coreG.addColorStop(0.7, 'rgba(35,5,75,.35)');
  coreG.addColorStop(1,   'rgba(50,10,90,0)');
  ctx.beginPath();
  ctx.arc(cx, cy, size * .52, 0, Math.PI * 2);
  ctx.fillStyle = coreG;
  ctx.fill();

  // Reddish blood-blush ring (fresh hit)
  const redG = ctx.createRadialGradient(cx, cy, size * .3, cx, cy, size * .85);
  redG.addColorStop(0,   'rgba(200,30,80,0)');
  redG.addColorStop(0.5, 'rgba(200,30,80,.18)');
  redG.addColorStop(1,   'rgba(200,30,80,0)');
  ctx.beginPath();
  ctx.ellipse(cx, cy, size * .9, size * .65, 0, 0, Math.PI * 2);
  ctx.fillStyle = redG;
  ctx.fill();
}

// ── Canvas: bonk splat ────────────────────────────────────────────

function paintBonkSplat(x, y) {
  const palette = [
    'rgba(233,69,96,',
    'rgba(139,47,201,',
    'rgba(255,120,0,',
    'rgba(0,200,255,',
  ];
  const c = palette[Math.floor(Math.random() * palette.length)];

  // Splat droplets
  const drops = 12 + Math.floor(Math.random() * 14);
  for (let i = 0; i < drops; i++) {
    const angle = Math.random() * Math.PI * 2;
    const dist  = 12 + Math.random() * 60;
    const r     = 4 + Math.random() * 13;
    ctx.beginPath();
    ctx.ellipse(
      x + Math.cos(angle) * dist,
      y + Math.sin(angle) * dist,
      r, r * (.35 + Math.random() * .65), angle, 0, Math.PI * 2
    );
    ctx.fillStyle = c + (0.45 + Math.random() * .35) + ')';
    ctx.fill();
  }

  // Central impact blob
  ctx.beginPath();
  ctx.arc(x, y, 14 + Math.random() * 9, 0, Math.PI * 2);
  ctx.fillStyle = c + '0.65)';
  ctx.fill();

  // Radiating brush strokes
  for (let i = 0; i < 8; i++) {
    const angle = (i / 8) * Math.PI * 2 + Math.random() * .5;
    const len   = 35 + Math.random() * 60;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + Math.cos(angle) * len, y + Math.sin(angle) * len);
    ctx.strokeStyle = c + (0.3 + Math.random() * .3) + ')';
    ctx.lineWidth   = 2 + Math.random() * 6;
    ctx.lineCap     = 'round';
    ctx.stroke();
  }
}

// ── Clear canvas ──────────────────────────────────────────────────

btnClear.addEventListener('click', () => {
  ctx.clearRect(0, 0, brushCanvas.width, brushCanvas.height);
});

// ── Event recording ───────────────────────────────────────────────

async function sendEvent(type, x, y) {
  await fetch('/event', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type, image: state.image, x, y }),
  });
  refreshTrends();
}

// ── Log ───────────────────────────────────────────────────────────

function addLogItem(type, icon) {
  const item = document.createElement('div');
  item.className = 'log-item';
  const time = new Date().toLocaleTimeString();
  item.innerHTML = `
    <span class="log-icon">${icon}</span>
    <span>${type === 'love' ? 'Sent love' : 'Bonked!'}</span>
    <span class="log-time">${time}</span>`;
  eventLog.prepend(item);
  while (eventLog.children.length > 50) eventLog.lastChild.remove();
}

// ── Trends ────────────────────────────────────────────────────────

async function refreshTrends() {
  const res  = await fetch('/trends');
  const data = await res.json();

  document.getElementById('db-love').textContent = data.totals['love']   || 0;
  document.getElementById('db-bonk').textContent = data.totals['hammer'] || 0;

  const days  = [...new Set(data.daily.map(d => d.day))].sort();
  const loveD = days.map(d => (data.daily.find(r => r.day === d && r.type === 'love')   || {}).count || 0);
  const bonkD = days.map(d => (data.daily.find(r => r.day === d && r.type === 'hammer') || {}).count || 0);

  if (!trendChart) {
    const tCtx = document.getElementById('trend-canvas').getContext('2d');
    trendChart = new Chart(tCtx, {
      type: 'bar',
      data: {
        labels: days,
        datasets: [
          { label: 'Love ❤️',  data: loveD, backgroundColor: 'rgba(255,107,157,.75)', borderRadius: 5 },
          { label: 'Bonk 🔨',  data: bonkD, backgroundColor: 'rgba(233,69,96,.75)',   borderRadius: 5 },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { labels: { color: '#eaeaea', font: { size: 11 } } } },
        scales: {
          x: { ticks: { color: '#a0a0c0' }, grid: { color: 'rgba(255,255,255,.05)' } },
          y: { ticks: { color: '#a0a0c0' }, grid: { color: 'rgba(255,255,255,.05)' }, beginAtZero: true },
        },
      },
    });
  } else {
    trendChart.data.labels           = days;
    trendChart.data.datasets[0].data = loveD;
    trendChart.data.datasets[1].data = bonkD;
    trendChart.update();
  }

  if (data.recent?.length && eventLog.children.length === 0) {
    data.recent.slice(0, 20).forEach(ev => {
      const item = document.createElement('div');
      item.className = 'log-item';
      const icon  = ev.event_type === 'love' ? '❤️' : '🔨';
      const label = ev.event_type === 'love' ? 'Sent love' : 'Bonked!';
      item.innerHTML = `
        <span class="log-icon">${icon}</span>
        <span>${label}</span>
        <span class="log-time">${ev.timestamp.slice(11,19)}</span>`;
      eventLog.appendChild(item);
    });
  }
}

// ── Utility: bind a drop zone + file input to an upload handler ───

function bindDropZone(zone, input, handler) {
  zone.addEventListener('click', () => input.click());
  input.addEventListener('change', () => { if (input.files[0]) handler(input.files[0]); });

  zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('drag-over'); });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('drag-over');
    if (e.dataTransfer.files[0]) handler(e.dataTransfer.files[0]);
  });
}

// ── Init ──────────────────────────────────────────────────────────
refreshTrends();
