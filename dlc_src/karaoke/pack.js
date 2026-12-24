/* Karaoke add-on (experimental).
   1. "Prepare" takes the singer out of the song. It works on the whole song, one short slice of sound at a time (this is why it needs about a minute):
      what sits in the middle of the stereo picture and keeps going (a voice, held notes) is taken out, while the drums (short hits) and the bass stay,
      and everything on the sides stays as it is.
   2. "Record" plays that version and records you at the same moment, with the words of the song on the screen.
   3. The mix is put together here (nothing is uploaded), you listen to it, and "Save as MP3" puts it in your music folder. */
(function(){
  IC.mic = 'M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm5.3-3c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.48 6-3.3 6-6.72h-1.7z';
  const btn = document.createElement('button');
  btn.className = 'cb'; btn.id = 'kkBtn'; btn.dataset.ic = 'mic'; btn.title = 'Karaoke (experimental): sing along to this song without its singer'; btn.innerHTML = ic('mic');
  $('#authorMixBtn').insertAdjacentElement('afterend', btn);
  const panel = document.createElement('section'); panel.id = 'karPanel'; panel.className = 'lywin'; panel.hidden = true; ($('#cmid') || document.body).appendChild(panel);
  const cmid = $('#cmid');
  function show(on){ panel.hidden = !on; if(cmid) cmid.classList.toggle('kkopen', on); btn.classList.toggle('on', on); }

  /* ---------- the panel ---------- */
  const kk = {st:'start', ctx:null, inst:null, worker:null, voice:null, vol:1, ivol:1, vpos:0, ipos:0, T:0, pk:null, autoG:1, mix:null, mixUrl:'', track:null, prog:0, msg:'', lat:.06, guide:true, mode:'inst', orig:null};
  const say = s => { kk.msg = s; const m = $('#kkMsg'); if(m) m.textContent = s; };
  function linesHtml(tr){   // the words, big, on a colour gradient: the same look as the lyrics page
    const d = typeof lyricsMem !== 'undefined' ? lyricsMem[tr.id] : null;
    if(!d || !d.lines || !d.lines.length) return `<div class="ly on" style="text-align:center;opacity:.7">${d ? 'No words for this song. Sing it from memory!' : 'Looking for the words…'}</div>`;
    return d.lines.map((l, i) => `<div class="ly${l.gap ? ' gap' : ''}" data-i="${i}">${l.gap ? '• • •' : typeof lyWords === 'function' ? lyWords(l.x) : esc(l.x)}</div>`).join('');
  }
  function stepper(){
    const s = kk.st, a = (s === 'start' || s === 'prep') ? 1 : ((s === 'ready' && !kk.mix) || s === 'count' || s === 'rec') ? 2 : 3;
    return '<div class="kksteps">' + ['Prepare', 'Record', 'Mix'].map((n, i) => `<div class="kkst${i + 1 < a ? ' done' : i + 1 === a ? ' on' : ''}"><i>${i + 1 < a ? '&#10003;' : i + 1}</i><span>${n}</span></div>`).join('<u></u>') + '</div>';
  }
  /* skipping the intro: where the first words are (from the lyrics) */
  const firstWords = tr => { const d = tr && typeof lyricsMem !== 'undefined' ? lyricsMem[tr.id] : null; return d && d.lines && d.lines.length ? d.lines[0].t : 0; };
  const skipOff = () => { const f = firstWords(kk.track); return kk.skip !== false && f > 10 ? Math.max(0, f - 4) : 0; };
  const introTxt = () => { const o = skipOff(); return o > 0 ? 'The first ' + Math.round(o) + ' seconds (the intro) are skipped.' : (firstWords(kk.track) > 10 ? 'The whole intro plays.' : ''); };
  function paint(){
    const s = kk.st, t = kk.track ? kk.track.title : '', g = typeof lyGrad === 'function' ? lyGrad((kk.track && kk.track.id) || 'karaoke') : ['hsl(262 70% 40%)', 'hsl(310 70% 22%)'];
    const head = sub => `<div class="lyhead kkhead"><span class="kkmic">${ic('mic')}</span><div><b>${esc(t)}</b><span class="s">${sub}</span></div><span class="lybadge">Karaoke</span><button class="lyx" data-kk="close" title="Close">&times;</button></div>`;
    const sty = `--g1:${g[0]};--g2:${g[1]}`;
    if(s === 'count' || s === 'rec'){
      panel.innerHTML = `<div class="kkroot kkrec" style="${sty}">${typeof lyFlow !== 'undefined' ? `<div class="lyflow" aria-hidden="true" style="--lyimg:${esc(lyFlow.style.getPropertyValue('--lyimg') || 'none')}"><i></i><i></i><i></i><i></i><b></b></div>` : ''}<div class="kkscroll" style="flex:none;padding-bottom:0">${head(s === 'count' ? 'Get ready…' : '<i class="kkdot"></i>Recording… sing!')}</div>
        <div id="kkCount"></div><div id="kkLines"><div class="kkpad"></div>${linesHtml(kk.track)}<div class="kkpad"></div></div>
        <div class="kkbar"><div class="kkmeter"><i id="kkLvl"></i></div><button class="kkbtn ghost" data-kk="skip" id="kkSkip" title="Jump to just before the first words" hidden>Skip intro &#9193;</button><button class="kkbtn stop" data-kk="stop">&#9632; Stop</button></div></div>`;
      kk.lyN = -1; kk.lyHad = !!(typeof lyricsMem !== 'undefined' && lyricsMem[kk.track.id]);
      return;
    }
    let body = '';
    if(s === 'start') body = `<div class="kkcard"><h4>Prepare the song</h4><p><b>Auto instrumental</b> takes the singer out of the song right now with an AI model on this PC (about 15 seconds, instant the next time). <b>Find one on YouTube</b> looks for a studio instrumental first, which can sound cleaner, and makes it by itself when there is none. Headphones work best.</p>
      <button class="kkbtn" data-kk="auto" title="The app takes the singer out of the song itself, about 15 seconds">&#10024; Auto instrumental</button>
      <button class="kkbtn ghost" data-kk="prep" title="Looks for a studio instrumental on YouTube first (better sound); if there is none, the app makes it itself">Find one on YouTube</button></div>`;
    else if(s === 'prep'){ const pc = Math.round(kk.prog * 100); body = `<div class="kkcard"><h4>Preparing the song…</h4><div class="kkprog"><i id="kkBar" style="width:${pc}%"></i></div><div class="kkpct"><span>Searching and lining up</span><b id="kkPct">${pc}%</b></div>
      <p class="kkdim">You can close this panel and keep using the app. It tells you when the song is ready.</p><button class="kkbtn ghost" data-kk="cancel">Cancel</button></div>`; }
    else if(s === 'ready') body = `<div class="kkcard"><h4>${kk.mix ? 'Record again' : 'Ready to sing'}</h4>
      ${kk.fileUrl ? '<label class="kksw"><input type="checkbox" data-kk-sing' + (kk.singer ? ' checked' : '') + '><span class="kknob"></span><span>Take the singer out of the song that is playing<small>The instrumental plays instead of the original, in time with it. Switch it off to hear the singer again.</small></span></label>' : ''}<p>After a 3 second countdown the song starts and the words show up big while you sing. ${introTxt()}</p>
      <label class="kksw"><input type="checkbox" data-kk-skip${kk.skip !== false ? ' checked' : ''}><span class="kknob"></span><span>Skip the intro<small>Starts a few seconds before the first words, so you do not wait. You can also press Skip while it plays.</small></span></label>
      <label class="kksw"><input type="checkbox" data-kk-guide${kk.guide ? ' checked' : ''}><span class="kknob"></span><span>Hear the original singer while I record<small>Use headphones. The singer is taken out again in the mix.</small></span></label>
      <button class="kkbtn rec" data-kk="rec">&#9679; ${kk.mix ? 'Record again' : 'Record'}</button></div>`;
    if(s === 'ready' && kk.mix) body += `<div class="kkcard"><h4>Your mix</h4><p class="kkhint">Drag a track left or right to move it (it stops on every 10 ms), or use the arrows for exactly 10 ms (Shift: 100 ms). Double-click it to put it back. Volume goes up to 500%.</p>
      ${laneHtml('i', 'The song, without the singer')}${laneHtml('v', 'Your voice')}
      <div class="kkseg"><label><input type="radio" name="kkMode" value="smart"${kk.mode === 'smart' ? ' checked' : ''}><span>Original song, with the singer taken out only where I sing</span></label>
      <label><input type="radio" name="kkMode" value="inst"${kk.mode === 'inst' ? ' checked' : ''}><span>No singer anywhere, only me</span></label></div>
      <label class="kksw"><input type="checkbox" data-kk-enh${kk.enh !== false ? ' checked' : ''}><span class="kknob"></span><span>Make my voice sound good<small>Cleans the noise, makes the words crisp, evens out loud and soft words, adds a little room, and lowers the music a bit while you sing. It cannot fix wrong notes.</small></span></label>
      ${kk.enh !== false ? deskHtml() : ''}
      <audio id="kkPrev" controls src="${kk.mixUrl}"></audio>
      <button class="kkbtn wide" data-kk="save">Save as MP3</button></div>`;
    panel.innerHTML = `<div class="kkroot" style="${sty}"><div class="kkscroll">${head('Sing along without the singer')}${stepper()}${body}<p class="kkmsg" id="kkMsg">${esc(kk.msg)}</p></div></div>`;
    const pv = $('#kkPrev'); if(pv) pv.addEventListener('play', () => audio.pause());
    drawLanes();
  }
  /* ---------- the two tracks ---------- */
  const posOf = w => w === 'v' ? kk.vpos : kk.ipos, volOf = w => w === 'v' ? kk.vol : kk.ivol;
  const posTxt = p => (p >= 0 ? '+' : '') + p.toFixed(2) + ' s';   // (a track always sits on a whole 10 ms step)
  const snap10 = p => Math.round(p * 100) / 100;
  function laneHtml(w, name){
    const v = Math.round(volOf(w) * 100);
    return `<div class="kktr ${w}"><div class="kkth"><b>${name}</b><span class="kknudge"><button class="kknb" data-kkn="${w}" data-d="-0.01" title="10 ms earlier (Shift: 100 ms)">&#9664;</button><span class="kkpos" id="kkPos${w}">${posTxt(posOf(w))}</span><button class="kknb" data-kkn="${w}" data-d="0.01" title="10 ms later (Shift: 100 ms)">&#9654;</button></span></div>
      <div class="kkvol"><input type="range" data-kkv="${w}" min="0" max="500" step="5" value="${v}"><output id="kkOut${w}">${v}%</output></div>
      <div class="kklane"><canvas class="kkblk ${w}" data-w="${w}" width="900" height="56"></canvas></div></div>`;
  }
  function drawLanes(){
    panel.querySelectorAll('.kkblk').forEach(c => {
      const w = c.dataset.w, pk = kk.pk && kk.pk[w], g = c.getContext('2d'); if(!pk) return;
      const sc = w === 'v' ? kk.autoG * kk.vol : kk.ivol; g.clearRect(0, 0, c.width, c.height); g.fillStyle = getComputedStyle(c).color;
      for(let x = 0; x < pk.length; x++){ const h = Math.min(1, pk[x] * sc) * 27 + 1; g.fillRect(x, 28 - h, 1, h * 2); }
      c.style.transform = 'translateX(' + (kk.T ? posOf(w) / kk.T * 100 : 0) + '%)';
    });
  }
  function remix(){ if(!kk.voice) return; makeMix(); const pv = $('#kkPrev'); if(pv){ const t = pv.currentTime, was = !pv.paused; pv.src = kk.mixUrl; pv.currentTime = t; if(was) pv.play().catch(() => {}); } }
  function setPos(w, p, commit){
    if(w === 'v') kk.vpos = p; else kk.ipos = p;
    const l = $('#kkPos' + w); if(l) l.textContent = posTxt(p);
    const c = panel.querySelector('.kkblk.' + w); if(c) c.style.transform = 'translateX(' + (kk.T ? p / kk.T * 100 : 0) + '%)';
    if(commit) remix();
  }
  let drag = null;
  panel.addEventListener('pointerdown', e => { const c = e.target.closest('.kkblk'); if(!c) return; const w = c.dataset.w; drag = {c, w, x0: e.clientX, p0: posOf(w), p: posOf(w), W: c.parentNode.clientWidth || 600}; try { c.setPointerCapture(e.pointerId); } catch(x){} e.preventDefault(); });
  panel.addEventListener('pointermove', e => { if(!drag) return; drag.p = snap10(Math.max(-20, Math.min(20, drag.p0 + (e.clientX - drag.x0) / drag.W * kk.T))); setPos(drag.w, drag.p, false); });
  panel.addEventListener('pointerup', () => { if(!drag) return; const d = drag; drag = null; setPos(d.w, d.p, true); });
  let nudgeT;
  panel.addEventListener('click', e => {   // the little arrows: move a track by exactly 10 ms (Shift: 100 ms)
    const b = e.target.closest('[data-kkn]'); if(!b) return;
    const w = b.dataset.kkn, p = snap10(Math.max(-20, Math.min(20, posOf(w) + (+b.dataset.d) * (e.shiftKey ? 10 : 1))));
    setPos(w, p, false); clearTimeout(nudgeT); nudgeT = setTimeout(remix, 350);   // (a quick series of clicks mixes once)
  });
  panel.addEventListener('dblclick', e => { const c = e.target.closest('.kkblk'); if(c) setPos(c.dataset.w, 0, true); });
  let fxT = 0;
  panel.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.kkfx; if(!k) return; const u = (FX_UI.find(x => x[0] === k) || [])[5]; kk.fx[k] = +e.target.value; kk.fxPre = ''; const o = $('#kkfx-' + k); if(o) o.textContent = fxVal(k, kk.fx[k], u); fxSave(); clearTimeout(fxT); fxT = setTimeout(remix, 450); });
  panel.addEventListener('click', e => { const b = e.target.closest('[data-kkpre]'); if(!b) return; const p = FX_PRE[b.dataset.kkpre]; kk.fx = Object.assign({}, FX_DEF, p); delete kk.fx.name; kk.fxPre = b.dataset.kkpre; kk.enh = true; fxSave(); remix(); paint(); });
  panel.addEventListener('input', e => { const w = e.target.dataset && e.target.dataset.kkv; if(!w) return; const v = e.target.value / 100; if(w === 'v') kk.vol = v; else kk.ivol = v; const o = $('#kkOut' + w); if(o) o.textContent = e.target.value + '%'; drawLanes(); });
  function open(){
    if(!cur){ toast('Play a song first'); return; }
    if(kk.track && kk.track.id !== cur.id && kk.st !== 'prep'){ kk.st = 'start'; kk.inst = null; kk.mix = null; kk.mixUrl = ''; kk.msg = ''; }
    if(kk.st === 'start' || !kk.track) kk.track = cur;
    if(kk.st === 'start' && kk.inst) kk.st = 'ready';
    if(typeof ly !== 'undefined' && ly.open && typeof closeLyrics === 'function') closeLyrics(false);   // (the lyrics and the karaoke share the right half)
    show(true); paint();
    if(kk.track) fetchLyrics(kk.track);   // (so the words are there when you start singing; saved songs are looked up by their title)
  }
  function close(){ if(kk.st === 'count' || kk.st === 'rec') stop(true); const pv = $('#kkPrev'); if(pv) pv.pause(); show(false); }

  /* the AI way: the app's own program takes the singer out with a small AI model on this PC (drums and bass stay) */
  async function prepAI(t){
    try {
      const r = await fetch('/api/karaoke/separate', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({...(t.local ? {local:t.local, title:t.title || ''} : {id:t.id, title:t.title || '', artist:(typeof authorOf === 'function' ? authorOf(t) : t.channel) || ''}), auto: !!kk.autoOnly})}).then(x => x.json());
      if(!r.id) throw new Error(r.error || 'could not start');
      for(;;){
        await new Promise(res => setTimeout(res, 700));
        if(kk.st !== 'prep') return null;
        const j = await fetch('/api/karaoke/job/' + r.id).then(x => x.json());
        if(j.status === 'error') throw new Error(j.error || 'failed');
        if(j.eta){ if(!kk.etaT || kk.etaV !== j.eta){ kk.etaT = performance.now(); kk.etaV = j.eta; } kk.prog = Math.min(.95, (performance.now() - kk.etaT) / 1000 / j.eta); } else kk.prog = Math.min(.1, kk.prog + .01);
        const bar = $('#kkBar'); if(bar) bar.style.width = Math.round(kk.prog * 100) + '%';
        const pc = $('#kkPct'); if(pc) pc.textContent = Math.round(kk.prog * 100) + '%';
        say(j.step || '');
        if(j.status === 'done'){ kk.note = j.note || ''; break; }
      }
      const dec = async u => { const ab = await kk.ctx.decodeAudioData(await (await fetch(u)).arrayBuffer()); return {L: ab.getChannelData(0).slice(), R: (ab.numberOfChannels > 1 ? ab.getChannelData(1) : ab.getChannelData(0)).slice(), sr: ab.sampleRate}; };
      kk.fileUrl = '/api/karaoke/file/' + r.id;
      const inst = await dec('/api/karaoke/file/' + r.id), orig = await dec('/api/karaoke/file/' + r.id + '?orig=1');
      inst.orig = orig; inst.lag = lagOf(orig, inst); return inst;
    } catch(e){ kk.aiErr = String(e && e.message || e); return null; }
  }
  /* where the instrumental sits against the original (an instrumental found on YouTube is often another upload: a longer intro,
     owner heard 'two songs on top of each other'): their loudness curves are compared over +-20 s; samples of lag (inst later = +) */
  function lagOf(o, s){
    if(!o || !s || !o.L || !s.L) return 0;
    const sr = s.sr || 44100, B = Math.round(sr * .02), n = Math.min(Math.floor(o.L.length / B), Math.floor(s.L.length / B), 60 * 50);
    const env = x => { const e = new Float32Array(n); for(let b = 0; b < n; b++){ let q = 0; for(let i = b * B; i < (b + 1) * B; i += 4){ const v = x[i] || 0; q += v * v; } e[b] = Math.sqrt(q); } const d = new Float32Array(n); for(let b = 1; b < n; b++) d[b] = Math.max(0, e[b] - e[b - 1]); return d; };
    const a = env(o.L), c = env(s.L), R = Math.min(1000, n >> 1); let best = 0, bv = -1;
    for(let L = -R; L <= R; L++){ let v = 0; for(let b = Math.max(0, -L); b < n - Math.max(0, L); b += 2) v += a[b] * c[b + L]; if(v > bv){ bv = v; best = L; } }
    return best * B;
  }
  async function prep(autoOnly){
    const t = kk.track; kk.autoOnly = autoOnly === true; kk.st = 'prep'; kk.prog = 0; kk.etaT = 0; kk.msg = 'Starting…'; kk.aiErr = ''; paint();
    if(!kk.ctx) kk.ctx = new (window.AudioContext || window.webkitAudioContext)();
    const ai = await prepAI(t);
    if(kk.st !== 'prep') return;
    if(ai){ kk.orig = ai.orig; kk.inst = ai; kk.ilag = ai.lag || 0; kk.st = 'ready'; kk.msg = 'The song is ready. ' + (kk.note || ''); if(!panel.hidden) paint(); else toast('Karaoke: the song is ready');
      if(singOn() && cur && kk.track && cur.id === kk.track.id){ singer(true, kk.fileUrl, kk.track.id); toast('The singer is taken out of the song. Open Karaoke to bring the singer back.'); }
      return; }
    kk.st = 'start'; kk.msg = kk.aiErr || 'No instrumental version was found.'; paint();
  }
  /* ---------- the singer taken out of the song that is playing: the instrumental plays instead of the original, in time with it ---------- */
  const singOn = () => { try { return localStorage.getItem('mm_kksing') !== '0'; } catch(e){ return true; } };
  function singSync(){
    const sa = kk.sa; if(!sa || !kk.singer) return;
    if(!cur || cur.id !== kk.singId){ singer(false); return; }
    if(Math.abs(audio.currentTime - sa.currentTime) > .25){ try { sa.currentTime = audio.currentTime; } catch(e){} }
    sa.volume = typeof masterVol === 'function' ? masterVol() : Math.max(0, Math.min(1, audio.volume)); sa.playbackRate = audio.playbackRate || 1;
    if(audio.paused !== sa.paused){ if(audio.paused) sa.pause(); else sa.play().catch(() => {}); }
  }
  function singer(on, url, id){   // on = the singer is out (the instrumental is heard)
    if(on){ kk.fileUrl = url || kk.fileUrl; kk.singId = id || (kk.track && kk.track.id) || (cur && cur.id); }
    if(on && !kk.fileUrl) return;
    kk.singer = !!on;
    if(on){
      if(!kk.sa){ kk.sa = new Audio(); kk.sa.preload = 'auto'; }
      if(kk.sa.getAttribute('src') !== kk.fileUrl) kk.sa.src = kk.fileUrl;
      audio.muted = true;
      try { kk.sa.currentTime = audio.currentTime || 0; } catch(e){}
      if(!audio.paused) kk.sa.play().catch(() => {});
      clearInterval(kk.saT); kk.saT = setInterval(singSync, 300);
    } else {
      clearInterval(kk.saT); if(kk.sa) kk.sa.pause(); audio.muted = false;
    }
    if(!panel.hidden) paint();
  }
  audio.addEventListener('seeked', () => singSync());
  audio.addEventListener('ended', () => { if(kk.sa) kk.sa.pause(); });
  audio.addEventListener('loadstart', () => setTimeout(() => { if(kk.singer && (!cur || cur.id !== kk.singId)) singer(false); }, 120));


  function cancel(){ if(kk.worker){ kk.worker.terminate(); kk.worker = null; } kk.st = 'start'; kk.msg = ''; paint(); }

  /* ---------- recording: the song and the microphone run on the same clock, so they stay together ---------- */
  let rec = null;
  // the Jam: while you record, the song runs inside karaoke (the main player is paused). The guests are told it is still playing, at the right moment, so they keep hearing the original.
  window.kkJamState = () => rec ? (kk.st === 'rec' ? {playing: true, pos: Math.max(0, rec.ctx.currentTime - rec.t0) + rec.off} : kk.st === 'count' ? {playing: false, pos: rec.off} : null) : null;
  async function record(){
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false, noiseSuppression:false, autoGainControl:false, channelCount:1}}); }
    catch(e){ say('No microphone access. Allow the microphone for this app (Windows Settings > Privacy > Microphone) and try again.'); return; }
    kk.recOnInst = !(kk.guide && kk.orig && kk.orig.L.length);   // (sung over the instrumental: its own clock, lined up with the original in the mix)
    const ctx = kk.ctx, sr = kk.inst.sr, guide = kk.guide && kk.orig && kk.orig.L.length ? kk.orig : kk.inst, n = Math.min(kk.inst.L.length, guide.L.length), L = guide.L, R = guide.R;
    if(kk.singer) singer(false);
    audio.pause(); await ctx.resume();
    kk.st = 'count'; kk.mix = null; kk.mixUrl = ''; paint();
    const voice = new Float32Array(n), micSrc = ctx.createMediaStreamSource(stream), sink = ctx.createGain();
    let proc = null;
    sink.gain.value = 0; sink.connect(ctx.destination);
    try {   // the microphone is captured on the audio thread (an AudioWorklet): nothing the page does at the same time can make it crackle
      if(!ctx.__kkw){
        const code = `class P extends AudioWorkletProcessor{constructor(){super();this.b=new Float32Array(2048);this.n=0;this.f=0}process(i){const d=i[0]&&i[0][0];if(d){for(let k=0;k<d.length;k++){if(this.n===0)this.f=currentFrame+k;this.b[this.n++]=d[k];if(this.n===2048){this.port.postMessage({f:this.f,d:this.b.slice()});this.n=0}}}return true}}registerProcessor('kk-cap',P)`;
        await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([code], {type:'text/javascript'})));
        ctx.__kkw = 1;
      }
      proc = new AudioWorkletNode(ctx, 'kk-cap', {numberOfInputs:1, numberOfOutputs:1, channelCount:1});
      proc.__worklet = true;
    } catch(e){ proc = ctx.createScriptProcessor(2048, 1, 1); }
    micSrc.connect(proc); proc.connect(sink);
    const buf = ctx.createBuffer(2, n, sr); buf.copyToChannel(L.subarray(0, n), 0); buf.copyToChannel(R.subarray(0, n), 1);
    const bs = ctx.createBufferSource(); bs.buffer = buf;
    const mg = ctx.createGain(); mg.gain.value = typeof masterVol === 'function' ? masterVol() : 1; bs.connect(mg); mg.connect(ctx.destination);   // (the song volume you chose counts here too: 0 is silent)
    rec = {mg, stream, proc, micSrc, sink, bs, voice, t0: 0, on: false, lyT: 0, track: kk.track, off: skipOff(), ctx, sr, buf};
    for(let i = 3; i > 0 && kk.st === 'count'; i--){ const c = $('#kkCount'); if(c) c.innerHTML = '<b>' + i + '</b>'; await new Promise(r => setTimeout(r, 1000)); }
    { const c = $('#kkCount'); if(c) c.textContent = ''; }
    if(kk.st !== 'count'){ cleanup(); return; }
    rec.t0 = ctx.currentTime + .15; kk.n = n;
    const put = (d, pos) => {
      let pk = 0;
      for(let i = 0; i < d.length; i++){ const v = Math.abs(d[i]); if(v > pk) pk = v; }
      const lv = $('#kkLvl'); if(lv) lv.style.width = Math.min(100, pk * 160) + '%';
      for(let i = 0; i < d.length; i++){ const j = pos + i; if(j >= 0 && j < n) voice[j] = d[i]; }
    };
    if(proc.__worklet) proc.port.onmessage = ev => put(ev.data.d, ev.data.f - Math.round(rec.t0 * ctx.sampleRate) + Math.round(rec.off * ctx.sampleRate));
    else proc.onaudioprocess = e => put(e.inputBuffer.getChannelData(0), Math.round((e.playbackTime - rec.t0) * sr) - e.inputBuffer.length + Math.round(rec.off * sr));
    bs.onended = () => { if(kk.st === 'rec') finish(); };
    bs.start(rec.t0, rec.off); kk.st = 'rec'; kk.lat = (ctx.outputLatency || ctx.baseLatency || .02) + .04; paint();
    const tr = rec.track, ly = () => {   // the line you are on lights up and the page scrolls to it
      if(kk.st !== 'rec') return;
      const d = typeof lyricsMem !== 'undefined' ? lyricsMem[tr.id] : null;
      if(!!d !== kk.lyHad){ kk.lyHad = !!d; const box = $('#kkLines'); if(box) box.innerHTML = '<div class="kkpad"></div>' + linesHtml(tr) + '<div class="kkpad"></div>'; kk.lyN = -1; }
      if(!d || !d.lines || !d.lines.length) return;
      const now = Math.max(0, ctx.currentTime - rec.t0) + rec.off + .3; let i = -1; for(let k = 0; k < d.lines.length; k++){ if(d.lines[k].t <= now) i = k; else break; }
      if(typeof lfKaraoke === 'function' && i === kk.lyN) return void lfKaraoke(document.querySelector('#kkLines .ly.on'), d, i, now - .3);   // (word by word, like the lyrics)
      if(i === kk.lyN) return; kk.lyN = i;
      const box = $('#kkLines'); if(!box) return;
      box.querySelectorAll('.ly').forEach((el, k) => { el.classList.toggle('on', k === i); el.classList.toggle('past', k < i); });
      const el = box.querySelector('.ly.on'); if(el) el.scrollIntoView({block:'center', behavior:'smooth'});
    };
    rec.lyT = setInterval(() => { if(rec && rec.mg && typeof masterVol === 'function') rec.mg.gain.value = masterVol(); ly(); const b = $('#kkSkip'); if(b && rec){ const f = firstWords(rec.track), now = Math.max(0, ctx.currentTime - rec.t0) + rec.off; b.hidden = !(f > 10 && f - 4 > now + 1); } }, 40);
  }
  /* "Skip intro" while it plays: the song jumps to 4 seconds before the first words (the recording stays on the same clock) */
  function skipNow(){
    if(!rec || kk.st !== 'rec') return;
    const f = firstWords(rec.track), now = Math.max(0, rec.ctx.currentTime - rec.t0) + rec.off, to = Math.max(0, f - 4);
    if(!(f > 10) || to <= now + 1) return;
    try { rec.bs.onended = null; rec.bs.stop(); } catch(e){}
    const bs = rec.ctx.createBufferSource(); bs.buffer = rec.buf; bs.connect(rec.mg || rec.ctx.destination);
    rec.t0 = rec.ctx.currentTime + .05; rec.off = to; rec.bs = bs;
    bs.onended = () => { if(kk.st === 'rec') finish(); };
    bs.start(rec.t0, to);
    const b = $('#kkSkip'); if(b) b.hidden = true;
  }
  function cleanup(){
    if(!rec) return; clearInterval(rec.lyT);
    try { rec.bs.onended = null; rec.bs.stop(); } catch(e){}
    try { rec.proc.onaudioprocess = null; if(rec.proc.port) rec.proc.port.onmessage = null; rec.proc.disconnect(); rec.micSrc.disconnect(); rec.sink.disconnect(); } catch(e){}
    rec.stream.getTracks().forEach(t => t.stop());
  }
  function stop(discard){
    if(kk.st === 'count'){ kk.st = 'ready'; cleanup(); rec = null; paint(); return; }
    if(kk.st !== 'rec') return;
    if(discard){ kk.st = 'ready'; cleanup(); rec = null; paint(); return; }
    finish();
  }
  function finish(){
    const v = rec.voice; cleanup(); rec = null; kk.voice = v; say('Making the mix…'); kk.st = 'ready';
    setTimeout(() => { makeMix(); if(kk.orig && kk.autoFirst !== false) autoMix(); paint(); say('Done! The mix is ' + Math.floor(kk.endSec / 60) + ':' + String(Math.round(kk.endSec % 60)).padStart(2, '0') + ' long: it ends 10 seconds after your last words. If your voice is not together with the music, drag the voice track and listen again.'); }, 30);
  }

  /* ---------- voice polish: what a small studio chain does to a recorded voice ----------
     cut the rumble and the muddy low mids, add presence and a little air, a noise gate between phrases, a compressor (soft and loud words come closer),
     and a short room reverb so the voice sits in the music. It cannot correct a wrong note (no pitch correction). */
  function biquad(type, f, q, g, sr){
    const A = Math.pow(10, g / 40), w = 2 * Math.PI * f / sr, c = Math.cos(w), s = Math.sin(w), al = s / (2 * q); let b0, b1, b2, a0, a1, a2;
    if(type === 'peak'){ b0 = 1 + al * A; b1 = -2 * c; b2 = 1 - al * A; a0 = 1 + al / A; a1 = -2 * c; a2 = 1 - al / A; }
    else if(type === 'hs'){ const sq = 2 * Math.sqrt(A) * al; b0 = A * ((A + 1) + (A - 1) * c + sq); b1 = -2 * A * ((A - 1) + (A + 1) * c); b2 = A * ((A + 1) + (A - 1) * c - sq); a0 = (A + 1) - (A - 1) * c + sq; a1 = 2 * ((A - 1) - (A + 1) * c); a2 = (A + 1) - (A - 1) * c - sq; }
    else { b0 = (1 + c) / 2; b1 = -(1 + c); b2 = (1 + c) / 2; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }   // 'hp'
    return [b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0];
  }
  function runBiquad(x, co){ let x1 = 0, x2 = 0, y1 = 0, y2 = 0; const [b0, b1, b2, a1, a2] = co; for(let i = 0; i < x.length; i++){ const xi = x[i], y = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = xi; y2 = y1; y1 = y; x[i] = y; } }
  function polishVoice(x, act, blk, sr, endN, P){
    P = P || FX_DEF;
    runBiquad(x, biquad('hp', 90, .7, 0, sr)); runBiquad(x, biquad('hp', 90, .7, 0, sr));
    runBiquad(x, biquad('peak', 250, 1, -3.5 + P.lo, sr)); runBiquad(x, biquad('peak', 450, 1.2, -1.5, sr));   // less mud and boxiness (+ your Low)
    runBiquad(x, biquad('peak', 1400, .8, P.mid, sr));   // your Mid
    runBiquad(x, biquad('peak', 3200, .9, 4.5, sr)); runBiquad(x, biquad('peak', 5800, 1, 2.5, sr)); runBiquad(x, biquad('hs', 9000, .7, 4 + P.hi, sr));   // presence and air: crisp words (+ your High)
    if(P.deess > 0){   // de-esser: the sharp "s" sounds are turned down only when they stick out
      const hs = Float32Array.from(x); runBiquad(hs, biquad('hp', 5500, .7, 0, sr)); runBiquad(hs, biquad('hp', 5500, .7, 0, sr));
      let e = 0, eb = 0; const a1 = 1 - Math.exp(-1 / (sr * .003)), a2 = 1 - Math.exp(-1 / (sr * .06));
      for(let i = 0; i < endN; i++){ const h = Math.abs(hs[i]), b0 = Math.abs(x[i]); e += (h - e) * (h > e ? a1 : a2); eb += (b0 - eb) * (b0 > eb ? a1 : a2); const r = eb > 1e-5 ? e / eb : 0; if(r > .45) x[i] -= hs[i] * Math.min(.85, (r - .45) * 2.4 * P.deess); }
    }
    const nb = act.length, gate = new Float32Array(nb); let g = 0;   // the noise gate: open while you sing, nearly closed in between (smooth, so nothing clicks)
    for(let b = 0; b < nb; b++){ let t = 0; for(let k = Math.max(0, b - 8); k <= Math.min(nb - 1, b + 3); k++) if(act[k]) t = 1; g += (t - g) * (t > g ? .4 : .06); gate[b] = g; }
    // the compressor: threshold about -20 dB, 3:1, quick to catch loud words, slow to let go
    const aA = 1 - Math.exp(-1 / (sr * .004)), aR = 1 - Math.exp(-1 / (sr * .12)), thr = .16 - .12 * P.comp, ratio = 1 + 5 * P.comp, mk = 1 + 1.2 * P.comp; let env = 0, sm = 1;   // (Compression 0..1: threshold and ratio)
    const gfl = .45 - .4 * P.gate;   // (Gate 0..1: how quiet it gets between phrases)
    for(let i = 0; i < endN; i++){
      const a = Math.abs(x[i]); env += (a - env) * (a > env ? aA : aR);
      const tg = env > thr ? (thr + (env - thr) / ratio) / env : 1; sm += (tg - sm) * (tg < sm ? aA : aR);
      const b = Math.min(nb - 1, (i / blk) | 0); x[i] *= sm * mk * (gfl + (1 - gfl) * gate[b]);
    }
    // a small room: four combs and two allpass filters, a little of it added back
    const rs = .8 + .7 * (P.size === undefined ? .3 : P.size), combs = [.0297, .0371, .0411, .0437].map(d => ({buf: new Float32Array(Math.round(d * rs * sr)), p: 0, lp: 0})), aps = [.005, .0017].map(d => ({buf: new Float32Array(Math.round(d * sr)), p: 0}));
    for(let i = 0; i < endN; i++){
      const inp = x[i] * .25; let o = 0;
      for(const c of combs){ const y = c.buf[c.p]; c.lp += (y - c.lp) * .35; c.buf[c.p] = inp + c.lp * .8; if(++c.p >= c.buf.length) c.p = 0; o += y; }
      for(const a of aps){ const y = a.buf[a.p], z = o + y * .5; a.buf[a.p] = z; o = y - z * .5; if(++a.p >= a.buf.length) a.p = 0; }
      x[i] += o * P.room;   // (Room 0..0.5: how much of the reverb is heard)
    }
    return gate;
  }

  /* ---------- the mixing desk (owner: a real mix of your voice into the song, done by itself, and by hand) ---------- */
  const FX_DEF = {lo: 0, mid: 0, hi: 0, comp: .45, gate: .7, deess: .5, room: .12, size: .3, echo: 0, echoT: .3, width: .25, duck: .14, keep: 0};
  const FX_PRE = {
    natural: {name: 'Natural', lo: 0, mid: 0, hi: 0, comp: .35, gate: .6, deess: .4, room: .1, size: .25, echo: 0, width: .15, duck: .1, keep: 0},
    pop: {name: 'Pop', lo: -1, mid: -1, hi: 3, comp: .65, gate: .75, deess: .6, room: .16, size: .35, echo: .12, echoT: .25, width: .35, duck: .16, keep: 0},
    rap: {name: 'Rap', lo: 1, mid: 2, hi: 2, comp: .8, gate: .85, deess: .5, room: .05, size: .2, echo: 0, width: .2, duck: .2, keep: .08},
    ballad: {name: 'Ballad', lo: 0, mid: -1, hi: 2, comp: .5, gate: .6, deess: .5, room: .3, size: .7, echo: .18, echoT: .42, width: .4, duck: .1, keep: 0},
    lofi: {name: 'Lo-fi', lo: 2, mid: 3, hi: -6, comp: .7, gate: .5, deess: .2, room: .2, size: .5, echo: .1, echoT: .35, width: 0, duck: .12, keep: 0},
    duet: {name: 'With the singer', lo: 0, mid: 0, hi: 2, comp: .5, gate: .7, deess: .5, room: .14, size: .35, echo: 0, width: .3, duck: .08, keep: .35}};
  try { kk.fx = Object.assign({}, FX_DEF, JSON.parse(localStorage.getItem('mm_kkfx') || 'null') || {}); } catch(e){ kk.fx = Object.assign({}, FX_DEF); }
  const fxSave = () => { try { localStorage.setItem('mm_kkfx', JSON.stringify(kk.fx)); } catch(e){} };
  const FX_UI = [['lo', 'Low', -9, 9, .5, 'dB'], ['mid', 'Middle', -9, 9, .5, 'dB'], ['hi', 'High', -9, 9, .5, 'dB'], ['comp', 'Compression', 0, 1, .05, '%'], ['gate', 'Quiet between phrases', 0, 1, .05, '%'], ['deess', 'Soften "s" sounds', 0, 1, .05, '%'],
    ['room', 'Room', 0, .5, .01, '%'], ['size', 'Room size', 0, 1, .05, '%'], ['echo', 'Echo', 0, .5, .01, '%'], ['echoT', 'Echo time', .08, .6, .01, 's'], ['width', 'Width (double)', 0, 1, .05, '%'], ['duck', 'Music steps back', 0, .4, .01, '%'], ['keep', 'The singer under you', 0, .6, .01, '%']];
  const fxVal = (k, v, u) => u === 'dB' ? (v > 0 ? '+' : '') + (+v).toFixed(1) + ' dB' : u === 's' ? (+v).toFixed(2) + ' s' : Math.round(v * 100) + '%';
  function deskHtml(){
    const P = kk.fx;
    return `<div class="kkcard kkdesk"><h4>Mixing desk</h4><p class="kkhint">${kk.autoSay ? esc(kk.autoSay) : 'Press Auto mix: the app lines your voice up with the singer, gives it the singer\'s loudness and tone. Then change anything by hand.'}</p>
      <div class="kkpre"><button class="kkbtn" data-kk="automix" title="Lines your voice up with the original singer and matches its loudness and tone">&#10024; Auto mix</button>${Object.entries(FX_PRE).map(([k, p]) => `<button class="kkchip${kk.fxPre === k ? ' on' : ''}" data-kkpre="${k}">${p.name}</button>`).join('')}</div>
      <div class="kkknobs">${FX_UI.map(([k, n, a, b, st, u]) => `<label class="kkk"><span>${n}</span><input type="range" min="${a}" max="${b}" step="${st}" value="${P[k] === undefined ? FX_DEF[k] : P[k]}" data-kkfx="${k}"><output id="kkfx-${k}">${fxVal(k, P[k] === undefined ? FX_DEF[k] : P[k], u)}</output></label>`).join('')}</div></div>`;
  }
  /* Auto mix: 1) where your voice really is against the original singer (envelopes compared, +-0.6 s), 2) the tone: your low, middle and
     high against the singer's (the difference is put on the EQ, at most 6 dB), 3) the loudness follows the singer (see makeMix),
     4) compression from how much your loud and soft words differ. */
  function bandRms(x, idx, sr){
    const lo = Float32Array.from(idx.map(i => x[i] || 0));
    const a = Float32Array.from(lo), b2 = Float32Array.from(lo), c2 = Float32Array.from(lo);
    runBiquad(a, biquad('peak', 180, .7, 12, sr)); runBiquad(b2, biquad('peak', 1200, .7, 12, sr)); runBiquad(c2, biquad('hs', 5000, .7, 12, sr));
    const r = v => { let s = 0; for(let i = 0; i < v.length; i++) s += v[i] * v[i]; return Math.sqrt(s / Math.max(1, v.length)); }, base = r(lo) + 1e-9;
    return [20 * Math.log10(r(a) / base), 20 * Math.log10(r(b2) / base), 20 * Math.log10(r(c2) / base)];
  }
  function autoMix(){
    if(!kk.voice || !kk.inst){ return; }
    const inst = kk.inst, og = kk.orig, sr = inst.sr, v = kk.voice, n = Math.min(inst.L.length, v.length);
    const B = Math.round(sr * .005), nb = Math.floor(n / B), ev = new Float32Array(nb), er = new Float32Array(nb), base = Math.round(kk.lat * sr) + (kk.recOnInst ? (kk.ilag || 0) : 0);
    for(let b = 0; b < nb; b++){ let s1 = 0, s2 = 0; for(let i = b * B; i < (b + 1) * B; i += 2){ const j = i + base, x = j >= 0 && j < v.length ? v[j] : 0; s1 += x * x; if(og){ const k3 = i + (kk.ilag || 0); const y = og.L[i] - (inst.L[k3] || 0); s2 += y * y; } } ev[b] = Math.sqrt(s1); er[b] = Math.sqrt(s2); }
    const say1 = [];
    if(og){
      const d1 = x => { const o = new Float32Array(x.length); for(let i = 1; i < x.length; i++) o[i] = Math.max(0, x[i] - x[i - 1]); return o; }, a = d1(ev), r = d1(er);   // (word starts: where the loudness rises)
      let best = 0, bv = -1; const R = Math.round(.6 / .005);
      for(let L = -R; L <= R; L++){ let s = 0; for(let b = Math.max(0, -L); b < nb - Math.max(0, L); b += 1) s += a[b + L] * r[b]; if(s > bv){ bv = s; best = L; } }
      const off = best * .005; kk.vpos = Math.round(-off * 100) / 100 + (kk.vpos || 0) * 0;   // (voice later than the singer -> moved earlier)
      say1.push('voice moved ' + (kk.vpos >= 0 ? '+' : '') + kk.vpos.toFixed(2) + ' s onto the singer');
    }
    // tone: only where both sing
    const shift = Math.round((kk.lat - kk.vpos) * sr) + (kk.recOnInst ? (kk.ilag || 0) : 0), idxV = [], idxR = [];
    const BL = Math.round(sr * .02);   // (whole 20 ms pieces where both sing, so the filters hear real sound, not scattered samples)
    for(let i0 = 0; i0 + BL < n && idxV.length < sr * 30; i0 += BL){ let sx = 0, sy = 0; for(let i = i0; i < i0 + BL; i += 4){ const j = i + shift, x = j >= 0 && j < v.length ? v[j] : 0, y = og ? og.L[i] - (inst.L[i + (kk.ilag || 0)] || 0) : 0; sx += x * x; sy += y * y; } if(Math.sqrt(sx / (BL / 4)) > .02 && (!og || Math.sqrt(sy / (BL / 4)) > .02)) for(let i = i0; i < i0 + BL; i++){ const j = i + shift; if(j >= 0 && j < v.length){ idxV.push(j); idxR.push(i); } } }
    const P = Object.assign({}, FX_PRE.natural, kk.fx);
    if(og && idxV.length > sr){
      const ref = new Float32Array(og.L.length); for(let i = 0; i < idxR.length; i++){ const k = idxR[i]; ref[k] = og.L[k] - (inst.L[k + (kk.ilag || 0)] || 0); }
      const bv2 = bandRms(v, idxV, sr), br = bandRms(ref, idxR, sr), cl = x => Math.max(-6, Math.min(6, Math.round(x * 2) / 2));
      P.lo = cl(br[0] - bv2[0]); P.mid = cl(br[1] - bv2[1]); P.hi = cl(br[2] - bv2[2]);
      say1.push('tone matched (low ' + fxVal('lo', P.lo, 'dB') + ', middle ' + fxVal('mid', P.mid, 'dB') + ', high ' + fxVal('hi', P.hi, 'dB') + ')');
    }
    // dynamics: loud and soft words far apart -> more compression
    const db = []; for(let b = 0; b < nb; b += 8) if(ev[b] > .02) db.push(20 * Math.log10(ev[b]));
    if(db.length > 50){ db.sort((a, b) => a - b); const spread = db[Math.floor(db.length * .9)] - db[Math.floor(db.length * .2)]; P.comp = Math.max(.3, Math.min(.85, (spread - 6) / 16)); say1.push('compression ' + Math.round(P.comp * 100) + '%'); }
    delete P.name; kk.fx = P; kk.fxPre = ''; fxSave(); kk.enh = true;
    kk.autoSay = 'Auto mix: ' + say1.join(', ') + '; level from the singer. Change anything below.';
    remix(); paint();
  }

  /* ---------- the mix ---------- */
  function makeMix(){
    const inst = kk.inst, sr = inst.sr, v = kk.voice, n = Math.min(inst.L.length, v.length), shift = Math.round((kk.lat - kk.vpos) * sr) + (kk.recOnInst ? (kk.ilag || 0) : 0), ish = Math.round(kk.ipos * sr);
    const og = kk.orig && kk.orig.L.length >= n ? kk.orig : null, smart = kk.mode === 'smart' && og;
    kk.T = n / sr;
    // where do you sing? (blocks of 20 ms, louder than the quiet of the room)
    const blk = Math.round(sr * .02), nb = Math.ceil(n / blk), w = new Float32Array(nb + 1), r = new Float32Array(nb);
    for(let b = 0; b < nb; b++){ let s2 = 0, k = 0; for(let i = b * blk; i < Math.min(n, (b + 1) * blk); i += 2){ const j = i + shift, x = j >= 0 && j < v.length ? v[j] : 0; s2 += x * x; k++; } r[b] = Math.sqrt(s2 / Math.max(1, k)); }
    const sorted = Float32Array.from(r).sort(), floor = sorted[Math.floor(nb * .2)] || 0, thr = Math.max(.006, floor * 4), act = new Uint8Array(nb);
    for(let b = 0; b < nb; b++) if(r[b] > thr) act[b] = 1;
    // how much was recorded: the mix ends 10 seconds after the last thing you sang (not at the end of the song)
    let lastB = -1; for(let b = nb - 1; b >= 0; b--) if(act[b]){ lastB = b; break; }
    const endN = lastB < 0 ? n : Math.min(n, (lastB + 1) * blk + Math.round(10 * sr));
    kk.endSec = endN / sr;
    // your voice, lined up with the song: cleaned and made to sound good (the "voice polish"), or just the plain recording
    const pvv = new Float32Array(n); for(let i = 0; i < n; i++){ const j = i + shift; pvv[i] = j >= 0 && j < v.length ? v[j] : 0; }
    let duck = null;
    const P = kk.fx || FX_DEF;
    if(kk.enh !== false) duck = polishVoice(pvv, act, blk, sr, endN, P);
    else { let px = 0, py = 0; for(let i = 0; i < n; i++){ const x = pvv[i], hp = x - px + .995 * py; px = x; py = hp; pvv[i] = hp; } }   // (a high-pass: takes out the rumble of the microphone)
    // the standard level: your voice, where you sing, is as loud as the song track is there (a little under it, so it sits in the music)
    let ev = 0, ei = 0, cn = 0;
    for(let b = 0; b < nb; b += 2){ if(!act[b]) continue; const i0 = b * blk; for(let i = i0; i < Math.min(n, i0 + blk); i += 4){ const x = pvv[i], k2 = i - ish, y = k2 >= 0 && k2 < n ? inst.L[k2] : 0; ev += x * x; ei += y * y; cn++; } }
    const rv = cn > 400 ? Math.sqrt(ev / cn) : 0, ri = cn > 400 ? Math.sqrt(ei / cn) : 0;
    let rref = 0;   // the original singer's own loudness where you sing: your voice is brought to it (the real singer's level in this mix)
    if(og){ let ss = 0, cc = 0; for(let b = 0; b < nb; b += 2){ if(!act[b]) continue; const i0 = b * blk; for(let i = i0; i < Math.min(n, i0 + blk); i += 4){ const k2 = i - ish, k3 = k2 + (kk.ilag || 0); if(k2 < 0 || k2 >= n || k3 < 0 || k3 >= inst.L.length) continue; const y = og.L[k2] - inst.L[k3]; ss += y * y; cc++; } } rref = cc > 400 ? Math.sqrt(ss / cc) : 0; }
    kk.autoG = rv > 1e-4 ? Math.min(12, Math.max(.3, (rref > ri * .25 ? rref : ri * .85) / rv)) : 1;
    const gain = kk.autoG * kk.vol, clip = x => { const a = Math.abs(x); return a < .7 ? x : Math.sign(x) * (.7 + .28 * Math.tanh((a - .7) / .28)); };   // (a soft ceiling only for the very loudest peaks)
    if(smart){
      const before = Math.round(.15 / .02), after = Math.round(.45 / .02), act2 = new Uint8Array(nb);
      for(let b = 0; b < nb; b++) if(act[b]) for(let k = Math.max(0, b - before); k <= Math.min(nb - 1, b + after); k++) act2[k] = 1;
      let cur2 = 0; for(let b = 0; b < nb; b++){ const tg = act2[b], rate = tg > cur2 ? .25 : .08; cur2 += (tg - cur2) * rate; w[b] = cur2; }
    }
    const oL = new Float32Array(n), oR = new Float32Array(n); let peak = 0;
    const wd = Math.round(.014 * sr), ed = Math.round((P.echoT || .3) * sr), eL = P.echo > 0 ? new Float32Array(n) : null, eR = P.echo > 0 ? new Float32Array(n) : null;
    for(let i = 0; i < endN; i++){
      const s = clip(pvv[i] * gain), k2 = i - ish, ok = k2 >= 0 && k2 < n;
      const k3 = k2 + (kk.ilag || 0), okI = k3 >= 0 && k3 < inst.L.length;   // (the instrumental lined up with the original)
      let l = okI ? inst.L[k3] : 0, rr = okI ? inst.R[k3] : 0;
      if(smart && ok){ const b = (i / blk) | 0, f = i / blk - b, k = w[b] + (w[b + 1] - w[b]) * f; l = og.L[k2] * (1 - k) + l * k; rr = og.R[k2] * (1 - k) + rr * k; }
      if(duck){ const b = Math.min(nb - 1, (i / blk) | 0), d = 1 - P.duck * duck[b]; l *= d; rr *= d; }   // the music steps back a little while you sing, so the words stay clear (Ducking)
      if(og && P.keep > 0 && ok && okI){ l += (og.L[k2] - inst.L[k3]) * P.keep; rr += (og.R[k2] - inst.R[k3]) * P.keep; }   // the original singer, quietly under you
      let sL = s, sR = s;
      if(P.width > 0){ const j = i - wd; const dv = j >= 0 ? clip(pvv[j] * gain) : 0; sL = s * (1 - P.width * .35) + dv * P.width * .35; sR = s * (1 - P.width * .35) - dv * P.width * .2 + s * P.width * .15; }   // (double: a copy 14 ms later on one side, a wider voice)
      if(P.echo > 0){ const j = i - ed; const e1 = j >= 0 ? eL[j] : 0, e2 = j >= 0 ? eR[j] : 0; eL[i] = s * .5 + e2 * .38; eR[i] = s * .35 + e1 * .38; sL += eL[i] * P.echo; sR += eR[i] * P.echo; }   // (ping-pong echo)
      l = l * kk.ivol + sL; rr = rr * kk.ivol + sR; oL[i] = l; oR[i] = rr;
      const a = Math.abs(l), bb = Math.abs(rr); if(a > peak) peak = a; if(bb > peak) peak = bb;
    }
    // what the two tracks look like (for the picture)
    const cols = 900, pi = new Float32Array(cols), pv2 = new Float32Array(cols);
    for(let c = 0; c < cols; c++){ const a0 = Math.floor(c * n / cols), a1 = Math.floor((c + 1) * n / cols); let mi = 0, mv = 0; for(let i = a0; i < a1; i += 8){ const y = Math.abs(inst.L[i]), j = i + shift, x = j >= 0 && j < v.length ? Math.abs(v[j]) : 0; if(y > mi) mi = y; if(x > mv) mv = x; } pi[c] = mi; pv2[c] = mv; }
    kk.pk = {i: pi, v: pv2}; drawLanes();
    const m = endN, fs = Math.round(sr * .05), fade = Math.min(Math.round(sr * 2), m >> 1), k = peak > .95 ? .95 / peak : 1, out = new DataView(new ArrayBuffer(44 + m * 4));
    const wr = (o, s) => { for(let i = 0; i < s.length; i++) out.setUint8(o + i, s.charCodeAt(i)); };
    wr(0, 'RIFF'); out.setUint32(4, 36 + m * 4, true); wr(8, 'WAVE'); wr(12, 'fmt '); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 2, true);
    out.setUint32(24, sr, true); out.setUint32(28, sr * 4, true); out.setUint16(32, 4, true); out.setUint16(34, 16, true); wr(36, 'data'); out.setUint32(40, m * 4, true);
    let o = 44; for(let i = 0; i < m; i++){ const f = Math.min(1, i / fs, (m - 1 - i) / fade), l = Math.max(-1, Math.min(1, oL[i] * k * f)), r = Math.max(-1, Math.min(1, oR[i] * k * f)); out.setInt16(o, l * 32767, true); out.setInt16(o + 2, r * 32767, true); o += 4; }
    if(kk.mixUrl) URL.revokeObjectURL(kk.mixUrl);
    kk.mix = new Blob([out], {type:'audio/wav'}); kk.mixUrl = URL.createObjectURL(kk.mix);
  }
  async function save(){
    if(!kk.mix) return; say('Saving as MP3…');
    try {
      const r = await fetch('/api/save-mix?title=' + encodeURIComponent(kk.track.title || 'Karaoke'), {method:'POST', body: kk.mix}).then(x => x.json());
      if(r.error){ say(r.error); return; }
      say('Saved: ' + r.file + ' (in your music folder)'); if(typeof loadSaved === 'function') loadSaved();
    } catch(e){ say('Could not save.'); }
  }

  window.kkTest = {kk, autoMix, makeMix, paint, show, lagOf};   // (for testing the mix by hand in the console)
  btn.onclick = () => { if(!panel.hidden) close(); else open(); };
  if(typeof showLyricsPanel === 'function'){   // opening the lyrics closes the karaoke (but never while recording)
    const orig = window.showLyricsPanel;
    window.showLyricsPanel = on => { if(on && !panel.hidden){ if(kk.st === 'count' || kk.st === 'rec'){ if(typeof ly !== 'undefined') ly.open = false; if(typeof paintLyricsBtn === 'function') paintLyricsBtn(); return; } show(false); } orig(on); };
  }
  audio.addEventListener('loadstart', () => setTimeout(() => { if(!panel.hidden && cur && kk.track && cur.id !== kk.track.id && (kk.st === 'start' || kk.st === 'ready')) open(); }, 50));
  panel.addEventListener('click', e => {
    const b = e.target.closest('[data-kk]'); if(!b) return;
    const k = b.dataset.kk;
    if(k === 'automix'){ autoMix(); return; }
    if(k === 'close') close(); else if(k === 'prep') prep(); else if(k === 'auto') prep(true); else if(k === 'cancel') cancel(); else if(k === 'rec') record(); else if(k === 'stop') stop(); else if(k === 'skip') skipNow(); else if(k === 'save') save();
  });
  panel.addEventListener('change', e => {   // (after you let go of a slider: the mix is made again and you listen to it)
    if(e.target.hasAttribute('data-kk-guide')){ kk.guide = e.target.checked; return; }
    if(e.target.hasAttribute('data-kk-sing')){ try { localStorage.setItem('mm_kksing', e.target.checked ? '1' : '0'); } catch(x){} singer(e.target.checked); return; }
    if(e.target.hasAttribute('data-kk-skip')){ kk.skip = e.target.checked; paint(); return; }
    if(e.target.hasAttribute('data-kk-enh')) kk.enh = e.target.checked;
    else if(e.target.dataset && e.target.dataset.kkv){ } else if(e.target.name === 'kkMode') kk.mode = e.target.value; else return;
    remix();
  });
})();
