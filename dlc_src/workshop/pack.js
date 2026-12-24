/* Workshop Styles: Flap Board.
   The add-on stands on its own (it does not need More styles). How it works:
   - DEF      the settings of each style. Kept in localStorage (mm_ws_<style>), shown under the gear by MM.section('style'),
              written to <html> as data-ws-<setting>, where pack.css reads them.
   - palette  every colour is worked out here once per change from your colour, by INK (index.html): surfaces are tints and shades of it, and
              every pair that lies on another is checked, writing 4.5:1, icons and edges 3:1. It goes into <style id="wsVars">.
              A part you coloured by hand in Color Studio keeps that colour; "Surfaces: my colours" takes the whole set.
   - scene    the picture behind the windows, one shader per style. Heavy mode moves it (30 pictures a second at the most, slowed by the
              governor of More styles); without it the same picture is drawn once and stands still. It can never be lighter (or, in the light
              look, darker) than what the writing on top of it allows: safe() in the shader.
   No files, no fonts, nothing is fetched. */
(() => {
  const I = window.INK; if(!I){ console.warn('Workshop Styles need a newer app (INK is missing)'); return; }
  const root = document.documentElement, $$ = s => document.querySelector(s), has = (...c) => c.some(x => root.classList.contains(x));
  const NAMES = {flap: 'Flap Board'}, MINE = Object.keys(NAMES);
  MINE.forEach(k => { if(!STYLES.some(s => s.k === k)) STYLES.push({k, n: NAMES[k]}); });
  const st = () => root.dataset.style || '', on = () => MINE.includes(st());

  /* ---------- settings ---------- */
  const SURF = ['base', 'Surfaces', [['tint', 'Tinted with your colour'], ['bw', 'Black and white'], ['mine', 'My Color Studio colours']], 'tint'];
  const MOVE = n => ['move', 'Movement', [['still', 'None'], ['short', n]], ''];
  const DEF = {
    flap: [
      ['title', 'Song title on flaps', [['l', 'Large'], ['m', 'Medium'], ['s', 'Small'], ['no', 'No, plain text']], 'm'],
      ['head', 'Headings on flaps', [['yes', 'Yes'], ['no', 'No, plain text']], 'yes'],
      ['font', 'Lettering', [['din', 'Road sign'], ['grot', 'Timetable'], ['mono', 'Typewriter']], 'din'],
      ['rows', 'Lines of the board', [['tight', 'Low'], ['mid', 'Normal'], ['tall', 'High']], 'mid'],
      ['wall', 'Behind the windows', [['wall', 'Wall of turning flaps'], ['calm', 'Wall, only the music moves it'], ['none', 'Plain']], 'wall'],
      SURF, MOVE('Flaps turn over')]};
  const read = s => { try { return JSON.parse(localStorage.getItem('mm_ws_' + s)) || {}; } catch(e){ return {}; } };
  /* movement and heavy mode are off for someone who has just installed the app, on for everybody else (decided once) */
  const NEWK = 'mm_ws_new', fresh = () => { try { const v = localStorage.getItem(NEWK); if(v) return v === '1'; if(!data || !data.settings) return true; const n = !((data.history || []).length || (data.playlists || []).length); localStorage.setItem(NEWK, n ? '1' : '0'); return n; } catch(e){ return true; } };
  const get = (s, k) => { const d = DEF[s].find(x => x[0] === k), v = read(s)[k]; return d[2].some(o => o[0] === v) ? v : d[3] || (fresh() ? 'still' : 'short'); };
  const put = (s, k, v) => { try { localStorage.setItem('mm_ws_' + s, JSON.stringify({...read(s), [k]: v})); } catch(e){} };

  /* heavy mode: the same place (mm_heavy) and the same switches as in the other styles */
  const HEAVY = {
    flap: {dim: 0, what: 'a wall of flaps that really turn behind the windows', parts: [['drift', 'Waves of turning flaps'], ['music', 'The music on the flaps'], ['relief', 'Flaps lift under the mouse'], ['beat', 'Move with the beat'], ['click', 'Flaps turn round where you click']]}};
  const HKEY = 'mm_heavy', hread = () => { try { return JSON.parse(localStorage.getItem(HKEY) || '{}') || {}; } catch(e){ return {}; } }, hsave = c => { const a = hread(), k = st(); a[k] = {...(a[k] || {}), ...c}; try { localStorage.setItem(HKEY, JSON.stringify(a)); } catch(e){} };
  let H = {on: false, p: {}, dim: 0, fine: true};   // read once per change, not per picture
  function heavy(){ const s = st(), h = HEAVY[s], c = hread()[s] || {}; if(!h) return H = {on: false, p: {}, dim: 0, fine: true}; let light = false; try { light = localStorage.getItem('mm_water') === 'light'; } catch(e){}
    return H = {on: c.on === undefined ? !fresh() : !!c.on, p: Object.fromEntries(h.parts.map(([k]) => [k, (c.p || {})[k] === undefined ? true : !!c.p[k]])), dim: (c.dim === undefined ? h.dim : +c.dim || 0) / 100, fine: !light}; }

  MM.section('style', () => { const s = st(); if(!DEF[s]) return ''; heavy(); const h = HEAVY[s];
    return `      <div class="lbl" style="margin-top:12px">${NAMES[s]}</div>` + DEF[s].map(([k, n, o]) => `<div class="vrow"><span>${n}</span><select data-wsset="${k}">${o.map(([v, t]) => `<option value="${v}"${get(s, k) === v ? ' selected' : ''}>${t}</option>`).join('')}</select></div>`).join('') +
      `<div class="fadd"><button class="pill sm" data-wsreset>Back to the usual settings</button></div>
      <div class="lbl" style="margin-top:12px">Heavy mode</div>
      <label class="jopt"><input type="checkbox" data-wsheavy${H.on ? ' checked' : ''}> Heavy mode: ${h.what}</label>
      <p class="hint">Heavy mode moves all the time and is work for the graphics card. It slows down by itself when the computer is busy. Switched off, the same picture stands still.</p>` +
      (!H.on ? '' : h.parts.map(([p, n]) => `      <label class="jopt"><input type="checkbox" data-wspart="${p}"${H.p[p] ? ' checked' : ''}> ${n}</label>`).join('\n')) +
      `\n      <div class="vrow"><span>Background darkness</span><input type="range" min="0" max="90" step="2" value="${Math.round(H.dim * 100)}" data-wsdim aria-label="Background darkness"></div>
      <div class="vrow"><span>Sharpness</span><select data-wsfine>${[['', 'Full (sharp)'], ['light', 'Lighter (softer, less work)']].map(([v, n]) => `<option value="${v}"${(H.fine ? '' : 'light') === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>`; });
  document.addEventListener('change', e => { const d = e.target.dataset; if(!d || !DEF[st()]) return;
    if(d.wsset){ put(st(), d.wsset, e.target.value); sync(true); }
    else if(d.wsheavy !== undefined){ hsave({on: e.target.checked}); sync(true); renderSettings(); }
    else if(d.wspart){ hsave({p: {...((hread()[st()] || {}).p || {}), [d.wspart]: e.target.checked}}); sync(true); }
    else if(d.wsfine !== undefined){ try { localStorage.setItem('mm_water', e.target.value); } catch(err){} sync(true); } });
  document.addEventListener('input', e => { if(e.target.dataset && e.target.dataset.wsdim !== undefined && DEF[st()]){ hsave({dim: +e.target.value}); heavy(); scene.draw(); } });
  document.addEventListener('click', e => { if(e.target.closest && e.target.closest('[data-wsreset]') && DEF[st()]){ try { localStorage.removeItem('mm_ws_' + st()); } catch(err){} sync(true); renderSettings(); } });

  /* ---------- colours ---------- */
  const HEX = /^#[0-9a-f]{6}$/i, own = p => { const v = root.style.getPropertyValue('--cc-' + p).trim(); return HEX.test(v) ? v : ''; };
  const LOOK = {   // lightness and the most colour of [window, list, desk, block, writing]
    flap: {dark: [[.215, .022], [.165, .018], [.175, .03], [.3, .055], [.965, .008]], light: [[.93, .014], [.985, .005], [.875, .03], [.985, .006], [.2, .02]]}};
  const DACC = {flap: '#f2b705'};
  /* a filled button: your colour, moved only as far as its writing needs it */
  const pair = c => { const w = I.con('#ffffff', c) >= 3 || I.con('#ffffff', c) >= I.con('#101014', c), i = w ? '#ffffff' : '#101014'; return [I.fit(c, i, 4.6), i]; };
  function palette(s, dk){
    const dark = dk === undefined ? root.dataset.theme === 'dark' : dk, b = LOOK[s][dark ? 'dark' : 'light'], base = get(s, 'base'), mine = base === 'mine', acc = own('title') || DACC[s];
    const pick = (p, i) => { const v = own(p); return v && (mine || root.classList.contains('cchand-' + p)) ? v : I.tone(acc, b[i][0], base === 'bw' ? 0 : b[i][1]); };
    const panel = pick('face', 0), well = pick('field', 1), desk = pick('desk', 2), block = I.tone(acc, b[3][0], base === 'bw' ? .02 : b[3][1]), night = I.lum(desk) < .18;
    const ink = I.fit(pick('text', 4), [panel, well], 9), soft = (i, bg) => I.fit(I.mix(i, [].concat(bg)[0], .3), bg, 4.9);
    const v = {panel, ink, ink2: soft(ink, [panel, well]), well, wink: I.fit(ink, well, 9), desk, block, blockink: I.fit(ink, block, 7), edge: I.fit(I.mix(ink, panel, .62), [panel, well], 3.1), line: I.mix(panel, ink, .16)};
    v.wink2 = soft(v.wink, well); v.block2 = soft(v.blockink, block);
    /* the desk: the writing on it is fixed first, then the picture may be as light (light look: as dark) as that writing can bear */
    v.dink = I.fit(ink, desk, 9); v.dink2 = soft(v.dink, desk); v.dink2 = I.fit(I.mix(v.dink, desk, .14), desk, 9);
    const L = I.lum(v.dink2), lim = night ? (L + .05) / 4.9 - .05 : Math.min(.93, (L + .05) * 4.9 - .05), far = I.hex([1, 1, 1].map(() => 255 * (lim <= .0031308 ? lim * 12.92 : 1.055 * lim ** (1 / 2.4) - .055)));
    v.dinkfar = far; v.accD = I.fit(acc, [desk, far], 4.5);
    [v.acc, v.onacc] = pair(acc); v.accT = I.fit(acc, [panel, well], 4.6); v.accI = I.fit(acc, [panel, well], 3.1); v.accB = I.fit(acc, block, 4.6); v.accE = I.fit(v.acc, [panel, well], 3.1);   // accT writing, accI icons, accB on a block, accE the edge of a filled button
    const key = pick2('btn'), bar = pick2('task'); function pick2(p){ const q = own(p); return q && (mine || root.classList.contains('cchand-' + p)) ? q : ''; }
    if(key){ v.key = key; v.kink = I.fit(ink, key, 4.6); } if(bar){ v.bar = bar; v.barink = I.fit(ink, bar, 7); }
    const K = base === 'bw' ? .03 : .4;
    return {v, night, lim, t: (night ? [[.13, .025], [.205, .035], [.27, .06], [.5, .21]] : [[.84, .025], [.95, .01], [.91, .03], [.78, .13]]).map(([l, c]) => I.tone(acc, l, Math.min(c, K)))};
  }

  /* ---------- the picture behind the windows ---------- */
  const VS = 'attribute vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }';
  const HEAD = `precision highp float;
  uniform vec2 size, mouse; uniform float scale, t, beat, day, dim, lim, pic, E[16]; uniform vec3 T0, T1, T2, T3; uniform vec4 G[4], O;
  float h(float n){ return fract(sin(n * 91.17) * 43758.55); }
  vec2 where(){ return vec2(gl_FragCoord.x, size.y * scale - gl_FragCoord.y) / scale; }
  float aa(float d){ return clamp(d * scale + .5, 0., 1.); }
  float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); float a = h(i.x + i.y * 57.), b = h(i.x + 1. + i.y * 57.), c = h(i.x + (i.y + 1.) * 57.), d = h(i.x + 1. + (i.y + 1.) * 57.); return mix(mix(a, b, f.x), mix(c, d, f.x), f.y); }
  vec4 safe(vec3 c){   // whatever was drawn: writing on top of it can be read
    vec3 l = pow(clamp(c, 0., 1.), vec3(2.2)) * (1. - dim * (day > .5 ? 0. : .85)); if(day > .5) l = mix(l, vec3(dot(l, vec3(.2126, .7152, .0722))) * vec3(.8), dim * .6);
    float L = dot(l, vec3(.2126, .7152, .0722)); if(day < .5) l *= min(1., lim / max(L, 1e-4)); else if(L < lim) l = mix(l, vec3(1.), (lim - L) / (1. - L));
    return vec4(pow(l, vec3(1. / 2.2)), 1.); }
  `;
  const FS = {
    /* a wall of split flaps: each cell has a hinge across the middle; the upper half falls, and shows the next colour. O: waves, music, mouse */
    flap: HEAD + `
    vec3 side(vec2 id, float n, float ho){ float a = n2(id * vec2(.17, .23) + n * 3.7), b = h(id.x * 3.1 + id.y * 17.3 + n * 7.7); vec3 c = mix(T1, T2, smoothstep(.35, .75, a)); if(b > .972) c = mix(T2, T3, .75); return mix(c, T3, ho); }
    void main(){
      vec2 P = where(), C = vec2(74., 52.) * max(.8, size.y / 1100.), g = P / C, id = floor(g), f = fract(g), mid = (id + .5) * C; vec2 nI = size / C;
      float ph = O.x > .5 ? dot(id, vec2(.031, .047)) - t * .055 + h(id.x * 7.3 + id.y * 3.9) * .05 + n2(id * .11) * .5 : .5, n = floor(ph), p = 1. - clamp(fract(ph) / .045, 0., 1.);   // (a front of turning flaps goes over the wall every eighteen seconds)
      float a0 = 0., a1 = 0.;
      if(O.y > .5){ float band = floor(clamp((id.x + .5) / nI.x, 0., .999) * 16.), lv = 0.; for(int i = 0; i < 16; i++) if(float(i) == band) lv = E[i]; lv *= nI.y * .8; float up = floor(nI.y) - id.y; a1 = clamp(lv - up, 0., 1.); }
      if(O.z > .5){ vec2 m = (mid - mouse) / (size.y * .13); a1 = max(a1, .3 * exp(-dot(m, m))); }
      for(int i = 0; i < 4; i++){ vec4 r = G[i]; if(r.w <= 0.) continue; float d = length(mid - r.xy); a1 = max(a1, smoothstep(0., 50., r.z - d) * smoothstep(-170., -60., d - r.z) * step(d, 430.)); }
      vec3 was = side(id, n + 1., 0.), now = side(id, n, 0.); float q = p; if(a1 > 0.){ was = p < .5 ? now : was; now = T3; q = a1; } else q = 1. - p;   // from \`was\` to \`now\`, q = how far the flap has fallen
      float y = f.y * 2. - 1., an = q * 3.14159, k = cos(an); vec3 c; float sh = 1.;
      if(y < 0.){ if(k > 0. && y > -k){ c = was; sh = mix(.45, 1., k); } else { c = now; sh = mix(1., .72, step(0., k) * (1. - q) ); } }
      else { if(k < 0. && y < -k){ c = now; sh = mix(1.35, 1., -k); } else { c = was; sh = 1. - .28 * smoothstep(0., .5, q) * step(q, .995); } if(q > .995) c = now; }
      vec2 e = (abs(f - .5) - .5) * C; float rim = -max(e.x, e.y) - 1.6; float round1 = length(max(abs(f - .5) * C - C * .5 + 6.6, 0.)) - 5.;
      c *= sh * (y < 0. ? mix(1.05, .93, f.y * 2.) : mix(1.03, .94, f.y * 2. - 1.)); if(day > .5) c = mix(c / max(sh, .01), c, .4); vec3 gap = day > .5 ? T0 : mix(T0 * .7, T1, .3); c = mix(c, c * (day > .5 ? 1.03 : 1.22) , aa(1. - abs(rim - .8)) * step(y, 0.) * step(e.x, e.y));
      c = mix(c, gap, aa(.75 - abs(y) * C.y * .5) * .6); c = mix(c, gap, aa(round1));
      vec2 L = (P - size * vec2(.5, .1)) / size.y; c *= mix(1.08, day > .5 ? .95 : .62, clamp(length(L * vec2(.7, 1.)), 0., 1.)) * (1. + beat * .06); gl_FragColor = safe(c); }`};
  const PICS = {flap: {wall: 0, calm: 0, none: 2}};
  const own1 = {k: .8, gap: 16, last: 0, n: 0, good: 0};   // (the same rules as the governor of More styles, for a PC without that add-on)
  const govern = () => { const G = window.__heavyGov; if(G) return G.govern(); const now = performance.now(), d = now - own1.last; own1.last = now; own1.n++; if(d < 400) own1.gap += (d - own1.gap) * .05; if(own1.n % 30 === 0){ if(own1.gap > 55){ own1.k = Math.max(.8, own1.k * .9); own1.good = 0; } else if(own1.gap < 45 && ++own1.good > 12){ own1.k = Math.min(1, own1.k * 1.08); own1.good = 0; } }
    if(window.__covered && window.__covered()) return false; return !(window.__atRest && window.__atRest() && own1.n % 3); };
  const govK = () => Math.max(.8, window.__heavyGov ? window.__heavyGov.k() : own1.k);   // (hard edges: drawn smaller they look like stairs)
  let mx = innerWidth * .5, my = innerHeight * .3; addEventListener('pointermove', e => { mx = e.clientX; my = e.clientY; }, {passive: true});
  const slow = matchMedia('(prefers-reduced-motion: reduce)');
  const scene = {el: null, gl: null, prog: null, u: {}, kind: '', no: false, t: 40, beat: 0, m: [mx, my], E: new Float32Array(16), rings: [], timer: 0, pal: null, o: null, drawn: 0,
    gone(){ clearInterval(this.timer); this.timer = 0; this.kind = ''; const gl = this.gl, el = this.el; this.gl = this.el = this.prog = null; if(el) el.remove(); const x = gl && gl.getExtension('WEBGL_lose_context'); if(x) x.loseContext(); },
    start(s){
      if(!this.gl){ const el = document.createElement('canvas'); el.id = 'wsScene'; el.setAttribute('aria-hidden', 'true'); const gl = el.getContext('webgl', {antialias: false, alpha: false, powerPreference: 'low-power'}); if(!gl){ this.no = true; return false; }
        el.addEventListener('webglcontextlost', () => { if(this.el !== el) return; this.gl = this.prog = null; this.el = null; this.kind = ''; el.remove(); if((this.lost = (this.lost || 0) + 1) < 4) setTimeout(() => this.draw(), 1500); else this.no = true; });
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); this.el = el; this.gl = gl; document.body.prepend(el); }
      const gl = this.gl, sh = (type, src) => { const x = gl.createShader(type); gl.shaderSource(x, src); gl.compileShader(x); if(!gl.getShaderParameter(x, gl.COMPILE_STATUS)) console.warn(s, gl.getShaderInfoLog(x)); return x; };
      if(this.prog) gl.deleteProgram(this.prog); const pr = this.prog = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS[s])); gl.linkProgram(pr);
      if(!gl.getProgramParameter(pr, gl.LINK_STATUS)){ console.warn(gl.getProgramInfoLog(pr)); this.gone(); this.no = true; return false; }
      gl.useProgram(pr); const p = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
      this.u = {}; for(const n of ['size', 'mouse', 'scale', 't', 'beat', 'day', 'dim', 'lim', 'pic', 'E', 'T0', 'T1', 'T2', 'T3', 'G', 'O']) this.u[n] = gl.getUniformLocation(pr, n === 'E' || n === 'G' ? n + '[0]' : n); this.kind = s; return true; },
    draw(T = 0){   // one picture; T = seconds since the last one (0: only repaint)
      const s = st(), P = this.pal; if(!P || !on() || this.no || has('mini')) return; const pic = PICS[s][this.o.wall]; if(pic === 2){ if(this.el) this.el.style.display = 'none'; return; }
      if((this.kind !== s || !this.gl) && !this.start(s)) return; this.el.style.display = '';
      const gl = this.gl, u = this.u, W = innerWidth, Hh = innerHeight, k = (H.fine ? Math.min(1.25, devicePixelRatio || 1) * (H.on ? govK() : 1) : .5) * Math.min(1, Math.sqrt(3.7e6 / (W * Hh))), cw = Math.max(8, Math.round(W * k / 8) * 8), ch = Math.max(8, Math.round(Hh * k / 8) * 8);
      if(this.el.width !== cw || this.el.height !== ch){ this.el.width = cw; this.el.height = ch; gl.viewport(0, 0, cw, ch); }
      const p = n => H.on && H.p[n], v = T && (p('beat') || p('music')) && typeof freqLevels === 'function' ? freqLevels(16) : null, low = v ? (v[0] + v[1] + v[2] + v[3]) / 400 : 0, hit = p('beat') ? low * low : 0;
      if(T){ this.beat += (hit - this.beat) * (hit > this.beat ? .35 : .1); for(let i = 0; i < 16; i++){ const e = v ? v[i] / 100 * (.55 + i * .03) : 0; this.E[i] += (e - this.E[i]) * (e > this.E[i] ? .4 : .12); } if(p('drift')) this.t += T; this.m[0] += (mx - this.m[0]) * .09; this.m[1] += (my - this.m[1]) * .09; this.rings = this.rings.filter(o => (o.t += T) < 1.1); }
      const g = new Float32Array(16); this.rings.forEach((o, i) => g.set([o.x, o.y, 14 + o.t * 380, 1 - o.t / 1.1], i * 4));
      gl.uniform2f(u.size, W, Hh); gl.uniform2f(u.mouse, this.m[0], this.m[1]); gl.uniform1f(u.scale, cw / W); gl.uniform1f(u.t, this.t % 6000); gl.uniform1f(u.beat, Math.min(1, this.beat)); gl.uniform1f(u.day, P.night ? 0 : 1); gl.uniform1f(u.dim, H.dim); gl.uniform1f(u.lim, P.lim); gl.uniform1f(u.pic, pic); gl.uniform1fv(u.E, this.E); gl.uniform4fv(u.G, g);
      P.t.forEach((c, i) => gl.uniform3fv(u['T' + i], I.rgb(c).map(x => x / 255)));
      gl.uniform4f(u.O, this.o.wall === 'wall' && (!H.on || p('drift')) ? 1 : 0, p('music') ? 1 : 0, p('relief') ? 1 : 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, 3); this.drawn++; },
    rest(){ return document.hidden || !on() || !H.on || slow.matches || has('mnone', 'lite', 'mini', 'splitting', 'mpause', 'nolive') || (has('calm') && !has('restfx', 'lffx')); },
    tick(){ if(this.rest() || !govern()) return; this.draw(window.__atRest && window.__atRest() ? .099 : .033); },
    set(pal, o){ this.pal = pal; this.o = o; this.draw(); if(H.on && !this.timer) this.timer = setInterval(() => this.tick(), 33); if(!H.on && this.timer){ clearInterval(this.timer); this.timer = 0; } }};
  addEventListener('pointerdown', e => { if(!on() || !H.on || !H.p.click || scene.rest()) return; scene.rings.push({x: e.clientX, y: e.clientY, t: 0}); if(scene.rings.length > 4) scene.rings.shift(); }, {passive: true});

  /* ---------- one place that puts everything in or takes it out again ---------- */
  const vars = document.createElement('style'); vars.id = 'wsVars'; document.head.appendChild(vars);
  let sig = '';
  let pvAt = '';
  function sync(force){
    const s = st(); { const k = [own('title'), own('btn'), own('text'), own('face'), get('flap', 'base')].join(); if(k !== pvAt || force){ pvAt = k; preview(); } }
    if(!MINE.includes(s)){ if(sig){ sig = ''; vars.textContent = ''; scene.gone(); for(const a of [...root.attributes]) if(a.name.startsWith('data-ws-')) root.removeAttribute(a.name); boards(); } return; }
    heavy(); const o = Object.fromEntries(DEF[s].map(d => [d[0], get(s, d[0])])), pal = palette(s), now = JSON.stringify([s, o, pal, innerWidth, innerHeight, has('mini')]);
    if(now === sig && !force) return; sig = now;
    for(const a of [...root.attributes]) if(a.name.startsWith('data-ws-') && !(a.name.slice(8) in o)) root.removeAttribute(a.name);
    for(const k in o) if(root.getAttribute('data-ws-' + k) !== o[k]) root.setAttribute('data-ws-' + k, o[k]);
    const v = pal.v, x = {};
    {
      const L = pal.night, A = own('title') || DACC.flap, c = o.base === 'bw' ? 0 : L ? .03 : .008, leaf = v.key || I.tone(A, L ? .275 : .995, c); v.leaf = leaf; v.leaf2 = v.key ? I.mix(leaf, '#000000', .1) : I.tone(A, L ? .245 : .965, c); v.leafink = I.fit(v.ink, [leaf, v.leaf2], 7.5); v.leafink2 = I.fit(I.mix(v.leafink, leaf, .28), [leaf, v.leaf2], 4.9); v.gap = I.tone(A, L ? .1 : .7, Math.min(c, .02)); v.leafacc = I.fit(A, [leaf, v.leaf2], 4.6);
      v.board = I.tone(A, .19, Math.min(c || 0, .02)); v.boardA = I.tone(A, .3, o.base === 'bw' ? 0 : .035); v.boardB = I.tone(A, .255, o.base === 'bw' ? 0 : .03); v.boardink = I.fit(I.mix(A, '#ffffff', .88), v.boardA, 7.5); v.boardacc = I.fit(A, [v.boardA, v.boardB], 4.6);   // (the letters of the board: always light on dark, like the real one)
      x.rowpad = {tight: '4px', mid: '8px', tall: '14px'}[o.rows];
    }
    vars.textContent = `html[data-style=${s}]{${[...Object.entries(v), ...Object.entries(x)].map(([k, q]) => `--w-${k}:${q}`).join(';')}}`;
    scene.set(pal, o); boards(true);
  }
  /* the little picture in Settings > Look is the real board: the same colours, letters on flaps */
  const pvCss = document.createElement('style'); pvCss.id = 'wsPv'; document.head.appendChild(pvCss);
  function preview(){
    const one = dk => { const p = palette('flap', dk), v = p.v, A = own('title') || DACC.flap, bw = get('flap', 'base') === 'bw', c = bw ? 0 : dk ? .03 : .008, leaf = v.key || I.tone(A, dk ? .275 : .995, c), leaf2 = v.key ? I.mix(leaf, '#000000', .1) : I.tone(A, dk ? .245 : .965, c), bA = I.tone(A, .3, bw ? 0 : .035), bB = I.tone(A, .255, bw ? 0 : .03), bi = I.fit(I.mix(A, '#ffffff', .88), bA, 7.5);
      const word = 'MSCH'; const cells = [...word].map((ch, i) => `<g transform='translate(${10 + i * 15} 0)'><rect width='13' height='10' rx='1.5' fill='${bA}'/><rect y='10.6' width='13' height='9.4' rx='1.5' fill='${bB}'/><text x='6.5' y='15.4' font-family='Bahnschrift,Arial Narrow,sans-serif' font-size='16' font-weight='600' text-anchor='middle' fill='${bi}'>${ch}</text><path d='M0 10.3H13' stroke='${I.tone(A, .12, .01)}' stroke-width='.8'/></g>`).join('');
      const row = (y, on) => `<rect x='16' y='${y}' width='106' height='9' rx='2' fill='${on ? v.acc : leaf}'/><rect x='16' y='${y + 4.5}' width='106' height='4.5' rx='2' fill='${on ? '#000000' : leaf2}' opacity='${on ? .09 : 1}'/><rect x='21' y='${y + 3}' width='${on ? 44 : 34}' height='2.6' rx='1' fill='${on ? v.onacc : I.fit(v.ink, [leaf, leaf2], 7.5)}'/>`;
      let wall = ''; for(let y = 0; y < 5; y++) for(let x = 0; x < 10; x++) wall += `<rect x='${x * 24 + .7}' y='${y * 18 + .7}' width='22.6' height='16.6' rx='2' fill='${p.t[(x * 7 + y * 5) % 11 === 0 ? 3 : (x * 3 + y * 7) % 4 === 0 ? 2 : 1]}'/><path d='M${x * 24} ${y * 18 + 9}h24' stroke='${p.t[0]}' stroke-width='1'/>`;
      const pic = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 150 90' preserveAspectRatio='xMidYMid slice'><rect width='150' height='90' fill='${p.t[0]}'/>${wall}<rect x='11' y='9' width='128' height='72' rx='5' fill='${v.panel}'/><g transform='translate(12 16)'><rect x='6' y='-1.5' width='67' height='23' rx='3' fill='${I.tone(A, .19, bw ? 0 : .02)}'/>${cells}</g>${row(43)}${row(54, 1)}${row(65)}<rect x='112' y='17' width='18' height='18' rx='3' fill='${v.acc}'/><path d='M118.500 21.500v9l7-4.500z' fill='${v.onacc}'/></svg>`;
      return `url("data:image/svg+xml,${encodeURIComponent(pic)}") center/cover`; };
    try { pvCss.textContent = `.pv[data-s=flap]{background:${one(false)}!important}.pv[data-s=flap][data-m=dark]{background:${one(true)}!important}.pv[data-s=flap]>*{display:none!important}`; } catch(e){}
  }
  let rT = 0; addEventListener('resize', () => { if(!on()) return; clearTimeout(rT); rT = setTimeout(() => sync(), 300); });

  /* ---------- a page turn: only when another page is opened, never when the same one is drawn again ---------- */
  const lives = () => typeof lively === 'function' ? lively() : !has('calm', 'mpause', 'mnone', 'lite', 'nolive');
  let page = '';
  const pageKey = () => { try { return [view.type, view.id || view.key || ''].join(':'); } catch(e){ return ''; } };
  function turned(){
    if(!on()) { page = pageKey(); return; } heads();
    const k = pageKey(); if(k === page) return; const first = !page; page = k;
    if(first || get(st(), 'move') === 'still' || !lives()) return; const c = $$('#center'); if(!c || !c.animate) return;
    [...c.querySelectorAll('.row,.tile,.rcard')].slice(0, 16).forEach((e, i) => e.animate([{transform: 'perspective(700px) rotateX(-88deg)', transformOrigin: '50% 0', opacity: 0}, {transform: 'perspective(700px) rotateX(9deg)', transformOrigin: '50% 0', opacity: 1, offset: .72}, {transform: 'perspective(700px) rotateX(0)', transformOrigin: '50% 0', opacity: 1}], {duration: 300, delay: 26 * i, fill: 'backwards', easing: 'cubic-bezier(.4,0,.5,1)'}));   // (the lines of the board fall into place one after another)
  }

  /* ---------- Flap Board: letters on real flaps (the text itself stays in the page, unseen, for everything that reads it) ----------
     A cell is two halves; when it turns, the upper half with the old letter falls to the middle and its back, the lower half of the new one, goes on down. */
  const GLYPHS = 'ABCDEFGHIKLMNOPRSTUVXYZ0123456789', NOCELL = /[\u0590-\u08ff\u0900-\u0dff\u0e00-\u0e7f\u3000-\u9fff\uac00-\ud7af]|\p{M}|\p{Extended_Pictographic}/u;   // (joined and wide scripts, and pictures, are not cut into cells)
  const halves = ch => `<b class="u"><s>${ch}</s></b><b class="d"><s>${ch}</s></b>`, safeCh = c => c === '<' ? '&lt;' : c === '&' ? '&amp;' : c;
  function flip(c, ch, ms){   // one turn of one cell
    const old = c.dataset.c || '', n = safeCh(ch), o = safeCh(old); c.dataset.c = ch; if(old === ch) return;
    c.innerHTML = `<b class="u"><s>${n}</s></b><b class="d"><s>${o}</s></b><b class="u f"><s>${o}</s></b><b class="d f"><s>${n}</s></b>`;
    const [, , a, b] = c.children; a.animate([{transform: 'rotateX(0)'}, {transform: 'rotateX(-90deg)'}], {duration: ms * .5, easing: 'ease-in', fill: 'forwards'});
    b.animate([{transform: 'rotateX(90deg)'}, {transform: 'rotateX(0)'}], {duration: ms * .5, delay: ms * .5, easing: 'ease-out', fill: 'both'}).onfinish = () => { if(b.isConnected) c.innerHTML = halves(n); }; }
  const run = new WeakMap();
  function setBoard(b, words, turn){   // words = [[letter, ...], ...]; the cells are kept and only turn
    const flat = words.flat(), me = (run.get(b) || 0) + 1; run.set(b, me);
    if(b.dataset.w !== words.map(w => w.length).join()){ b.dataset.w = words.map(w => w.length).join(); b.innerHTML = words.map(w => `<span>${'<i></i>'.repeat(w.length)}</span>`).join(''); }
    [...b.querySelectorAll('i')].forEach((c, i) => { const ch = flat[i]; if(!turn){ c.dataset.c = ch; c.innerHTML = halves(safeCh(ch)); return; }
      let left = ch.trim() ? 1 + (i * 7) % 3 : 0; const step = () => { if(run.get(b) !== me || !c.isConnected) return; const end = left-- <= 0; flip(c, end ? ch : GLYPHS[Math.floor(Math.random() * GLYPHS.length)], end ? 190 : 110); if(!end) setTimeout(step, 112); }; setTimeout(step, i * 22); }); }
  let board = null, shown = '', seen = null, saidH = '';
  function title(force){
    const t = $$('#nowTitle'); if(!t) return; const size = st() === 'flap' ? get('flap', 'title') : 'no', nm = t.parentElement;
    if(size === 'no' || has('mini')){ if(board){ board.remove(); board = null; } t.classList.remove('wsHid'); shown = ''; if(seen){ seen.disconnect(); seen = null; } return; }
    if(!board || board.parentElement !== nm){ if(board) board.remove(); board = document.createElement('span'); board.id = 'wsFlaps'; board.className = 'wsBoard'; board.setAttribute('aria-hidden', 'true'); t.after(board); shown = ''; }
    if(!seen){ let w = 0; seen = new ResizeObserver(e => { const n = Math.round(e[0].contentRect.width); if(n !== w){ w = n; title(); } }); seen.observe(nm); }
    const txt = [...(t.textContent || '').trim().toUpperCase()], room = nm.clientWidth - 8, cell = {l: 27, m: 22, s: 17}[size], cw = Math.min(cell, Math.floor(room / Math.max(1, txt.length)));   // (a long title gets narrower flaps; a very long one stays ordinary text)
    const fits = txt.length && cw >= 12 && !NOCELL.test(txt.join('')); t.classList.toggle('wsHid', !!fits); board.hidden = !fits; if(!fits){ shown = ''; return; }
    const pad = Math.min(4, Math.floor(room / cw) - txt.length), k = [txt.join(''), cw, pad].join('|'); if(k === shown && !force) return; const news = shown.split('|')[0] !== txt.join(''); shown = k;
    board.style.setProperty('--cw', cw + 'px'); board.style.setProperty('--fh', Math.round(Math.min(cell, cw * 1.25) * 1.5) + 'px'); setBoard(board, [[...txt, ...Array(Math.max(0, pad)).fill(' ')]], news && get('flap', 'move') !== 'still' && lives()); }
  function heads(){   // the headline of a page
    const want = st() === 'flap' && get('flap', 'head') === 'yes' && !has('mini'); document.querySelectorAll('#center .wsHead').forEach(b => { if(!want || !b.previousElementSibling || b.previousElementSibling.tagName !== 'H1'){ const p = b.previousElementSibling; if(p) p.classList.remove('wsHid'); b.remove(); } }); if(!want) return;
    const h = $$('#center .rhello h1') || $$('#center .dhead h1'); if(!h) return;
    { const b = h.nextElementSibling; if(b && b.classList.contains('wsHead')){ const tick = h.querySelector('.vtick'); if(tick && !b.querySelector('.wsTick')){ const c = tick.cloneNode(true); c.classList.add('wsTick'); b.appendChild(c); } return; } }   // (the tick comes a moment after the name)
    const said = h.textContent.trim().replace(/\s+/g, ' ').toUpperCase(), words = said.split(' ').map(w => [...w]), n = said.length, long = Math.max(...words.map(w => w.length)), room = (h.parentElement.clientWidth || 300) - 6; if(!n || n > 34 || NOCELL.test(said)) return;
    const cw = Math.floor(Math.min(46, room / Math.max(long, Math.min(n, 9)) - .5)); if(cw < 17) return;
    const b = document.createElement('div'); b.className = 'wsBoard wsHead'; b.setAttribute('aria-hidden', 'true'); b.style.setProperty('--cw', cw + 'px'); b.style.setProperty('--fh', Math.round(cw * 1.42) + 'px'); h.after(b); h.classList.add('wsHid'); setBoard(b, words, said !== saidH && get('flap', 'move') !== 'still' && lives()); saidH = said; const tick = h.querySelector('.vtick'); if(tick){ const c = tick.cloneNode(true); c.classList.add('wsTick'); b.appendChild(c); } }
  function boards(force){ title(force); if(force || st() !== 'flap'){ document.querySelectorAll('.wsHead').forEach(b => { if(b.previousElementSibling) b.previousElementSibling.classList.remove('wsHid'); b.remove(); }); heads(); } }

  /* ---------- the choice of the style outlives a restart even while the app does not know its name yet ---------- */
  const KEEP = 'mm_ws_style', saved = () => { try { return (data.settings && data.settings.style) || ''; } catch(e){ return ''; } };
  function keep(){ try { if(on()) localStorage.setItem(KEEP, JSON.stringify({k: st(), base: MINE.includes(saved()) ? '' : saved()})); else localStorage.removeItem(KEEP); } catch(e){} }
  (() => { let m = null; try { m = JSON.parse(localStorage.getItem(KEEP) || 'null'); } catch(e){} if(m && MINE.includes(m.k) && !on() && saved() && saved() === m.base) applyLook(m.k); })();
  let last = st(), lastKey = '';
  const PARTS = ['face', 'field', 'desk', 'text', 'title', 'btn', 'task'], key = () => [st(), root.dataset.theme, has('mini'), ...PARTS.map(p => own(p) + (has('cchand-' + p) ? '!' : ''))].join('|');   // (the page touches <html> many times a second while a song plays: only a real change goes on)
  new MutationObserver(() => { if(st() !== last){ last = st(); keep(); } const k = key(); if(k === lastKey) return; lastKey = k; sync(); }).observe(root, {attributes: true, attributeFilter: ['data-style', 'data-theme', 'style', 'class']});
  /* Color Studio: this style follows your colours by itself, a ready set must not be painted flat over them */
  try { if(typeof CC_NATIVE !== 'undefined') MINE.forEach(k => { if(!CC_NATIVE.includes(k)) CC_NATIVE.push(k); }); } catch(e){}
  MM.on('init', () => { try { if(typeof CC_NATIVE !== 'undefined'){ MINE.forEach(k => { if(!CC_NATIVE.includes(k)) CC_NATIVE.push(k); }); if(on() && typeof applyColors === 'function') applyColors(); } } catch(e){} last = st(); sync(true);
    const t = $$('#nowTitle'); if(t) new MutationObserver(() => { if(st() === 'flap') title(); }).observe(t, {childList: true, characterData: true, subtree: true});
    const c = $$('#center'); if(c){ page = pageKey(); new MutationObserver(turned).observe(c, {childList: true}); } });
  window.__wsScene = scene;
  sync();
})();
