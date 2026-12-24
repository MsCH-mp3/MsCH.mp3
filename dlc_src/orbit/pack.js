/* Glass Space: liquid glass windows floating over a lit space, and a home page of song cards that hover in 3D.
   The solid skeleton comes with More styles (the style key is in its selector lists). Made by Renderr. */
window.MM_ORBIT = true; if(typeof newStylesSync === 'function') newStylesSync();   // it is picked with the other new styles (Settings > Add-ons > New UI Styles)
(() => {
  const root = document.documentElement;
  const on = () => /^(orbit|persona|desk)$/.test(root.dataset.style || '') && !root.classList.contains('mini');
  const desk = () => root.dataset.style === 'desk';   // Sky Desk: the same 3D windows as a desk of monitors in the sky (no card stage)
  const persona = () => root.dataset.style === 'persona';
  const still = () => document.hidden || ['calm', 'mnone', 'mpause', 'lite', 'splitting', 'lfcovered'].some(c => root.classList.contains(c));
  let stage = null, world = null, gl = null, canvas = null, u = null, noGl = false, timer = 0, T = 0, beat = 0;
  let tick = 0, mx = .5, my = .5, sx = .5, sy = .5, look = 0, lastQi = null, listMode = false, sig = '';
  const cards = new Map();

  /* ---- the space behind everything: a floor of light running to the horizon, beams from above, glass balls at different depths ---- */
  const VS = 'attribute vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }';
  const FS = `precision highp float;
  uniform vec2 size, look; uniform float scale, t, beat, day; uniform vec3 c;
  float h(float n){ return fract(sin(n * 91.17) * 43758.55); }
  void main(){
    vec2 P = vec2(gl_FragCoord.x, size.y * scale - gl_FragCoord.y) / scale;
    vec2 uv = P / size; vec2 m = look - .5;
    float hz = .6 + m.y * .05;
    vec3 deep = mix(c * .035, mix(vec3(1.), c, .2), day), mid = mix(c * .3, mix(vec3(1.), c, .42), day), lit = mix(mix(c, vec3(1.), .45), vec3(1.), day);
    vec3 col = mix(deep, mid, exp(-pow((uv.y - hz) * 3.4, 2.)));
    for(int i = 0; i < 4; i++){ float k = float(i);   /* beams from lamps above */
      float x0 = .12 + k * .26 + sin(t * (.13 + k * .031) + k * 2.) * .09 + m.x * .06;
      float lean = (uv.x - x0) - uv.y * sin(t * (.09 + k * .02) + k) * .22;
      float w = .018 + uv.y * (.07 + k * .008);
      col += lit * exp(-pow(lean / w, 2.)) * (1. - smoothstep(.1, hz + .25, uv.y)) * (.2 + beat * .22) * mix(1., .5, day);
      col += lit * exp(-length((uv - vec2(x0, -.02)) * vec2(size.x / size.y, 1.)) * 13.) * .5; }
    if(uv.y > hz){ float v = uv.y - hz, z = .42 / (v + .012);   /* the polished floor */
      float gx = (uv.x - .5 - m.x * .12) * z * 3.4, gz = z * 1.5 + t * .55;
      float lx = 1. - smoothstep(0., .012 + z * .006, abs(fract(gx + .5) - .5)), lz = 1. - smoothstep(0., .015 + z * z * .004, abs(fract(gz + .5) - .5));
      col = mix(mid * .8, deep, smoothstep(0., .4, v));
      col = mix(col, lit, max(lx, lz) * smoothstep(0., .09, v) * (.34 + beat * .35));
      col += lit * exp(-pow((uv.x - .5 - sin(t * .21) * .18) / (.06 + v * .5), 2.)) * (1. - smoothstep(0., .38, v)) * .26; }
    col += lit * exp(-abs(uv.y - hz) * 110.) * (.5 + beat * .4) * mix(1., .28, day);
    for(int i = 0; i < 10; i++){ int n = i / 2; float side = mod(float(i), 2.) * 2. - 1.;   /* glass balls, in pairs that frame the cards */
      vec3 b = n == 0 ? vec3(.47, .5, 112.) : n == 1 ? vec3(.285, .205, 28.) : n == 2 ? vec3(.232, .135, 11.) : n == 3 ? vec3(.335, .715, 50.) : vec3(.205, .84, 18.);
      float depth = .3 + b.z / 160., R = b.z * size.y / 880.;
      vec2 q = vec2((.5 + side * b.x) * size.x, b.y * size.y + sin(t * .34 + float(n) * 1.7 + side * .8) * 11. * depth) - m * 120. * depth;
      vec2 d = (P - q) / R; float r = length(d); if(r > 1.5) continue;
      float soft = n == 0 ? .3 : .035, body = 1. - smoothstep(1. - soft, 1. + soft, r);
      col = mix(col, mix(mix(col * 1.35 + c * .08, col * .84 + c * .16, day), lit, pow(min(r, 1.), 4.) * .6), body * (.32 + depth * .34));
      col += lit * body * (exp(-dot(d - vec2(-.35, -.4), d - vec2(-.35, -.4)) * 30.) * .75 + exp(-dot(d - vec2(.3, .5), d - vec2(.3, .5)) * 14.) * .2) * depth * mix(1., .6, day);
      col += lit * exp(-pow((r - 1.) / .05, 2.)) * .2 * depth * mix(1., .6, day); }
    for(int i = 0; i < 22; i++){ float k = float(i) + 60.; vec2 q = vec2(h(k) * size.x, mod(h(k * 3.) * size.y - t * (5. + h(k * 2.) * 16.), size.y)) - m * 50. * h(k * 9.); float d = length(P - q);
      col += lit * exp(-d * d / (2. + h(k * 4.) * 7.)) * (.35 + .35 * sin(t * 1.7 + k)) * mix(1., .6, day); }
    col *= 1. - .34 * pow(length((uv - .5) * 1.25), 2.4) * mix(1., .4, day);
    gl_FragColor = vec4(min(col, 1.), 1.);
  }`;
  /* ---- Sky Desk: a sky in your colour, clouds drifting at three depths, little glowing cubes rising behind the desk ---- */
  const FS_SKY = `precision highp float;
  uniform vec2 size, look; uniform float scale, t, beat, day; uniform vec3 c;
  float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.55); }
  float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1., 0.)), f.x), mix(h(i + vec2(0., 1.)), h(i + vec2(1., 1.)), f.x), f.y); }
  float fbm(vec2 p){ float v = 0., a = .5; for(int i = 0; i < 5; i++){ v += a * n(p); p = p * 2.03 + 17.1; a *= .5; } return v; }
  void main(){
    vec2 P = vec2(gl_FragCoord.x, size.y * scale - gl_FragCoord.y) / scale; vec2 uv = P / size; vec2 m = look - .5; float asp = size.x / size.y;
    vec3 top = mix(c * .16 + vec3(.01, .015, .04), mix(c, vec3(.3, .5, .95), .2) * .92, day);
    vec3 hor = mix(c * .5 + vec3(.04, .05, .08), mix(c, vec3(1.), .7), day);
    vec3 col = mix(top, hor, smoothstep(0., 1., uv.y));
    vec2 sp = vec2(.8 + m.x * .02, .18 + m.y * .02); float sd = length((uv - sp) * vec2(asp, 1.));
    col += mix(mix(c, vec3(1.), .65) * .55, vec3(1., .96, .86), day) * (exp(-sd * 9.) * .5 + smoothstep(.052, .044, sd) * mix(.7, .95, day));
    if(day < .5){ float s = h(floor(P / 3.)); col += vec3(1.) * step(.9965, s) * (.5 + .5 * sin(t * 2. + s * 80.)) * (1. - uv.y) * .8; }
    for(int L = 0; L < 3; L++){ float k = float(L);
      vec2 q = vec2(uv.x * asp, uv.y) * (1.5 + k * .9) + vec2(t * (.01 + k * .009), k * 3.1) - m * (.05 + k * .07);
      float d = fbm(q), cov = smoothstep(.5 - k * .03, .8, d) * smoothstep(-.1, .5 + k * .18, uv.y);
      vec3 cc = mix(mix(c, vec3(1.), .55 - k * .12) * mix(.4, 1., day), vec3(1.), day * .3);
      cc *= .8 + .35 * (d - fbm(q + vec2(.12, .18))) + .08 * k;
      col = mix(col, cc, cov * (.5 + k * .17)); }
    for(int i = 0; i < 14; i++){ float k = float(i) + 3.; vec2 o = vec2(h(vec2(k, 1.)), h(vec2(k, 7.)));
      vec2 q = vec2(o.x, fract(o.y - t * (.004 + .01 * h(vec2(k, 3.))))) - m * .04 * (1. + h(vec2(k, 5.)));
      vec2 d = (uv - q) * vec2(asp, 1.); float a = t * (.25 + h(vec2(k, 9.))) + k; d = mat2(cos(a), -sin(a), sin(a), cos(a)) * d;
      float s = .007 + .013 * h(vec2(k, 11.)); vec2 e = abs(d) - s; float box = max(e.x, e.y);
      col += mix(c, vec3(1.), .5) * (smoothstep(.0025, 0., abs(box)) * .55 + exp(-max(box, 0.) * 90.) * .1) * (.6 + beat * .6); }
    col *= 1. - .22 * pow(length(uv - .5) * 1.2, 2.5);
    gl_FragColor = vec4(min(col, 1.), 1.);
  }`;
  function accent(){
    const k = document.createElement('canvas'); k.width = k.height = 1; const q = k.getContext('2d', {willReadFrequently: true});
    q.fillStyle = '#2b8fe0'; q.fillStyle = getComputedStyle(root).getPropertyValue('--sel').trim() || '#2b8fe0'; q.fillRect(0, 0, 1, 1);
    const dk = getComputedStyle(root).getPropertyValue('--cc-desk').trim();   // the desktop colour you picked tints the space (its hue, kept bright enough to light it)
    if(dk){ q.fillStyle = dk; q.fillRect(0, 0, 1, 1); }
    const d = q.getImageData(0, 0, 1, 1).data; let rgb = [d[0] / 255, d[1] / 255, d[2] / 255];
    if(dk){ const mx = Math.max(...rgb), mn = Math.min(...rgb), l = (mx + mn) / 2; if(l < .5 && mx > mn){ const k = .5 / Math.max(l, .05); rgb = rgb.map(v => Math.min(1, v * k)); } else if(mx === mn) rgb = [.17, .35, .6]; }
    return rgb;
  }
  let acc = null, accAt = 0, drawnAt = 0, worldAt = '', leanAt = '', beats = 0;
  function startGl(){
    canvas = document.createElement('canvas'); canvas.id = 'orbGl';
    gl = canvas.getContext('webgl', {antialias: false, powerPreference: 'low-power'}); if(!gl){ noGl = true; canvas = null; return false; }
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.warn(gl.getShaderInfoLog(s)); return s; };
    const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, desk() ? FS_SKY : FS)); canvas.kind = desk() ? 'sky' : 'space'; gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog, gl.LINK_STATUS)){ console.warn(gl.getProgramInfoLog(prog)); noGl = true; gl = canvas = null; return false; }
    gl.useProgram(prog); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const p = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
    u = {}; for(const n of ['size', 'look', 'scale', 't', 'beat', 'day', 'c']) u[n] = gl.getUniformLocation(prog, n);
    document.body.appendChild(canvas); return true;
  }
  function draw(){
    if(canvas && canvas.kind !== (desk() ? 'sky' : 'space')){ const lose = gl.getExtension('WEBGL_lose_context'); canvas.remove(); if(lose) lose.loseContext(); canvas = gl = u = null; }
    if(!canvas && (noGl || !startGl())) return;
    if(still() && canvas.drawn) return;
    canvas.drawn = true;
    const low = (() => { try { const v = typeof freqLevels === 'function' ? freqLevels(12) : null; return v ? (v[0] + v[1] + v[2]) / 300 : 0; } catch(e){ return 0; } })();
    beat += (low * low - beat) * (low * low > beat ? .35 : .1); { const n = performance.now(); T += Math.min(.1, (n - drawnAt) / 1000); drawnAt = n; } sx += (mx - sx) * .05; sy += (my - sy) * .05;
    const W = innerWidth, H = innerHeight, k = Math.min(.85, 1500 / W), cw = Math.round(W * k), ch = Math.round(H * k);
    if(canvas.width !== cw || canvas.height !== ch){ canvas.width = cw; canvas.height = ch; gl.viewport(0, 0, cw, ch); }
    if(!acc || performance.now() - accAt > 800){ acc = accent(); accAt = performance.now(); }
    gl.uniform2f(u.size, W, H); gl.uniform2f(u.look, sx, sy); gl.uniform1f(u.scale, cw / W); gl.uniform1f(u.t, T % 4000); gl.uniform1f(u.beat, Math.min(1, beat));
    gl.uniform1f(u.day, root.dataset.theme !== 'dark' ? 1 : 0); gl.uniform3f(u.c, acc[0], acc[1], acc[2]);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if(world && !still()){ const w = `rotateY(${((sx - .5) * 9).toFixed(2)}deg) rotateX(${((.5 - sy) * 6).toFixed(2)}deg)`; if(w !== worldAt || !world.style.transform){ worldAt = w; world.style.transform = w; } }
  }

  /* ---- the cards ---- */
  function songs(){
    if(cur || queue.length){   // what was heard stands on the left (the last one next to the front card), what comes next on the right
      const q = (queue.length ? queue.slice(Math.max(0, qi)) : [cur]).filter(t => t && !(typeof isNoise === 'function' && isNoise(t) && !(cur && t.id === cur.id))), hist = (data.history || []).filter(t => t && t.id && !q.some(x => x.id === t.id) && !(typeof isNoise === 'function' && isNoise(t))).slice(0, 14).reverse();   // the left is the History, last heard next to the front card
      return {list: [...hist, ...q], at: hist.length, off: hist.length};
    }
    const seen = new Set(), list = [];
    for(const t of [...(rec.tracks || []), ...(data.history || []), ...(data.favorites || []), ...(data.playlists || []).flatMap(p => p.tracks)]){
      if(t && t.id && t.thumb !== undefined && !seen.has(t.id) && !(typeof isNoise === 'function' && isNoise(t))){ seen.add(t.id); list.push(t); if(list.length >= 40) break; } }
    return {list, at: 0, off: 0};
  }
  function place(el, d){   // where a card hovers, d places away from the front one
    const a = Math.abs(d), s = Math.sign(d);
    const x = a ? s * (262 + (a - 1) * 158) : 0, y = a ? (a % 2 ? -34 : 38) * (s > 0 ? 1 : -.7) : -8, z = a ? -150 - a * 150 : 130, ry = a ? -s * (30 + a * 5) : 0;
    el.style.transform = `translate3d(${x}px,${y}px,${z}px) rotateY(${ry}deg) rotateZ(${a ? s * a * 1.4 : 0}deg)`;
    el.style.opacity = a > 3 ? 0 : 1 - a * .13; el.style.zIndex = 20 - a; el.style.pointerEvents = a > 3 ? 'none' : '';
    el.classList.toggle('front', !d);
  }
  function cardOf(t){
    const el = document.createElement('div'); el.className = 'oc';
    const img = typeof artUrl === 'function' ? artUrl(t) : t.thumb;
    el.innerHTML = `<div class="ocf" style="animation-delay:${(-Math.random() * 9).toFixed(2)}s;animation-duration:${(6.5 + Math.random() * 3.5).toFixed(2)}s"><div class="occ">${img ? `<img src="${esc(img)}"${img !== t.thumb ? ` data-yt="${esc(t.thumb)}"` : ''} alt="">` : '<span>♪</span>'}<i></i></div><div class="ocn"><b data-nm="${esc(t.id)}">${esc(typeof songName === 'function' ? songName(t) : t.title || '')}</b><span>${esc(artistName(t) || '')}</span></div><em>${ic('play')}</em></div>`;
    return el;
  }
  function cardsNow(){
    if(!world) return;
    const {list, at} = songs();
    if(lastQi !== at + ':' + queue.length){ lastQi = at + ':' + queue.length; look = 0; }
    const front = Math.max(0, Math.min(list.length - 1, at + look)), want = new Map();
    const n = list.length;
    for(const d of [0, 1, -1, 2, -2, 3, -3, 4, -4]){ const i = n > 8 ? (front + d + n) % n : front + d, t = list[i]; if(t && !want.has(t.id)) want.set(t.id, {t, d, i}); }
    for(const [id, el] of cards) if(!want.has(id)){ cards.delete(id); el.style.opacity = 0; el.style.pointerEvents = 'none'; el.style.transform += ' translateZ(-500px)'; setTimeout(() => el.remove(), 800); }
    for(const [id, w] of want){
      let el = cards.get(id);
      if(!el){ el = cardOf(w.t); cards.set(id, el); world.appendChild(el); place(el, w.d + Math.sign(w.d || 1)); el.style.opacity = 0; void el.offsetWidth; }
      const became = !w.d && !el.classList.contains('front');
      el.dataset.i = w.i; place(el, w.d); el.classList.toggle('now', !!cur && cur.id === id);
      if(became && el.firstElementChild.animate && !still()) el.querySelector('.occ').animate([{transform: 'perspective(900px) rotateY(-84deg) scale(.86)'}, {transform: 'perspective(900px) rotateY(9deg) scale(1.04)', offset: .75}, {transform: 'none'}], {duration: 950, easing: 'cubic-bezier(.22,.9,.25,1)'});
    }
    stage.classList.toggle('empty', !list.length);
  }
  function pick(i){
    const {list, off} = songs(); if(!list[i]) return;
    if(cur && list[i].id === cur.id){ togglePlay(); return; }
    look = 0;
    if(!queue.length){ queue = list.slice(off); playAt(Math.max(0, i - off)); }
    else if(i < off){ const j = Math.max(0, qi) + 1; queue.splice(j, 0, list[i]); playAt(j); }   // a song from the history comes back right after this one
    else { const id = list[i].id, j = queue.findIndex((x, n) => n >= Math.max(0, qi) && x.id === id); playAt(j >= 0 ? j : Math.max(0, qi) + (i - off)); } if(typeof renderQueue === 'function') renderQueue(); setTimeout(cardsNow, 30);
  }
  function build(){
    const holder = document.getElementById('cmid'); if(!holder) return;
    stage = document.createElement('div'); stage.id = 'orbStage';
    stage.innerHTML = `<div class="ohead"><b>Your space</b><span>Click a card to play it. The wheel and the arrows look further.</span></div><div class="oworld"></div><div class="oempty">Play or like some songs and their cards will hover here.</div>
      <div class="obar"><button data-orb="-1" title="Look back">${ic('left')}</button><button data-orb="list" title="Show the usual page">Usual page</button><button data-orb="1" title="Look ahead">${ic('right')}</button></div>`;
    holder.appendChild(stage); world = stage.querySelector('.oworld'); cards.clear(); lastQi = null;
    stage.addEventListener('click', e => {
      const b = e.target.closest('[data-orb]');
      if(b){ if(b.dataset.orb === 'list'){ listMode = true; sync(); } else step(+b.dataset.orb); return; }
      const c = e.target.closest('.oc'); if(c) pick(+c.dataset.i);
    });
    let wheelAt = 0;
    stage.addEventListener('wheel', e => { e.preventDefault(); if(performance.now() - wheelAt < 130) return; wheelAt = performance.now(); step(Math.sign(e.deltaY || e.deltaX)); }, {passive: false});
  }
  /* a page is open and a window is asked for (words, karaoke, video, FX Studio): the page closes first, then the window comes, so they never lie on each other */
  const SIDE = ['lyWin', 'karPanel', 'pvPanel'];
  function handoff(){
    if(!on() || !root.classList.contains('orbpage') || root.classList.contains('orbhandoff')) return;
    root.classList.add('orbhandoff'); view = {type: 'home'}; renderCenter(); setTimeout(() => root.classList.remove('orbhandoff'), 560);
  }
  function closeSide(){   // FX Studio takes the place of the words / the karaoke (the simple icons stay)
    try { if(typeof ly === 'object' && ly.open && typeof closeLyrics === 'function') closeLyrics(false); } catch(e){}
    const kp = document.getElementById('karPanel'); if(kp && !kp.hidden){ const x = kp.querySelector('[data-kk=close],[data-kk=x],.kkx,.lyx'); if(x) x.click(); }
  }
  const watch = () => {
    const mid = document.getElementById('cmid'); if(!mid || mid.dataset.orbw) return; mid.dataset.orbw = 1;
    new MutationObserver(ms => { for(const m of ms) if(m.target.hidden === false && SIDE.includes(m.target.id)) handoff(); }).observe(mid, {subtree: true, attributes: true, attributeFilter: ['hidden']});
    new MutationObserver(ms => { for(const m of ms) for(const n of m.addedNodes) if(n.id === 'fxWin' || n.id === 'mashWin'){ closeSide(); handoff(); } }).observe(document.body, {childList: true});
  };
  watch(); addEventListener('load', watch);
  /* the video stands in the space; a button under it brings it to the whole screen, and back, flying */
  function pvFly(){
    const pv = document.getElementById('pvPanel'); if(!pv) return;
    const r0 = pv.getBoundingClientRect(), full = root.classList.toggle('orbpvfull'), r1 = pv.getBoundingClientRect();
    const b = pv.querySelector('#orbPvFull'); if(b) b.textContent = full ? 'Back to the space' : 'Full screen';
    if(!pv.animate || still()) return;
    pv.animate([{transformOrigin: '0 0', transform: `translate(${r0.left - r1.left}px,${r0.top - r1.top}px) scale(${r0.width / r1.width},${r0.height / r1.height}) perspective(1500px) rotateY(${full ? -12 : 0}deg)`}, {transformOrigin: '0 0', transform: 'none'}], {duration: 700, easing: 'cubic-bezier(.16,.86,.22,1)'});
  }
  function pvBtn(){
    const pv = document.getElementById('pvPanel'); if(!pv || pv.hidden){ if(root.classList.contains('orbpvfull')) root.classList.remove('orbpvfull'); return; }
    const old = pv.querySelector('#orbPvFull'); if(old) old.remove(); return;   // (no Full screen button under the previews any more)
    const b = document.createElement('button'); b.id = 'orbPvFull'; b.className = 'pill sm'; b.textContent = 'Full screen'; b.title = 'The video on the whole screen (Esc goes back)'; b.onclick = pvFly; pv.appendChild(b);
  }
  addEventListener('keydown', e => { if(e.key === 'Escape' && root.classList.contains('orbpvfull')) pvFly(); });
  function step(n){ const {list, at} = songs(); look = Math.max(-at, Math.min(list.length - 1 - at, look + n)); cardsNow(); }
  /* any other page is a pane of glass standing in the space: it leans with the mouse and can be moved by its head */
  const pane = () => document.getElementById('center');
  let px = 0, py = 0, grab = null, over = false, wasPaged = false;
  const isHandle = t => t === pane() || (!!t.closest && !!t.closest('.dhead,.rhello,.rhead') && !t.closest('button,input,select,textarea,a,.cov,[data-act],.row,.tile'));
  function paneAt(){ const el = pane(); if(el){ el.style.setProperty('--ox', px.toFixed(1) + 'px'); el.style.setProperty('--oy', py.toFixed(1) + 'px'); } }
  function lean(){
    const el = pane(); if(!el || grab || !root.classList.contains('orbpage') || still()) return;
    const ry = (over ? 3 : 10) + (sx - .5) * (over ? 1.5 : 6), rx = (over ? .5 : 2.4) + (.5 - sy) * (over ? 1 : 4);
    const l = ry.toFixed(2) + '|' + rx.toFixed(2); if(l === leanAt) return; leanAt = l;
    el.style.setProperty('--ory', ry.toFixed(2) + 'deg'); el.style.setProperty('--orx', rx.toFixed(2) + 'deg');
  }
  addEventListener('pointerdown', e => {
    const el = pane(); if(e.button || !root.classList.contains('orbpage') || !el || !el.contains(e.target) || !isHandle(e.target)) return;
    if(e.target === el){ const r = el.getBoundingClientRect(); if(e.clientX > r.right - 26) return; }   // (that is the scrollbar)
    grab = {x: e.clientX - px, y: e.clientY - py, id: e.pointerId}; root.classList.add('orbdrag'); e.preventDefault();
  });
  addEventListener('pointermove', e => {
    const el = pane(); over = !!el && el.contains(e.target);
    if(!grab) return; const w = el.clientWidth * .45, h = el.clientHeight * .45;
    px = Math.max(-w, Math.min(w, e.clientX - grab.x)); py = Math.max(-h * .6, Math.min(h, e.clientY - grab.y)); paneAt();
  }, {passive: true});
  const drop = () => { grab = null; root.classList.remove('orbdrag'); };
  addEventListener('pointerup', drop); addEventListener('pointercancel', drop);
  addEventListener('dblclick', e => { if(root.classList.contains('orbpage') && pane() && pane().contains(e.target) && isHandle(e.target)){ px = py = 0; paneAt(); } });
  function fit(){   // the cards take the room the screen gives them
    if(!stage || !world || performance.now() - (stage._fit || 0) < 400) return; stage._fit = performance.now();   // (measured a few times a second, not on every beat)
    const mid = stage.parentElement; let l = '', r = '';   // the words (or the karaoke, or the video), when open, have their own side: the cards move over
    const ly_ = ['lyWin', 'karPanel', 'pvPanel'].map(i => document.getElementById(i)).find(e => e && !e.hidden && e.parentElement === mid && getComputedStyle(e).display !== 'none');
    if(root.classList.contains('orbhome') && root.classList.contains('orbpanel')) r = Math.round(mid.clientWidth * .5) + 'px'; else
    if(root.classList.contains('orbhome') && ly_ && getComputedStyle(ly_).position !== 'fixed'){
      if(ly_.offsetLeft > mid.clientWidth * .2) r = (mid.clientWidth - ly_.offsetLeft) + 'px'; else if(ly_.offsetWidth < mid.clientWidth * .8) l = (ly_.offsetLeft + ly_.offsetWidth) + 'px';
    }
    if(stage.style.left !== l) stage.style.left = l; if(stage.style.right !== r) stage.style.right = r;
    if(!stage.clientWidth) return;
    const s = Math.max(.7, Math.min(2.4, Math.min(stage.clientWidth / 860, (stage.clientHeight - 125) / 345))).toFixed(3);
    if(world.dataset.s !== s){ world.dataset.s = s; world.style.setProperty('--s', s); }
  }

  /* ---- the name of the program, cast in glass: made from the title picture itself, in the colour of the space ---- */
  let nameImg = null, nameCv = null, nameSig = '';
  function noName(){ if(nameCv){ if(nameCv.parentNode) nameCv.parentNode.classList.remove('orbnamed'); nameCv.remove(); nameCv = null; nameSig = ''; } }
  function glassName(){
    const box = document.querySelector('.side .banner95 .logo2'); if(!box || root.dataset.brand || persona() || desk()){ noName(); return; }
    if(!nameImg){ nameImg = new Image(); nameImg.src = '/assets/title.png'; }
    if(!nameImg.complete || !nameImg.naturalWidth) return;
    const c = accent(), day = root.dataset.theme !== 'dark', s = c.join() + day;
    if(nameCv && nameCv.parentNode === box && s === nameSig) return;
    const W = 900, H = Math.round(W * nameImg.naturalHeight / nameImg.naturalWidth), P = 40;
    const make = () => { const k = document.createElement('canvas'); k.width = W + P * 2; k.height = H + P * 2; return k; };
    const mask = make(), mq = mask.getContext('2d', {willReadFrequently: true}); mq.drawImage(nameImg, P, P, W, H);
    const d = mq.getImageData(0, 0, mask.width, mask.height), a = d.data;
    for(let i = 0; i < a.length; i += 4){   // the letters only: their colour and dark edge, not the pale halo and the shadow of the picture
      const hi = Math.max(a[i], a[i + 1], a[i + 2]), lo = Math.min(a[i], a[i + 1], a[i + 2]);
      if(!(a[i + 3] > 90 && ((hi - lo) > hi * .38 && hi > 30 || a[i + 3] > 235 && hi < 55))) a[i + 3] = 0;
    }
    mq.putImageData(d, 0, 0);
    const mix = (to, k) => c.map((v, i) => Math.round(v * 255 * (1 - k) + to[i] * k)), rgb = (v, al) => `rgba(${v[0]},${v[1]},${v[2]},${al})`;
    const white = [255, 255, 255], ink = [4, 18, 34];
    const filled = (paint, cut, dx, dy) => { const k = make(), q = k.getContext('2d'); q.drawImage(mask, 0, 0); if(cut){ q.globalCompositeOperation = 'destination-out'; q.drawImage(mask, dx, dy); } q.globalCompositeOperation = 'source-in'; q.fillStyle = paint; q.fillRect(0, 0, k.width, k.height); return k; };
    if(!nameCv){ nameCv = document.createElement('canvas'); nameCv.className = 'orbName'; }
    nameCv.width = mask.width; nameCv.height = mask.height;
    const q = nameCv.getContext('2d');
    q.save(); q.shadowColor = rgb(mix(white, .15), day ? .5 : .95); q.shadowBlur = 36; q.shadowOffsetY = 6; q.drawImage(filled(rgb(mix(white, .2), .9)), 0, 0); q.restore();
    q.globalCompositeOperation = 'destination-out'; q.drawImage(mask, 0, 0); q.globalCompositeOperation = 'source-over';
    const g = q.createLinearGradient(0, P, 0, P + H);
    if(day){ g.addColorStop(0, rgb(mix(white, .35), .92)); g.addColorStop(.48, rgb(mix(ink, .2), .86)); g.addColorStop(.52, rgb(mix(ink, .45), .9)); g.addColorStop(1, rgb(mix(white, .12), .94)); }
    else { g.addColorStop(0, rgb(mix(white, .88), .95)); g.addColorStop(.48, rgb(mix(white, .42), .62)); g.addColorStop(.52, rgb(mix(ink, .2), .56)); g.addColorStop(1, rgb(mix(white, .55), .85)); }
    q.drawImage(filled(g), 0, 0);
    const shade = make(), sq = shade.getContext('2d'); sq.filter = 'grayscale(1) brightness(1.9) contrast(1.15)'; sq.drawImage(nameImg, P, P, W, H); sq.filter = 'none'; sq.globalCompositeOperation = 'destination-in'; sq.drawImage(mask, 0, 0);
    q.globalCompositeOperation = 'soft-light'; q.drawImage(shade, 0, 0);   // (the carving of the old letters stays in the glass)
    q.globalCompositeOperation = 'source-over';
    q.drawImage(filled(rgb(white, .95), true, 5, 6), 0, 0);                    // light on the upper left edges
    q.drawImage(filled(rgb(mix(white, .45), .9), true, -4, -5), 0, 0);         // a second, coloured light from below
    const wide = make(), wq = wide.getContext('2d'); for(let i = 0; i < 12; i++) wq.drawImage(mask, Math.cos(i * Math.PI / 6) * 3, Math.sin(i * Math.PI / 6) * 3);
    wq.globalCompositeOperation = 'destination-out'; wq.drawImage(mask, 0, 0); wq.globalCompositeOperation = 'source-in'; wq.fillStyle = day ? rgb(mix(ink, .55), .85) : rgb(mix(white, .7), .8); wq.fillRect(0, 0, wide.width, wide.height);
    q.drawImage(wide, 0, 0);
    q.globalCompositeOperation = 'source-atop';
    const band = q.createLinearGradient(0, 0, nameCv.width, nameCv.height * .9);
    for(const [at, al] of [[0, 0], [.2, 0], [.27, .55], [.33, 0], [.58, 0], [.62, .32], [.65, 0], [1, 0]]) band.addColorStop(at, rgb(white, al));
    q.fillStyle = band; q.fillRect(0, 0, nameCv.width, nameCv.height); q.globalCompositeOperation = 'source-over';
    nameCv.style.cssText = `left:${-P / W * 100}%;top:${-P / H * 100}%;width:${nameCv.width / W * 100}%;height:${nameCv.height / H * 100}%`;
    if(nameCv.parentNode !== box) box.appendChild(nameCv); box.classList.add('orbnamed'); nameSig = s;
  }
  function turnWidgets(){ for(const w of document.querySelectorAll('.wgt')){ const r = w.getBoundingClientRect(), left = r.left + r.width / 2 < innerWidth / 2; if(w.classList.contains('orbL') !== left) w.classList.toggle('orbL', left); if(w.classList.contains('orbR') === left) w.classList.toggle('orbR', !left); } }

  const back = document.createElement('button'); back.id = 'orbBack'; back.textContent = 'Back to the cards'; back.onclick = () => { listMode = false; sync(); };

  let p5v = '';
  const flat = () => { try { return localStorage.getItem('mm_orbflat') === '1'; } catch(e){ return false; } };   // the classic flat layout: no floating 3D space, simple motion
  if(typeof MM === 'object' && MM.section) MM.section('style', () => !/^(orbit|persona|desk)$/.test(root.dataset.style) ? '' : `      <div class="lbl" style="margin-top:12px">3D space</div>
      <label class="jopt"><input type="checkbox" data-orbflat${flat() ? '' : ' checked'}> Floating 3D space: windows at angles, depth and cards (off = the classic flat layout with simple motion, same look)</label>`);
  document.addEventListener('change', e => { if(e.target.dataset && e.target.dataset.orbflat !== undefined){ try { localStorage.setItem('mm_orbflat', e.target.checked ? '0' : '1'); } catch(err){} sync(); } });
  let rsz = 0; addEventListener('resize', () => { if(rsz) return; rsz = requestAnimationFrame(() => { rsz = 0; if(!on()) return; nameSig = ''; sync(); turnWidgets(); glassName(); fit(); }); });   // (the glass name is drawn again, the cards fit again)
  const P5 = k => { try { return localStorage.getItem('mm_p5' + k); } catch(e){ return null; } };
  if(typeof MM === 'object' && MM.section) MM.section('style', () => root.dataset.style !== 'persona' ? '' : `      <div class="lbl" style="margin-top:12px">Pointy Style motion</div>
      <label class="jopt"><input type="checkbox" data-p5="page"${P5('page') !== '0' ? ' checked' : ''}> Every new page tilts towards you and slams down</label>
      <label class="jopt"><input type="checkbox" data-p5="rows"${P5('rows') !== '0' ? ' checked' : ''}> Songs and lists fly in one by one</label>`);
  document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.p5; if(k){ try { localStorage.setItem('mm_p5' + k, e.target.checked ? '1' : '0'); } catch(err){} sync(); } });
  /* what the windows are made of: glass, or the look of an older style */
  const MATS = [['glass', 'Liquid glass'], ['frost', 'Frosted glass'], ['solid', 'Solid panels'], ['neon', 'Neon outline'], ['square', 'Square, like Windows']];
  const matNow = () => { try { const m = localStorage.getItem('mm_orbmat'); return MATS.some(x => x[0] === m) ? m : 'glass'; } catch(e){ return 'glass'; } };
  function applyMat(){ const m = matNow(), want = on() && !persona() && !desk() && m !== 'glass' ? m : ''; if((root.dataset.orbmat || '') !== want){ if(want) root.dataset.orbmat = want; else delete root.dataset.orbmat; } }
  if(typeof MM === 'object' && MM.section) MM.section('style', () => root.dataset.style !== 'orbit' ? '' : `      <div class="lbl" style="margin-top:12px">Windows are made of</div>
      <div class="opts">${MATS.map(([k, n]) => `<label class="jopt"><input type="radio" name="orbmat" data-orbmat="${k}"${matNow() === k ? ' checked' : ''}> ${n}</label>`).join('')}</div>`);
  document.addEventListener('change', e => { if(e.target.dataset && e.target.dataset.orbmat){ try { localStorage.setItem('mm_orbmat', e.target.dataset.orbmat); } catch(err){} applyMat(); } });
  /* ---- Sky Desk: a real monitor body (bezel, chin with logo and power light, 3D neck and foot) behind each screen; the player is a sound card ---- */
  const MONS = [['.side', 'l'], ['#center', 'c'], ['.queue', 'r'], ['#lyWin', 'y'], ['#fxWin', 'x'], ['#pvPanel', 'v']], frames = {};
  const LIT = () => { try { return localStorage.getItem('mm_dklight') !== '0'; } catch(e){ return true; } };
  if(typeof MM === 'object' && MM.section) MM.section('style', () => root.dataset.style !== 'desk' ? '' : `      <div class="lbl" style="margin-top:12px">Sky Desk</div>
      <label class="jopt"><input type="checkbox" data-dklight${LIT() ? ' checked' : ''}> 3D light: light falls from the sky onto the monitors and the sound card, with shadows and shine in your colour</label>`);
  document.addEventListener('change', e => { if(e.target.dataset && e.target.dataset.dklight !== undefined){ try { localStorage.setItem('mm_dklight', e.target.checked ? '1' : '0'); } catch(err){} deskFrames(); } });
  const FRONT = '<div class="dkio"><i class="dkjack"><b>IN 1</b></i><i class="dkgain" style="--g:.62"><b>GAIN</b></i><i class="dkjack"><b>IN 2</b></i><i class="dkgain" style="--g:.4"><b>GAIN</b></i><i class="dk48"><b>48V</b></i></div><div class="dkkeys"></div><div class="dkout"><i class="dkmeter">' + '<u></u>'.repeat(10) + '</i><i class="dkphone"><b>PHONES</b></i><span class="dkvol" title="Volume: drag the fader, or turn the mouse wheel. The long mark is 100 % (double-click), after it the sound gets louder than normal"><i></i><b>VOLUME</b></span></div>';
  const MOVED = ['nowLyrics', 'plBtns', 'quick'];
  function cardFront(want){   // the song buttons (lyrics, speed, MP3, blend, smart shuffle ...) become the keys on the front of the sound card
    const pl = document.querySelector('.player'); if(!pl) return;
    let fr = pl.querySelector(':scope > .dkfront');
    if(want && !fr){ fr = document.createElement('div'); fr.className = 'dkfront'; fr.innerHTML = FRONT; pl.appendChild(fr); }
    if(want){ const k = fr.querySelector('.dkkeys'); MOVED.forEach(id => { const el = document.getElementById(id); if(el && el.parentNode !== k) k.appendChild(el); }); cardLive(fr); return; }
    if(!fr) return;
    const acts = pl.querySelector('.pl-acts'), heart = document.getElementById('nowHeart'), more = document.getElementById('nowMore');
    if(acts){ ['nowLyrics', 'plBtns'].forEach(id => { const el = document.getElementById(id); if(el) acts.insertBefore(el, heart && heart.parentNode === acts ? heart : acts.firstChild); }); const q = document.getElementById('quick'); if(q) acts.insertBefore(q, more && more.parentNode === acts ? more : null); }
    fr.remove();
  }
  document.addEventListener('click', e => { if(e.target.closest && e.target.closest('.dklm') && typeof lmEnter === 'function') lmEnter(); });
  function cardLive(fr){   // the level meter follows the music, the big knob shows the volume
    const v = document.getElementById('vol'), kn = fr.querySelector('.dkvol'); if(v && kn) kn.style.setProperty('--v', (volPos(+v.value) / 150).toFixed(3));
    let lv = 0; try { const a = typeof freqLevels === 'function' ? freqLevels(8) : null; if(a && !audio.paused) lv = Math.min(1, (a[1] + a[2] + a[3]) / 230); } catch(e){}
    const n = Math.round(lv * 10); fr.querySelectorAll('.dkmeter u').forEach((u, i) => { const on = i < n; if(u.classList.contains('on') !== on) u.classList.toggle('on', on); });
  }
  function setVol(n){ const v = document.getElementById('vol'); if(!v) return; v.value = Math.round(Math.max(0, Math.min(200, n))); v.dispatchEvent(new Event('input', {bubbles: true})); v.dispatchEvent(new Event('change', {bubbles: true})); }
  addEventListener('dblclick', e => { const kn = e.target.closest && e.target.closest('.dkvol'); if(kn){ setVol(100); volTip(kn, 100); } });
  addEventListener('wheel', e => { const kn = e.target.closest && e.target.closest('.dkvol'); if(!kn) return; e.preventDefault(); const v = volStep(+document.getElementById('vol').value, e.deltaY < 0 ? 2 : -2); setVol(v); volTip(kn, v); }, {passive: false});
  addEventListener('pointerdown', e => { const kn = e.target.closest && e.target.closest('.dkvol'); if(!kn || e.button !== 0) return; e.preventDefault(); e.stopPropagation();   // the fader goes where the pointer is
    const go = ev => { const r = kn.getBoundingClientRect(), n = Math.round(volOf(Math.max(0, Math.min(150, (ev.clientX - r.left - 6) / Math.max(1, r.width - 12) * 150)))), v = n > 95 && n < 110 ? 100 : n; setVol(v); volTip(kn, v); }, up = () => { removeEventListener('pointermove', go); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); }; go(e); addEventListener('pointermove', go); addEventListener('pointerup', up); addEventListener('pointercancel', up); }, true);
  const MERGE = () => { try { return localStorage.getItem('mm_dkmerge') !== '0'; } catch(e){ return true; } };
  if(typeof MM === 'object' && MM.section) MM.section('style', () => root.dataset.style !== 'desk' ? '' : `      <label class="jopt"><input type="checkbox" data-dkmerge${MERGE() ? ' checked' : ''}> Windows and widgets that touch become one monitor</label>`);
  document.addEventListener('change', e => { if(e.target.dataset && e.target.dataset.dkmerge !== undefined){ try { localStorage.setItem('mm_dkmerge', e.target.checked ? '1' : '0'); } catch(err){} deskFrames(); } });
  const GAP = 12;   // (only windows really touching: the monitors stand about 24 px apart)
  function touch(a, b){ const ov = (a1, a2, b1, b2) => Math.min(a2, b2) - Math.max(a1, b1);
    const h = ov(a.top, a.bottom, b.top, b.bottom) > Math.min(a.height, b.height) * .4, v = ov(a.left, a.right, b.left, b.right) > Math.min(a.width, b.width) * .4;
    const gx = Math.max(a.left, b.left) - Math.min(a.right, b.right), gy = Math.max(a.top, b.top) - Math.min(a.bottom, b.bottom);   // (edge to edge only: a widget floating over a window is not part of it)
    const col = ov(a.left, a.right, b.left, b.right) > Math.max(a.width, b.width) * .75;   // (same column, about the same width: a widget docked on the queue)
    return (h && gx > -8 && gx < GAP) || (v && gy > -8 && gy < GAP) || (col && gy < GAP); }
  let dkRaf = 0, dkHot = 0, dkLast = 0;   // (dkHot: until when the frames follow at full speed; at rest 25 times a second is enough for the slow floating: it was 15 % of a core)
  { const hot = () => { dkHot = performance.now() + 1100; }; ['pointerdown', 'pointerup', 'click', 'keydown', 'transitionrun', 'animationstart'].forEach(n => document.addEventListener(n, hot, {capture: true, passive: true})); addEventListener('resize', hot); document.addEventListener('pointermove', e => { if(e.buttons) hot(); }, {capture: true, passive: true}); }
  function deskFrames(){
    const want = on() && desk() && !root.classList.contains('lite');
    root.classList.toggle('dklight', want && LIT());
    cardFront(want && !root.classList.contains('mini'));
    const els = [];
    if(want){ for(const [sel, k] of MONS){ const el = document.querySelector(sel); if(el && el.offsetWidth) els.push({el, k}); }
      document.querySelectorAll('.wgt').forEach((el, n) => { if(el.offsetWidth && el.offsetHeight) els.push({el, k: 'w' + n}); }); }
    // which ones touch: they share one monitor
    const grp = els.map((_, n) => n), top = n => grp[n] === n ? n : (grp[n] = top(grp[n]));
    if(els.length && MERGE()){ const R = els.map(x => x.el.getBoundingClientRect()); for(let a = 0; a < els.length; a++) for(let b = a + 1; b < els.length; b++) if(touch(R[a], R[b])) grp[top(b)] = top(a); }
    const groups = {}; els.forEach((x, n) => (groups[top(n)] = groups[top(n)] || []).push(x));
    const seen = new Set();
    for(const g of Object.values(groups)){
      const key = g.map(x => x.k).join('+'); seen.add(key);
      g.forEach(x => x.el.classList.toggle('dkjoin', g.length > 1));
      let fr = frames[key];
      if(!fr){ fr = frames[key] = document.createElement('div'); fr.innerHTML = '<i class="dkb"></i><i class="dkscr"></i><i class="dkneck"><s></s></i><i class="dkbase"></i><i class="dklogo">MsCH</i><i class="dkled"></i><i class="dksheen"></i>'; document.body.insertBefore(fr, document.body.firstChild); }
      fr.className = 'dkmon ' + (g.length > 1 ? 'dkg' : 'dk' + (g[0].k[0] === 'w' ? 'w' : g[0].k)) + (g.some(x => x.k === 'c') ? ' dkhasc' : '');
      const P = 11, B = g.every(x => x.k[0] === 'w') ? 20 : 30, cen = g.find(x => x.k === 'c');
      let sig, st;
      if(g.length === 1){ const el = g[0].el; let x = 0, y = 0, e = el; while(e){ x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent; }
        const cs = getComputedStyle(el), o = cs.transformOrigin.split(' ').map(parseFloat);
        sig = [x, y, el.offsetWidth, el.offsetHeight, cs.transform, cs.translate, cs.transformOrigin, B].join('|');
        st = {left: x - P + 'px', top: y - P + 'px', width: el.offsetWidth + P * 2 + 'px', height: el.offsetHeight + P + B + 'px', transform: cs.transform === 'none' ? '' : cs.transform, translate: cs.translate === 'none' ? '' : cs.translate, transformOrigin: (o[0] + P) + 'px ' + (o[1] + P) + 'px'};
      } else { const zz = parseFloat(root.style.zoom) || 1, R = g.map(x => { const q = x.el.getBoundingClientRect(); return {left: q.left / zz, top: q.top / zz, right: q.right / zz, bottom: q.bottom / zz}; }), l = Math.min(...R.map(r => r.left)), t = Math.min(...R.map(r => r.top)), r = Math.max(...R.map(r => r.right)), b = Math.max(...R.map(r => r.bottom));
        sig = [l, t, r, b].map(Math.round).join('|');
        st = {left: l - P + 'px', top: t - P + 'px', width: r - l + P * 2 + 'px', height: b - t + P + B + 'px', transform: '', translate: '', transformOrigin: ''}; }
      const fl = parseFloat(st.left), ft = parseFloat(st.top);
      if(cen){ const zc = parseFloat(root.style.zoom) || 1, cq = cen.el.getBoundingClientRect(), cr = {left: cq.left / zc, top: cq.top / zc, width: cq.width / zc, height: cq.height / zc, bottom: cq.bottom / zc}, sc = fr.querySelector('.dkscr');   // the screen of the main monitor is drawn here, so the equalizer can play inside it
        const s2 = g.length === 1 ? {left: P + 'px', top: P + 'px', width: cen.el.offsetWidth + 'px', height: cen.el.offsetHeight + 'px'} : {left: cr.left - fl + 'px', top: cr.top - ft + 'px', width: cr.width + 'px', height: cr.height + 'px'};
        Object.assign(sc.style, s2);
        const bv = document.getElementById('bigviz'), mid = bv && bv.parentNode;
        if(bv && mid){ const mr = mid.getBoundingClientRect(); Object.assign(bv.style, {left: cen.el.offsetLeft + 'px', width: cen.el.offsetWidth + 'px', right: 'auto', bottom: Math.max(0, mr.bottom / zc - cr.bottom) + 'px', borderRadius: '6px'}); } }
      if(fr.dataset.sig === sig) continue; fr.dataset.sig = sig;
      Object.assign(fr.style, st);
    }
    for(const k of Object.keys(frames)) if(!seen.has(k)){ frames[k].remove(); delete frames[k]; }
    if(!want){ document.querySelectorAll('.dkjoin').forEach(e => e.classList.remove('dkjoin')); const bv = document.getElementById('bigviz'); if(bv && bv.style.borderRadius) ['left', 'width', 'right', 'bottom', 'borderRadius'].forEach(p => bv.style[p] = ''); }
  }
  function sync(){
    const active = on(), PS = active && persona(), P = active && (persona() || flat() || desk()), home = active && !P && view.type === 'home' && !listMode;
    root.classList.toggle('orbitlive', active); root.classList.toggle('orbhome', home); root.classList.toggle('orbpage', active && !home && !P); root.classList.toggle('p5live', PS); root.classList.toggle('orbflat', active && flat());
    applyMat();
    if(P && stage){ stage.remove(); stage = world = null; cards.clear(); }
    root.classList.toggle('p5nopage', P5('page') === '0'); root.classList.toggle('p5norow', P5('rows') === '0');
    if(PS && !flat() && pane() && pane().animate && !still() && P5('page') !== '0'){   // every new page tilts towards you by about 25 degrees, then slams down
      const vs = view.type + '|' + (view.id || view.key || view.title || '');
      if(vs !== p5v){ p5v = vs; pane().animate([{transform: 'perspective(1700px) translateY(-16%) rotateX(-58deg) scale(.88)', opacity: 0, offset: 0}, {transform: 'perspective(1700px) rotateX(25deg) scale(1.03)', opacity: 1, offset: .55}, {transform: 'perspective(1700px) rotateX(-5deg) translateY(1.2%)', offset: .78}], {duration: 1000, easing: 'cubic-bezier(.2,.8,.25,1)'}); }
    } else if(!PS) p5v = '';
    if(!active || home){ drop(); over = false; }
    if(active && !timer) timer = setInterval(() => { if(root.classList.contains('lfcovered')) return; if(++beats % 2 && typeof __atRest === 'function' && __atRest()) return;   // (at rest: every second step)
      if(!document.hidden){ draw(); lean(); if(typeof __floatStep === 'function') __floatStep(); if(desk()) deskFrames(); { const w = document.getElementById('fxWin'), f = !!w && w.classList.contains('open'); if(f !== root.classList.contains('orbfx')) root.classList.toggle('orbfx', f);
          if(f){ const c = document.getElementById('cmid'), r = c && c.getBoundingClientRect(); if(r && r.width > 300 && !w.dataset.moved){ w.style.left = (r.left + r.width * .75) + 'px'; w.style.top = (r.top + r.height / 2) + 'px'; w.style.width = Math.round(r.width * .5) + 'px'; w.style.maxHeight = Math.round(r.height) + 'px'; } }
          if(persona()){ const v = ['title', 'desk', 'btn'].map(k => (root.style.getPropertyValue('--cc-' + k) || '').trim()).find(s => /^#[0-9a-f]{6}$/i.test(s)) || '#e60012'; if(root.style.getPropertyValue('--p5') !== v) root.style.setProperty('--p5', v); } } if(++tick % 20 === 1){ pvBtn(); glassName(); turnWidgets(); } } if(stage && (root.classList.contains('orbhome') || root.classList.contains('orbpage'))){ fit(); const s = (cur && cur.id) + '|' + qi + '|' + queue.length + '|' + (rec.tracks || []).length; if(s !== sig){ sig = s; cardsNow(); } } }, 33);
    if(!active || !desk()) deskFrames();
    if(active && desk() && !dkRaf){ const loop = () => { if(!(on() && desk())){ dkRaf = 0; return; } const n = performance.now(); if(!document.hidden && (n < dkHot || n - dkLast >= 39)){ dkLast = n; deskFrames(); } dkRaf = requestAnimationFrame(loop); }; dkRaf = requestAnimationFrame(loop); }   // (the monitor bodies follow their windows every frame, not every 33 ms: no lag behind a moving window)
    if(!active){ noName(); if(timer){ clearInterval(timer); timer = 0; } if(canvas){ const lose = gl.getExtension('WEBGL_lose_context'); canvas.remove(); if(lose) lose.loseContext(); canvas = gl = u = null; } if(stage){ stage.remove(); stage = world = null; cards.clear(); } back.remove(); return; }
    if(active && !P && !stage){ build(); sig = ''; if(stage){ cardsNow(); fit(); } }
    const paged = active && !home && !P;
    if(paged && !wasPaged && pane() && pane().animate && !still()) pane().animate([{transform: 'perspective(1700px) translate(-62%,2%) rotateY(-52deg) rotateX(4deg) scale(.82)', opacity: 0, offset: 0}], {duration: 900, easing: 'cubic-bezier(.16,.86,.22,1)'});
    wasPaged = paged;
    if(active && view.type === 'home' && listMode){ if(!back.isConnected) document.body.appendChild(back); } else back.remove();
    if(view.type !== 'home') listMode = false;
  }
  /* Settings, Jam and Taste open like a playlist: the cards (or the page) slide aside and the glass panel stands in the space, leaning */
  const panelSync = () => { if(document.hidden) return; const fw = document.getElementById('fxWin'), fo = !!fw && fw.classList.contains('open'), sp = ['setPanel', 'jamPanel', 'tastePanel'].some(i => { const e = document.getElementById(i); return e && !e.hidden && getComputedStyle(e).display !== 'none'; }); const op = on() && !flat() && !desk() && (sp || fo), was = root.classList.contains('orbpanel'); if(op){ const cm = document.getElementById('cmid'), cr = cm && cm.getBoundingClientRect(); if(cr && cr.width > 200){ const sv = {'--sd-l': Math.round(cr.left + cr.width * .5) + 'px', '--sd-t': Math.round(cr.top) + 'px', '--sd-w': Math.round(cr.width * .5) + 'px', '--sd-h': Math.round(cr.height) + 'px'}; for(const q in sv) if(root.style.getPropertyValue(q) !== sv[q]) root.style.setProperty(q, sv[q]); } } if(op && !was && sp && typeof view === 'object' && view.type !== 'home' && !persona()){ view = {type: 'home'}; try { renderCenter(); } catch(e){} } if(op !== was){ root.classList.toggle('orbpanel', op); if(!op && sp && (typeof winPos === 'object')){ Object.keys(winPos).forEach(k => { if(/^#(setPanel|jamPanel|tastePanel) /.test(k)) delete winPos[k]; }); document.querySelectorAll('#setPanel .jbox,#jamPanel .jbox,#tastePanel .jbox').forEach(b => { b.style.removeProperty('translate'); delete b.dataset.wsig; }); try { localStorage.setItem('mm_winpos', JSON.stringify(winPos)); } catch(e){} root.classList.add('orbland'); setTimeout(() => root.classList.remove('orbland'), 1000); } } };
  setInterval(panelSync, 120);   // (the panels are also watched, so the leaning pose is set before the first frame: it never shows flat first)
  ['setPanel', 'jamPanel', 'tastePanel'].forEach(i => { const e = document.getElementById(i); if(e) new MutationObserver(panelSync).observe(e, {attributes: true, attributeFilter: ['hidden', 'style', 'class']}); });  addEventListener('pointermove', e => { mx = e.clientX / innerWidth; my = e.clientY / innerHeight; }, {passive: true});
  addEventListener('pointerdown', e => { const x = e.target.closest && e.target.closest('#setPanel .jx'); if(x && e.button === 0 && typeof settingsClose === 'function'){ e.preventDefault(); settingsClose(); const eat = c => { c.stopPropagation(); c.preventDefault(); }; addEventListener('click', eat, true); setTimeout(() => removeEventListener('click', eat, true), 400); } }, true);   // (the × works at once, even if the page behind redraws the panel between press and release)
  new MutationObserver(sync).observe(root, {attributes: true, attributeFilter: ['data-style']});
  const center = document.getElementById('center'); if(center) new MutationObserver(sync).observe(center, {childList: true});
  MM.on('trackstart', () => setTimeout(cardsNow, 60));
  setTimeout(sync, 0);
})();
