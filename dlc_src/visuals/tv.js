/* The "new song" scenes of Visual extras, drawn with a small WebGL renderer of their own (no libraries, no model files):
   MsTV.show(kind, song, opts)   kind 'tv': a wooden 3D television drops from the top and takes the cassette of the song
                                 kind 'gram': a gramophone with a brass horn, and the record of the song
   MsTV.sounds(kind) says when which sound belongs. Made by Renderr. */
(() => {
  const LAND = 850;
  const LENGTH = {tv: 7200, gram: 7600};
  const SOUNDS = {tv: [['smash', LAND - 20], ['seat', 2900]], gram: [['gland', LAND - 15], ['gplace', 2850], ['vinyl', 3850]]};
  const TAU = Math.PI * 2;

  /* ------------------------------------------------ little maths ------------------------------------------------ */
  const mul = (a, b) => { const o = new Float32Array(16); for(let c = 0; c < 4; c++) for(let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
  const I = () => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  const T = (x, y, z) => { const m = I(); m[12] = x; m[13] = y; m[14] = z; return m; };
  const S = (x, y = x, z = x) => { const m = I(); m[0] = x; m[5] = y; m[10] = z; return m; };
  const RX = a => { const m = I(), c = Math.cos(a), s = Math.sin(a); m[5] = c; m[6] = s; m[9] = -s; m[10] = c; return m; };
  const RY = a => { const m = I(), c = Math.cos(a), s = Math.sin(a); m[0] = c; m[2] = -s; m[8] = s; m[10] = c; return m; };
  const RZ = a => { const m = I(), c = Math.cos(a), s = Math.sin(a); m[0] = c; m[1] = s; m[4] = -s; m[5] = c; return m; };
  const M = (...list) => list.reduce(mul);
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = a => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const clamp = v => Math.max(0, Math.min(1, v));
  const span = (t, a, b) => clamp((t - a) / (b - a));
  const mix = (a, b, k) => a + (b - a) * k;
  const inOut = k => k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
  const out3 = k => 1 - Math.pow(1 - k, 3);
  const back = k => 1 + 2.7 * Math.pow(k - 1, 3) + 1.7 * Math.pow(k - 1, 2);

  /* ------------------------------------------------ shapes ------------------------------------------------ */
  function grid(nu, nv, f){   // a surface from f(u, v) -> [pos, uv]; the normals come from the surface itself
    const p = [], n = [], t = [], ix = [], e = .0015;
    for(let j = 0; j <= nv; j++) for(let i = 0; i <= nu; i++){
      const u = i / nu, v = j / nv, [pos, uv] = f(u, v);
      const uu = Math.min(1 - e, Math.max(e, u)), vv = Math.min(1 - e, Math.max(e, v));
      const du = sub(f(uu + e, vv)[0], f(uu - e, vv)[0]), dv = sub(f(uu, vv + e)[0], f(uu, vv - e)[0]);
      p.push(...pos); n.push(...norm(cross(du, dv))); t.push(...uv);
    }
    for(let j = 0; j < nv; j++) for(let i = 0; i < nu; i++){ const a = j * (nu + 1) + i, b = a + 1, c = a + nu + 1, d = c + 1; ix.push(a, b, c, b, d, c); }
    return {p, n, t, ix};
  }
  function join(list){ const o = {p: [], n: [], t: [], ix: []}; for(const g of list){ const base = o.p.length / 3; o.p.push(...g.p); o.n.push(...g.n); o.t.push(...g.t); o.ix.push(...g.ix.map(i => i + base)); } return o; }
  function rbox(w, h, d, r, tile = 1){   // a box with soft edges
    const half = [w / 2, h / 2, d / 2]; r = Math.min(r, ...half);
    const line = H => { const a = [-H]; for(let i = 1; i <= 5; i++) a.push(-H + r * i / 5); for(let i = 5; i >= 0; i--) a.push(H - r * i / 5); return a; };
    const faces = [[0, 2, 1, 1], [0, 2, 1, -1], [1, 0, 2, 1], [1, 0, 2, -1], [2, 1, 0, 1], [2, 1, 0, -1]], out = [];
    for(const [k, a, b, s] of faces){
      const A = line(half[a]), B = line(half[b]), p = [], n = [], t = [], ix = [];
      for(const y of B) for(const x of A){
        const q = [0, 0, 0]; q[k] = s * half[k]; q[a] = x; q[b] = y;
        const inner = q.map((v, i) => Math.max(-half[i] + r, Math.min(half[i] - r, v))), dir = norm(sub(q, inner));
        p.push(inner[0] + dir[0] * r, inner[1] + dir[1] * r, inner[2] + dir[2] * r); n.push(...dir);
        t.push((k === 0 ? q[2] : q[0]) / tile + .5, (k === 1 ? q[2] : q[1]) / tile + .5);
      }
      const nA = A.length;
      for(let j = 0; j < B.length - 1; j++) for(let i = 0; i < nA - 1; i++){ const o = j * nA + i; ix.push(o, o + 1, o + nA, o + 1, o + nA + 1, o + nA); }
      out.push({p, n, t, ix});
    }
    return join(out);
  }
  const lathe = (prof, seg = 40, wave) => grid(seg, prof.length - 1, (u, v) => {   // prof: [radius, height] from the bottom up, around the y axis
    const k = v * (prof.length - 1), i = Math.min(prof.length - 2, Math.floor(k)), f = k - i, a = prof[i], b = prof[i + 1], an = -u * TAU;
    let r = mix(a[0], b[0], f); if(wave) r *= wave(an, v);
    return [[Math.cos(an) * r, mix(a[1], b[1], f), Math.sin(an) * r], [u, v]];
  });
  const cyl = (r, h, seg = 36, bev = Math.min(r, h) * .12, wave) => lathe([[0, -h / 2], [r - bev, -h / 2], [r - bev * .3, -h / 2 + bev * .3], [r, -h / 2 + bev], [r, h / 2 - bev], [r - bev * .3, h / 2 - bev * .3], [r - bev, h / 2], [0, h / 2]], seg, wave);
  const rod = (r1, r2, h, seg = 20) => lathe([[0, 0], [r1, 0], [r2, h], [0, h]], seg);
  const ball = (r, squash = 1) => lathe(Array.from({length: 13}, (_, i) => { const a = -Math.PI / 2 + i / 12 * Math.PI; return [Math.max(0, Math.cos(a) * r), Math.sin(a) * r * squash]; }), 28);
  const torus = (R, r, seg = 56) => grid(seg, 14, (u, v) => { const a = -u * TAU, b = v * TAU; return [[Math.cos(a) * (R + Math.cos(b) * r), Math.sin(b) * r, Math.sin(a) * (R + Math.cos(b) * r)], [u, v]]; });
  const plane = (w, h) => ({p: [-w / 2, -h / 2, 0, w / 2, -h / 2, 0, -w / 2, h / 2, 0, w / 2, h / 2, 0], n: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], t: [0, 0, 1, 0, 0, 1, 1, 1], ix: [0, 1, 2, 1, 3, 2]});
  const squircle = (a, w, h, e) => { const c = Math.cos(a), s = Math.sin(a); return [Math.sign(c) * Math.pow(Math.abs(c), e) * w / 2, Math.sign(s) * Math.pow(Math.abs(s), e) * h / 2]; };
  const frame = (w, h, band, depth, e = .22) => grid(96, 10, (u, v) => {   // a rounded picture frame with a soft profile, facing +z
    const a = u * TAU, k = v, o = squircle(a, w + band * 2, h + band * 2, e), i = squircle(a, w, h, e);
    return [[mix(o[0], i[0], k), mix(o[1], i[1], k), Math.sin(Math.min(1, k * 1.25) * Math.PI) * depth], [u, v]];
  });
  const crt = (w, h, bulge, e = .22) => grid(96, 12, (u, v) => {   // the curved glass
    const [x, y] = squircle(u * TAU, w, h, e), k = 1 - v;
    return [[x * k, y * k, bulge * (1 - k * k)], [x * k / w + .5, y * k / h + .5]];
  });
  function horn(){   // the brass horn: a tube that grows along a bent path into a fluted bell
    const P = [[.62, .02, -.34], [.8, .78, -.62], [.34, 1.28, -.5], [-.2, 1.52, .34]];
    const bez = t => [0, 1, 2].map(i => { const a = 1 - t; return a * a * a * P[0][i] + 3 * a * a * t * P[1][i] + 3 * a * t * t * P[2][i] + t * t * t * P[3][i]; });
    const radius = t => .055 + .08 * t + .74 * Math.pow(t, 3.6);
    const at = (t, a, grow = 0) => {
      const c = bez(t), d = norm(sub(bez(Math.min(1, t + .002)), bez(Math.max(0, t - .002)))), s = norm(cross(d, [0, 0, 1])), q = norm(cross(d, s));
      const r = radius(t) * (1 + .055 * Math.pow(t, 3) * Math.cos(a * 12)) + grow;
      return [c[0] + (s[0] * Math.cos(a) + q[0] * Math.sin(a)) * r, c[1] + (s[1] * Math.cos(a) + q[1] * Math.sin(a)) * r, c[2] + (s[2] * Math.cos(a) + q[2] * Math.sin(a)) * r];
    };
    const ring = (t, thick) => grid(96, 10, (u, v) => { const a = u * TAU, b = v * TAU, o = at(t, a, Math.cos(b) * thick), d = norm(sub(bez(1), bez(.99))); return [[o[0] + d[0] * Math.sin(b) * thick, o[1] + d[1] * Math.sin(b) * thick, o[2] + d[2] * Math.sin(b) * thick], [u, v]]; });
    return {tube: [0, 1, 2, 3, 4, 5].map(k => grid(96, 8, (u, v) => [at((k + v) / 6, u * TAU), [u, (k + v) / 6]])), lip: ring(1, .026), bands: join([ring(.12, .016), ring(.34, .014), ring(.6, .012)]), mouth: bez(1), dir: norm(sub(bez(1), bez(.96)))};
  }

  /* ------------------------------------------------ painted textures (2D canvas) ------------------------------------------------ */
  const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  function woodPic(base, dark, light){
    const c = canvas(512, 512), g = c.getContext('2d'); g.fillStyle = base; g.fillRect(0, 0, 512, 512);
    for(let i = 0; i < 230; i++){
      const y = Math.random() * 560 - 24, a = 3 + Math.random() * 14, f = .006 + Math.random() * .012, p = Math.random() * 7;
      g.strokeStyle = Math.random() < .66 ? `rgba(${dark},${.07 + Math.random() * .26})` : `rgba(${light},${.05 + Math.random() * .2})`; g.lineWidth = .7 + Math.random() * 4.2;
      g.beginPath(); for(let x = 0; x <= 512; x += 8){ const yy = y + Math.sin(x * f + p) * a + Math.sin(x * f * 3.1 + p) * a * .28; x ? g.lineTo(x, yy) : g.moveTo(x, yy); } g.stroke();
    }
    for(let i = 0; i < 2600; i++){ g.fillStyle = `rgba(${dark},${Math.random() * .3})`; g.fillRect(Math.random() * 512, Math.random() * 512, 2 + Math.random() * 6, 1); }
    return c;
  }
  const authorOf2 = t => String(t.channel || '').replace(/\s*-\s*Topic$/i, '');
  function fit(g, text, max){ let s = String(text || ''); if(g.measureText(s).width <= max) return s; while(s.length > 1 && g.measureText(s + '…').width > max) s = s.slice(0, -1); return s + '…'; }
  function cropped(g, im, x, y, w, h){ const k = Math.max(w / im.width, h / im.height), sw = w / k, sh = h / k; g.drawImage(im, (im.width - sw) / 2, (im.height - sh) / 2, sw, sh, x, y, w, h); }
  function coverPic(im, colors){   // the picture of the song, square
    const c = canvas(512, 512), g = c.getContext('2d');
    if(im) cropped(g, im, 0, 0, 512, 512);
    else { const gr = g.createLinearGradient(0, 0, 512, 512); gr.addColorStop(0, colors[0]); gr.addColorStop(1, colors[1]); g.fillStyle = gr; g.fillRect(0, 0, 512, 512); g.fillStyle = 'rgba(255,255,255,.85)'; g.font = '260px serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('♪', 256, 270); }
    return c;
  }
  function screenPic(im, t, colors){
    const c = canvas(640, 480), g = c.getContext('2d');
    if(im){ g.filter = 'blur(18px) brightness(.55) saturate(1.4)'; cropped(g, im, -40, -40, 720, 560); g.filter = 'none'; const s = Math.min(600 / im.width, 340 / im.height); g.drawImage(im, 320 - im.width * s / 2, 190 - im.height * s / 2, im.width * s, im.height * s); }
    else { const gr = g.createLinearGradient(0, 0, 640, 480); gr.addColorStop(0, colors[0]); gr.addColorStop(1, colors[1]); g.fillStyle = gr; g.fillRect(0, 0, 640, 480); }
    const sh = g.createLinearGradient(0, 300, 0, 480); sh.addColorStop(0, 'rgba(0,0,0,0)'); sh.addColorStop(1, 'rgba(0,0,0,.85)'); g.fillStyle = sh; g.fillRect(0, 300, 640, 180);
    g.textAlign = 'center'; g.fillStyle = '#fff'; g.shadowColor = '#000'; g.shadowBlur = 8;
    g.font = '700 38px "Segoe UI",sans-serif'; g.fillText(fit(g, t.title, 560), 320, 408);
    g.font = '26px "Segoe UI",sans-serif'; g.fillStyle = 'rgba(255,255,255,.82)'; g.fillText(fit(g, authorOf2(t), 520), 320, 446);
    g.font = '700 26px Consolas,monospace'; g.textAlign = 'left'; g.fillStyle = '#7dff9a'; g.fillText('▶ PLAY', 44, 52);
    return c;
  }
  function labelPic(cov, t){   // the paper label of the cassette
    const c = canvas(640, 360), g = c.getContext('2d');
    g.fillStyle = '#f1e8d2'; g.fillRect(0, 0, 640, 360); g.drawImage(cov, 20, 20, 190, 190);
    g.fillStyle = '#d2483c'; g.fillRect(228, 20, 392, 20); g.fillStyle = '#e8a33a'; g.fillRect(228, 44, 392, 12); g.fillStyle = '#2f6d78'; g.fillRect(228, 60, 392, 8);
    g.fillStyle = '#241c14'; g.font = '700 34px "Segoe Print","Comic Sans MS",cursive'; g.fillText(fit(g, t.title, 384), 230, 122);
    g.font = '26px "Segoe Print","Comic Sans MS",cursive'; g.fillStyle = '#5a4a38'; g.fillText(fit(g, authorOf2(t), 384), 230, 164);
    g.strokeStyle = 'rgba(60,45,30,.3)'; g.lineWidth = 2; for(const y of [134, 176, 208]){ g.beginPath(); g.moveTo(230, y); g.lineTo(616, y); g.stroke(); }
    g.fillStyle = '#17141a'; g.beginPath(); g.roundRect(70, 232, 500, 106, 53); g.fill();
    g.fillStyle = '#4a2f22'; g.beginPath(); g.arc(150, 285, 50, 0, TAU); g.fill(); g.beginPath(); g.arc(490, 285, 34, 0, TAU); g.fill();
    g.fillStyle = '#241c14'; g.font = '700 54px Georgia,serif'; g.fillText('A', 24, 308); g.font = '700 18px Consolas,monospace'; g.fillText('60', 590, 296);
    return c;
  }
  function textPic(text, w, h, ink, bg){
    const c = canvas(w, h), g = c.getContext('2d');
    if(bg){ const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, bg[0]); gr.addColorStop(.55, bg[1]); gr.addColorStop(1, bg[2]); g.fillStyle = gr; g.beginPath(); g.roundRect(2, 2, w - 4, h - 4, h * .28); g.fill(); g.strokeStyle = 'rgba(60,35,5,.8)'; g.lineWidth = 3; g.beginPath(); g.roundRect(9, 9, w - 18, h - 18, h * .2); g.stroke(); }
    g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `700 ${h * .56}px Georgia,serif`; g.fillText(text, w / 2, h / 2 + h * .04);
    return c;
  }
  function dotPic(){ const c = canvas(128, 128), g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.5, 'rgba(255,255,255,.45)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); return c; }
  function notePic(ch){ const c = canvas(128, 128), g = c.getContext('2d'); g.font = '104px "Segoe UI Symbol",serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineWidth = 7; g.strokeStyle = 'rgba(40,20,0,.75)'; g.strokeText(ch, 64, 68); g.fillStyle = '#fff'; g.fillText(ch, 64, 68); return c; }

  /* ------------------------------------------------ the renderer ------------------------------------------------ */
  const VS = `attribute vec3 p,n;attribute vec2 t;uniform mat4 PV,W;varying vec3 vN,vW,vL;varying vec2 vT;
    void main(){vec4 w=W*vec4(p,1.);vW=w.xyz;vL=p;vN=mat3(W)*n;vT=t;gl_Position=PV*w;}`;
  const FS = `precision highp float;varying vec3 vN,vW,vL;varying vec2 vT;uniform vec3 eye,color,glowC,glowP;uniform sampler2D tex;
    uniform float useTex,metal,gloss,alpha,mode,time,noise,power,glow;
    float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
    vec3 env(vec3 r){float y=r.y;vec3 c=mix(vec3(.10,.07,.05),vec3(.30,.27,.27),smoothstep(-.7,.05,y));c=mix(c,vec3(.55,.65,.85),smoothstep(.1,.95,y));
      c+=vec3(1.5,1.35,1.1)*pow(max(dot(r,normalize(vec3(-.55,.62,.55))),0.),18.);c+=vec3(.55,.65,.95)*pow(max(dot(r,normalize(vec3(.85,.25,.35))),0.),10.);
      c+=vec3(.8,.75,.7)*smoothstep(.12,0.,abs(r.x-.1))*smoothstep(0.,.5,r.z);return c;}
    void main(){
      if(mode>2.5){vec4 s=texture2D(tex,vT);float a=s.a*alpha;gl_FragColor=vec4(color*s.rgb*a,a);return;}
      vec3 N=normalize(vN),V=normalize(eye-vW);bool inside=dot(N,V)<0.;if(inside)N=-N;
      vec3 base=color;vec4 s=vec4(1.);if(useTex>.5){s=texture2D(tex,vT);base*=s.rgb;}
      float ao=1.,mt=metal,gl=gloss;
      if(mode>1.5){float r=length(vL.xz)/.8;
        if(r<.36){base=texture2D(tex,vec2(vL.x,-vL.z)/(.8*.36*2.)+.5).rgb;mt=0.;gl=30.;if(r<.026)base=vec3(.02);else if(r>.345)base=vec3(.82,.64,.3);}
        else{float g=sin(r*430.)*.5+.5;float band=smoothstep(.004,.0,abs(r-.58))+smoothstep(.004,.0,abs(r-.77));base=vec3(.018,.018,.022)+g*.018+band*.05;mt=0.;gl=70.;}}
      if(inside&&mt>.5){base*=mix(.22,.95,smoothstep(.35,1.,vT.y));}
      vec3 L=normalize(vec3(-.55,.75,.6)),F=normalize(vec3(.8,.2,.4));
      float d=max(dot(N,L),0.),d2=max(dot(N,F),0.),hemi=N.y*.5+.5;
      vec3 R=reflect(-V,N);float fr=pow(1.-max(dot(N,V),0.),3.);
      vec3 dif=base*(mix(vec3(.17,.13,.11),vec3(.34,.37,.46),hemi)+vec3(1.05,.96,.84)*d+vec3(.24,.3,.46)*d2)*(1.-mt*.82);
      float sp=pow(max(dot(N,normalize(L+V)),0.),gl)*(gl/60.+.15);
      vec3 col=dif+vec3(1.,.95,.85)*sp*mix(vec3(.5),base*1.6,mt)+env(R)*mix(vec3(.035+fr*.4)*clamp(gl/40.,.15,1.),base*(1.+fr*.6),mt);
      if(mode>1.5&&length(vL.xz)/.8>.36){vec2 rad=normalize(vec2(vW.x-glowP.x,vW.z-glowP.z));float a1=pow(abs(dot(rad,normalize(vec2(.75,.66)))),14.),a2=pow(abs(dot(rad,normalize(vec2(-.55,.83)))),26.);col+=vec3(.17,.19,.25)*a1+vec3(.2,.15,.1)*a2;}
      if(mode>.5&&mode<1.5){
        vec2 uv=vT;float open=clamp(power*1.6,0.,1.),tall=clamp((power-.35)*1.8,.012,1.);
        vec3 off=vec3(.035,.055,.05)+env(R)*(.07+fr*.5);vec3 pic=vec3(0.);
        float jit=(h(vec2(floor(uv.y*90.),floor(time*24.)))-.5)*noise*.06;
        if(abs(uv.y-.5)<tall*.5&&abs(uv.x-.5)<open*.5){vec2 q=vec2(uv.x+jit,(uv.y-.5)/tall+.5);
          pic.r=texture2D(tex,q+vec2(.0025+noise*.012,0.)).r;pic.g=texture2D(tex,q).g;pic.b=texture2D(tex,q-vec2(.0025+noise*.012,0.)).b;
          pic=mix(pic,vec3(h(floor(uv*vec2(220.,170.))+floor(time*30.))),noise);pic*=.9+.12*sin(uv.y*560.);pic+=vec3(.9,.95,1.)*(1.-tall)*.9;
          pic*=1.+.05*sin(uv.y*9.-time*7.);}
        float vg=smoothstep(.78,.3,length((uv-.5)*vec2(1.,1.08)));
        col=off+pic*vg*step(.001,power)*1.08+vec3(1.)*pow(max(dot(N,normalize(L+V)),0.),90.)*.7+vec3(.5,.6,.8)*smoothstep(.02,0.,abs(uv.x*.7-uv.y+.52))*.07;}
      vec3 gp=glowP-vW;float gd=length(gp);if(glow>0.&&mode<.5)col+=glowC*base*glow*max(dot(N,gp/gd),0.)/(1.+gd*gd*2.4);
      col=col*(1.+col*.12)/(1.+col*.2);
      float a=alpha*s.a;gl_FragColor=vec4(col*a,a);
    }`;

  const DIRS = []; for(const x of [-1, 0, 1]) for(const y of [-1, 0, 1]) for(const z of [-1, 0, 1]) if(x || y || z){ DIRS.push(norm([x, y, z])); if(x && y && z) DIRS.push(norm([x, y * 2.4, z]), norm([x * 2.4, y, z]), norm([x, y, z * 2.4])); }
  function rim(p){   // the outermost points of a shape: enough to know its outline on the screen
    const keep = new Set();
    for(const d of DIRS){ let best = -1e9, at = 0; for(let i = 0; i < p.length; i += 3){ const v = p[i] * d[0] + p[i + 1] * d[1] + p[i + 2] * d[2]; if(v > best){ best = v; at = i; } } keep.add(at); }
    return [...keep].map(i => [p[i], p[i + 1], p[i + 2]]);
  }
  function hull(pts){
    pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const turn = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), half = list => { const h = []; for(const q of list){ while(h.length > 1 && turn(h[h.length - 2], h[h.length - 1], q) <= 0) h.pop(); h.push(q); } h.pop(); return h; };
    return half(pts).concat(half(pts.slice().reverse()));
  }
  const within = (poly, q) => poly.every((a, i) => { const b = poly[(i + 1) % poly.length]; return (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) >= 0; });

  const breath = () => new Promise(r => setTimeout(r, 0));   // lets the page draw a frame between two heavy pieces
  /* the program is compiled by the graphics driver beside the page; asking for the result too early makes the whole page wait (0.1 s at the start of every song) */
  let kept = null;   // the drawing surface of the set before: used again, so nothing is compiled a second time
  async function warmed(cv){
    if(kept && !kept.gl.isContextLost()){ const k = kept; kept = null; return k; } kept = null; await breath();
    const gl = cv.getContext('webgl', {alpha: true, antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: false}); if(!gl) return null;
    const ext = gl.getExtension('KHR_parallel_shader_compile'), sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); ['p', 'n', 't'].forEach((n, i) => gl.bindAttribLocation(pr, i, n)); gl.linkProgram(pr);
    if(ext) for(let i = 0; i < 100 && !gl.getProgramParameter(pr, ext.COMPLETION_STATUS_KHR); i++) await new Promise(r => setTimeout(r, 25));
    const things = []; for(const k of ['Texture', 'Buffer']){ const make = gl['create' + k].bind(gl); gl['create' + k] = () => { const x = make(); things.push([k, x]); return x; }; }
    return {gl, pr, cv, things};
  }
  function renderer(cv, made){
    const gl = made ? made.gl : cv.getContext('webgl', {alpha: true, antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: false});
    if(!gl) return null;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)){ console.warn(gl.getShaderInfoLog(s)); return null; } return s; };
    let pr = made && made.pr; if(!pr){ const a = sh(gl.VERTEX_SHADER, VS), b = sh(gl.FRAGMENT_SHADER, FS); if(!a || !b) return null;
    pr = gl.createProgram(); gl.attachShader(pr, a); gl.attachShader(pr, b);
    ['p', 'n', 't'].forEach((n, i) => gl.bindAttribLocation(pr, i, n)); gl.linkProgram(pr); } if(!gl.getProgramParameter(pr, gl.LINK_STATUS)) return null;
    gl.useProgram(pr);
    const U = {}; ['PV', 'W', 'eye', 'color', 'glowC', 'glowP', 'tex', 'useTex', 'metal', 'gloss', 'alpha', 'mode', 'time', 'noise', 'power', 'glow'].forEach(n => U[n] = gl.getUniformLocation(pr, n));
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.uniform1i(U.tex, 0);
    const mesh = g => {
      const buf = (data, loc, size) => { const bf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW); return [bf, loc, size]; };
      const ix = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ix); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(g.ix), gl.STATIC_DRAW);
      return {at: [buf(g.p, 0, 3), buf(g.n, 1, 3), buf(g.t, 2, 2)], ix, count: g.ix.length, rim: rim(g.p)};
    };
    const texture = pic => {
      const tx = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tx); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, pic);
      const pow = n => !(n & (n - 1)), mip = pow(pic.width) && pow(pic.height);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, mip ? gl.REPEAT : gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, mip ? gl.REPEAT : gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR); if(mip) gl.generateMipmap(gl.TEXTURE_2D);
      return tx;
    };
    const white = texture(canvas(2, 2));
    const draw = (m, mat, world) => {
      if(out.seen && !mat.flat) out.seen(m, world);
      for(const [bf, loc, size] of m.at){ gl.bindBuffer(gl.ARRAY_BUFFER, bf); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0); }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, m.ix); gl.bindTexture(gl.TEXTURE_2D, mat.tex || white);
      gl.uniformMatrix4fv(U.W, false, world); gl.uniform3fv(U.color, mat.color || [1, 1, 1]); gl.uniform1f(U.useTex, mat.tex && !mat.mode ? 1 : 0);
      gl.uniform1f(U.metal, mat.metal || 0); gl.uniform1f(U.gloss, mat.gloss || 24); gl.uniform1f(U.alpha, mat.alpha === undefined ? 1 : mat.alpha); gl.uniform1f(U.mode, mat.mode || 0);
      if(mat.flat) gl.depthMask(false);
      gl.drawElements(gl.TRIANGLES, m.count, gl.UNSIGNED_SHORT, 0);
      if(mat.flat) gl.depthMask(true);
    };
    const out = {gl, U, mesh, texture, draw, seen: null, free(){ if(made && !kept && !gl.isContextLost()){ made.things.splice(0).forEach(([k, x]) => gl['delete' + k](x)); made.cv.width = made.cv.height = 1; kept = made; return; } const x = gl.getExtension('WEBGL_lose_context'); if(x) x.loseContext(); }};
    return out;
  }

  const hex = s => { const m = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})/i.exec(String(s || '').trim()); return m ? m.slice(1).map(v => parseInt(v, 16) / 255) : null; };
  const BRASS = {color: [.93, .69, .28], metal: 1, gloss: 70}, CHROME = {color: [.82, .85, .9], metal: 1, gloss: 90};
  const BLACK = {color: [.05, .045, .045], gloss: 40}, DARK = {color: [.1, .085, .07], gloss: 18}, IVORY = {color: [.9, .84, .68], gloss: 60};

  /* ------------------------------------------------ the television ------------------------------------------------ */
  function tvScene(r, tex){
    const m = r.mesh, walnut = {tex: tex.walnut, gloss: 55}, face = {tex: tex.walnut, color: [.74, .66, .62], gloss: 40}, leg = {tex: tex.walnut, color: [.6, .5, .45], gloss: 60};
    const body = m(rbox(1.95, 1.34, .94, .17, 1.5)), plate = m(rbox(1.83, 1.22, .03, .014, 1.7));
    const bez = m(frame(1.2, .93, .09, .075)), bez2 = m(frame(1.36, 1.09, .024, .028)), glass = m(crt(1.22, .95, .085));
    const panel = m(rbox(.38, 1.07, .05, .02)), knob = m(cyl(.1, .1, 48, .02, a => 1 + .035 * Math.cos(a * 26))), knobTop = m(cyl(.062, .03, 32)), tick = m(rbox(.012, .07, .008, .003));
    const skirt = m(torus(.108, .008)), slat = m(rbox(.29, .017, .026, .008)), lamp = m(ball(.027)), lampRing = m(torus(.034, .008, 28));
    const slot = m(rbox(.88, .05, .05, .02)), lip = m(rbox(.98, .105, .024, .012)), badge = m(plane(.3, .082));
    const foot = m(rod(.032, .066, .46)), cap = m(rod(.027, .034, .075)), dome = m(ball(.16, .5)), mast = m(rod(.012, .007, .72, 10)), tip = m(ball(.028));
    const vent = m(rbox(.9, .012, .05, .006)), plinth = m(rbox(1.6, .075, .74, .03, 1.5));
    /* the cassette */
    const shell = m(rbox(.8, .5, .115, .028)), label = m(plane(.72, .405)), win = m(rbox(.34, .004, .004, .002)), hub = m(cyl(.037, .016, 12, .004, a => 1 + .16 * Math.max(0, Math.cos(a * 6)))), wedge = m(rbox(.52, .085, .135, .02)), screw = m(cyl(.014, .008, 14));
    const cass = (base, spin) => {
      r.draw(shell, {color: [.075, .075, .09], gloss: 75}, base);
      r.draw(label, {tex: tex.label, gloss: 14}, M(base, T(0, .022, .0595)));
      for(const x of [-.19, .19]){ r.draw(hub, IVORY, M(base, T(x, -.074, .067), RX(Math.PI / 2), RY(spin))); }
      r.draw(wedge, DARK, M(base, T(0, -.222, 0)));
      for(const [x, y] of [[-.37, .22], [.37, .22], [-.37, -.22], [.37, -.22]]) r.draw(screw, CHROME, M(base, T(x, y, .056), RX(Math.PI / 2)));
      r.draw(win, CHROME, M(base, T(0, -.205, .07)));
    };
    return {
      height: 2.5, dust: .95,
      paint(ms, root, o){
        const on = span(ms, 3350, 4000), noise = on <= 0 ? 0 : Math.max(.025, 1 - span(ms, 3550, 4300));
        const yaw = -.3 + .5 * inOut(span(ms, 3500, 5200)) - .3 * inOut(span(ms, 5300, 6700));
        const W = M(root, RY(yaw + o.fall * 1.9), T(0, 1.2, 0), RX(o.fall * .5), T(0, -1.2, 0));
        const B = M(W, T(0, 1.13, 0));
        r.gl.uniform3f(r.U.glowC, .75, .88, 1.15);
        const gp = M(B, T(-.2, .1, 1.15)); r.gl.uniform3f(r.U.glowP, gp[12], gp[13], gp[14]);
        r.gl.uniform1f(r.U.glow, on * (1.15 + Math.sin(ms / 70) * .06));
        for(const [x, z] of [[-.72, .26], [.72, .26], [-.72, -.26], [.72, -.26]]){
          const L = M(W, T(x, .49, z), RZ(x > 0 ? .17 : -.17), RX(z > 0 ? -.13 : .13), T(0, -.46, 0));
          r.draw(foot, leg, L); r.draw(cap, BRASS, L);
        }
        r.draw(plinth, leg, M(W, T(0, .45, 0)));
        r.draw(body, walnut, B);
        r.draw(plate, face, M(B, T(0, 0, .474)));
        for(let i = 0; i < 5; i++) r.draw(vent, BLACK, M(B, T(0, .674, -.28 + i * .09)));
        /* the screen */
        const SC = M(B, T(-.24, .055, .494));
        r.gl.uniform1f(r.U.power, on); r.gl.uniform1f(r.U.noise, noise);
        r.draw(glass, {mode: 1, tex: tex.screen}, M(SC, T(0, 0, -.005)));
        r.draw(bez, {color: [.075, .06, .05], gloss: 55}, SC); r.draw(bez2, BRASS, M(SC, T(0, 0, .002)));
        /* the controls */
        const P = M(B, T(.67, .035, .497));
        r.draw(panel, {color: [.7, .54, .27], metal: .85, gloss: 26}, P);
        [[.37, -.9 + 2.2 * inOut(span(ms, 3150, 3450))], [.12, .5 + 1.5 * inOut(span(ms, 4300, 4800))]].forEach(([y, a]) => {
          const K = M(P, T(0, y, .07), RX(Math.PI / 2));
          r.draw(skirt, CHROME, M(P, T(0, y, .03), RX(Math.PI / 2)));
          r.draw(knob, {color: [.12, .095, .075], gloss: 65}, K); r.draw(knobTop, CHROME, M(K, T(0, .06, 0))); r.draw(tick, BLACK, M(P, T(0, y, .148), RZ(-a), T(0, .025, 0)));
        });
        for(let i = 0; i < 9; i++) r.draw(slat, DARK, M(P, T(0, -.1 - i * .043, .03)));
        r.draw(lampRing, CHROME, M(P, T(0, -.49, .035), RX(Math.PI / 2)));
        r.draw(lamp, on > 0 ? {color: [5, .55, .3], gloss: 90} : {color: [.3, .05, .04], gloss: 90}, M(P, T(0, -.49, .035)));
        r.draw(lip, BRASS, M(B, T(-.24, -.55, .49))); r.draw(slot, BLACK, M(B, T(-.24, -.55, .496)));
        r.draw(badge, {tex: tex.badge, gloss: 50}, M(B, T(.67, -.585, .53), S(.8)));
        /* the antenna */
        const A = M(B, T(.18, .665, -.08));
        r.draw(dome, CHROME, A);
        const sway = Math.sin(ms / 95) * .09 * Math.max(0, 1 - span(ms, LAND, 2300)) * (ms > LAND ? 1 : 0);
        for(const s of [-1, 1]){ const K = M(A, T(s * .05, .055, 0), RZ(-s * .66 + sway), RX(-.2)); r.draw(mast, CHROME, K); r.draw(tip, CHROME, M(K, T(0, .72, 0))); }
        /* the cassette: flies in, shows its label, tips over and slides into the slot */
        if(ms > 1250 && ms < 3180){
          const come = out3(span(ms, 1250, 2050)), go = inOut(span(ms, 2250, 2850)), push = span(ms, 2880, 3150);
          const side = o.side;
          const x = mix(mix(side * 3.4, side * .9, come), -.24, go), y = mix(mix(1.1, .62, come) + Math.sin(ms / 190) * .035 * (1 - go), -.55, go) + Math.sin(go * Math.PI) * .18;
          const z = mix(mix(1.5, 1.35, come), .78, go) - push * .48;
          const C = M(B, T(x, y, z), RY(mix(side * (2.6 * (1 - come) + .4), 0, go) + Math.sin(ms / 240) * .1 * (1 - go)), RX(-Math.PI / 2 * inOut(span(ms, 2380, 2860))), RZ(side * .16 * (1 - go)), S(mix(.95, 1, go)));
          cass(C, ms / 160);
        }
        if(on > 0) return {flare: [B, -.24, .05, 1.1, on], notes: null};
        return {};
      },
    };
  }

  /* ------------------------------------------------ the gramophone ------------------------------------------------ */
  function gramScene(r, tex){
    const m = r.mesh, wood = {tex: tex.mahogany, gloss: 70}, wood2 = {tex: tex.mahogany, color: [.66, .55, .5], gloss: 80};
    const box = m(rbox(1.96, .52, 1.62, .055, 1.5)), lid = m(rbox(2.06, .085, 1.72, .04, 1.5)), base = m(rbox(2.1, .1, 1.76, .048, 1.5)), panel = m(rbox(1.5, .32, .024, .012, 1.2));
    const trimX = m(rbox(1.62, .018, .018, .008)), trimY = m(rbox(.018, .36, .018, .008)), post = m(lathe([[0, 0], [.05, 0], [.062, .04], [.036, .09], [.045, .2], [.036, .34], [.062, .4], [.05, .45], [0, .46]], 24));
    const bun = m(lathe([[0, -.15], [.075, -.15], [.12, -.1], [.125, -.05], [.075, 0], [.095, .02], [0, .02]], 32)), stud = m(ball(.026)), plate = m(plane(.54, .135));
    const platter = m(cyl(.84, .075, 120, .016, a => 1 + .0028 * Math.cos(a * 120))), felt = m(cyl(.815, .012, 80, .003)), vinyl = m(cyl(.8, .018, 96, .006)), spindle = m(lathe([[0, 0], [.022, 0], [.018, .07], [.009, .1], [0, .104]], 20));
    const pivot = m(lathe([[0, 0], [.13, 0], [.13, .035], [.07, .055], [.055, .17], [.08, .19], [.075, .23], [0, .25]], 32)), arm = m(rod(.027, .022, .9, 16)), head = m(cyl(.095, .06, 40, .018)), headRing = m(torus(.072, .011, 32)), needle = m(rod(.003, .012, .07, 8)), weight = m(cyl(.06, .11, 28));
    const H = horn(), tube = H.tube.map(m), lipM = m(H.lip), bands = m(H.bands), socket = m(lathe([[0, 0], [.17, 0], [.17, .04], [.11, .07], [.085, .19], [.1, .2], [.095, .24], [0, .24]], 36));
    const shaft = m(rod(.028, .028, .26, 14)), crankArm = m(rbox(.055, .28, .04, .018)), pin = m(rod(.018, .018, .12, 10)), grip = m(lathe([[0, 0], [.04, .005], [.058, .05], [.045, .12], [.05, .15], [0, .16]], 24)), boss = m(torus(.065, .018, 30));
    const BR = {color: [.95, .7, .27], metal: 1, gloss: 55};
    return {
      height: 2.75, dust: 1.05,
      paint(ms, root, o){
        const yaw = -.34 + .3 * inOut(span(ms, 3900, 5400)) - .2 * inOut(span(ms, 5600, 7000));
        const W = M(root, RY(yaw + o.fall * 1.7), T(0, .5, 0), RX(o.fall * .35), T(0, -.5, 0));
        r.gl.uniform1f(r.U.glow, 0); r.gl.uniform1f(r.U.power, 0); r.gl.uniform1f(r.U.noise, 0);
        for(const [x, z] of [[-.87, .7], [.87, .7], [-.87, -.7], [.87, -.7]]) r.draw(bun, wood2, M(W, T(x, .15, z)));
        r.draw(base, wood2, M(W, T(0, .2, 0)));
        r.draw(box, wood, M(W, T(0, .5, 0)));
        r.draw(lid, wood2, M(W, T(0, .785, 0)));
        /* the front and the sides: raised panels with a brass line, little turned columns at the corners */
        for(const [rot, dist, sx] of [[0, .81, 1], [Math.PI / 2, .98, .8], [-Math.PI / 2, .98, .8]]){
          const F = M(W, T(0, .5, 0), RY(rot), T(0, 0, dist));
          r.draw(panel, {tex: tex.walnut, color: [1.05, .86, .7], gloss: 90}, M(F, S(sx, 1, 1)));
          for(const y of [-.172, .172]) r.draw(trimX, BR, M(F, T(0, y, .012), S(sx * .95, 1, 1)));
          for(const x of [-.77, .77]){ r.draw(trimY, BR, M(F, T(x * sx, 0, .012))); for(const y of [-.172, .172]) r.draw(stud, BR, M(F, T(x * sx, y, .016))); }
        }
        for(const [x, z] of [[-.95, .78], [.95, .78], [-.95, -.78], [.95, -.78]]) r.draw(post, BR, M(W, T(x, .27, z), S(.9, 1.04, .9)));
        r.draw(plate, {tex: tex.plate, gloss: 60}, M(W, T(0, .5, .828)));
        /* the crank on the right side */
        const turn = inOut(span(ms, 1700, 3750)) * TAU * 4;
        const K = M(W, T(1.0, .5, .24));
        r.draw(boss, BR, M(K, T(.012, 0, 0), RZ(Math.PI / 2)));
        r.draw(shaft, CHROME, M(K, RZ(-Math.PI / 2)));
        const A = M(K, T(.25, 0, 0), RX(turn + .7));
        r.draw(crankArm, CHROME, M(A, T(0, -.115, 0))); r.draw(pin, CHROME, M(A, T(0, -.23, 0), RZ(-Math.PI / 2))); r.draw(grip, wood, M(A, T(.09, -.23, 0), RZ(-Math.PI / 2)));
        /* the platter and the record (it spins up after the crank) */
        const run = Math.max(0, ms - 3000) / 1000, ang = run < 1 ? run * run * 2 : 2 + (run - 1) * 4;
        const C = M(W, T(-.2, .865, .06));
        r.gl.uniform3f(r.U.glowP, C[12], C[13], C[14]);
        r.draw(platter, CHROME, C);
        r.draw(felt, {color: [.36, .055, .07], gloss: 6}, M(C, T(0, .042, 0)));
        const placed = ms >= 2850;
        if(placed) r.draw(vinyl, {mode: 2, tex: tex.cover}, M(C, T(0, .062, 0), RY(-ang)));
        else if(ms > 1250){
          const come = out3(span(ms, 1250, 2100)), go = inOut(span(ms, 2200, 2850)), s = o.side;
          const x = mix(mix(s * 3.5, s * 1.05, come), 0, go), y = mix(mix(1.6, 1.15, come) + Math.sin(ms / 200) * .035 * (1 - go), .062, go) + Math.sin(go * Math.PI) * .35, z = mix(.75, 0, go);
          r.draw(vinyl, {mode: 2, tex: tex.cover}, M(C, T(x, y, z), RZ(s * .35 * (1 - go)), RX(mix(1.3, 0, inOut(span(ms, 1950, 2800)))), RY(-s * (1 - come) * 7)));
        }
        r.draw(spindle, CHROME, M(C, T(0, .045, 0)));
        /* the tone arm: swings over, then the needle goes down */
        const swing = inOut(span(ms, 3150, 3750)), drop = inOut(span(ms, 3750, 3900));
        const P = M(W, T(.74, .828, .36));
        r.draw(pivot, BR, P);
        const R = M(P, T(0, .21, 0), RY(mix(-Math.PI * .5, -Math.PI * .86, swing)), RZ(mix(.055, -.045, drop) + (ms > 3900 ? Math.sin(ms / 110) * .0035 : 0)));
        r.draw(arm, CHROME, M(R, RZ(-Math.PI / 2)));
        r.draw(weight, BR, M(R, T(-.1, 0, 0), RZ(Math.PI / 2)));
        const Hd = M(R, T(.9, -.02, 0));
        r.draw(head, CHROME, M(Hd, RX(.35))); r.draw(headRing, BR, M(Hd, RX(.35), T(0, .032, 0))); r.draw(needle, CHROME, M(Hd, T(0, -.095, 0)));
        /* the horn: it breathes with the music once the needle is down */
        const beat = ms > 3950 ? Math.pow(Math.max(0, Math.sin((ms - 3950) / 1000 * Math.PI * 4)), 6) : 0;
        r.draw(socket, BR, M(W, T(.62, .825, -.34)));
        const HW = M(W, T(.62, 1.03, -.34), RY(.1 + Math.sin(ms / 900) * .012), S(1 + beat * .018), T(-.62, -.02, .34));
        for(const piece of tube) r.draw(piece, BR, HW); r.draw(lipM, {color: [1, .8, .38], metal: 1, gloss: 90}, HW); r.draw(bands, {color: [.7, .47, .15], metal: 1, gloss: 40}, HW);
        const mouth = M(HW, T(...H.mouth));
        return {notes: ms > 4050 ? [mouth[12], mouth[13], mouth[14]] : null};
      },
    };
  }

  /* ------------------------------------------------ one show ------------------------------------------------ */
  const pictures = {};
  function picture(src){
    if(!src) return Promise.resolve(null);
    const yt = /i\.ytimg\.com\/vi(?:_webp)?\/([\w-]{11})\//.exec(src), url = yt ? '/api/coverimg/' + yt[1] : src;   // (through the app, so the picture may be drawn in 3D)
    return pictures[url] || (pictures[url] = new Promise(done => {
      const im = new Image(); if(!yt && /^https?:/i.test(url) && !url.startsWith(location.origin)) im.crossOrigin = 'anonymous';
      im.onload = () => done(im); im.onerror = () => { delete pictures[url]; done(null); }; im.src = url;
    }));
  }
  let woods = null;

  // opts: w, h = the screen (CSS px); px, py = the spot (0..1 across, 0..1 down); sound(name); mount = parent; done()
  function show(kind, t, o){
    kind = kind === 'gram' ? 'gram' : 'tv';
    const vw = o.w, vh = o.h, D = LENGTH[kind];
    const el = document.createElement('div'); el.id = 'tvDrop'; el.className = kind;
    el.innerHTML = '<canvas></canvas><div class="tvcap"><b></b><span></span></div>';
    el.querySelector('.tvcap b').textContent = t.title || '';
    el.querySelector('.tvcap span').textContent = authorOf2(t);
    let dead = false, raf = 0, timers = [], R = null, drawAt = () => {};
    const ctl = {el, duration: D,
      at(ms){ cancelAnimationFrame(raf); timers.forEach(clearTimeout); drawAt(ms); },   // (for looking at one moment)
      stop(){ if(dead) return; dead = true; cancelAnimationFrame(raf); timers.forEach(clearTimeout); el.remove(); if(R) R.free(); if(o.done) o.done(); }};

    async function build(im){
      if(dead) return;
      let cv = el.querySelector('canvas'); const dpr = Math.min(1.75, window.devicePixelRatio || 1), made = await warmed(cv); if(dead) return;
      if(made && made.cv !== cv){ cv.replaceWith(made.cv); cv = made.cv; cv.style.opacity = 1; }
      cv.width = Math.round(vw * dpr); cv.height = Math.round(vh * dpr);
      R = made && renderer(cv, made); if(!R){ ctl.stop(); return; }
      const rest = async () => { await breath(); return dead; };
      const gl = R.gl, css = getComputedStyle(document.documentElement);
      const colors = [css.getPropertyValue('--sel').trim() || '#5566cc', css.getPropertyValue('--sel2').trim() || '#33aaaa'].map(c => /^#|^rgb|^hsl/.test(c) ? c : '#5566cc');
      if(!woods) woods = {walnut: woodPic('#6d4023', '36,16,4', '196,132,76'), mahogany: woodPic('#6a2a18', '32,6,2', '198,104,62')};
      if(await rest()) return;
      const cov = coverPic(im, colors), tex = {walnut: R.texture(woods.walnut), mahogany: R.texture(woods.mahogany)};
      const dot = R.texture(dotPic()); if(await rest()) return;
      if(kind === 'tv'){ tex.screen = R.texture(screenPic(im, t, colors)); tex.label = R.texture(labelPic(cov, t)); tex.badge = R.texture(textPic('MsCH', 256, 72, '#3a2304', ['#fff3c4', '#cf9c36', '#8d5d18'])); }
      else { tex.cover = R.texture(cov); tex.plate = R.texture(textPic('MsCH.mp3', 512, 128, '#3a2304', ['#fff3c4', '#cf9c36', '#8d5d18'])); }
      if(await rest()) return;
      const scene = (kind === 'tv' ? tvScene : gramScene)(R, tex);
      if(await rest()) return;
      o.mount.appendChild(el);   // (put on the page when everything is ready)
      const quad = R.mesh(plane(1, 1)), noteTex = ['♪', '♫', '♬'].map(c => R.texture(notePic(c)));

      /* where it stands on the screen: a square room of side `room` px, put where the person chose */
      const room = Math.max(260, Math.min(vh * .62, vw * .55));
      const cx = room * .5 + 6 + (o.px === undefined ? 1 : o.px) * Math.max(0, vw - room - 12);
      const cy = Math.min(vh - room * .44, Math.max(room * .5, room * .5 + (o.py === undefined ? .5 : o.py) * (vh - room)));
      const side = cx > vw / 2 ? -1 : 1;
      const eye = kind === 'gram' ? [0, 3.7, 10.3] : [0, 2.75, 8.2], target = [0, kind === 'gram' ? 1.42 : 1.18, 0];   // (the horn needs more room)
      const z = norm(sub(eye, target)), x = norm(cross([0, 1, 0], z)), y = cross(z, x), dd = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
      const view = new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dd(x, eye), -dd(y, eye), -dd(z, eye), 1]);
      const f = 1 / Math.tan(14 * Math.PI / 180), near = .5, far = 40;
      const proj = new Float32Array([f, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]);
      const place = I(); place[0] = room / vw; place[5] = room / vh; place[12] = 2 * cx / vw - 1; place[13] = 1 - 2 * cy / vh;
      const PV = M(place, proj, view);
      const toScreen = p => { const w = PV[3] * p[0] + PV[7] * p[1] + PV[11] * p[2] + PV[15]; return [((PV[0] * p[0] + PV[4] * p[1] + PV[8] * p[2] + PV[12]) / w + 1) / 2 * vw, (1 - (PV[1] * p[0] + PV[5] * p[1] + PV[9] * p[2] + PV[13]) / w) / 2 * vh]; };
      const cap = el.querySelector('.tvcap'), under = toScreen([0, -.12, .9]);
      const half = cap.offsetWidth / 2 + 8;
      cap.style.left = Math.max(half, Math.min(vw - half, under[0])) + 'px';
      cap.style.top = Math.min(vh - cap.offsetHeight - 8, under[1]) + 'px';

      const how = Math.random() < .5 ? -1 : 1;
      const sprite = (tx, pos, size, color, alpha) => R.draw(quad, {mode: 3, tex: tx, color, alpha, flat: true}, M(T(...pos), S(size, size, 1)));
      const flat = (pos, w, d, color, alpha) => R.draw(quad, {mode: 3, tex: dot, color, alpha, flat: true}, M(T(...pos), RX(-Math.PI / 2), S(w, d, 1)));

      /* on the desktop: the outline of everything drawn, in real pixels of the window */
      let outline = [];
      if(o.desk) R.seen = (mm, world) => {
        const pts = mm.rim.map(q => { const s = toScreen([world[0] * q[0] + world[4] * q[1] + world[8] * q[2] + world[12], world[1] * q[0] + world[5] * q[1] + world[9] * q[2] + world[13], world[2] * q[0] + world[6] * q[1] + world[10] * q[2] + world[14]]); return [s[0] * dpr1, s[1] * dpr1]; });
        const h = hull(pts); if(h.length > 2) outline.push(h.map(q => [Math.round(q[0]), Math.round(q[1])]));
      };
      const dpr1 = window.devicePixelRatio || 1;
      const area = h => { let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for(const [x, y] of h){ x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } return (x1 - x0) * (y1 - y0); };
      ctl.shape = () => {
        const kept = [];   // (what lies inside a bigger outline adds nothing)
        for(const h of outline.slice().sort((a, b) => area(b) - area(a))) if(!kept.some(k => h.every(q => within(k, q)))) kept.push(h);
        if(+cap.style.opacity > .5){ const b = cap.getBoundingClientRect(), r = Math.min(parseFloat(getComputedStyle(cap).borderTopLeftRadius) || 0, b.height / 2), round = [];
          for(const [x, y, from] of [[b.right - r, b.top + r, -90], [b.right - r, b.bottom - r, 0], [b.left + r, b.bottom - r, 90], [b.left + r, b.top + r, 180]]) for(let i = 0; i <= 5; i++){ const a = (from + i * 18) * Math.PI / 180; round.push([Math.round((x + Math.cos(a) * r) * dpr1), Math.round((y + Math.sin(a) * r) * dpr1)]); }
          kept.unshift(round); }
        return kept;
      };

      drawAt = ms => {
        if(dead) return;
        outline = [];
        gl.viewport(0, 0, cv.width, cv.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.uniformMatrix4fv(R.U.PV, false, PV); gl.uniform3fv(R.U.eye, eye); gl.uniform1f(R.U.time, ms / 1000);
        /* the fall, the blow and the little bounces after it; at the end it jumps and shrinks away */
        const k = span(ms, 0, LAND), up = (1 - k * k) * 7.5;
        const a = (ms - LAND) / 1000, bounce = ms > LAND ? Math.abs(Math.sin(a * 9.5)) * .3 * Math.exp(-a * 4.2) : 0;
        const squash = ms > LAND ? Math.cos(a * 21) * .12 * Math.exp(-a * 7.5) : -k * .03;
        const wob = ms > LAND ? Math.sin(a * 11) * .09 * Math.exp(-a * 3.4) * how : 0;
        const leave = span(ms, D - 750, D), jump = leave > 0 ? Math.sin(Math.min(1, leave * 1.6) * Math.PI) * .35 : 0, size = leave > .35 ? Math.max(.001, 1 - back(span(leave, .35, 1))) : 1;
        const root = M(T(0, up + bounce + jump, 0), RZ(wob), S((1 + squash * .6) * size, (1 - squash) * size, (1 + squash * .6) * size));
        const fade = o.desk ? 1 : 1 - span(ms, D - 450, D);   // (a window cannot be half there: on the desktop it only shrinks away)
        /* the soft shadow under it */
        const near0 = Math.max(0, 1 - (up + bounce + jump) / 4);
        flat([0, .005, 0], 3.3 - up * .15, 2.4 - up * .12, [0, 0, 0], .62 * near0 * size);
        flat([0, .008, 0], 2.2, 1.5, [0, 0, 0], .5 * near0 * near0 * size);
        const extra = scene.paint(ms, root, {fall: (1 - out3(span(ms, 0, LAND + 250))) * how, side}) || {};
        if(extra.flare){ const [B, fx, fy, fz, on] = extra.flare, w = M(B, T(fx, fy, fz)); flat([w[12], .012, w[14] + .35], 2.5 * on, 1.7 * on, [.45, .62, .9], .34 * on * fade); }
        /* dust thrown up by the landing */
        if(ms > LAND && ms < LAND + 900){ const p = (ms - LAND) / 900; for(let i = 0; i < 16; i++){ const an = i / 16 * TAU + (i % 3) * .2, far2 = scene.dust + out3(p) * (.7 + (i % 4) * .16); sprite(dot, [Math.cos(an) * far2, .12 + p * (.2 + (i % 5) * .07), Math.sin(an) * far2 * .75], .3 + p * .45, [.86, .76, .62], .5 * (1 - p)); } }
        /* notes rising out of the horn */
        if(extra.notes){ for(let i = 0; i < 6; i++){ const p = ((ms - 4050) / 2100 + i / 6) % 1; if(ms - 4050 < i * 350) continue; const n = extra.notes; sprite(noteTex[i % 3], [n[0] - .15 - p * (.7 + (i % 3) * .25) + Math.sin(p * 9 + i) * .13, n[1] + .15 + p * 1.15, n[2] + .4], .24 + p * .12, i % 2 ? [1, .86, .45] : [.75, .9, 1], Math.sin(p * Math.PI) * .95 * fade); } }
        cv.style.opacity = fade;
        cap.style.opacity = span(ms, 1000, 1350) * (1 - span(ms, D - 800, D - 500));
        cap.style.transform = `translate(-50%,${(1 - out3(span(ms, 1000, 1450))) * 14}px)`;
      };

      const t0 = performance.now();
      const loop = () => { if(dead) return; const ms = performance.now() - t0; if(ms >= D){ ctl.stop(); return; } drawAt(ms); raf = requestAnimationFrame(loop); };
      if(!o.desk) loop();
      else (async () => {   // first the window is cut to this frame and the next, then the frame is shown
        while(!dead){
          const ms = performance.now() - t0; if(ms >= D) break;
          drawAt(ms + 45); const next = ctl.shape(); drawAt(ms);
          try { await o.shape(ctl.shape().concat(next)); } catch(e){ break; }
          await new Promise(r => setTimeout(r, 12));
        }
        ctl.stop();
      })();
      if(o.sound) SOUNDS[kind].forEach(([n, at]) => timers.push(setTimeout(() => o.sound(n), at)));
      timers.push(setTimeout(() => ctl.stop(), D + 400));   // (a hidden window draws no frames: it still goes away)
    }

    let went = false; const go = im => { if(!went){ went = true; ctl.ready = true; build(im); } };
    picture(t.thumb).then(go); setTimeout(() => go(null), 1500);
    return ctl;
  }
  window.MsTV = {show, sounds: kind => SOUNDS[kind === 'gram' ? 'gram' : 'tv']};
})();
