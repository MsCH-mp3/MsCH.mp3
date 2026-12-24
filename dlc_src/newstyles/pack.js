/* New UI Styles: shows the extra styles you picked (their looks come with More styles). */
window.MM_NEWSTYLES = true; newStylesSync();


/* ---------- Old TV and Clay Studio: their 3D scenes, drawn behind the windows (canvas at z-index -1) ---------- */
(function(){
  const H = document.documentElement, st = () => H.dataset.style;
  const still = () => H.classList.contains('calm') || H.classList.contains('lite') || document.hidden || matchMedia('(prefers-reduced-motion: reduce)').matches;
  const pc = document.createElement('canvas'); pc.width = pc.height = 1; const px = pc.getContext('2d', {willReadFrequently: true});
  const probe = document.createElement('i'); probe.style.cssText = 'position:fixed;width:0;height:0;pointer-events:none;visibility:hidden';
  function col(v){ if(!probe.isConnected) document.body.appendChild(probe); probe.style.backgroundColor = 'var(' + v + ')'; const s = getComputedStyle(probe).backgroundColor;
    px.clearRect(0, 0, 1, 1); px.fillStyle = '#000'; px.fillStyle = s; px.fillRect(0, 0, 1, 1); const d = px.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2]]; }
  const box = el => { if(!el) return null; const r = el.getBoundingClientRect(); return r.width > 40 && r.height > 40 && getComputedStyle(el).display !== 'none' ? r : null; };
  const layer = id => { const c = document.createElement('canvas'); c.id = id; c.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:-1;pointer-events:none'; document.body.prepend(c); return c; };

  /* ===== Old TV: a dark room with a television and two old portrait monitors, modelled in Blender (blend\oldtv_scene.py, PS1-like:
     pixel-snapped noisy textures on smooth models), the camera drifting round them. blend\stitch_tv.py packs the 160 frames into a
     looping video tv_room.webm; each video frame holds four light passes stacked: base (moon, LEDs), scr (light of the screens alone),
     bulb (the hanging bulb alone), refl (unused). WebGL adds base+scr+bulb behind the windows (screen light = style colour,
     flicker, bulb outages); .tvLit in each glass is the room's light on it (--tvb follows the bulb).
     tv_room.json has, per frame, the corners of each glass: .cwin (top 80% of the TV), .player (on-screen display, bottom 20%),
     .side and .queue (the monitors), each laid on its glass with a matrix3d. All sizes are in page px: the UI zoom (mm_zoom = CSS
     zoom on <html>) is divided out. Settings: style gear (mm_tvpush, mm_tvmove, mm_tvlit, mm_tvfx, mm_tvbulb). ===== */
  const TVD = '/dlc/newstyles/';
  let tv = null, tvAt = 0, room = null, tvFr = -1, tvKey = '';
  const TVO = k => { try { return localStorage.getItem('mm_tv' + k); } catch(e){ return null; } };
  const tvOn = k => (k === 'lit' || k === 'bulb') ? TVO(k) === '1' : TVO(k) !== '0';   // (owner: flat, calm light by default; the bulb and the room light on the glass are opt-in)
  const FS_TV = `precision mediump float;
uniform sampler2D uV; uniform vec4 uM; uniform vec2 uR; uniform vec3 uC; uniform float uF, uL;
vec3 lin(vec3 c){ return c * c; }
vec3 at(vec2 uv, float k){ return lin(texture2D(uV, vec2(uv.x, (clamp(uv.y, .004, .996) + k) / 3.0)).rgb); }
void main(){
  vec2 uv = (vec2(gl_FragCoord.x, uR.y - gl_FragCoord.y) - uM.zw) / uM.xy;
  if(uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0){ gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec3 c = at(uv, 0.0) + at(uv, 1.0) * uC * uF + at(uv, 2.0) * vec3(1.0, .93, .85) * uL;
  gl_FragColor = vec4(sqrt(c), 1.0);
}`;
  const TV_EL = [['.cwin', 'main'], ['.player', 'osd'], ['.side', 'left'], ['.queue', 'right']];
  function tvInit(){
    const c = document.createElement('canvas'); c.id = 'tvRoom'; c.style.cssText = 'position:fixed;left:0;top:0;z-index:0;pointer-events:none';
    H.appendChild(c);
    const o = {c, glass: {}, ready: false, mt: 0};
    const v = document.createElement('video'); v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'auto'; v.src = TVD + 'tv_room.webm?4'; o.v = v;
    const tick = (now, meta) => { o.mt = meta.mediaTime; o.fresh = true; v.requestVideoFrameCallback(tick); };
    if(v.requestVideoFrameCallback) v.requestVideoFrameCallback(tick);
    v.addEventListener('loadeddata', () => { o.ready = true; tvAt = 0; });
    const gl = c.getContext('webgl', {antialias: false, alpha: false});
    if(!gl) o.bad = true;
    else try {
      const sh = (k, s) => { const x = gl.createShader(k); gl.shaderSource(x, s); gl.compileShader(x); if(!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
      const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}')); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS_TV)); gl.linkProgram(pr);
      gl.useProgram(pr); const bf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const a = gl.getAttribLocation(pr, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
      o.u = {}; for(const n of ['uV', 'uM', 'uR', 'uC', 'uF', 'uL']) o.u[n] = gl.getUniformLocation(pr, n);
      gl.uniform1i(o.u.uV, 0); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      for(const [k, x] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, x);
      o.gl = gl;
    } catch(e){ console.warn('Old TV scene:', e.message); o.bad = true; }
    fetch(TVD + 'tv_room.json?4').then(x => x.json()).then(j => { room = j; tvKey = ''; }).catch(() => {});
    for(const [, k] of TV_EL){ const g = document.createElement('div'); g.className = 'tvGlass'; g.dataset.k = k; g.innerHTML = '<i class="tvLit"></i><i class="tvN"></i><i class="tvL"></i>'; o.glass[k] = g; }
    return o;
  }
  const uiZoom = () => parseFloat(H.style.zoom) || 1;
  const view = () => { const z = uiZoom(); return [innerWidth / z, innerHeight / z]; };
  /* the frame covers the window unless that would cut a screen off; then it shrinks (black around it) */
  function tvFit(){
    const [W, Hh] = view(), j = room;
    if(!j.box){ let x0 = 1, y0 = 1, x1 = 0, y1 = 0;
      for(const f of j.frames) for(const k in f) for(const [x, y] of f[k]){ x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      j.box = [x0 - .015, y0 - .02, x1 + .015, y1 + .02]; }
    const [bx0, by0, bx1, by1] = j.box;
    let s = Math.max(W / j.fw, Hh / j.fh); s = Math.min(s, W / ((bx1 - bx0) * j.fw), Hh / ((by1 - by0) * j.fh));
    const Dw = j.fw * s, Dh = j.fh * s, cx = (bx0 + bx1) / 2, cy = (by0 + by1) / 2;
    const fitc = (V, D, c) => D <= V ? (V - D) / 2 : Math.min(0, Math.max(V - D, V / 2 - c * D));
    return [Dw, Dh, fitc(W, Dw, cx), fitc(Hh, Dh, cy)];
  }
  function hom(P, Lw, Lh){
    const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = P;
    const dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3, den = dx1 * dy2 - dx2 * dy1;
    const g = (dx3 * dy2 - dx2 * dy3) / den, h = (dx1 * dy3 - dx3 * dy1) / den;
    const a = x1 - x0 + g * x1, b = x3 - x0 + h * x3, d = y1 - y0 + g * y1, e = y3 - y0 + h * y3;
    return 'matrix3d(' + [a / Lw, d / Lw, 0, g / Lw, b / Lh, e / Lh, 0, h / Lh, 0, 0, 1, 0, x0, y0, 0, 1].map(v => +v.toFixed(7)).join(',') + ')';
  }
  /* layout sizes on each glass, fixed per window size so nothing reflows while the camera moves */
  function tvSizes(map){
    const j = room, f = j.frames[0], [Dw] = map, wOf = q => ((q[1][0] - q[0][0]) + (q[2][0] - q[3][0])) / 2 * Dw;
    const Lw = Math.max(720, wOf(f.main) / .82), mw = Math.max(270, wOf(f.left) / .82), Ow = Math.max(1000, Lw * 1.35);
    return {main: [Lw, Lw / j.aspect.main], osd: [Ow, Ow / j.aspect.osd], left: [mw, mw / j.aspect.mon], right: [mw, mw / j.aspect.mon]};
  }
  /* the screens flicker and sometimes dip or lose horizontal hold; the bulb hums and now and then cuts out */
  let fev = 0, fend = 0, lev = 0, lseq = [];
  function lights(t, calm){
    if(calm) return [1, .9, 0];
    const s = t / 1000; let f = .9 + .05 * Math.sin(s * 7.3) + .03 * Math.sin(s * 23.1 + 1) + .02 * Math.sin(s * 61);
    const fx = tvOn('fx');
    if(fx && t > fev){ fend = t + 70 + Math.random() * 220; fev = t + 3500 + Math.random() * 9000; }
    let dip = 0; if(fx && t < fend){ dip = .35 + Math.random() * .4; f *= 1 - dip; }
    let l = .92 + .04 * Math.sin(s * 50) * Math.sin(s * 3.1) + (Math.random() - .5) * .03;
    if(tvOn('bulb')){
      if(t > lev){ lev = t + 7000 + Math.random() * 14000; lseq = []; let at = t; const n = 2 + Math.floor(Math.random() * 5);
        for(let i = 0; i < n; i++){ const off = 40 + Math.random() * (i === n - 1 && Math.random() < .35 ? 1600 : 160); lseq.push([at, at + off]); at += off + 30 + Math.random() * 140; } }
      for(const [a, b] of lseq) if(t >= a && t < b){ l = .04; break; }
    }
    return [f, l, dip];
  }
  /* the camera moves in a little toward the screen under the pointer (after a rest) and back out when it leaves */
  let zNow = 1, zAt = [.5, .5], zK = '', zT = 0;
  addEventListener('pointerover', e => { if(st() !== 'crt' || !room) return;
    const hit = TV_EL.find(([sel]) => e.target.closest && e.target.closest(sel)); const k = hit ? (hit[1] === 'osd' ? 'main' : hit[1]) : '';
    if(k !== zK){ zK = k; zT = performance.now(); } }, true);
  const PUSH = {soft: 1.18, mid: 1.32, close: 1.55};
  function tvZoom(t, F){
    const p = TVO('push'), amt = p === '0' ? 1 : PUSH[p] || PUSH.soft, on = zK && t - zT > 700 && amt > 1;
    if(on){ const q = zK === 'main' ? F.main.concat(F.osd) : F[zK]; zAt = [q.reduce((a, v) => a + v[0], 0) / q.length, q.reduce((a, v) => a + v[1], 0) / q.length]; }
    const want = on ? amt : 1; zNow += (want - zNow) * .045; if(Math.abs(want - zNow) < .001) zNow = want;
    if(zNow === 1) return tv.map;
    const [Dw, Dh, ox, oy] = tv.map, [W, Hh] = view(), k = Math.min(1, (zNow - 1) / (amt - 1 || .3)), Z = zNow;
    const px = ox + zAt[0] * Dw, py = oy + zAt[1] * Dh, tx = px + (W / 2 - px) * k * .6, ty = py + (Hh / 2 - py) * k * .6;
    return [Dw * Z, Dh * Z, tx - zAt[0] * Dw * Z, ty - zAt[1] * Dh * Z];
  }
  function tvFrame(t){
    if(!tv) tv = tvInit();
    tv.c.style.display = '';
    const calm = still(), move = tvOn('move') && !calm;
    if(tv.v.paused === move && tv.ready){ if(move) tv.v.play().catch(() => {}); else tv.v.pause(); }
    if(calm ? (tvAt && t - tvAt < 1500) : t - tvAt < 15) return; tvAt = t;   // (every screen frame: the screens glide between the room's 20 video frames, see lerp below)
    if(!room) return;
    const [W, Hh] = view(), key = W + 'x' + Hh;
    if(key !== tvKey){ tvKey = key; tv.map = tvFit(); tv.size = tvSizes(tv.map); tvFr = -1;
      for(const [sel, k] of TV_EL){ const el = document.querySelector(sel); if(!el) continue; const [Lw, Lh] = tv.size[k];   // (sizes only on resize: a custom property makes the whole window recalculate)
        el.style.setProperty('--tvw', Lw.toFixed(1) + 'px'); el.style.setProperty('--tvh', Lh.toFixed(1) + 'px');
        el.style.setProperty('--tvr', (k === 'main' ? room.radius * Lw : k === 'osd' ? 0 : Lw * .07).toFixed(1) + 'px'); } }
    const n = room.n, ft = tv.ready ? (tv.v.currentTime || 0) * room.fps : 0, fr = Math.floor(ft + .01) % n, fa = move ? Math.min(1, Math.max(0, ft - Math.floor(ft))) : 0;
    const F0 = room.frames[fr], F1 = room.frames[(fr + 1) % n], F = fa < .01 ? F0 : Object.fromEntries(Object.keys(F0).map(k => [k, F0[k].map((p, i) => [p[0] + (F1[k][i][0] - p[0]) * fa, p[1] + (F1[k][i][1] - p[1]) * fa])]));
    const zm = tvZoom(t, F), moving = zm !== tv.lastMap; tv.lastMap = zm;   // (the glass corners glide between frames: no 20 fps stepping)
    const [f, l, dip] = lights(t, calm), [Dw, Dh, ox, oy] = zm, d = ((1 - f) * .55).toFixed(2), b = tvOn('lit') ? l.toFixed(1) : '0';
    tv.els = tv.els || {};
    for(const [sel, k] of TV_EL){
      let el = tv.els[k]; if(!el || !el.isConnected) el = tv.els[k] = document.querySelector(sel);   // (looked up once, not 4 times a frame)
      if(!el) continue;
      const g = tv.glass[k]; if(g.parentNode !== el) el.appendChild(g);
      if(fr !== tvFr || fa || moving || !el.style.transform){ const [Lw, Lh] = tv.size[k]; el.style.setProperty('transform', hom(F[k].map(([x, y]) => [ox + x * Dw, oy + y * Dh]), Lw, Lh), 'important'); }
      if(g._d !== d){ g._d = d; g.style.setProperty('--tvd', d); }
      if(g._b !== b){ g._b = b; g.style.setProperty('--tvb', b); }
      if(g._dip !== (dip > 0)){ g._dip = dip > 0; g.classList.toggle('dip', g._dip); }
    }
    tvFr = fr;
    if(H.classList.contains('tvquiet') === tvOn('fx')) H.classList.toggle('tvquiet', !tvOn('fx'));
    if(!tv.ready || tv.bad) return;
    // the room is a blurry video anyway: draw it at most 1280 px wide and let the canvas stretch
    const z = uiZoom(), sc0 = Math.min(1, 960 / (W * z)) * z, w = Math.round(W * sc0), h = Math.round(Hh * sc0), c = tv.c;
    if(c.width !== w || c.height !== h){ c.width = w; c.height = h; c.style.width = W + 'px'; c.style.height = Hh + 'px'; }
    const gl = tv.gl, u = tv.u;
    if(tv.fresh || !tv.up){ gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, tv.v); tv.fresh = false; tv.up = true; }
    if(!tv.scAt || t - tv.scAt > 2000){ tv.scAt = t;   // (reading the style colour forces a style pass: once in 2 s is plenty)
      const dark = H.dataset.theme === 'dark', sel = col('--sel').map(v => v / 255), mixw = dark ? .3 : .55, kk = dark ? 1 : 1.35;
      tv.sc = sel.map(v => Math.pow(v * (1 - mixw) + mixw, 2) * kk); }
    gl.viewport(0, 0, w, h);
    gl.uniform4f(u.uM, Dw * sc0, Dh * sc0, ox * sc0, oy * sc0); gl.uniform2f(u.uR, w, h); gl.uniform3f(u.uC, ...tv.sc);
    gl.uniform1f(u.uF, f); gl.uniform1f(u.uL, l * .85);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }  function tvOff(){ if(tv){ tv.c.style.display = 'none'; tv.v.pause(); for(const k in tv.glass) tv.glass[k].remove(); for(const [sel] of TV_EL){ const el = document.querySelector(sel); if(el && el.style.transform) el.style.removeProperty('transform'); } tvKey = ''; } H.classList.remove('tvquiet'); }
  if(typeof MM === 'object' && MM.section) MM.section('style', () => true ? '' : `      <div class="lbl" style="margin-top:12px">Old TV</div>
      <label class="jopt"><input type="checkbox" data-tvset="move"${tvOn('move') ? ' checked' : ''}> The camera drifts slowly round the room</label>
      <label class="jopt"><input type="checkbox" data-tvset="lit"${tvOn('lit') ? ' checked' : ''}> The light of the room falls on the screens (the bulb and the window shine on the glass)</label>
      <label class="jopt"><input type="checkbox" data-tvset="fx"${tvOn('fx') ? ' checked' : ''}> Interference on the TV: noise, lines crawling down, dips</label>
      <label class="jopt"><input type="checkbox" data-tvset="bulb"${tvOn('bulb') ? ' checked' : ''}> The bulb flickers and sometimes goes out</label>
      <div class="lbl" style="margin-top:8px">Move in to the screen under the mouse</div>
      <div class="opts">${[['0', 'Off'], ['soft', 'A little'], ['mid', 'Closer'], ['close', 'Close']].map(([k, n]) => `<label class="jopt"><input type="radio" name="tvpush" data-tvpush="${k}"${(TVO('push') || 'soft') === k ? ' checked' : ''}> ${n}</label>`).join('')}</div>`);
  document.addEventListener('change', e => { const d = e.target.dataset || {};
    try { if(d.tvset) localStorage.setItem('mm_tv' + d.tvset, e.target.checked ? '1' : '0'); else if(d.tvpush) localStorage.setItem('mm_tvpush', d.tvpush); } catch(err){}
    tvAt = 0; });  /* ===== Clay Studio: soft clay slabs under the windows, real shadows on the backdrop, clay toys, all in WebGL ===== */
  let cg = null, cgAt = 0;
  const FS = `precision highp float;
uniform vec2 uR, uV; uniform float uT, uK, uDk; uniform vec3 uC, uW; uniform int uN; uniform vec4 uB[8];
const float HZ = 120.0, TH = 64.0;
const vec3 L = normalize(vec3(-0.45, -0.62, 0.65));
vec3 RD = normalize(vec3(-0.27, -0.38, -1.0));
float sdRB(vec3 p, vec3 b, float r){ vec3 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - r; }
float smin(float a, float b, float k){ float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0); return mix(b, a, h) - k * h * (1.0 - h); }
float map(vec3 p, out float id){
  float d = p.z - (9.0 * sin(p.x * 0.007 + uT * 0.45) * sin(p.y * 0.009 - uT * 0.32) + 5.0 * sin((p.x + p.y) * 0.013 + uT * 0.7)); id = 0.0;
  for(int i = 0; i < 8; i++){ if(i >= uN) break; vec4 b = uB[i];
    float s = sdRB(p - vec3(b.x + b.z * 0.5, b.y + b.w * 0.5, HZ - TH * 0.5), vec3(b.z * 0.5, b.w * 0.5, TH * 0.5), min(28.0, min(b.z, b.w) * 0.22));
    if(s < d){ d = s; id = 1.0; } }
  float bl = 1e5;
  for(int j = 0; j < 4; j++){ float f = float(j);
    vec3 c = vec3(uV.x * (0.12 + 0.25 * f) + 50.0 * sin(uT * 0.21 + f * 2.1), uV.y * (0.18 + 0.21 * mod(f * 1.7, 3.0)) + 40.0 * cos(uT * 0.17 + f * 1.3), 34.0 + 12.0 * sin(uT * 0.3 + f) + 30.0);
    bl = smin(bl, length(p - c) - (34.0 + 9.0 * f), 26.0); }
  if(bl < d){ d = bl; id = 2.0; }
  return d;
}
vec3 nrm(vec3 p){ float i; vec2 e = vec2(0.6, -0.6);
  return normalize(e.xyy * map(p + e.xyy, i) + e.yyx * map(p + e.yyx, i) + e.yxy * map(p + e.yxy, i) + e.xxx * map(p + e.xxx, i)); }
float shadow(vec3 p){ float r = 1.0, t = 2.0, i;
  for(int k = 0; k < 28; k++){ float h = map(p + L * t, i); r = min(r, 9.0 * h / t); t += clamp(h, 2.0, 30.0); if(r < 0.01 || t > 260.0) break; }
  return clamp(r, 0.0, 1.0); }
float occl(vec3 p, vec3 n){ float o = 0.0, s = 1.0, i; for(int k = 1; k < 5; k++){ float h = 6.0 * float(k); o += (h - map(p + n * h, i)) * s; s *= 0.6; } return clamp(1.0 - o / 26.0, 0.0, 1.0); }
void main(){
  vec2 q = vec2(gl_FragCoord.x, uR.y - gl_FragCoord.y) / uK;
  vec3 o = vec3(q, HZ + 1.0), p = o; float t = 0.0, id = 0.0;
  for(int k = 0; k < 80; k++){ p = o + RD * t; float d = map(p, id); if(d < 0.3) break; t += d * 0.85; if(p.z < -30.0) break; }
  vec3 n = nrm(p);
  float sh = shadow(p + n * 0.8), ao = occl(p, n), dif = dot(n, L), wrap = clamp((dif + 0.45) / 1.45, 0.0, 1.0);
  vec3 base = id < 0.5 ? mix(uW, uC, 0.5 + 0.5 * sin(p.x * 0.004 - p.y * 0.003 + uT * 0.25)) * (1.08 - 0.22 * q.y / uV.y) : (id < 1.5 ? uC : mix(uC, vec3(1.0), 0.12));
  vec3 colr = base * ((uDk > 0.5 ? 0.38 : 0.55) + (uDk > 0.5 ? 0.62 : 0.6) * wrap * mix(0.35, 1.0, sh)) * mix(0.55, 1.0, ao);
  colr += base * base * 0.22 * (1.0 - clamp(dif, 0.0, 1.0)) * (id > 0.5 ? 1.0 : 0.0);
  colr += vec3(1.0) * pow(max(dot(reflect(-L, n), -RD), 0.0), 18.0) * 0.12 * sh * (id > 0.5 ? 1.0 : 0.0);
  gl_FragColor = vec4(colr, 1.0);
}`;
  function clayInit(){
    const c = layer('clayGl'), gl = c.getContext('webgl', {antialias: false, alpha: false});
    if(!gl){ c.remove(); return {bad: true}; }
    const sh = (k, s) => { const o = gl.createShader(k); gl.shaderSource(o, s); gl.compileShader(o); if(!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    try {
      const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}')); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr);
      if(!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
      gl.useProgram(pr); const bf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const a = gl.getAttribLocation(pr, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
      const u = {}; for(const n of ['uR', 'uV', 'uT', 'uK', 'uDk', 'uC', 'uW', 'uN', 'uB']) u[n] = gl.getUniformLocation(pr, n);
      return {c, gl, u};
    } catch(e){ console.warn('Clay Studio scene:', e.message); c.remove(); return {bad: true}; }
  }
  function clayFrame(t){
    if(!cg) cg = clayInit();
    if(cg.bad){ H.classList.remove('claygl'); return; }
    cg.c.style.display = ''; H.classList.add('claygl');
    const calm = still(); if(calm ? (cgAt && t - cgAt < 1500) : t - cgAt < 33) return; cgAt = t;
    const W = innerWidth, Hh = innerHeight, K = .5, gl = cg.gl, u = cg.u;
    const w = Math.round(W * K), h = Math.round(Hh * K); if(cg.c.width !== w || cg.c.height !== h){ cg.c.width = w; cg.c.height = h; }
    gl.viewport(0, 0, w, h);
    const rs = [...document.querySelectorAll('.side,.queue,.cwin,.player,.wgt,#lyWin,#fxWin')].map(box).filter(Boolean).slice(0, 8);
    const arr = new Float32Array(32); rs.forEach((r, i) => arr.set([r.left, r.top, r.width, r.height], i * 4));
    const n = v => col(v).map(x => Math.pow(x / 255, 2.2));
    gl.uniform2f(u.uR, w, h); gl.uniform2f(u.uV, W, Hh); gl.uniform1f(u.uT, t / 1000); gl.uniform1f(u.uK, K); gl.uniform1f(u.uDk, H.dataset.theme === 'dark' ? 1 : 0);
    const sl = n('--sl2'), wl = n('--st1');
    gl.uniform3f(u.uC, ...sl.map(v => Math.pow(v, 1 / 2.2))); gl.uniform3f(u.uW, ...wl.map(v => Math.pow(v, 1 / 2.2)));
    gl.uniform1i(u.uN, rs.length); gl.uniform4fv(u.uB, arr);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function loop(t){
    if(st() === 'clay') requestAnimationFrame(loop); else setTimeout(() => loop(performance.now()), 1000);   // (only Clay was drawn here: nothing to do 144 times a second)
    const s = st();
    tvOff();   // (1.14.128: Old TV has no room video any more, its sets are plain CSS)
    if(s === 'clay') clayFrame(t); else { if(cg && cg.c) cg.c.style.display = 'none'; H.classList.remove('claygl'); }
  }
  requestAnimationFrame(loop);
})();

/* Old TV: a widget on the left half turns like the left set, one on the right like the queue (checked once a second) */
setInterval(() => { if(document.documentElement.dataset.style !== 'crt' || document.hidden) return; document.querySelectorAll('.wgt').forEach(w => { const r = w.getBoundingClientRect(), l = r.left + r.width / 2 < innerWidth / 2; if(w.classList.contains('tvL') !== l) w.classList.toggle('tvL', l); }); }, 1000);

/* 1.14.157 Old TV in 3D (owner: real 3D sets, far in a room; behind them a dreamcore space of loose floating blocks, see-through, in depth,
   moving a little with the pointer). Every window gets a real box behind it (back, four sides) that stands and turns exactly like the
   window (same parent, same perspective, same turn); the room is a CSS 3D scene of the chosen colour. Paused in calm / no motion / lite. */
(() => {
  const H = document.documentElement, on = () => H.dataset.style === 'crt' && !H.classList.contains('mini');
  const WINS = ['.side', '.cwin', '.queue', '.player', '.wgt'];
  let room = null, cases = new Map(), lastKey = '';
  function makeRoom(){
    room = document.createElement('div'); room.id = 'tvDream';
    const rnd = (a, b) => a + Math.random() * (b - a);
    let h = '<div class="tdSky"></div><div class="tdScene"><div class="tdFloor"></div>';
    for(let i = 0; i < 16; i++){
      const s = rnd(90, 330), far = rnd(-1100, -120), side = Math.random() < .5 ? -1 : 1, x = i % 3 ? side * rnd(28, 70) : rnd(-60, 60), y = rnd(-48, 40), op = rnd(.45, .85).toFixed(2), sp = rnd(18, 44).toFixed(1), d = rnd(-40, 0).toFixed(1);
      h += `<div class="tdBox" style="--s:${s.toFixed(0)}px;--x:${x.toFixed(1)}vw;--y:${y.toFixed(1)}vh;--z:${far.toFixed(0)}px;--op:${op};--sp:${sp}s;--d:${d}s;--r:${rnd(0, 360).toFixed(0)}deg"><div class="tdSpin">` +
        ['f', 'b', 'l', 'r', 't', 'u'].map(k => `<i class="${k}"></i>`).join('') + '</div></div>';
    }
    room.innerHTML = h + '</div>';
    document.body.prepend(room);
    addEventListener('pointermove', e => { if(!on() || !room) return; room.style.setProperty('--px', ((e.clientX / innerWidth) - .5).toFixed(3)); room.style.setProperty('--py', ((e.clientY / innerHeight) - .5).toFixed(3)); }, {passive: true});
  }
  function caseFor(el){
    let c = cases.get(el);
    if(!c || !c.isConnected){ c = document.createElement('div'); c.className = 'tvCase'; c.innerHTML = '<i class="bk"></i><i class="l"></i><i class="r"></i><i class="t"></i><i class="u"></i>'; cases.set(el, c); }
    if(c.parentNode !== el.parentNode) el.parentNode.insertBefore(c, el);
    return c;
  }
  function place(){
    if(!on()){ if(room) room.hidden = true; cases.forEach(c => c.remove()); cases.clear(); H.classList.remove('tv3d'); return; }
    if(!room) makeRoom(); room.hidden = false; H.classList.add('tv3d');
    const seen = new Set(), parts = [];
    document.querySelectorAll(WINS.join(',')).forEach(el => {
      if(!el.offsetParent || el.offsetWidth < 60) return;
      const cs = getComputedStyle(el), c = caseFor(el); seen.add(el);
      const k = [el.offsetLeft, el.offsetTop, el.offsetWidth, el.offsetHeight, cs.rotate, cs.transformOrigin, cs.transform].join('|'); parts.push(k);
      if(c.dataset.k === k) return; c.dataset.k = k;
      Object.assign(c.style, {left: el.offsetLeft + 'px', top: el.offsetTop + 'px', width: el.offsetWidth + 'px', height: el.offsetHeight + 'px', rotate: cs.rotate, transformOrigin: cs.transformOrigin, transform: cs.transform === 'none' ? '' : cs.transform});
    });
    cases.forEach((c, el) => { if(!seen.has(el)){ c.remove(); cases.delete(el); } });
    lastKey = parts.join(';');
  }
  let t = 0; const soon = () => { clearTimeout(t); t = setTimeout(place, 60); };
  addEventListener('resize', soon); setInterval(place, 700);
  try { new MutationObserver(soon).observe(H, {attributes: true, attributeFilter: ['data-style', 'style', 'class']}); } catch(e){}
  setTimeout(place, 400);
})();
