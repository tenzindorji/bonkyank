"""
BonkYank – Streamlit edition
Run with:  streamlit run streamlit_app.py
"""
import os
import sqlite3
import threading
import uuid
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory

# ── Constants ──────────────────────────────────────────────────────────────────
API_PORT   = 5001
UPLOAD_DIR = Path('static/uploads')
DB_PATH    = 'events.db'
ALLOWED    = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ── Background Flask mini-API ──────────────────────────────────────────────────
# Runs in a daemon thread; serves uploaded files and records events to SQLite.
_api = Flask('bonkyank-api')

@_api.after_request
def _cors(r):
    r.headers.update({
        'Access-Control-Allow-Origin':  '*',
        'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type',
    })
    return r

@_api.route('/uploads/<path:fn>')
def _serve_upload(fn):
    return send_from_directory(str(UPLOAD_DIR.resolve()), fn)

@_api.route('/api/event', methods=['POST', 'OPTIONS'])
def _api_event():
    if request.method == 'OPTIONS':
        return '', 204
    d = request.get_json(silent=True) or {}
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        'INSERT INTO events(event_type,image_name,x_pos,y_pos) VALUES(?,?,?,?)',
        (d.get('type', '?'), d.get('image', ''),
         float(d.get('x', 0)), float(d.get('y', 0)))
    )
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@_api.route('/api/upload-hammer', methods=['POST', 'OPTIONS'])
def _api_hammer():
    if request.method == 'OPTIONS':
        return '', 204
    f = request.files.get('file')
    if not f:
        return jsonify({'error': 'no file'}), 400
    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else ''
    if ext not in ALLOWED:
        return jsonify({'error': 'bad type'}), 400
    fn = f'hammer_{uuid.uuid4().hex}.{ext}'
    f.save(str(UPLOAD_DIR / fn))
    return jsonify({'url': f'http://localhost:{API_PORT}/uploads/{fn}'})

def _init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT,
            image_name TEXT,
            x_pos      REAL DEFAULT 0,
            y_pos      REAL DEFAULT 0,
            timestamp  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

import socket as _socket

@st.cache_resource
def _start_background_api():
    """Start the background Flask API once per Streamlit server lifetime."""
    _init_db()
    # If port already occupied (e.g. hot-reload), assume our API is running
    with _socket.socket() as _s:
        if _s.connect_ex(('127.0.0.1', API_PORT)) == 0:
            return API_PORT
    threading.Thread(
        target=lambda: _api.run(
            port=API_PORT, debug=False, use_reloader=False, threaded=True
        ),
        daemon=True,
    ).start()
    import time; time.sleep(0.6)   # Let Flask bind before first request
    return API_PORT

_start_background_api()

# ── DB read helpers ────────────────────────────────────────────────────────────

def _db():
    return sqlite3.connect(DB_PATH)

def db_totals():
    conn = _db()
    r = dict(conn.execute(
        'SELECT event_type, COUNT(*) FROM events GROUP BY event_type'
    ).fetchall())
    conn.close()
    return r

def db_today():
    conn = _db()
    r = dict(conn.execute(
        "SELECT event_type, COUNT(*) FROM events "
        "WHERE date(timestamp)=date('now') GROUP BY event_type"
    ).fetchall())
    conn.close()
    return r

def db_daily(n=7):
    conn = _db()
    rows = conn.execute(f'''
        SELECT date(timestamp) AS day, event_type, COUNT(*) AS cnt
        FROM   events
        WHERE  timestamp >= date('now', '-{n - 1} days')
        GROUP  BY day, event_type
        ORDER  BY day
    ''').fetchall()
    conn.close()
    return rows   # list of (day, event_type, count)

def db_recent(n=25):
    conn = _db()
    rows = conn.execute(
        'SELECT event_type, image_name, timestamp '
        'FROM events ORDER BY timestamp DESC LIMIT ?',
        (n,)
    ).fetchall()
    conn.close()
    return rows

# ── Game HTML component ────────────────────────────────────────────────────────
# Uses <<PLACEHOLDER>> tokens so CSS/JS braces don't need escaping.

_GAME_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8"/>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{
  background:#1a1a2e;display:flex;flex-direction:column;
  align-items:center;padding:10px 10px 16px;
  font-family:'Segoe UI',system-ui,sans-serif;color:#eaeaea;gap:10px;
}
/* ── Arena ── */
#arena-wrap{
  position:relative;border-radius:14px;overflow:hidden;
  background:#0a0a1a;width:100%;
  display:flex;align-items:center;justify-content:center;min-height:280px;
}
#target-img{
  display:block;max-width:100%;max-height:400px;width:100%;
  object-fit:contain;user-select:none;pointer-events:none;
}
#brush-canvas{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none}
#arena-wrap.mode-love  {cursor:crosshair}
#arena-wrap.mode-hammer{cursor:crosshair}
/* ── Mode badge ── */
#mode-badge{
  border-radius:50px;padding:4px 14px;font-size:.76rem;
  font-weight:700;letter-spacing:1px;text-transform:uppercase;
}
#mode-badge.idle  {background:rgba(255,255,255,.07);color:#a0a0c0}
#mode-badge.love  {background:rgba(255,107,157,.2); color:#ff6b9d}
#mode-badge.hammer{background:rgba(233,69,96,.2);   color:#e94560}
/* ── Buttons ── */
#actions{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}
.btn{
  border:none;border-radius:50px;font-size:.92rem;font-weight:700;
  padding:10px 20px;cursor:pointer;
  transition:transform .15s,filter .15s;display:flex;align-items:center;gap:6px;
}
.btn:hover {transform:scale(1.07);filter:brightness(1.15)}
.btn:active{transform:scale(.94)}
.btn-love  {background:linear-gradient(135deg,#ff6b9d,#ff8e53);color:#fff;box-shadow:0 4px 14px rgba(255,107,157,.4)}
.btn-hammer{background:linear-gradient(135deg,#e94560,#8b2fc9);color:#fff;box-shadow:0 4px 14px rgba(233,69,96,.4)}
.btn-util  {background:rgba(255,255,255,.09);color:#a0a0c0}
.btn-util:hover{background:rgba(255,255,255,.16)}
/* ── Hammer upload strip ── */
#hammer-strip{
  display:flex;align-items:center;gap:10px;width:100%;
  background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);
  border-radius:10px;padding:9px 14px;
}
#hammer-strip label{font-size:.8rem;color:#a0a0c0;cursor:pointer;flex:1}
#hammer-strip label:hover{color:#eaeaea}
#hammer-file{display:none}
#hammer-prev{max-height:32px;border-radius:5px;display:none}
/* ── Floating hearts ── */
.floating-heart{
  position:absolute;font-size:1.9rem;pointer-events:none;
  animation:floatHeart 1.5s ease-out forwards;z-index:20;
}
@keyframes floatHeart{
  0%  {opacity:1;transform:translate(-50%,-50%) scale(.4)}
  35% {opacity:1;transform:translate(-50%,-140%) scale(1.3)}
  100%{opacity:0;transform:translate(-50%,-300%) scale(.7)}
}
/* ── Cartoon hammer ── */
.hammer-cartoon{
  position:absolute;pointer-events:none;z-index:30;
  transform-origin:75% 75%;
  animation:cartoonHammer .65s cubic-bezier(.22,1.2,.5,1) forwards;
  line-height:1;
}
.hammer-cartoon.emoji-hammer{
  font-size:8rem;
  filter:drop-shadow(0 0 24px rgba(255,80,0,.9)) drop-shadow(2px 4px 0 #000);
}
.hammer-cartoon.img-hammer{width:200px;height:auto}
.hammer-cartoon.img-hammer img{
  width:100%;height:auto;display:block;
  filter:drop-shadow(0 0 20px rgba(255,80,0,.7)) drop-shadow(3px 5px 0 rgba(0,0,0,.6));
}
@keyframes cartoonHammer{
  0%  {opacity:1;transform:translate(-50%,-50%) translate(120px,-240px) rotate(-95deg) scale(2.8);filter:blur(5px)}
  38% {opacity:1;transform:translate(-50%,-50%) translate(0,0) rotate(25deg) scale(1.25);filter:blur(0)}
  50% {opacity:1;transform:translate(-50%,-50%) translate(0,6px) rotate(-8deg) scale(1.3,.72)}
  65% {opacity:1;transform:translate(-50%,-50%) translate(0,-8px) rotate(6deg) scale(1.05)}
  80% {opacity:1;transform:translate(-50%,-50%) translate(0,0) rotate(0deg) scale(1.0)}
  100%{opacity:0;transform:translate(-50%,-50%) translate(60px,-120px) rotate(-40deg) scale(.6)}
}
/* ── Screen shake ── */
@keyframes screenShake{
  0%  {transform:translate(0,0)}
  12% {transform:translate(-5px,-4px)}
  25% {transform:translate(5px,4px)}
  37% {transform:translate(-4px,3px)}
  50% {transform:translate(4px,-3px)}
  62% {transform:translate(-2px,2px)}
  75% {transform:translate(2px,-1px)}
  100%{transform:translate(0,0)}
}
.shake{animation:screenShake .42s ease-out}
/* ── Crack flash ── */
.crack-flash{
  position:absolute;inset:0;pointer-events:none;
  animation:crackFlash .35s ease-out forwards;z-index:19;
}
@keyframes crackFlash{
  0%  {background:rgba(255,60,60,.4)}
  50% {background:rgba(255,200,0,.15)}
  100%{background:transparent}
}
/* ── Impact stars ── */
.impact-star{
  position:absolute;pointer-events:none;font-size:2rem;
  animation:starBurst 1s ease-out forwards;z-index:22;
}
@keyframes starBurst{
  0%  {opacity:1;transform:translate(-50%,-50%) scale(.3) rotate(0deg)}
  30% {opacity:1;transform:translate(-50%,-50%) scale(1.6) rotate(180deg)}
  100%{opacity:0;transform:translate(var(--dx),var(--dy)) scale(.5) rotate(360deg)}
}
/* ── Speech bubble ── */
.expr-bubble{
  position:absolute;pointer-events:none;z-index:40;
  max-width:200px;padding:10px 14px;border-radius:16px;border:3px solid #111;
  box-shadow:4px 4px 0 #111;font-weight:900;font-size:1rem;
  text-align:center;line-height:1.3;
  animation:bubblePop 2.2s ease-out forwards;transform-origin:bottom center;
}
.expr-bubble::after{
  content:'';position:absolute;bottom:-18px;left:50%;
  transform:translateX(-50%);border:9px solid transparent;border-top-color:#111;
}
.expr-bubble::before{
  content:'';position:absolute;bottom:-13px;left:50%;
  transform:translateX(-50%);border:7px solid transparent;z-index:1;
}
.expr-bubble.love-expr{background:#fff700;color:#1a0030}
.expr-bubble.love-expr::before{border-top-color:#fff700}
.expr-bubble.hammer-expr{background:linear-gradient(135deg,#ff3c00,#ff8800);color:#fff;border-color:#1a0000}
.expr-bubble.hammer-expr::after {border-top-color:#1a0000}
.expr-bubble.hammer-expr::before{border-top-color:#ff3c00}
@keyframes bubblePop{
  0%  {opacity:0;transform:translate(-50%,-100%) scale(.2) rotate(-6deg)}
  12% {opacity:1;transform:translate(-50%,-120%) scale(1.2) rotate(4deg)}
  22% {opacity:1;transform:translate(-50%,-115%) scale(.95) rotate(-2deg)}
  35% {opacity:1;transform:translate(-50%,-118%) scale(1.02) rotate(1deg)}
  70% {opacity:1;transform:translate(-50%,-125%) scale(1.0) rotate(0deg)}
  100%{opacity:0;transform:translate(-50%,-210%) scale(.8) rotate(0deg)}
}
</style>
</head>
<body>

<div id="arena-wrap">
  <img id="target-img" src="<<IMAGE_URL>>" alt="target"/>
  <canvas id="brush-canvas"></canvas>
</div>

<span id="mode-badge" class="idle">Select a mode</span>

<div id="actions">
  <button id="btn-love"   class="btn btn-love">  ❤️ Love it</button>
  <button id="btn-hammer" class="btn btn-hammer">🔨 Bonk it</button>
  <button id="btn-clear"  class="btn btn-util">  🧹 Clear</button>
</div>

<div id="hammer-strip">
  <span>🔨</span>
  <label for="hammer-file">Upload a custom hammer image</label>
  <input type="file" id="hammer-file" accept="image/*"/>
  <img id="hammer-prev" alt="hammer"/>
</div>

<script>
'use strict';
const API        = 'http://localhost:<<API_PORT>>';
const IMAGE_FILE = '<<IMAGE_FILE>>';

const state = { mode: 'idle', hammerImg: null };

const arenaWrap   = document.getElementById('arena-wrap');
const targetImg   = document.getElementById('target-img');
const brushCanvas = document.getElementById('brush-canvas');
const ctx         = brushCanvas.getContext('2d');
const modeBadge   = document.getElementById('mode-badge');
const btnLove     = document.getElementById('btn-love');
const btnHammer   = document.getElementById('btn-hammer');
const btnClear    = document.getElementById('btn-clear');
const hammerFile  = document.getElementById('hammer-file');
const hammerPrev  = document.getElementById('hammer-prev');

// ── Canvas resize ──
function resizeCanvas() {
  brushCanvas.width  = arenaWrap.offsetWidth;
  brushCanvas.height = arenaWrap.offsetHeight;
}
targetImg.onload = resizeCanvas;
if (targetImg.complete) resizeCanvas();
window.addEventListener('resize', resizeCanvas);

// ── Mode ──
btnLove.addEventListener('click',   () => setMode(state.mode === 'love'   ? 'idle' : 'love'));
btnHammer.addEventListener('click', () => setMode(state.mode === 'hammer' ? 'idle' : 'hammer'));

function setMode(m) {
  state.mode = m;
  arenaWrap.classList.remove('mode-love', 'mode-hammer');
  if (m !== 'idle') arenaWrap.classList.add('mode-' + m);
  modeBadge.className = 'mode-badge ' + m;
  const labels = {
    idle:   'Select a mode',
    love:   '❤️ Love Mode – click the photo!',
    hammer: '🔨 Bonk Mode – click to bonk!',
  };
  modeBadge.textContent = labels[m];
}

// ── Arena click ──
arenaWrap.addEventListener('click', e => {
  if (state.mode === 'idle') return;
  const r = arenaWrap.getBoundingClientRect();
  const x = e.clientX - r.left, y = e.clientY - r.top;
  if (state.mode === 'love')   doLove(x, y);
  if (state.mode === 'hammer') doHammer(x, y);
});

// ── Hammer upload ──
hammerFile.addEventListener('change', async () => {
  if (!hammerFile.files[0]) return;
  const fd = new FormData();
  fd.append('file', hammerFile.files[0]);
  const res = await fetch(API + '/api/upload-hammer', { method: 'POST', body: fd });
  const d   = await res.json();
  if (d.url) {
    state.hammerImg    = d.url;
    hammerPrev.src     = d.url;
    hammerPrev.style.display = 'block';
  }
});

// ── Clear ──
btnClear.addEventListener('click', () =>
  ctx.clearRect(0, 0, brushCanvas.width, brushCanvas.height)
);

// ── Expressions ──
const LOVE_LINES = [
  'KYAAA!! \uD83D\uDE0D\uD83D\uDE0D', 'MY HEART EXPLODED!! \uD83D\uDC93\uD83D\uDC93',
  'OHHHH STOPPPP!! \uD83D\uDE48\uD83D\uDC95', "I'M BLUSHING SO HARD!! \uD83D\uDE33",
  'TOO CUTE, I DIED!! \uD83D\uDC80\u2764\uFE0F', 'SENPAI NOTICED ME!! \u2728\uD83D\uDC9D',
  'I CANNOT EVEN RN!! \uD83E\uDD2F', 'SQUEEEEEEE!! \uD83D\uDC37\uD83D\uDC9E',
  'LITERAL HEART EYES!! \uD83D\uDC40\u2764\uFE0F', 'COMPLETELY MELTING!! \uD83E\uDEE0\uD83C\uDF38',
  'MY KOKORO!! \uD83D\uDC9D', 'AAAAAAA!! \uD83D\uDE2D\u2764\uFE0F',
  "I'M NOT CRYING.. I'M CRYING!! \uD83D\uDE2D\uD83D\uDC98",
  'TOO WHOLESOME!! \uD83C\uDF0D\u2764\uFE0F',
];
const HAMMER_LINES = [
  'B  O  N  K !! \uD83E\uDD15\uD83D\uDCAB', 'OW OW OW OW!! \uD83D\uDE35',
  'NOT THE FACE!! \uD83D\uDE24\uD83D\uDCA5', 'MY LAST BRAINCELL!! \uD83E\uDDE0\uD83D\uDC80',
  'THE ABSOLUTE DISRESPECT!! \uD83D\uDE21', 'STARS EVERYWHERE!! \u2B50\u2B50\u2B50',
  'THONKKKKKK!! \uD83D\uDCA5', 'CONCUSSION #47!! \uD83D\uDC80', 'CALL 911!! \uD83D\uDE91',
  'I FELT THAT!! \uD83D\uDE35\u200D\uD83D\uDCAB', 'I SEE THE LIGHT!! \uD83D\uDC7C',
  'MOM?? IS THAT YOU?! \uD83D\uDC7C\uD83D\uDC80',
  'NOT AGAIN!! \uD83D\uDE2D\uD83D\uDCA5', 'SEND HELP!! \uD83D\uDCDE',
];

const HEARTS = ['\u2764\uFE0F','\uD83D\uDC96','\uD83D\uDC97','\uD83D\uDC93','\uD83D\uDC9E','\uD83D\uDC9D','\uD83D\uDC95','\uD83C\uDF38','\uD83D\uDCAB'];
const IMPACT = ['\uD83D\uDCA5','\uD83D\uDCA2','\u26A1','\u2728','\uD83C\uDF1F','\u2604\uFE0F','\uD83D\uDD25'];

function showExpression(type, x, y) {
  const lines = type === 'love' ? LOVE_LINES : HAMMER_LINES;
  const text  = lines[Math.floor(Math.random() * lines.length)];
  const el    = document.createElement('div');
  el.className   = 'expr-bubble ' + type + '-expr';
  el.textContent = text;
  el.style.left  = (x + (Math.random() - .5) * 80) + 'px';
  el.style.top   = y + 'px';
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

function spawnFloater(x, y, text, cls) {
  const el = document.createElement('span');
  el.className = cls; el.textContent = text;
  el.style.left = x + 'px'; el.style.top = y + 'px';
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ── Love ──
function doLove(x, y) {
  const n = 5 + Math.floor(Math.random() * 5);
  for (let i = 0; i < n; i++) {
    setTimeout(() => spawnFloater(
      x + (Math.random() - .5) * 70,
      y + (Math.random() - .5) * 35,
      HEARTS[Math.floor(Math.random() * HEARTS.length)],
      'floating-heart'
    ), i * 70);
  }
  paintLoveSplat(x, y);
  showExpression('love', x, y);
  sendEvent('love', x, y);
}

// ── Hammer ──
function doHammer(x, y) {
  spawnBigHammer(x, y);
  shakeArena();
  flashCrack();
  spawnImpactStars(x, y);
  paintBruise(x, y);
  paintBonkSplat(x, y);
  showExpression('hammer', x, y);
  sendEvent('hammer', x, y);
}

function spawnBigHammer(x, y) {
  const el = document.createElement('div');
  el.className = 'hammer-cartoon';
  if (state.hammerImg) {
    el.classList.add('img-hammer');
    const img = document.createElement('img');
    img.src = state.hammerImg; img.alt = 'BONK';
    el.appendChild(img);
  } else {
    el.classList.add('emoji-hammer');
    el.textContent = '\uD83D\uDD28';
  }
  el.style.left = x + 'px'; el.style.top = y + 'px';
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

function spawnImpactStars(x, y) {
  const n = 5 + Math.floor(Math.random() * 4);
  for (let i = 0; i < n; i++) {
    const a  = (i / n) * Math.PI * 2 + Math.random() * .5;
    const d  = 50 + Math.random() * 90;
    const dx = Math.cos(a) * d, dy = Math.sin(a) * d;
    setTimeout(() => {
      const el = document.createElement('span');
      el.className = 'impact-star';
      el.textContent = IMPACT[Math.floor(Math.random() * IMPACT.length)];
      el.style.left = x + 'px'; el.style.top = y + 'px';
      el.style.setProperty('--dx', (dx - 16) + 'px');
      el.style.setProperty('--dy', (dy - 16) + 'px');
      arenaWrap.appendChild(el);
      el.addEventListener('animationend', () => el.remove());
    }, i * 40);
  }
}

function shakeArena() {
  arenaWrap.classList.remove('shake');
  void arenaWrap.offsetWidth;
  arenaWrap.classList.add('shake');
  arenaWrap.addEventListener('animationend', () => arenaWrap.classList.remove('shake'), { once: true });
}

function flashCrack() {
  const el = document.createElement('div');
  el.className = 'crack-flash';
  arenaWrap.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ── Canvas: love splat + heart ──
function paintLoveSplat(x, y) {
  const colors = ['rgba(255,107,157,', 'rgba(255,142,83,', 'rgba(255,210,120,'];
  const c = colors[Math.floor(Math.random() * colors.length)];
  for (let i = 0; i < 7; i++) {
    ctx.beginPath();
    ctx.arc(x + (Math.random() - .5) * 36, y + (Math.random() - .5) * 36,
            7 + Math.random() * 18, 0, Math.PI * 2);
    ctx.fillStyle = c + (0.1 + Math.random() * .1) + ')';
    ctx.fill();
  }
  drawCanvasHeart(x, y, 16);
}

function drawCanvasHeart(cx, cy, size) {
  ctx.save(); ctx.translate(cx, cy); ctx.scale(size / 10, size / 10);
  ctx.beginPath();
  ctx.moveTo(0, -2);
  ctx.bezierCurveTo(5, -8, 10, -2, 0, 6);
  ctx.bezierCurveTo(-10, -2, -5, -8, 0, -2);
  ctx.fillStyle = 'rgba(255,107,157,' + (0.22 + Math.random() * .12) + ')';
  ctx.fill(); ctx.restore();
}

// ── Canvas: bruise ──
function paintBruise(x, y) {
  const size = 28 + Math.random() * 22;
  const cx = x + (Math.random() - .5) * 12, cy = y + (Math.random() - .5) * 12;

  const outerG = ctx.createRadialGradient(cx, cy, 0, cx, cy, size * 1.6);
  outerG.addColorStop(0,   'rgba(90,40,130,0)');
  outerG.addColorStop(0.5, 'rgba(100,60,150,.14)');
  outerG.addColorStop(1,   'rgba(140,120,30,.06)');
  ctx.beginPath();
  ctx.ellipse(cx, cy, size * 1.5, size * 1.1, Math.random() * .8, 0, Math.PI * 2);
  ctx.fillStyle = outerG; ctx.fill();

  const midG = ctx.createRadialGradient(cx, cy, 0, cx, cy, size);
  midG.addColorStop(0,    'rgba(50,15,110,.6)');
  midG.addColorStop(0.55, 'rgba(70,25,130,.42)');
  midG.addColorStop(1,    'rgba(110,60,180,0)');
  ctx.beginPath();
  ctx.ellipse(cx, cy, size, size * .75, Math.random() * .8, 0, Math.PI * 2);
  ctx.fillStyle = midG; ctx.fill();

  const coreG = ctx.createRadialGradient(cx, cy, 0, cx, cy, size * .5);
  coreG.addColorStop(0,   'rgba(15,0,55,.75)');
  coreG.addColorStop(0.7, 'rgba(35,5,75,.35)');
  coreG.addColorStop(1,   'rgba(50,10,90,0)');
  ctx.beginPath();
  ctx.arc(cx, cy, size * .52, 0, Math.PI * 2);
  ctx.fillStyle = coreG; ctx.fill();
}

// ── Canvas: bonk splat + brush strokes ──
function paintBonkSplat(x, y) {
  const palette = ['rgba(233,69,96,', 'rgba(139,47,201,', 'rgba(255,120,0,', 'rgba(0,200,255,'];
  const c = palette[Math.floor(Math.random() * palette.length)];
  const drops = 12 + Math.floor(Math.random() * 14);
  for (let i = 0; i < drops; i++) {
    const a = Math.random() * Math.PI * 2, d = 12 + Math.random() * 60, r = 4 + Math.random() * 13;
    ctx.beginPath();
    ctx.ellipse(x + Math.cos(a) * d, y + Math.sin(a) * d, r, r * (.35 + Math.random() * .65), a, 0, Math.PI * 2);
    ctx.fillStyle = c + (0.45 + Math.random() * .35) + ')'; ctx.fill();
  }
  ctx.beginPath(); ctx.arc(x, y, 14 + Math.random() * 9, 0, Math.PI * 2);
  ctx.fillStyle = c + '0.65)'; ctx.fill();
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2 + Math.random() * .5, len = 35 + Math.random() * 60;
    ctx.beginPath(); ctx.moveTo(x, y);
    ctx.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len);
    ctx.strokeStyle = c + (0.3 + Math.random() * .3) + ')';
    ctx.lineWidth = 2 + Math.random() * 6; ctx.lineCap = 'round'; ctx.stroke();
  }
}

// ── API ──
async function sendEvent(type, x, y) {
  try {
    await fetch(API + '/api/event', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ type, image: IMAGE_FILE, x, y }),
    });
  } catch (e) { console.warn('event post failed', e); }
}
</script>
</body>
</html>
"""

def _fix_surrogates(s: str) -> str:
    """Convert surrogate pairs in a Python string to proper Unicode code points.

    The _GAME_HTML constant was written via a JSON-based tool that encoded
    non-BMP emoji (e.g. 😍 = U+1F60D) as UTF-16 surrogate pairs
    (U+D83D + U+DE0D).  Python 3 stores those as isolated surrogate code
    points, which cannot be UTF-8–encoded.  This function merges every valid
    high/low surrogate pair into its proper scalar value.
    """
    out, i = [], 0
    while i < len(s):
        code = ord(s[i])
        if 0xD800 <= code <= 0xDBFF and i + 1 < len(s):   # high surrogate
            lo = ord(s[i + 1])
            if 0xDC00 <= lo <= 0xDFFF:                     # valid pair
                out.append(chr(0x10000 + (code - 0xD800) * 0x400 + (lo - 0xDC00)))
                i += 2
                continue
        out.append(s[i])
        i += 1
    return ''.join(out)


def build_game_html(image_url: str, image_filename: str, api_port: int) -> str:
    return (
        _fix_surrogates(_GAME_HTML)
        .replace('<<IMAGE_URL>>',  image_url)
        .replace('<<IMAGE_FILE>>', image_filename)
        .replace('<<API_PORT>>',   str(api_port))
    )

# ── Streamlit page ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title='BonkYank',
    page_icon='💘',
    layout='centered',
)

# ── Header ──────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div style="text-align:center;padding:6px 0 18px">
      <h1 style="font-size:2.6rem;margin-bottom:4px">💘 BonkYank</h1>
      <p style="color:#888;font-size:.9rem">
        Upload &bull; Love it ❤️ or Bonk it 🔨 &bull; Track the drama
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Session state ────────────────────────────────────────────────────────────────
for key, default in [('image_url', None), ('image_filename', None)]:
    if key not in st.session_state:
        st.session_state[key] = default

# ── Upload section (shown before image loaded) ──────────────────────────────────
if st.session_state.image_url is None:
    st.markdown("### 📸 Upload a picture to love or bonk!")
    uploaded = st.file_uploader(
        'Choose an image',
        type=list(ALLOWED),
        label_visibility='collapsed',
    )
    if uploaded is not None:
        ext = uploaded.name.rsplit('.', 1)[-1].lower() if '.' in uploaded.name else 'jpg'
        fn  = f'{uuid.uuid4().hex}.{ext}'
        (UPLOAD_DIR / fn).write_bytes(uploaded.read())
        st.session_state.image_url      = f'http://localhost:{API_PORT}/uploads/{fn}'
        st.session_state.image_filename = fn
        st.rerun()

# ── Game section (shown after image loaded) ─────────────────────────────────────
else:
    game_html = build_game_html(
        st.session_state.image_url,
        st.session_state.image_filename,
        API_PORT,
    )
    components.html(game_html, height=640, scrolling=False)

    if st.button('📸 Change Photo', use_container_width=False):
        st.session_state.image_url      = None
        st.session_state.image_filename = None
        st.rerun()

# ── Analytics ───────────────────────────────────────────────────────────────────
st.divider()

col_title, col_refresh = st.columns([8, 1])
col_title.markdown('### 📊 Analytics')
if col_refresh.button('🔄', help='Refresh analytics'):
    st.rerun()

totals = db_totals()
today  = db_today()
daily  = db_daily()
recent = db_recent()

love_total = totals.get('love',   0)
bonk_total = totals.get('hammer', 0)
love_today = today.get('love',    0)
bonk_today = today.get('hammer',  0)

# ── Metric cards ────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric('❤️ Total Love',  love_total)
c2.metric('🔨 Total Bonks', bonk_total)
c3.metric('❤️ Today',       love_today)
c4.metric('🔨 Today',       bonk_today)

# ── 7-day trend chart (Plotly) ───────────────────────────────────────────────────
today_d = date.today()
days    = [(today_d - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
love_by_day = defaultdict(int)
bonk_by_day = defaultdict(int)
for row_day, row_type, row_cnt in daily:
    if row_type == 'love':   love_by_day[row_day] = row_cnt
    if row_type == 'hammer': bonk_by_day[row_day] = row_cnt

fig = go.Figure()
fig.add_bar(
    name='Love ❤️',
    x=[d[5:] for d in days],   # MM-DD labels
    y=[love_by_day.get(d, 0) for d in days],
    marker_color='#ff6b9d',
    marker_line_width=0,
)
fig.add_bar(
    name='Bonk 🔨',
    x=[d[5:] for d in days],
    y=[bonk_by_day.get(d, 0) for d in days],
    marker_color='#e94560',
    marker_line_width=0,
)
fig.update_layout(
    barmode='group',
    plot_bgcolor='rgba(0,0,0,0)',
    paper_bgcolor='rgba(0,0,0,0)',
    font=dict(color='#eaeaea', size=12),
    legend=dict(orientation='h', x=0, y=1.12),
    margin=dict(l=0, r=0, t=32, b=0),
    height=240,
    xaxis=dict(gridcolor='rgba(255,255,255,.05)', tickcolor='#a0a0c0'),
    yaxis=dict(gridcolor='rgba(255,255,255,.05)', tickcolor='#a0a0c0', rangemode='tozero'),
)
st.plotly_chart(fig, width='stretch')

# ── Recent events table ──────────────────────────────────────────────────────────
if recent:
    st.markdown('**🕐 Recent Events**')
    df = pd.DataFrame(recent, columns=['Type', 'Image', 'Timestamp'])
    df['Type'] = df['Type'].map(
        {'love': '❤️ Love', 'hammer': '🔨 Bonk'}
    ).fillna(df['Type'])
    df['Time']  = df['Timestamp'].str[11:19]
    df['Image'] = df['Image'].str[:28]
    st.dataframe(
        df[['Type', 'Time', 'Image']],
        width='stretch',
        hide_index=True,
    )
else:
    st.caption('No events recorded yet — go bonk someone!')
