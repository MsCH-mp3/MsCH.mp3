/* Mashup add-on: song B is laid over the song that plays (A), in time and in tune.
   The server (/api/mash/<id>, mashdsp.py) measures the precise tempo, the first downbeat, the key and the loudness of both songs.
   B is stretched to the tempo of A, shifted into a fitting key, shaped with filters against A, started on a bar of A,
   kept locked to A's beats, and balanced in loudness while it plays. Audio: B goes into ag.fxIn (so the FX rack works on it too);
   A's shaping sits between ag.preG and ag.fxIn and is removed again at the end. */
(() => {
  'use strict';
  const $q = s => document.querySelector(s), esc2 = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), db2g = d => Math.pow(10, d / 20);
  const KEY = 'mm_mash';
  const cfg = (() => { const d = {mode: 'auto', bars: 16, lvl: -2, alvl: 0, split: 300, fade: 1, duck: 25, swap: 8, start: 20, auto: true, follow: true, v: 2}; try { const s = JSON.parse(localStorage.getItem(KEY) || '{}'); if(s.v !== 2) delete s.mode; return {...d, ...s, v: 2}; } catch(e){ return d; } })();
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(cfg)); } catch(e){} };
  let B = null, plan = null, run = null, win = null, status = '', workletReady = null;
  const STYLES2 = [['auto', '★ Auto: pick what sounds best'], ['bassA', 'Beat + bass of A, melody of B'], ['bassB', 'Beat + bass of B, melody of A'], ['trade', 'Trade: they take turns with the beat'], ['layer', 'Layer both songs'],
    ['vocB', '🎤 Voice of B + instrumental of A'], ['vocA', '🎤 Voice of A + instrumental of B']];
  const NAMES = {layer: 'both songs layered', bassA: 'beat of A + melody of B', bassB: 'beat of B + melody of A', trade: 'taking turns with the beat', vocB: 'voice of B on the instrumental of A', vocA: 'voice of A on the instrumental of B'};
  const isVoc = m => m === 'vocB' || m === 'vocA';
  /* Auto takes the cleanest way there is: the voice of B on the instrumental of A, when this PC can separate voices */
  let canSep = false; const askSep = id => fetch('/api/sep/' + encodeURIComponent(id)).then(x => x.json()).then(x => { canSep = x.available !== false && x.status !== 'error'; paint(); }).catch(() => {});
  const eff = () => cfg.mode === 'auto' && canSep ? 'vocB' : cfg.mode;
  /* the voice is laid by its phrases: long silences of the singer are jumped over by whole parts, and both songs follow how their beat really wanders */
  const bend = (list, t) => { if(!list || !list.length) return 0; let i = 0; while(i < list.length && list[i][0] < t) i++; if(!i) return list[0][1]; if(i === list.length) return list[i - 1][1]; const a = list[i - 1], b = list[i], k = (t - a[0]) / Math.max(.01, b[0] - a[0]); return a[1] + (b[1] - a[1]) * k; };
  function gaps(r){
    if(r.voc !== 'vocB' || !r.sung || !r.sung.length) return; const t = r.el.currentTime, now = r.sung.some(p => t > p[0] - .15 && t < p[1] + .25); if(now) return;
    const nx = r.sung.find(p => p[0] > t); if(!nx) return; const bar = 240 / plan.b.bpm, part = bar * 4, wait = nx[0] - t, n = Math.floor((wait - bar * .75) / part); if(n < 1) return;   // (less than four empty bars: that is a breath)
    r.pos += n * part; try { r.el.currentTime = t + n * part; } catch(e){} setTimeout(() => lock(r, true), 260); syncSay(r, 'The singer had ' + Math.round(wait) + ' s of rest: jumped ' + n * 4 + ' bars ahead, still on the beat.');
  }
  /* voice modes: both songs are split into voice + instrumental by the AI separation on this PC (/api/sep, kept on disk: instant the next time).
     Song A then plays from its separated part in a second player, kept in time with the main player, whose own sound is switched off meanwhile. */
  const sepPost = (id, now) => fetch('/api/sep/' + encodeURIComponent(id) + (now ? '?now=1' : ''), {method: 'POST'}).then(x => x.json()).catch(() => ({status: 'error', error: 'no connection'}));
  async function sepBoth(idA, idB, alive){
    for(;;){
      const [a, b] = await Promise.all([sepPost(idA, true), sepPost(idB, true)]);
      if(!alive()) return false;
      const bad = [a, b].find(s => s.status === 'error'); if(bad){ say('Voice separation failed: ' + (bad.error || 'unknown error')); return false; }
      if(a.status === 'done' && b.status === 'done') return true;
      const w = a.status === 'done' ? b : a, who = w.device === 'gpu' ? '⚡ Graphics card is working' : w.device === 'cpu' ? 'The processor is working (no graphics card found, slower)' : 'Getting the songs ready';
      prog(.12 + .84 * ((a.p || 0) + (b.p || 0)) / 2, who + ': splitting voice and instrumental · A ' + Math.round((a.p || 0) * 100) + ' % · B ' + Math.round((b.p || 0) * 100) + ' %');
      await new Promise(res => setTimeout(res, 400));
    }
  }
  /* the progress bar while the mashup is prepared (song A waits, paused) */
  let progF = null;
  function prog(f, text){
    progF = f; if(text) say(text);
    const e = win && win.querySelector('.mmprog'); if(!e) return;
    e.hidden = f == null; const i = e.querySelector('i'); if(i && f != null) i.style.width = Math.round(clamp(f, 0, 1) * 100) + '%';
  }
  const sepPrefetch = () => { if(isVoc(eff()) && B && cur && !cur.local){ sepPost(cur.id); sepPost(B.id); } };   // (you chose a voice mode: the work starts at once, before you press Mashup)
  function altSync(r){   // the second player of A follows the main player: speed, pause, place
    const al = r.alt; if(!al || !r.on) return;
    al.el.volume = audio.volume; al.g.gain.setTargetAtTime(typeof lvGain === 'number' ? lvGain : 1, ag.ctx.currentTime, .3);
    if(audio.paused !== al.el.paused){ if(audio.paused) al.el.pause(); else al.el.play().catch(() => {}); }
    const rA = audio.playbackRate || 1, err = al.el.currentTime - audio.currentTime;
    if(Math.abs(err) > .2){ try { al.el.currentTime = audio.currentTime + .03; } catch(e){} al.el.playbackRate = rA; }
    else al.el.playbackRate = rA * (1 - clamp(err * .5, -.02, .02));
  }
  /* Auto: two beats and two basses at once sound muddy, so one song gives the rhythm: the one whose beat is heavier */
  function pick(a, b){
    const w = s => (s.low || 0) * 2 + Math.min(s.punch || 0, 4) / 4, wa = w(a), wb = w(b);
    if((a.punch || 0) < 1.15 && (b.punch || 0) < 1.15 && (a.low || 0) < .2 && (b.low || 0) < .2) return {mode: 'layer', why: 'neither song has a heavy beat'};
    if(cfg.bars >= 24 && Math.abs(wa - wb) < .1) return {mode: 'trade', why: 'both beats are about as strong'};
    return wa >= wb ? {mode: 'bassA', why: 'A has the heavier beat'} : {mode: 'bassB', why: 'B has the heavier beat'};
  }
  const wanted = () => run && run.voc ? run.voc : cfg.mode !== 'auto' ? cfg.mode : plan ? pick(plan.a, plan.b).mode : 'bassA';
  const KEYS = ['C', 'C♯', 'D', 'E♭', 'E', 'F', 'F♯', 'G', 'A♭', 'A', 'B♭', 'B'], keyName = k => k ? KEYS[k.root] + ' ' + k.mode : '?';

  /* the pitch shifter for song B (two crossfading read heads on a short delay line) */
  const WORKLET = `class P extends AudioWorkletProcessor{static get parameterDescriptors(){return [{name:'ratio',defaultValue:1,minValue:.25,maxValue:4,automationRate:'k-rate'}];}
    constructor(){super();this.N=16384;this.b=[new Float32Array(this.N),new Float32Array(this.N)];this.w=0;this.ph=0;this.g=Math.round(sampleRate*.06);}
    process(i,o,p){const I=i[0],O=o[0];if(!I||!I.length||!O.length)return true;const r=p.ratio[0],N=this.N,m=N-1,g=this.g,step=(1-r)/g;
      for(let n=0;n<O[0].length;n++){for(let c=0;c<O.length;c++)this.b[c][this.w]=(I[c]||I[0])[n];
        if(Math.abs(r-1)<1e-4){for(let c=0;c<O.length;c++)O[c][n]=this.b[c][this.w];}else{
        let p1=this.ph,p2=p1+.5;if(p2>=1)p2-=1;const s1=Math.sin(Math.PI*p1),s2=Math.sin(Math.PI*p2),w1=s1*s1,w2=s2*s2;
        for(let c=0;c<O.length;c++){const b=this.b[c];let q1=this.w-p1*g;if(q1<0)q1+=N;const a1=Math.floor(q1),f1=q1-a1;let q2=this.w-p2*g;if(q2<0)q2+=N;const a2=Math.floor(q2),f2=q2-a2;
          O[c][n]=(b[a1&m]*(1-f1)+b[(a1+1)&m]*f1)*w1+(b[a2&m]*(1-f2)+b[(a2+1)&m]*f2)*w2;}
        this.ph+=step;if(this.ph<0)this.ph+=1;else if(this.ph>=1)this.ph-=1;}
        this.w=(this.w+1)&m;}return true;}}
    registerProcessor('mm-mash-pitch',P);`;
  async function ensureAudio(){
    if(typeof ag !== 'object' || !ag){ if(typeof initAudio === 'function') initAudio(); }
    if(typeof ag !== 'object' || !ag) return false;
    if(!workletReady) workletReady = ag.ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([WORKLET], {type: 'text/javascript'}))).then(() => true).catch(() => false);
    await workletReady; ag.ctx.resume().catch(() => {}); return true;
  }

  /* following the beat: while the mashup plays, both songs are listened to (before any effect) and B is moved onto A's real hits.
     The worklet gives, every 512 samples, how much the low part (kick) and the high part (snare, hats) of A and of B just rose. */
  const ONSETS = `class O extends AudioWorkletProcessor{constructor(){super();this.lp=[0,0];this.x1=[0,0];this.sum=[0,0,0,0];this.prev=[0,0,0,0];this.n=0;this.buf=[];this.k=1-Math.exp(-2*Math.PI*160/sampleRate);}
    process(i){const len=128;for(let s=0;s<2;s++){const I=i[s],L=I&&I[0],R=I&&(I[1]||I[0]);for(let n=0;n<len;n++){const v=L?(L[n]+R[n])*.5:0;this.lp[s]+=this.k*(v-this.lp[s]);const h=v-this.x1[s];this.x1[s]=v;this.sum[s*2]+=this.lp[s]*this.lp[s];this.sum[s*2+1]+=h*h;}}
      this.n+=len;if(this.n>=512){const o=[];for(let q=0;q<4;q++){const l=Math.log1p(this.sum[q]/this.n*1e4);o.push(Math.max(0,l-this.prev[q]));this.prev[q]=l;this.sum[q]=0;}this.n=0;this.buf.push(o);if(this.buf.length>=24){this.port.postMessage(this.buf);this.buf=[];}}return true;}}
    registerProcessor('mm-mash-onsets',O);`;
  /* how late B's hits are against A's (seconds, + = B is late), found by sliding one over the other; frames = [lowA, highA, lowB, highB] */
  function beatLag(frames, fps, maxLag, beat){
    const norm = a => { let m = 0; a.forEach(v => m += v); m /= a.length; let s = 0; a.forEach(v => s += (v - m) * (v - m)); s = Math.sqrt(s / a.length) || 1; return a.map(v => (v - m) / s); };
    const col = i => norm(frames.map(f => f[i])), la = col(0), ha = col(1), lb = col(2), hb = col(3);
    const mix = (l, h) => { const x = l.map((v, i) => v * 2 + h[i]); return norm(x.map((v, i) => v * .5 + ((x[i - 1] || 0) + (x[i + 1] || 0)) * .25)); };
    const A = mix(la, ha), B = mix(lb, hb);
    const corr = (a, b, d) => { let s = 0, n = 0; for(let i = Math.max(0, -d); i < a.length && i + d < b.length; i++){ s += a[i] * b[i + d]; n++; } return n ? s / n : 0; };
    const L = Math.round(maxLag * fps), c = []; for(let d = -L; d <= L; d++) c.push(corr(A, B, d));
    let k = 0; c.forEach((v, i) => { if(v > c[k]) k = i; });
    const mean = c.reduce((s, v) => s + v, 0) / c.length, edge = k === 0 || k === c.length - 1;
    let frac = 0; if(!edge){ const den = c[k - 1] - 2 * c[k] + c[k + 1]; if(den) frac = clamp(.5 * (c[k - 1] - c[k + 1]) / den, -.5, .5); }
    /* is B half a beat off (its kick between A's kicks)? only the low part tells that */
    const soft = a => a.map((v, i) => v * .5 + ((a[i - 1] || 0) + (a[i + 1] || 0)) * .25), sa = soft(la), sb = soft(lb);
    const best = mid => { let m = -1; for(let d = Math.round(mid * fps) - 3; d <= Math.round(mid * fps) + 3; d++) m = Math.max(m, corr(sa, sb, d)); return m; };
    const on = best(0), off = beat ? Math.max(best(beat / 2), best(-beat / 2)) : 0;
    return {lag: (k - L + frac) / fps, score: c[k], clear: c[k] - mean, ok: !edge && c[k] > .12 && c[k] - mean > .08, half: !!beat && off > .25 && off > Math.max(on, c[k]) * 1.6};
  }
  window.mashSync = {worklet: ONSETS, lag: beatLag};
  let onsetReady = null;
  async function listen(r){   // hang the beat ears on both songs (not for the voice modes: a voice has no beat to follow)
    if(!cfg.follow || r.voc || r.ears) return;
    r.ears = true;
    if(!onsetReady) onsetReady = ag.ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([ONSETS], {type: 'text/javascript'}))).then(() => true).catch(() => false);
    if(!(await onsetReady) || run !== r){ r.ears = false; return; }
    try {
      const n = new AudioWorkletNode(ag.ctx, 'mm-mash-onsets', {numberOfInputs: 2, numberOfOutputs: 1, outputChannelCount: [1]}), mute = ag.ctx.createGain();
      mute.gain.value = 0; ag.preG.connect(n, 0, 0); r.lp.connect(n, 0, 1); n.connect(mute); mute.connect(ag.ctx.destination);
      r.heard = []; r.from = performance.now() + 2500;
      n.port.onmessage = e => { if(run !== r) return; if(audio.paused || r.el.paused || performance.now() < r.from){ r.heard.length = 0; return; } r.heard.push(...e.data); const max = Math.round(ag.ctx.sampleRate / 512 * 8); if(r.heard.length > max) r.heard.splice(0, r.heard.length - max); };
      r.ear = [n, mute];
    } catch(e){ r.ears = false; }
  }
  const syncSay = (r, t) => { r.syncText = t; const e = win && win.querySelector('.mmsync'); if(e) e.textContent = t; };
  function follow(r){
    const now = performance.now(), dt = r.last ? Math.min(1, (now - r.last) / 1000) : 0; r.last = now;
    if(!cfg.follow || r.manual || !r.ear) return;
    r.auto = clamp((r.auto || 0) + (r.drift || 0) * dt, -.6, .6);   // a small steady tempo error that keeps coming back is taken out all the time
    const fps = ag.ctx.sampleRate / 512; if(r.heard.length < fps * 6) return;
    const rA = audio.playbackRate || 1, beat = 60 / plan.a.bpm / rA, m = beatLag(r.heard, fps, Math.min(.13, beat * .3), beat);
    r.heard.length = 0; r.from = now + 600;
    if(m.half && !r.halved){
      if(++r.halves >= 2){ r.auto = clamp((r.auto || 0) + beat / 2 * plan.rate, -.6, .6); r.halved = true; r.from = now + 2500; lock(r, true); syncSay(r, 'Beat follow: B was half a beat off, moved.'); }
      else r.halves = r.halves || 1;
      return;
    }
    r.halves = 0;
    if(!m.ok){ syncSay(r, 'Beat follow: listening (no clear hits in this part).'); return; }
    const late = m.lag + (r.pitch && plan.shift ? .03 : 0);   // (the key shifter makes B another 30 ms late)
    if(Math.abs(late) < .012){ r.same = 0; syncSay(r, 'Beat follow: B is on A\'s beat.'); return; }
    const sign = Math.sign(late); r.same = sign === r.sign ? (r.same || 0) + 1 : 0; r.sign = sign;
    if(r.same >= 2) r.drift = clamp((r.drift || 0) + sign * .0006, -.004, .004);
    r.auto = clamp((r.auto || 0) + late * .65 * plan.rate, -.6, .6); r.from = now + 3000;
    syncSay(r, 'Beat follow: B was ' + Math.round(Math.abs(late) * 1000) + ' ms ' + (late > 0 ? 'late' : 'early') + ', pulling it in.');
  }

  /* what fits: the tempo (half and double count as the same beat) and the key (same, relative, or a fifth away) */
  function tempoFit(bA, bB){ let best = null; [bA / bB, bA / bB / 2, bA / bB * 2].forEach(r => { if(!best || Math.abs(Math.log(r)) < Math.abs(Math.log(best))) best = r; }); return clamp(best, .6, 1.6); }
  function keyFit(kA, kB){
    const rel = {root: (kA.root + (kA.mode === 'major' ? 9 : 3)) % 12, mode: kA.mode === 'major' ? 'minor' : 'major'};
    let best = null;
    [[kA, 'the same key'], [rel, 'the relative key'], [{root: (kA.root + 7) % 12, mode: kA.mode}, 'a fifth above'], [{root: (kA.root + 5) % 12, mode: kA.mode}, 'a fifth below']].forEach(([T, why]) => {
      if(T.mode !== kB.mode) return; let s = (T.root - kB.root + 12) % 12; if(s > 6) s -= 12; if(!best || Math.abs(s) < Math.abs(best.s)) best = {s, why, T};
    });
    return best || {s: 0, why: 'no better key found', T: kB};
  }
  const say = t => { status = t; const e = win && win.querySelector('.mmst'); if(e) e.textContent = t; };

  /* the shape of the two songs, so that they do not fight; the filters stay in place and only glide, so a change of style never clicks */
  function shape(r, mode){
    const ctx = ag.ctx, t = ctx.currentTime, sp = cfg.split;
    if(!r.aNodes){
      const mk = (type, f, q) => { const n = ctx.createBiquadFilter(); n.type = type; n.frequency.value = f; n.Q.value = q; return n; };
      r.aHp = mk('highpass', 10, .7); r.aLp = mk('lowpass', 20000, .7); r.aMid = mk('peaking', 1800, .8); r.aGain = ctx.createGain();
      r.aNodes = [r.aHp, r.aLp, r.aMid, r.aGain];
      try { ag.preG.disconnect(); let prev = ag.preG; r.aNodes.forEach(n => { prev.connect(n); prev = n; }); prev.connect(ag.fxIn); prev.connect(r.aAn); } catch(e){}
    }
    const to = (p, v) => p.setTargetAtTime(v, t, .12);
    let ah = 10, al = 20000, mid = 0, aDb = 0, bh = 10, bl = 20000;
    if(mode === 'vocB'){ bh = 140; mid = -1.5; }        // A's instrumental stays whole, a little room in the middle for B's voice
    else if(mode === 'vocA'){ ah = 120; bl = 20000; mid = 1; }   // A is only a voice: no rumble under it
    else if(mode === 'layer'){ mid = -3; aDb = -1.5; bh = sp * .45; }
    else if(mode === 'bassA'){ al = sp * 1.45; aDb = 1; bh = sp * .85; }
    else { ah = sp * .95; aDb = -1; bl = sp * 1.45; }
    to(r.aHp.frequency, ah); to(r.aLp.frequency, al); to(r.aMid.gain, mid); to(r.aGain.gain, db2g(aDb + cfg.alvl));
    to(r.hp.frequency, bh); to(r.lp.frequency, bl); r.mode = mode;
  }
  /* B's loudness: matched to A, your B level, and a little more when B carries the beat */
  const bGain = r => db2g(r.base + (r.mode === 'bassB' ? 1.5 : 0) + cfg.lvl + (r.trim || 0));
  /* pump: B steps back for a moment on every beat of A, so A's kick stays clear (the two songs sound like one) */
  function pump(r){
    if(!cfg.duck || !plan || isVoc(r.mode)) return;
    const rA = audio.playbackRate || 1, beat = 60 / plan.a.bpm, now = audio.currentTime, t = ag.ctx.currentTime;
    for(let k = Math.ceil((now - plan.a.t0) / beat); plan.a.t0 + k * beat < now + .6 * rA; k++){
      if(k <= (r.lastBeat == null ? -1e9 : r.lastBeat)) continue; r.lastBeat = k;
      const at = t + Math.max(0, (plan.a.t0 + k * beat - now) / rA);
      r.duck.gain.setTargetAtTime(1 - cfg.duck / 100 * .75, at, .012); r.duck.gain.setTargetAtTime(1, at + .07, beat / rA * .18);
    }
  }
  /* trade: every few bars the other song takes the beat */
  function trade(r){
    if(wanted() !== 'trade') return;
    const n = Math.floor((audio.currentTime - r.tEntry) / (4 * 60 / plan.a.bpm) / cfg.swap), m = n % 2 ? 'bassB' : 'bassA';
    if(m !== r.mode){ shape(r, m); r.g.gain.setTargetAtTime(bGain(r), ag.ctx.currentTime, .15); say('Mashup is playing: ' + NAMES[m] + '.'); }
  }
  /* a setting changed while it plays: everything is shaped again at once */
  function reshape(){
    const r = run; if(!r || !r.on) return;
    const w = wanted(); shape(r, w === 'trade' ? (r.mode === 'bassB' ? 'bassB' : 'bassA') : w); r.trim = 0; r.g.gain.setTargetAtTime(bGain(r), ag.ctx.currentTime, .25);
    say('Mashup is playing: ' + NAMES[w] + '.'); paint();
  }
  function clean(r){
    if(!r) return; (r.timers || []).forEach(clearTimeout); clearInterval(r.keep);
    try { r.el.pause(); r.el.removeAttribute('src'); r.el.load(); } catch(e){}
    try { [r.src, r.hp, r.lp, r.pitch, r.g, r.duck, r.bAn, ...(r.ear || [])].forEach(n => n && n.disconnect()); } catch(e){}
    if(r.ear){ r.ear[0].port.onmessage = null; try { ag.preG.disconnect(r.ear[0]); } catch(e){} }
    if(r.alt){ try { r.alt.el.pause(); r.alt.el.removeAttribute('src'); r.alt.el.load(); r.alt.src.disconnect(); r.alt.g.disconnect(); } catch(e){} }
    if(r.aNodes){ try { ag.preG.disconnect(); r.aNodes.forEach(n => n.disconnect()); ag.preG.connect(ag.fxIn); } catch(e){} }   // song A goes back to its own way
  }
  function stop(fast){
    const r = run; if(!r) return; run = null;
    if(fast !== true){
      const t = ag.ctx.currentTime;
      try { r.g.gain.cancelScheduledValues(t); r.g.gain.setValueAtTime(r.g.gain.value, t); r.g.gain.linearRampToValueAtTime(0, t + .6);
        if(r.aGain) r.aGain.gain.setTargetAtTime(1, t, .2);
        if(r.aHp){ r.aHp.frequency.setTargetAtTime(10, t, .2); r.aLp.frequency.setTargetAtTime(20000, t, .2); r.aMid.gain.setTargetAtTime(0, t, .2); } } catch(e){}
      setTimeout(() => clean(r), 750);
    } else clean(r);
    say('Mashup stopped.'); paint();
  }

  const pool = () => {   // what B can be: the queue, then the latest history
    const seen = new Set(cur ? [cur.id] : []), out = [];
    [...queue, ...((typeof data !== 'undefined' && data.history) || []).slice(0, 20), ...((typeof data !== 'undefined' && data.favorites) || []).slice(0, 20)].forEach(t => { if(t && !t.local && !seen.has(t.id)){ seen.add(t.id); out.push(t); } });
    return out.slice(0, 50);
  };

  async function start(){
    if(!(await ensureAudio())){ toast('Play a song first'); return; }
    if(!cur || cur.local){ toast('Play a song from YouTube first: that is song A'); return; }
    if(!B){ toast('Choose song B first'); return; }
    if(run) stop(true);
    const tok = start.tok = {};   // (a newer start makes an older one, still waiting, give up)
    const fromStart = cfg.from !== 'here';
    // from the beginning: song A stops and waits while everything is prepared, then both songs start together
    if(fromStart){ audio.pause(); try { audio.currentTime = 0; } catch(e){} } else if(audio.paused) audio.play().catch(() => {});
    const fail = m => { prog(null); say(m); if(fromStart && start.tok === tok && audio.paused) audio.play().catch(() => {}); };
    const A1 = cur, B1 = B; prog(.03, 'Measuring tempo, bars and key of both songs…');
    let a, b;
    try { [a, b] = await Promise.all([api('/api/mash/' + A1.id + '?dur=' + Math.round(audio.duration || A1.duration || 0)), api('/api/mash/' + B1.id + '?dur=' + Math.round(B1.duration || 0))]); } catch(e){ fail('Could not measure the songs. Check the internet.'); return; }
    if(cur !== A1 || B !== B1 || start.tok !== tok) return;
    if(!a || a.error || !a.bpm || !b || b.error || !b.bpm){ fail('Could not measure one of the songs (' + ((a && a.error) || (b && b.error) || 'no tempo') + ').'); return; }
    const rA = audio.playbackRate || 1, kf = keyFit(a, b), voc = isVoc(eff()) ? eff() : '';
    plan = {a, b, rate: tempoFit(a.bpm * rA, b.bpm), shift: kf.s, why: kf.why, T: kf.T, Aid: A1.id, Bid: B1.id};
    paint(); prog(.1);
    if(voc){ if(!(await sepBoth(A1.id, B1.id, () => start.tok === tok && cur === A1 && B === B1))){ if(start.tok === tok) fail(status); return; }
      const ask = (id, m) => api('/api/mash/' + id + '/parts?bpm=' + m.bpm + '&t0=' + m.t0).catch(() => null); prog(.96, 'Finding the sung phrases and the real beats…'); const [pa, pb] = await Promise.all([ask(A1.id, a), ask(B1.id, b)]); if(cur !== A1 || B !== B1 || start.tok !== tok) return;
      plan.pa = pa && !pa.error ? pa : null; plan.pb = pb && !pb.error ? pb : null; }
    prog(.97, 'Loading song B…');
    const ctx = ag.ctx, el = new Audio(); el.crossOrigin = 'anonymous'; el.preload = 'auto'; el.preservesPitch = true; el.playbackRate = plan.rate;
    const src = ctx.createMediaElementSource(el), hp = ctx.createBiquadFilter(), lp = ctx.createBiquadFilter(), g = ctx.createGain(), duck = ctx.createGain(), bAn = ctx.createAnalyser(), aAn = ctx.createAnalyser();
    hp.type = 'highpass'; lp.type = 'lowpass'; hp.frequency.value = 20; lp.frequency.value = 20000; g.gain.value = 0; bAn.fftSize = aAn.fftSize = 4096;
    let pitch = null; try { if(await workletReady){ pitch = new AudioWorkletNode(ctx, 'mm-mash-pitch', {outputChannelCount: [2], channelCount: 2, channelCountMode: 'explicit'}); pitch.parameters.get('ratio').value = Math.pow(2, plan.shift / 12); } } catch(e){ pitch = null; }
    src.connect(hp); hp.connect(lp); let last = lp; if(pitch){ lp.connect(pitch); last = pitch; } last.connect(g); g.connect(duck); duck.connect(ag.fxIn); g.connect(bAn);
    const r = run = {el, src, hp, lp, pitch, g, duck, bAn, aAn, timers: [], aNodes: null, A: A1, B: B1, trim: 0, voc, sung: voc && plan.pb ? plan.pb.sung : null};
    if(fromStart){   // both from the beginning: the first downbeat of B lands on the first downbeat of A (B waits if its intro is shorter)
      const first = (t0, bpm) => { const bar = 240 / bpm; return ((t0 % bar) + bar) % bar; };   // (t0 is a downbeat somewhere in the song: the first one is within one bar of the start)
      const a0 = first(a.t0, a.bpm), b0 = first(b.t0, b.bpm);
      r.entry = Math.max(0, a0 - b0 * rA / plan.rate);
      r.pos = Math.max(0, b0 - (a0 - r.entry) * plan.rate / rA);
      if(voc === 'vocB' && r.sung && r.sung.length){ const bar = 240 / b.bpm, n = Math.floor((r.sung[0][0] - r.pos) / bar / 4) - 1; if(n > 0) r.pos += n * 4 * bar; }   // (a long intro without a voice: the singer comes in after one part of A)
    } else {
      const pB = 60 / b.bpm, want = Math.max(4, cfg.start / 100 * (B1.duration || b.dur || 200));
      const step = b.p0 == null ? pB * 4 : pB * 16, from = b.p0 == null ? b.t0 : b.p0;
      r.pos = from + Math.ceil((want - from) / step) * step;   // where a new part of B begins (or at least on a bar)
    }
    el.addEventListener('loadedmetadata', () => { try { el.currentTime = r.pos; } catch(e){} }, {once: true});
    el.src = voc ? '/api/sep/' + encodeURIComponent(B1.id) + '/' + (voc === 'vocB' ? 'voc' : 'inst') : '/api/proxy/' + encodeURIComponent(B1.id); el.load();
    if(voc){   // A's separated part, in a second player (it joins A's shaping chain when the mashup starts)
      const ae = new Audio(); ae.crossOrigin = 'anonymous'; ae.preload = 'auto';
      const as = ctx.createMediaElementSource(ae), agn = ctx.createGain(); as.connect(agn);
      ae.src = '/api/sep/' + encodeURIComponent(A1.id) + '/' + (voc === 'vocB' ? 'inst' : 'voc'); ae.load();
      r.alt = {el: ae, src: as, g: agn};
    }
    let n = 0; const wait = setInterval(() => {
      n++; if(run !== r){ clearInterval(wait); return; }
      if(n > 220){ clearInterval(wait); stop(true); fail('Song B did not load. Try again.'); return; }
      if(el.readyState >= 3 && !el.seeking && Math.abs(el.currentTime - r.pos) < .5 && (!r.alt || r.alt.el.readyState >= 1)){
        clearInterval(wait); prog(null);
        if(fromStart){ try { audio.currentTime = 0; } catch(e){} audio.play().catch(() => {}); go(r, r.entry); } else go(r);
      }
    }, 200); r.timers.push(wait);
  }
  function go(r, fixed){
    const a = plan.a, rA = audio.playbackRate || 1, bar = 4 * 60 / a.bpm, barReal = bar / rA;
    const tNow = audio.currentTime, nextBar = a.t0 + Math.ceil((tNow + 1.2 - a.t0) / bar) * bar;
    let phrase = a.p0 == null ? nextBar : a.p0 + Math.ceil((tNow + 1.2 - a.p0) / (bar * 4)) * bar * 4;   // B likes to come in where a new part of A begins
    if((phrase - tNow) / rA > 10) phrase = nextBar;
    const tEntry = fixed != null ? fixed : phrase;
    const whole = cfg.bars >= 68, bLeft = ((r.B.duration || plan.b.dur || 0) - r.pos) / plan.rate * rA;   // (how much of A's time B still lasts)
    const bars = whole ? Math.max(4, Math.floor(Math.min((audio.duration || 0) - tEntry, bLeft > 0 ? bLeft : 1e9) / bar) - 1) : Math.max(4, cfg.bars);
    if(!whole && audio.duration && tEntry + bars * bar > audio.duration - 2){ say('Song A is too close to its end for this many bars. Use fewer bars or start earlier.'); stop(true); return; }
    r.tEntry = tEntry; r.barReal = barReal; say(fixed != null ? 'Starting both songs…' : 'Waiting for the next bar of song A…');
    if(r.alt){ try { r.alt.el.currentTime = tEntry; } catch(e){} r.alt.el.playbackRate = rA; }
    r.timers.push(setTimeout(() => {
      if(run !== r) return; const ctx = ag.ctx, t = ctx.currentTime;
      r.el.play().catch(() => {}); const w = wanted(); shape(r, w === 'trade' ? 'bassA' : w);
      if(r.alt){   // from this bar on, A is heard from its separated part: the main player's own sound is switched off until the end
        r.alt.el.volume = audio.volume; r.alt.g.gain.value = typeof lvGain === 'number' ? lvGain : 1;
        try { ag.preG.disconnect(); r.alt.g.connect(r.aHp); } catch(e){}
        r.alt.el.play().catch(() => {});
      }
      r.base = clamp(a.loud + (typeof lvGain === 'number' && lvGain > 0 ? 20 * Math.log10(lvGain) : 0) - plan.b.loud, -14, 9); r.lastBeat = null;   // (A is heard with its leveling gain, B is not leveled)
      r.g.gain.cancelScheduledValues(t); r.g.gain.setValueAtTime(0, t); r.g.gain.linearRampToValueAtTime(bGain(r), t + Math.max(.05, cfg.fade * barReal));
      r.on = performance.now(); say('Mashup is playing: ' + NAMES[w] + ', ' + (whole ? 'the whole song' : bars + ' bars') + '.'); paint();
      listen(r);   // (after shape(): that is where A's own wiring is made)
      r.timers.push(setTimeout(() => lock(r, true), 350));
      if(r.alt) r.timers.push(setTimeout(() => altSync(r), 300));
      let tick = 0; r.keep = setInterval(() => { altSync(r); if(audio.paused) return; pump(r); trade(r); follow(r); gaps(r); if(++tick % 3) return; lock(r, false); level(r); if(audio.currentTime >= tEntry + (bars + 1) * bar) { if(run === r) stop(); } }, 230);   // (it ends after the bars of song A, so pausing never cuts it short)
    }, Math.max(0, (tEntry - tNow) * 1000 / rA - 25)));
    r.waiting = true;
  }
  /* you pause the player: song B pauses with it; you play again: B goes on, locked to A's beats again */
  audio.addEventListener('pause', () => {
    const r = run; if(!r) return;
    if(!r.on){ (r.timers || []).forEach(clearTimeout); r.timers = []; r.held = true; say('Paused. The mashup starts when you press play.'); return; }
    r.el.pause(); if(r.alt) r.alt.el.pause(); r.lastBeat = null; say('Paused together with the player.'); try { r.duck.gain.cancelScheduledValues(ag.ctx.currentTime); r.duck.gain.value = 1; } catch(e){}
  });
  audio.addEventListener('play', () => {
    const r = run; if(!r) return;
    if(r.held){ r.held = false; setTimeout(() => { if(run === r && !audio.paused) go(r); }, 250); return; }
    if(r.on) say('Mashup is playing: ' + NAMES[r.mode] + '.');
    if(r.on){ altSync(r); r.el.play().then(() => setTimeout(() => lock(r, true), 300)).catch(() => {}); }
  });
  audio.addEventListener('seeked', () => { const r = run; if(r && r.on){ r.lastBeat = null; try { r.duck.gain.cancelScheduledValues(ag.ctx.currentTime); r.duck.gain.value = 1; } catch(e){} setTimeout(() => lock(r, true), 200); } });
  /* B stays on A's beats: the place B should be at is worked out from A's clock; a small error is smoothed away with a tiny speed change, a big one at the start by a jump */
  function lock(r, first){
    if(run !== r || r.el.paused || audio.paused || !plan) return;
    const rA = audio.playbackRate || 1, expect = r.pos + (audio.currentTime - r.tEntry) / rA * plan.rate + (r.nudge || 0) + (r.auto || 0) + (plan.pb ? bend(plan.pb.drift, r.el.currentTime) - bend(plan.pb.drift, r.pos) : 0) - (plan.pa ? (bend(plan.pa.drift, audio.currentTime) - bend(plan.pa.drift, r.tEntry)) * plan.rate / rA : 0), err = r.el.currentTime - expect;
    if(first && Math.abs(err) > .02){ try { r.el.currentTime = expect + .02; } catch(e){} return; }
    if(Math.abs(err) > .25){ try { r.el.currentTime = expect; } catch(e){} r.el.playbackRate = plan.rate; }
    else r.el.playbackRate = plan.rate * (1 - clamp(err * .35, -.015, .015));
  }
  const rms = an => { const d = new Float32Array(an.fftSize); an.getFloatTimeDomainData(d); let s = 0; for(let i = 0; i < d.length; i++) s += d[i] * d[i]; return 10 * Math.log10(s / d.length + 1e-12); };
  /* the loudness balance: B is held at the loudness of A (plus your B LEVEL), moving slowly */
  function level(r){
    if(run !== r || !cfg.auto || audio.paused || r.el.paused || performance.now() - r.on < Math.max(1, cfg.fade) * r.barReal * 1000) return;
    const da = rms(r.aAn), dbb = rms(r.bAn); if(da < -48 || dbb < -55) return;   // (a quiet moment tells nothing)
    r.trim = clamp(r.trim + clamp((da + cfg.lvl - dbb) * .18, -1.2, 1.2), -9, 9);
    r.g.gain.setTargetAtTime(bGain(r), ag.ctx.currentTime, .35);
  }

  /* ---------------- the window ---------------- */
  function open(){
    if(win && !win.isConnected) win = null;
    if(win){ close(); return; }
    win = document.createElement('div'); win.id = 'mashWin'; document.body.appendChild(win); wire(); paint(); requestAnimationFrame(() => win && win.classList.add('open'));
    let dx = 0, dy = 0, mv = false;
    win.addEventListener('pointerdown', e => { const h = e.target.closest('.mmh'); if(!h || e.target.closest('button')) return; mv = true; const rc = win.getBoundingClientRect(); dx = e.clientX - rc.left; dy = e.clientY - rc.top; win.setPointerCapture(e.pointerId); });
    win.addEventListener('pointermove', e => { if(!mv) return; win.style.left = Math.max(0, e.clientX - dx) + 'px'; win.style.top = Math.max(0, e.clientY - dy) + 'px'; win.style.transform = 'none'; });
    win.addEventListener('pointerup', () => { mv = false; });
  }
  /* the same mashup as a page of FX Studio */
  function mount(box){
    if(win && win.isConnected && !win.classList.contains('emb')) close();
    win = document.createElement('div'); win.id = 'mashWin'; win.className = 'emb'; box.appendChild(win); wire(); paint(); if(cur && !cur.local) askSep(cur.id);
  }
  function wire(){    win.addEventListener('click', e => {
      const b = e.target.closest('[data-m]'); if(!b) return; const k = b.dataset.m;
      if(k === 'close') close(); else if(k === 'go') start(); else if(k === 'stop') stop();
      else if(plan && run){ run.manual = true; syncSay(run, 'Beat follow: paused for this mashup, you are placing B by hand.'); const beat = 60 / plan.b.bpm; run.nudge = (run.nudge || 0) + ({bm: -beat, bp: beat, nm: -.015, np: .015}[k] || 0); lock(run, true); }
    });
    win.addEventListener('input', e => {
      const k = e.target.dataset.s; if(!k) return; const v = +e.target.value;
      if(['bars', 'lvl', 'alvl', 'split', 'fade', 'duck', 'swap', 'start'].includes(k)){ cfg[k] = v; save(); if(run && run.on){ if(k === 'lvl') run.g.gain.setTargetAtTime(bGain(run), ag.ctx.currentTime, .1); else if(k === 'alvl' || k === 'split') shape(run, run.mode); else if(k === 'duck' && !v){ run.duck.gain.cancelScheduledValues(ag.ctx.currentTime); run.duck.gain.setTargetAtTime(1, ag.ctx.currentTime, .05); } } }
      else if(k === 'rate' && plan){ plan.rate = v; if(run){ run.el.playbackRate = v; run.pos = run.el.currentTime - (audio.currentTime - run.tEntry) / (audio.playbackRate || 1) * v; run.nudge = 0; } }
      else if(k === 'shift' && plan){ plan.shift = v; if(run && run.pitch) run.pitch.parameters.get('ratio').setTargetAtTime(Math.pow(2, v / 12), ag.ctx.currentTime, .05); }
      const o = e.target.parentElement.querySelector('b'); if(o) o.textContent = fmt(k, v);
    });
    win.addEventListener('change', e => {
      const k = e.target.dataset.c; if(!k) return;
      if(k === 'b'){ B = pool().find(t => t.id === e.target.value) || null; sepPrefetch(); if(run){ toast('New song B: the mashup is made again'); start(); } }
      else if(k === 'mode'){
        const old = cfg.mode; cfg.mode = e.target.value; save(); sepPrefetch();
        if(run && (isVoc(old) || run.voc || isVoc(eff()))){ toast('The mashup is made again in the new style'); start(); }   // (a voice mode plays other files: it is started again)
        else if(run && run.on){ reshape(); toast('The mashup is rebuilt in the new style'); } else { paint(); if(run) toast('It starts in the new style'); } }
      else if(k === 'auto'){ cfg.auto = e.target.checked; save(); }
      else if(k === 'follow'){ cfg.follow = e.target.checked; save(); if(run && run.on){ if(cfg.follow){ run.manual = false; listen(run); } else { run.drift = 0; syncSay(run, ''); } } }
      else if(k === 'from'){ cfg.from = e.target.value; save(); paint(); }
    });
  }
  function close(){ if(!win || win.classList.contains('emb')) return; const w = win; win = null; w.classList.remove('open'); setTimeout(() => w.remove(), 200); }
  const fmt = (k, v) => k === 'bars' && +v >= 68 ? 'whole song' : k === 'bars' || k === 'swap' ? v + ' bars' : k === 'fade' ? (+v ? v + (+v === 1 ? ' bar' : ' bars') : 'at once') : k === 'duck' ? v + ' %' : k === 'split' ? v + ' Hz' : k === 'lvl' || k === 'alvl' ? (v > 0 ? '+' : '') + v + ' dB' : k === 'start' ? v + ' %' : k === 'rate' ? (+v).toFixed(3) + '×' : (v > 0 ? '+' : '') + v + ' st';
  function paint(){
    if(!win) return;
    const list = pool(), card = (tag, t, m) => `<div class="mmsong"><i>${tag}</i><div><b>${esc2(t ? t.title : 'Nothing playing')}</b><span>${m ? Math.round(m.bpm * 10) / 10 + ' BPM · ' + keyName(m) : 'not measured yet'}</span></div></div>`;
    const sl = (label, k, min, max, step, v, off) => `<label class="mmsl${off ? ' off' : ''}"><span>${label}</span><input type="range" data-s="${k}" min="${min}" max="${max}" step="${step}" value="${v}"${off ? ' disabled' : ''}><b>${fmt(k, v)}</b></label>`;
    const more = !!win.querySelector('.mmmore[open]'), emb = win.classList.contains('emb');
    win.innerHTML = `${emb ? '' : '<div class="mmh"><span class="mmlogo">MASHUP</span><button data-m="close" title="Close">×</button></div>'}
      <div class="mmbody">
        <div class="mmsongs">${card('A', cur, plan && cur && plan.Aid === cur.id ? plan.a : null)}${card('B', B, plan && B && plan.Bid === B.id ? plan.b : null)}</div>
        <label class="mmsel"><span>SONG B</span><select data-c="b"><option value="">— choose a song —</option>${list.map(t => `<option value="${esc2(t.id)}"${B && B.id === t.id ? ' selected' : ''}>${esc2(t.title.slice(0, 60))}</option>`).join('')}</select></label>
        <label class="mmsel"><span>STYLE</span><select data-c="mode">${STYLES2.map(([v, n]) => `<option value="${v}"${cfg.mode === v ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
        ${plan ? `<p class="mmfit">B speed ${plan.rate.toFixed(3)}× · key ${(plan.shift > 0 ? '+' : '') + plan.shift} st → ${KEYS[plan.T.root]} ${plan.T.mode} (${plan.why})${cfg.mode === 'auto' ? eff() === 'vocB' ? '<br>Auto picked: ' + NAMES.vocB + ' (the cleanest way)' : '<br>Auto picked: ' + NAMES[pick(plan.a, plan.b).mode] + ' (' + pick(plan.a, plan.b).why + ')' : ''}</p>` : ''}
        <label class="mmck"><input type="checkbox" data-c="follow"${cfg.follow ? ' checked' : ''}> Follow A's beat while playing (B is moved onto A's real hits)</label>
        <label class="mmsel"><span>START</span><select data-c="from"><option value="start"${cfg.from !== 'here' ? ' selected' : ''}>Both songs from the beginning (A waits while it is prepared)</option><option value="here"${cfg.from === 'here' ? ' selected' : ''}>B joins at the next bar of A, A keeps playing</option></select></label>
        ${sl('Length', 'bars', 8, 68, 4, cfg.bars)}${sl('B level', 'lvl', -12, 4, 1, cfg.lvl)}${sl('B starts at', 'start', 0, 85, 1, cfg.start, cfg.from !== 'here')}
        <details class="mmmore"${more ? ' open' : ''}><summary>More settings</summary><div>
        ${sl('A level', 'alvl', -9, 4, 1, cfg.alvl)}${sl('Split', 'split', 150, 800, 10, cfg.split)}${sl('Pump', 'duck', 0, 80, 5, cfg.duck)}
        ${sl('B fades in', 'fade', 0, 8, 1, cfg.fade)}${sl('Trade every', 'swap', 4, 16, 4, cfg.swap)}
        ${sl('B speed', 'rate', .6, 1.6, .001, plan ? plan.rate : 1, !plan)}${sl('Key shift', 'shift', -6, 6, 1, plan ? plan.shift : 0, !plan)}
        <label class="mmck"><input type="checkbox" data-c="auto"${cfg.auto ? ' checked' : ''}> Keep both songs balanced in loudness by itself</label></div></details>
        <div class="mmbtns"><button class="mmgo" data-m="go">▶ ${run ? 'Make it again' : 'Mashup'}</button><button data-m="stop">■ Stop</button><span></span><button data-m="bm" title="B one beat earlier">◀ beat</button><button data-m="bp" title="B one beat later">beat ▶</button><button data-m="nm" title="B a little earlier">◀ ms</button><button data-m="np" title="B a little later">ms ▶</button></div>
        <div class="mmprog"${progF == null ? ' hidden' : ''}><i style="width:${Math.round((progF || 0) * 100)}%"></i></div>
        <p class="mmst">${esc2(status)}</p>
        <p class="mmsync">${esc2(run && cfg.follow ? run.syncText || '' : '')}</p>
        <p class="mmtip">With the voice engine the singer of B is laid on the music of A: phrase by phrase, on the real beats, without long silences. Songs with a clear beat and a close tempo fit best. If it sounds wrong, try B speed at half or double, or another key shift.</p>
      </div>`;
  }
  window.mashMount = mount; window.mashRunning = () => !!run; window.mashStop = () => stop();
  window.mashOpen = () => { if(typeof fxOpen === 'function') fxOpen('mash'); else open(); };   // a page of Effects Studio
  MM.on('trackstart', () => { if(run) stop(true); plan = null; paint(); });   // song A changed: the mashup ends

  // (no button of its own on the player: Mashup is a page of FX Studio, and it is in the ⋯ menu)
})();
