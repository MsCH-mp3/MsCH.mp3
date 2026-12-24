/* MsCH.mp3 smart features: rules (build your own "when ... then ..." sentences), auto-save, game mode, the link catcher,
   the weekly recap and the in-game overlay key. Loaded by index.html after the main script. Everything is kept in UI (saved in the app settings). */
(function(){
if(typeof MINI !== 'undefined' && MINI) return;
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const DAY = 864e5;
const num = (v, d = 0) => { v = parseFloat(v); return isFinite(v) ? v : d; };
const lc = s => String(s || '').toLowerCase().trim();
const thumbOf = id => `https://i.ytimg.com/vi/${id}/mqdefault.jpg`;
const keep = () => saveUI();

/* =====================================================================================
   RULES: the word lists. [text with {} where the box goes, kind of box, starting value]
   ===================================================================================== */
const WHEN = {
  start: ['a song starts'], end: ['a song ends'], like: ['I like a song'], plays: ['a song gets its {}th play', 'n', 3],
  every: ['every {}th song', 'n', 5], pause: ['the music pauses'], play: ['the music starts'],
  game_on: ['a full-screen game starts'], game_off: ['the game closes'], link: ['I copy a YouTube link'],
  time: ['the clock shows {}', 'time', '22:00'], qempty: ['the queue runs out'], join: ['a friend joins my Jam'],
};
const IFS = {
  author_is: ['the author is {}', 'text', ''], author_has: ['the author contains {}', 'text', ''], title_has: ['the title contains {}', 'text', ''],
  title_not: ['the title does not contain {}', 'text', ''], long: ['it is longer than {} min', 'n', 7], short: ['it is shorter than {} min', 'n', 2],
  liked: ['I liked it'], unliked: ['I did not like it yet'], played: ['I played it {} times or more', 'n', 3], newauthor: ['I have not heard this author today'],
  hours: ['it is between {}', 'range', '22-6'], weekday: ['today is {}', 'wd', 'we'], game: ['a game is running'], nogame: ['no game is running'],
  mixon: ['Mix is on'], mixoff: ['Mix is off'], jam: ['a Jam is on'], nojam: ['no Jam is on'], vol_gt: ['the volume is above {}%', 'n', 50],
};
const THEN = {
  skip: ['skip it'], like: ['like it'], unlike: ['take the like away'], dislike_song: ['never play this song again'], block_author: ['block this author'],
  add_pl: ['add it to {}', 'pl', ''], save: ['save it as an MP3'], vol: ['set the volume to {}%', 'n', 30], vol_down: ['lower the volume by {}%', 'n', 20], vol_back: ['bring the volume back'],
  pause: ['pause the music'], play: ['play the music'], mix_on: ['turn Mix on'], mix_off: ['turn Mix off'], speed: ['set the speed to {} (1 to 10)', 'n', 4],
  eq: ['use the equalizer {}', 'eq', 'night'], toast: ['say {}', 'text', 'Hello!'], sleep: ['start the sleep timer for {} min', 'n', 30],
  queue_link: ['play the copied link now'], enqueue_link: ['add the copied link to the queue'], mixplay: ['start the mix {}', 'mix', 'chill'],
  fresh_on: ['turn the fresh filter on'], recap: ['show my weekly recap'], overlay: ['show the overlay'],
};
const WD = [['mon', 'Monday'], ['tue', 'Tuesday'], ['wed', 'Wednesday'], ['thu', 'Thursday'], ['fri', 'Friday'], ['sat', 'Saturday'], ['sun', 'Sunday'], ['wk', 'a weekday'], ['we', 'a weekend day']];
const EQS = [['flat', 'Flat (off)'], ['bass', 'Bass boost'], ['vocal', 'Clear vocals'], ['night', 'Night (softer)']];
const TEMPLATES = [
  ['Game mode: quiet while I play', 'Lowers the music when a full-screen game starts and brings it back when it closes.', [
    {when: {k: 'game_on'}, ifs: [], then: [{k: 'vol', v: 25}]}, {when: {k: 'game_off'}, ifs: [], then: [{k: 'vol_back'}]}]],
  ['Game mode: focus mix', 'A game starts: start the Focus mix and keep the sound low.', [{when: {k: 'game_on'}, ifs: [], then: [{k: 'mixplay', v: 'focus'}, {k: 'vol', v: 30}]}]],
  ['Save the songs I love', 'A song that gets its 3rd play is saved as an MP3.', [{when: {k: 'plays', v: 3}, ifs: [], then: [{k: 'save'}]}]],
  ['Night calm', 'Late at night songs get the softer equalizer and a lower volume.', [{when: {k: 'start'}, ifs: [{k: 'hours', v: '23-6'}], then: [{k: 'eq', v: 'night'}, {k: 'vol', v: 40}]}]],
  ['Skip the very long ones', 'Songs longer than 10 minutes are skipped.', [{when: {k: 'start'}, ifs: [{k: 'long', v: 10}], then: [{k: 'skip'}]}]],
  ['No reaction videos', 'Songs with "reaction" or "tutorial" in the title are skipped.', [
    {when: {k: 'start'}, ifs: [{k: 'title_has', v: 'reaction'}], then: [{k: 'skip'}]}, {when: {k: 'start'}, ifs: [{k: 'title_has', v: 'tutorial'}], then: [{k: 'skip'}]}]],
  ['Link catcher on autopilot', 'Every YouTube link you copy goes straight to the end of the queue.', [{when: {k: 'link'}, ifs: [], then: [{k: 'enqueue_link'}, {k: 'toast', v: 'Link added to the queue'}]}]],
  ['Morning mix', 'At 08:00 the Chill mix starts.', [{when: {k: 'time', v: '08:00'}, ifs: [], then: [{k: 'mixplay', v: 'chill'}]}]],
  ['Welcome, friend', 'A friend joins the Jam: say hello.', [{when: {k: 'join'}, ifs: [], then: [{k: 'toast', v: 'A friend joined the Jam!'}]}]],
  ['Something new each time', 'A song you played 5+ times today: skip it and turn the fresh filter on.', [{when: {k: 'plays', v: 5}, ifs: [], then: [{k: 'skip'}, {k: 'fresh_on'}]}]],
];
const rid = () => 'r' + Math.random().toString(36).slice(2, 8);
const rules = () => (UI.rules = UI.rules || []);
const def = (T, k) => T[k] || ['?'];

/* ---------- running the rules ---------- */
let gameNow = false, volBack = null, burst = [];
const hourIn = (v, h) => { const [a, b] = String(v || '22-6').split('-').map(Number); return a <= b ? h >= a && h < b : h >= a || h < b; };
const wdOk = (v, d) => { const k = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'][d]; return v === k || (v === 'wk' && d >= 1 && d <= 5) || (v === 'we' && (d === 0 || d === 6)); };
/* variables: a name and a value kept by the app (UI.vars). Any text box that says something can use {name}, {title}, {author}, {vol}, {queue}, {hour}, {minute}. */
const V = () => (UI.vars = UI.vars || {});
const tpl = (s, x) => String(s ?? '').replace(/\{(\w+)\}/g, (m, k) => {
  const t = x && x.track, L = {title: t ? t.title : '', author: t ? (typeof authorOf === 'function' ? authorOf(t) : t.channel || '') : '', vol: $('#vol').value, queue: Math.max(0, queue.length - qi - 1), hour: new Date().getHours(), minute: new Date().getMinutes()};
  if(k in L) return L[k]; const vv = V(); return k in vv ? vv[k] : m;
});
function cmpVar(a){
  a = Array.isArray(a) ? a : []; const l = V()[a[0]], ln = parseFloat(l === undefined ? 0 : l), rn = parseFloat(a[2]), numeric = isFinite(ln) && isFinite(rn);
  const A = numeric ? ln : String(l === undefined ? 0 : l), B = numeric ? rn : String(a[2] ?? '');
  switch(a[1]){ case '=': return A === B; case '≠': return A !== B; case '>': return A > B; case '<': return A < B; case '≥': return A >= B; case '≤': return A <= B; }
  return false;
}
function condOk(c, x){
  const t = x.track, A = t ? lc(typeof authorOf === 'function' ? authorOf(t) : t.channel) : '', T = t ? lc(t.title) : '', v = c.v;
  switch(c.k){
    case 'author_is': return !!t && A === lc(v);
    case 'author_has': return !!t && !!lc(v) && A.includes(lc(v));
    case 'title_has': return !!t && !!lc(v) && T.includes(lc(v));
    case 'title_not': return !!t && !T.includes(lc(v));
    case 'long': return !!t && (t.duration || 0) / 60 > num(v);
    case 'short': return !!t && (t.duration || 0) > 0 && (t.duration || 0) / 60 < num(v);
    case 'liked': return !!t && isFav(t.id);
    case 'unliked': return !!t && !isFav(t.id);
    case 'played': return !!t && playCount(t) >= num(v);
    case 'newauthor': return !!t && !(UI.wlog || []).some(e => e[2] && lc(e[2]) === A && e[0] !== t.id && Date.now() - e[3] < DAY);
    case 'hours': return hourIn(v, new Date().getHours());
    case 'weekday': return wdOk(v, new Date().getDay());
    case 'game': return gameNow;
    case 'nogame': return !gameNow;
    case 'mixon': return !!mix;
    case 'mixoff': return !mix;
    case 'jam': return !!jam.active;
    case 'nojam': return !jam.active;
    case 'vol_gt': return num($('#vol').value) > num(v);
    case 'var_cmp': return cmpVar(v);
    case 'queue_gt': return Math.max(0, queue.length - qi - 1) > num(v);
    case 'playing': return !audio.paused;
    case 'paused': return audio.paused;
    case 'vol_lt': return num($('#vol').value) < num(v);
    case 'shuffle_on': return !!shuffle;
    case 'repeat_on': return !!repeat;
    case 'dark_on': return typeof dark === 'function' && dark();
    case 'author_not': return !!t && A !== lc(v);
    case 'plays_lt': return !!t && playCount(t) < num(v);
    case 'in_pl': case 'not_in_pl': { const p = (data.playlists || []).find(q => q.id === v), has = !!(t && p && (p.tracks || []).some(y => y.id === t.id)); return c.k === 'in_pl' ? has : !!t && !has; }
    case 'local': return !!t && !!t.local;
    case 'online': return !!t && !t.local;
    case 'favs_gt': return (data.favorites || []).length > num(v);
    case 'speed_gt': return num(sound.speed, 4) > num(v);
    case 'eq_is': return sound.eq === v;
  }
  return true;
}
function whenOk(w, x){
  if(w.k === 'plays') return x.plays === num(w.v, 3);
  if(w.k === 'every') return x.n % Math.max(1, num(w.v, 5)) === 0;
  if(w.k === 'every_min') return x.m % Math.max(1, num(w.v, 10)) === 0;
  return true;
}
function setVolume(v){ v = Math.max(0, Math.min(200, Math.round(v))); window.__ruleVol = Date.now(); $('#vol').value = v; setVol(v); }
async function playTracks(list){ if(!list || !list.length) return; queue = [...list]; playAt(0); }
function playNow(t){
  if(!t) return;
  window.__picked = t.id; setTimeout(() => { if(window.__picked === t.id) window.__picked = ''; }, 5000);
  const i = queue.findIndex(x => x.id === t.id);
  if(i >= 0){ playAt(i); return; }
  queue.splice(Math.max(0, qi + 1), 0, t); playAt(Math.max(0, qi + 1)); renderQueue();
}
async function act(a, x){
  const t = x.track, v = a.v;
  switch(a.k){
    case 'skip':
      if(!t || t === cur || (cur && t.id === cur.id)){
        if(t && window.__picked === t.id){ toast('A rule would skip this, but you picked it yourself'); break; }   // (a song you click is never skipped by a rule)
        if(t) toast('Skipped by one of your rules (Settings > Rules)');
        next(false);
      }
      break;
    case 'like': if(t && !isFav(t.id)) toggleFav(t); break;
    case 'unlike': if(t && isFav(t.id)) toggleFav(t); break;
    case 'dislike_song': if(t) setDislike('song', t); break;
    case 'block_author': if(t) setDislike('artist', t); break;
    case 'add_pl': if(t && v && data.playlists.some(p => p.id === v)) addToPlaylist(v, t); break;
    case 'save': if(t) autoSave(t, true); break;
    case 'vol': if(volBack == null) volBack = num($('#vol').value, 80); setVolume(num(v, 30)); break;
    case 'vol_down': if(volBack == null) volBack = num($('#vol').value, 80); setVolume(num($('#vol').value) - num(v, 20)); break;
    case 'vol_back': if(volBack != null){ setVolume(volBack); volBack = null; } break;
    case 'pause': audio.pause(); break;
    case 'play': audio.play().catch(() => {}); break;
    case 'mix_on': if(!mix) $('#mix').click(); break;
    case 'mix_off': if(mix) $('#mix').click(); break;
    case 'speed': sound.speed = Math.max(1, Math.min(10, Math.round(num(v, 4)))); applySpeed(); call('/api/settings', {sound}); break;
    case 'eq': sound.eq = v; if(window.fxTone) fxTone(v); call('/api/settings', {sound}); break;
    case 'toast': toast(tpl(v, x)); break;
    case 'var_set': { const a = Array.isArray(v) ? v : []; if(a[0]){ const raw = tpl(a[1], x).trim(); V()[a[0]] = /^-?\d+(\.\d+)?$/.test(raw) ? parseFloat(raw) : raw; keep(); } break; }
    case 'var_add': { const a = Array.isArray(v) ? v : []; if(a[0]){ V()[a[0]] = (parseFloat(V()[a[0]]) || 0) + num(a[1], 1); keep(); } break; }
    case 'var_clear': UI.vars = {}; keep(); break;
    case 'prev': prev(); break;
    case 'seek': if(audio.duration && isFinite(audio.duration)) audio.currentTime = audio.duration * Math.max(0, Math.min(100, num(v, 50))) / 100; break;
    case 'clearq': queue = queue.slice(0, qi + 1); if(typeof renderQueue === 'function') renderQueue(); break;
    case 'mute': if(volBack == null) volBack = num($('#vol').value, 80); setVolume(0); break;
    case 'vol_up': if(volBack == null) volBack = num($('#vol').value, 80); setVolume(num($('#vol').value) + num(v, 10)); break;
    case 'speed_up': sound.speed = Math.max(1, Math.min(10, Math.round(num(sound.speed, 4) + num(v, 1)))); applySpeed(); call('/api/settings', {sound}); break;
    case 'shuffle_set': if(!!shuffle !== (v !== 'off')) $('#shuffle').click(); break;
    case 'repeat_set': if(!!repeat !== (v !== 'off')) $('#repeat').click(); break;
    case 'playpl': { const p = (data.playlists || []).find(q => q.id === v); if(p && (p.tracks || []).length) playTracks(p.tracks); break; }
    case 'enqpl': { const p = (data.playlists || []).find(q => q.id === v); if(p) (p.tracks || []).forEach(y => enqueue(y)); break; }
    case 'copy': if(t && navigator.clipboard) navigator.clipboard.writeText((typeof authorOf === 'function' ? authorOf(t) + ' - ' : '') + t.title).then(() => toast('Song name copied')).catch(() => {}); break;
    case 'sleep': setSleep('time', Math.max(1, num(v, 30))); break;
    case 'queue_link': if(x.link) playNow(x.link); break;
    case 'enqueue_link': if(x.link){ enqueue(x.link); } break;
    case 'mixplay': {
      await openMix(v || 'chill');
      for(let i = 0; i < 40 && !(view.tracks && view.tracks.length) && view.loading !== false; i++) await new Promise(r => setTimeout(r, 250));
      if(view.tracks && view.tracks.length) playTracks(view.tracks);
      break; }
    case 'fresh_on': UI.rep = {...repCfg(), filter: true}; keep(); break;
    case 'recap': openRecap(); break;
    case 'overlay': overlayToggle(); break;
  }
}
function fire(kind, x = {}){
  x.track = x.track || (typeof cur !== 'undefined' ? cur : null);
  try { runGraph(kind, x); } catch(e){ console.error('node rules', e); }   // the node flows (Settings > Rules > node editor)
  const L = UI.rules; if(!L || !L.length) return;
  const now = Date.now(); burst = burst.filter(b => now - b < 2000);
  L.forEach(r => {
    if(!r.on || !r.when || r.when.k !== kind || !whenOk(r.when, x) || !(r.ifs || []).every(c => condOk(c, x))) return;
    if(burst.length > 24) return;   // a rule that keeps triggering itself is stopped
    burst.push(now);
    (r.then || []).forEach(a => { try { act(a, x); } catch(e){ console.error('rule', e); } });
  });
}

/* ---------- what starts the rules ---------- */
let startN = 0, counted = '', lastFav = -1, lastJam = -1;
/* the weekly recap counts a song only when you really listened to 85% of it (time played, so skipping ahead does not count) */
let logE = null, logT = 0, logLast = -1;
const LISTEN_OK = 0.85;
audio.addEventListener('timeupdate', () => {
  if(!logE || !cur || audio.paused) return;
  const c = audio.currentTime;
  if(logLast >= 0){ const d = c - logLast; if(d > 0 && d < 2.5) logT += d; }
  logLast = c;
  const dur = (audio.duration && isFinite(audio.duration) ? audio.duration : logE[4]) || 0;
  if(dur > 0){ const f = Math.min(1, logT / dur), was = logE[5] || 0; if(f > was + 0.01 || (f >= LISTEN_OK && was < LISTEN_OK)){ logE[5] = Math.round(f * 100) / 100; if(was < LISTEN_OK && f >= LISTEN_OK) keep(); } }
});
audio.addEventListener('seeking', () => { logLast = -1; });
const dayTag = () => new Date().toLocaleDateString('sv');
MM.on('trackstart', t => {
  if(!t || !t.id) return;
  startN++; counted = '';
  const w = UI.wlog = UI.wlog || [], now = Date.now(), last = w[w.length - 1];
  if(!(last && last[0] === t.id && now - last[3] < 20000)){
    w.push([t.id, String(t.title || '').slice(0, 90), (typeof authorOf === 'function' ? authorOf(t) : t.channel || '').slice(0, 50), now, Math.round(t.duration || 0), 0]);
    UI.wlog = w.filter(e => now - e[3] < 21 * DAY).slice(-3000);
  }
  logE = UI.wlog[UI.wlog.length - 1]; logT = 0; logLast = -1; if(logE && logE[0] !== t.id) logE = null;
  if(typeof recPrune === 'function' && recPrune()) renderCenter();   // (the "no playing songs in recommendations" switch)
  fire('start', {track: t, n: startN});
  fire('every', {track: t, n: startN});
  if(queue.length - qi <= 1) setTimeout(() => { if(cur === t && queue.length - qi <= 1) fire('qempty', {track: t}); }, 1500);
});
audio.addEventListener('timeupdate', () => {
  if(!cur || counted === cur.id || audio.currentTime < 30) return;
  counted = cur.id; const t = cur;
  setTimeout(() => {   // (the main page counts the play a moment earlier)
    const n = playCount(t);
    fire('plays', {track: t, plays: n});
    const A = UI.auto || {};
    if(A.on && !t.local && n >= num(A.n, 3)) autoSave(t, false);
  }, 2500);
});
audio.addEventListener('ended', () => fire('end', {track: cur}));
setTimeout(() => fire('app_start', {}), 4000);   // "MsCH.mp3 has just started"
{ let vt = 0; const vs = $('#vol'); if(vs) vs.addEventListener('input', () => { if(Date.now() - (window.__ruleVol || 0) < 800) return; clearTimeout(vt); vt = setTimeout(() => fire('vol_change', {}), 900); }); }   // (only your own hand, not a rule)
let halfId = '', leftId = '';
audio.addEventListener('timeupdate', () => {   // halfway, and 30 seconds left (for the node flows)
  if(!cur || !audio.duration || !isFinite(audio.duration)) return;
  const c = audio.currentTime, d = audio.duration;
  if(halfId !== cur.id && c >= d / 2){ halfId = cur.id; fire('half', {track: cur}); }
  if(leftId !== cur.id && d > 60 && d - c <= 30){ leftId = cur.id; fire('left30', {track: cur}); }
});
audio.addEventListener('pause', () => { if(!audio.ended && cur) fire('pause', {track: cur}); });
audio.addEventListener('play', () => { if(cur) fire('play', {track: cur}); });
setInterval(() => {   // a few slow checks: likes, friends, the clock, a game
  if(document.hidden) return;
  if(typeof data !== 'undefined' && data.favorites){
    const n = data.favorites.length;
    if(lastFav >= 0 && n > lastFav) fire('like', {track: data.favorites[0]});
    else if(lastFav >= 0 && n < lastFav) fire('unlike_ev', {});
    lastFav = n;
  }
  const g = jam.active ? (jam.guests || []).length : 0;
  if(lastJam >= 0 && g > lastJam) fire('join', {});
  lastJam = g;
}, 1500);
let lastMin = '', mcount = 0;
setInterval(() => {
  const d = new Date(), hm = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  ((UI.graph && UI.graph.nodes) || []).forEach(n => {   // "I did nothing for N minutes": once per quiet spell
    if(n.t === 'when' && n.k === 'idle' && n.on !== false && (Date.now() - lastAct) / 60000 >= num(n.v, 10) && nrun['idle' + n.id] !== lastAct){ nrun['idle' + n.id] = lastAct; try { runFrom(n.id, 'out', {track: cur}, new Set([n.id])); } catch(e){} }
  });
  if(hm === lastMin) return; lastMin = hm;
  mcount++; fire('every_min', {m: mcount}); if(hm.endsWith(':00')) fire('hourly', {});
  (UI.rules || []).forEach(r => { if(r.on && r.when && r.when.k === 'time' && r.when.v === hm && (r.ifs || []).every(c => condOk(c, {track: cur}))) (r.then || []).forEach(a => act(a, {track: cur})); });
  ((UI.graph && UI.graph.nodes) || []).forEach(n => { if(n.t === 'when' && n.k === 'time' && n.on !== false && n.v === hm) { try { runFrom(n.id, 'out', {track: cur}, new Set([n.id])); } catch(e){} } });
}, 5000);
setInterval(async () => {   // a full-screen game
  if(document.hidden && !gameNow) return;
  try {
    const r = await api('/api/game'), g = !!(r && r.game);
    if(g !== gameNow){ gameNow = g; fire(g ? 'game_on' : 'game_off', {}); }
  } catch(e){}
}, 4000);

/* =====================================================================================
   AUTO-SAVE
   ===================================================================================== */
function autoSave(t, forced){
  const A = UI.auto = UI.auto || {}, saved = A.saved = A.saved || {};
  if(!t || t.local || !/^[A-Za-z0-9_-]{11}$/.test(t.id || '') || (saved[t.id] && !forced)) return;
  saved[t.id] = 1; keep();
  call('/api/save', {id: t.id, title: t.title}).then(r => { if(r && !r.error) toast('Saving “' + String(t.title).slice(0, 40) + '” as an MP3'); }).catch(() => {});
}

/* =====================================================================================
   LINK CATCHER
   ===================================================================================== */
let clipBusy = false;
setInterval(async () => {
  if(document.hidden || clipBusy || (UI.clip && UI.clip.on === false)) return;
  clipBusy = true;
  try {
    const c = await api('/api/clip');
    if(c && c.id){
      await call('/api/clip/seen', {});
      const t = await api('/api/resolve?id=' + encodeURIComponent(c.id));
      if(t && t.id){ fire('link', {track: cur, link: t}); clipCard(t); }
    }
  } catch(e){}
  clipBusy = false;
}, 2000);
function clipCard(t){
  let el = $('#clipCard'); if(!el){ el = document.createElement('div'); el.id = 'clipCard'; document.body.appendChild(el); }
  el.innerHTML = `<button class="nx" data-cl="x" title="Close">&times;</button><small>You copied a link</small>
    <div class="cc"><img src="${esc(t.thumb)}" alt=""><div><b>${esc(t.title)}</b><span>${esc(t.channel || '')}${t.duration ? ' · ' + fmt(t.duration) : ''}</span></div></div>
    <div class="ndb"><button class="pill sm primary" data-cl="now">Play now</button><button class="pill sm" data-cl="next">Play next</button><button class="pill sm" data-cl="queue">Add to queue</button></div>`;
  el._t = t; el.hidden = false; el.classList.add('show');
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove('show'), 20000);
}
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('#clipCard [data-cl]'); if(!b) return;
  const el = $('#clipCard'), t = el._t, k = b.dataset.cl;
  if(k === 'now') playNow(t); else if(k === 'next') enqueue(t, true); else if(k === 'queue') enqueue(t);
  el.classList.remove('show');
});

/* =====================================================================================
   OVERLAY (the phone remote on top of a game) and its key
   ===================================================================================== */
const HK = [['ctrl+shift+m', 'Ctrl + Shift + M'], ['ctrl+alt+m', 'Ctrl + Alt + M'], ['ctrl+alt+o', 'Ctrl + Alt + O'], ['ctrl+shift+o', 'Ctrl + Shift + O'], ['ctrl+alt+p', 'Ctrl + Alt + P'], ['ctrl+shift+f9', 'Ctrl + Shift + F9'], ['ctrl+alt+space', 'Ctrl + Alt + Space'], ['ctrl+shift+space', 'Ctrl + Shift + Space'], ['f10', 'F10'], ['ctrl+f10', 'Ctrl + F10']];
const pyApi = () => window.pywebview && window.pywebview.api;
function overlayToggle(){ const a = pyApi(); if(a && a.overlay_toggle) a.overlay_toggle(); else toast('The overlay works in the desktop app'); }
let hkActive = '';
function sendHotkey(){
  const a = pyApi(); if(!a || !a.set_hotkey) return;
  const want = UI.hotkey || 'ctrl+shift+m';
  Promise.resolve(a.set_hotkey(want)).then(k => { hkActive = k || ''; if(k && k !== want) toast('The overlay key ' + want.replace(/\+/g, ' + ') + ' is used by another program: using ' + k.replace(/\+/g, ' + ') + ' instead'); const s = $('#hkNow'); if(s) s.textContent = (k || want).split('+').map(x => x[0].toUpperCase() + x.slice(1)).join(' + '); }).catch(() => {});
}
window.addEventListener('pywebviewready', sendHotkey);
setTimeout(sendHotkey, 2500);

/* =====================================================================================
   a little window for the recap
   ===================================================================================== */
function modal(html, cls){
  closeModal();
  const b = document.createElement('div'); b.id = 'mxBack';
  b.innerHTML = `<div class="mxbox ${cls || ''}" role="dialog"><button class="mxx" data-mx="close" title="Close">&times;</button>${html}</div>`;
  document.body.appendChild(b);
  b.addEventListener('click', e => { if(e.target === b || e.target.closest('[data-mx=close]')) closeModal(); });
  requestAnimationFrame(() => b.classList.add('on')); return b.firstElementChild;
}
function closeModal(){ const b = $('#mxBack'); if(b){ if(b._close) b._close(); b.remove(); } }
document.addEventListener('keydown', e => { if(e.key === 'Escape' && $('#mxBack')) closeModal(); });

/* =====================================================================================
   WEEKLY RECAP
   ===================================================================================== */
function recapData(days = 7){
  const now = Date.now(), L = (UI.wlog || []).filter(e => now - e[3] < days * DAY && (e[5] || 0) >= LISTEN_OK);   // only songs listened to at least 85%
  const songs = {}, auth = {}, byDay = {}, byHour = Array(24).fill(0); let secs = 0;
  L.forEach(e => {
    const s = songs[e[0]] = songs[e[0]] || {id: e[0], title: e[1], artist: e[2], n: 0}; s.n++;
    if(e[2]) auth[e[2]] = (auth[e[2]] || 0) + 1;
    const d = new Date(e[3]), k = d.toLocaleDateString('sv'); byDay[k] = (byDay[k] || 0) + 1; byHour[d.getHours()]++;
    secs += e[4] || 210;
  });
  const days7 = Array.from({length: days}, (_, i) => { const d = new Date(now - (days - 1 - i) * DAY); return {k: d.toLocaleDateString('sv'), n: byDay[d.toLocaleDateString('sv')] || 0, w: d.toLocaleDateString([], {weekday: 'short'})}; });
  const top = Object.values(songs).sort((a, b) => b.n - a.n).slice(0, 5), topA = Object.entries(auth).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const peak = byHour.indexOf(Math.max(...byHour));
  return {count: L.length, hours: secs / 3600, authors: Object.keys(auth).length, active: days7.filter(d => d.n).length, days: days7, top, topA, peak: L.length ? peak : -1};
}
function recapHtml(r, big){
  const mx = Math.max(1, ...r.days.map(d => d.n)), ma = Math.max(1, ...r.topA.map(a => a[1]));
  return `<div class="rc"><h2>Your week in music</h2>
    <div class="rcn"><div><b>${r.count}</b><span>songs</span></div><div><b>${r.hours.toFixed(1)}</b><span>hours</span></div><div><b>${r.authors}</b><span>authors</span></div><div><b>${r.active}/7</b><span>days</span></div></div>
    <div class="rcbars">${r.days.map(d => `<div title="${d.n} songs"><i style="height:${Math.max(4, d.n / mx * 100)}%"></i><span>${esc(d.w)}</span></div>`).join('')}</div>
    ${r.peak >= 0 ? `<p class="rcp">You listen the most around <b>${String(r.peak).padStart(2, '0')}:00</b>.</p>` : ''}
    <div class="rcc"><div><h3>Top songs</h3>${r.top.map((s, i) => `<div class="rs"><em>${i + 1}</em><img src="${thumbOf(esc(s.id))}" alt="" loading="lazy"><div><b>${esc(s.title)}</b><span>${esc(s.artist)}</span></div><small>${s.n}×</small></div>`).join('') || '<p class="hint">Play some songs first: the recap fills up as you listen.</p>'}</div>
    <div><h3>Top authors</h3>${r.topA.map(a => `<div class="ra"><span>${esc(a[0])}</span><i style="width:${a[1] / ma * 100}%"></i><small>${a[1]}</small></div>`).join('')}</div></div></div>`;
}
window.mxShareWeek = async function(){   // the Jam: show this week's most played songs (only songs listened to 85%) to the friends
  const r = recapData(7);
  if(!r.top.length){ toast('Listen to some songs first: nothing to share yet'); return false; }
  const res = await call('/api/jam/share', {share: {title: 'My week in music', hours: r.hours, count: r.count, items: r.top.map(s => ({id: s.id, title: s.title, channel: s.artist, n: s.n}))}});
  if(res && res.ok){ toast('Your week is shared with the Jam'); return true; }
  toast('Could not share (is the Jam running?)'); return false;
};
function openRecap(){ modal(recapHtml(recapData(7), true), 'wide'); }

/* =====================================================================================
   SETTINGS PAGES
   ===================================================================================== */
const opt = (list, v) => list.map(([x, n]) => `<option value="${x}"${String(v) === String(x) ? ' selected' : ''}>${esc(n)}</option>`).join('');
function boxHtml(def_, v, attrs){
  const [label, type] = def_;
  if(!label.includes('{}')) return `<span class="w">${esc(label)}</span>`;
  const [pre, post] = label.split('{}');
  let inp = '';
  if(type === 'n') inp = `<input class="wb" type="number" value="${esc(v ?? '')}" style="width:68px" ${attrs}>`;
  else if(type === 'text') inp = `<input class="wb" type="text" value="${esc(v ?? '')}" placeholder="a word" style="width:150px" ${attrs}>`;
  else if(type === 'time') inp = `<input class="wb" type="time" value="${esc(v || '22:00')}" ${attrs}>`;
  else if(type === 'range'){ const [a, b] = String(v || '22-6').split('-'); const h = Array.from({length: 24}, (_, i) => [i, String(i).padStart(2, '0') + ':00']); inp = `<select class="wb" data-rg="a" ${attrs}>${opt(h, +a)}</select> and <select class="wb" data-rg="b" ${attrs}>${opt(h, +b)}</select>`; }
  else if(type === 'wd') inp = `<select class="wb" ${attrs}>${opt(WD, v)}</select>`;
  else if(type === 'pl') inp = `<select class="wb" ${attrs}><option value="">(pick a playlist)</option>${(data.playlists || []).map(p => `<option value="${esc(p.id)}"${v === p.id ? ' selected' : ''}>${esc(p.name)}</option>`).join('')}</select>`;
  else if(type === 'onoff') inp = `<select class="wb" ${attrs}>${opt([['on', 'on'], ['off', 'off']], v)}</select>`;
  else if(type === 'eq') inp =`<select class="wb" ${attrs}>${opt(EQS, v)}</select>`;
  else if(type === 'mix') inp = `<select class="wb" ${attrs}>${opt(MIXES.filter(m => !['replay', 'taste', 'weekly'].includes(m.k)).map(m => [m.k, m.n]), v)}</select>`;
  if(type === 'cmp' || type === 'kv' || type === 'kvn'){   // a name and a value (variables)
    const a = Array.isArray(v) ? v : [], ops = [['=', 'is'], ['≠', 'is not'], ['>', 'is above'], ['<', 'is below'], ['≥', 'is at least'], ['≤', 'is at most']];
    const nm = `<input class="wb" type="text" placeholder="name" value="${esc(a[0] ?? '')}" data-pp="0" style="width:84px" ${attrs}>`;
    if(type === 'cmp') inp = nm + `<select class="wb" data-pp="1" style="width:112px" ${attrs}>${opt(ops, a[1] || '>')}</select><input class="wb" type="text" value="${esc(a[2] ?? '')}" data-pp="2" style="width:100%" ${attrs}>`;
    else if(type === 'kv') inp = nm + `<span class="w">to</span><input class="wb" type="text" value="${esc(a[1] ?? '')}" data-pp="1" style="width:84px" ${attrs}>`;
    else inp = nm + `<span class="w">by</span><input class="wb" type="number" value="${esc(a[1] ?? 1)}" data-pp="1" style="width:64px" ${attrs}>`;
  }
  return `${inp}${post.trim() ? `<span class="w">${esc(post)}</span>` : ''}`;   // (the words before the box are in the first box already)
}
const kindSel = (T, k, attrs) => `<select class="wb kind" ${attrs}>${opt(Object.entries(T).map(([x, d]) => [x, d[0].replace('{}', '…')]), k)}</select>`;
function ruleHtml(r, i){
  const wd = def(WHEN, r.when.k), part = (T, o, role, j) => {
    const d = def(T, o.k), a = `data-ri="${i}" data-role="${role}" data-j="${j}"`;
    return `<span class="wbx">${kindSel(T, o.k, a + ' data-f="k"')}${d[0].includes('{}') ? ' ' + boxHtml(d, o.v, a + ' data-f="v"') : ''}${role !== 'when' ? `<button class="wx" data-rl="rm${role}" data-ri="${i}" data-j="${j}" title="Remove">&times;</button>` : ''}</span>`;
  };
  return `<div class="rule${r.on ? '' : ' off'}"><div class="rtop"><label class="rsw"><input type="checkbox" data-rl="on" data-ri="${i}"${r.on ? ' checked' : ''}><i></i></label><b>Rule ${i + 1}</b>
      <span class="rb"><button class="pill sm" data-rl="dup" data-ri="${i}">Copy</button><button class="pill sm danger" data-rl="del" data-ri="${i}">Delete</button></span></div>
    <div class="sent"><span class="w k">When</span>${part(WHEN, r.when, 'when', 0)}</div>
    ${(r.ifs || []).map((c, j) => `<div class="sent"><span class="w k">and if</span>${part(IFS, c, 'if', j)}</div>`).join('')}
    <div class="sent"><span class="w k"></span><button class="pill sm" data-rl="addif" data-ri="${i}">+ and if…</button></div>
    ${(r.then || []).map((a, j) => `<div class="sent"><span class="w k">${j ? 'and' : 'then'}</span>${part(THEN, a, 'then', j)}</div>`).join('')}
    <div class="sent"><span class="w k"></span><button class="pill sm" data-rl="addthen" data-ri="${i}">+ and then…</button></div></div>`;
}
/* =====================================================================================
   NODE RULES: the same words (When / If / Then) as cards joined by lines, like Blender or DaVinci Resolve.
   A flow starts at a When card. An If card lets the flow go on through its green "yes" exit (or the red "no" exit).
   Many lines into one card = OR, a chain of If cards = AND. Extra cards (experimental): Wait, Chance, Counter, Note.
   Saved in UI.graph = {easy, nodes:[{id,t,k,v,x,y,on}], edges:[{a,p,b}]}.
   ===================================================================================== */
const XT = {delay: ['wait {} seconds', 'n', 10], chance: ['only {}% of the time', 'n', 50], count: ['every {}th time it gets here', 'n', 3],
  once: ['only the first time each day'], cool: ['not more than once in {} min', 'n', 10], note: ['note: {}', 'text', '']};
const G = () => (UI.graph = UI.graph || {easy: true, nodes: [], edges: []});
const nid = () => 'n' + Math.random().toString(36).slice(2, 8);
const nodeById = id => G().nodes.find(n => n.id === id);
/* more cards than the sentence rules have (the old sentence rules keep their own, shorter lists) */
const WHEN_X = {...WHEN,
  every_min: ['every {} minutes', 'n', 10], hourly: ['a new hour starts'], idle: ['I did nothing for {} min', 'n', 10],
  half: ['a song reaches halfway'], left30: ['a song has 30 seconds left'],
  app_start: ['MsCH.mp3 has just started'], vol_change: ['I change the volume'], unlike_ev: ['I take a like away']};
const IFS_X = {...IFS,
  var_cmp: ['variable {}', 'cmp', ['count', '>', 0]], queue_gt: ['the queue has more than {} songs', 'n', 3],
  playing: ['the music is playing'], paused: ['the music is paused'], vol_lt: ['the volume is below {}%', 'n', 50],
  shuffle_on: ['Shuffle is on'], repeat_on: ['Repeat is on'], dark_on: ['the dark look is on'],
  author_not: ['the author is not {}', 'text', ''], plays_lt: ['I played it fewer than {} times', 'n', 3],
  in_pl: ['it is in the playlist {}', 'pl', ''], not_in_pl: ['it is not in the playlist {}', 'pl', ''],
  local: ['it is a saved MP3'], online: ['it plays from YouTube'], favs_gt: ['I have more than {} liked songs', 'n', 20],
  speed_gt: ['the speed is above {}', 'n', 4], eq_is: ['the equalizer is {}', 'eq', 'flat']};
const THEN_X = {...THEN,
  var_set: ['set variable {}', 'kv', ['count', '0']], var_add: ['change variable {}', 'kvn', ['count', 1]], var_clear: ['forget all variables'],
  prev: ['go back to the previous song'], seek: ['jump to {}% of the song', 'n', 50], clearq: ['clear the rest of the queue'],
  mute: ['mute the sound'], vol_up: ['raise the volume by {}%', 'n', 10], speed_up: ['change the speed by {} (minus = slower)', 'n', 1],
  shuffle_set: ['turn Shuffle {}', 'onoff', 'on'], repeat_set: ['turn Repeat {}', 'onoff', 'on'],
  playpl: ['play the playlist {}', 'pl', ''], enqpl: ['add the playlist {} to the queue', 'pl', ''], copy: ['copy the song name']};
/* the lists in the picker panel are grouped like this (a card kind that is not listed lands in "More") */
const GROUPS = {
  when: [['Songs', ['start', 'end', 'like', 'unlike_ev', 'plays', 'every', 'half', 'left30', 'qempty']], ['Time', ['time', 'every_min', 'hourly', 'idle', 'app_start']], ['Player', ['play', 'pause', 'vol_change']], ['Games, links, friends', ['game_on', 'game_off', 'link', 'join']]],
  if: [['The song', ['author_is', 'author_not', 'author_has', 'title_has', 'title_not', 'long', 'short', 'liked', 'unliked', 'played', 'plays_lt', 'newauthor', 'in_pl', 'not_in_pl', 'local', 'online']], ['Time', ['hours', 'weekday']], ['Player', ['mixon', 'mixoff', 'playing', 'paused', 'shuffle_on', 'repeat_on', 'vol_gt', 'vol_lt', 'speed_gt', 'eq_is', 'queue_gt', 'favs_gt', 'dark_on']], ['Games and Jam', ['game', 'nogame', 'jam', 'nojam']], ['Advanced: variables', ['var_cmp']]],
  then: [['The song', ['skip', 'prev', 'like', 'unlike', 'dislike_song', 'block_author', 'add_pl', 'save', 'seek', 'copy']], ['Sound', ['vol', 'vol_down', 'vol_up', 'vol_back', 'mute', 'eq', 'speed', 'speed_up', 'pause', 'play']], ['Queue and mixes', ['mix_on', 'mix_off', 'mixplay', 'playpl', 'enqpl', 'clearq', 'shuffle_set', 'repeat_set', 'queue_link', 'enqueue_link', 'fresh_on']], ['Show and timers', ['toast', 'recap', 'overlay', 'sleep']], ['Advanced: variables', ['var_set', 'var_add', 'var_clear']]],
  x: [['Special cards', ['delay', 'chance', 'count', 'once', 'cool', 'note']]]};
function kindSelG(T, k, attrs, groups){   // the card-type list, with group headings (the picker panel shows them)
  const used = new Set(), mk = key => `<option value="${key}"${k === key ? ' selected' : ''}>${esc(T[key][0].replace('{}', '…'))}</option>`;
  let h = groups.map(([name, keys]) => { const ks = keys.filter(x => T[x]); ks.forEach(x => used.add(x)); return ks.length ? `<optgroup label="${esc(name)}">${ks.map(mk).join('')}</optgroup>` : ''; }).join('');
  const rest = Object.keys(T).filter(x => !used.has(x)); if(rest.length) h += `<optgroup label="More">${rest.map(mk).join('')}</optgroup>`;
  return `<select class="wb kind" ${attrs}>${h}</select>`;
}
const nodeT = n => n.t === 'when' ? WHEN_X : n.t === 'if' ? IFS_X : n.t === 'then' ? THEN_X : XT;
const pdc = (T, k) => { const d = paramDefault(T, k); return d && typeof d === 'object' ? JSON.parse(JSON.stringify(d)) : d; };   // (a copy, so two cards never share one list)
const nodeDef = n => nodeT(n)[n.k] || ['?'];
const isNote = n => n.t === 'x' && n.k === 'note';
const outPorts = n => isNote(n) ? [] : (n.t === 'if' || (n.t === 'x' && ['chance', 'count', 'once', 'cool'].includes(n.k))) ? ['yes', 'no'] : ['out'];
const hasIn = n => n.t !== 'when' && !isNote(n);
const nrun = {};   // counters of the Counter cards
function runFrom(id, port, x, seen){ G().edges.filter(e => e.a === id && e.p === port).forEach(e => visit(e.b, x, seen)); }
function visit(id, x, seen){
  const n = nodeById(id); if(!n || seen.has(id)) return; seen.add(id);   // (a card runs at most once per event: this also stops loops)
  if(n.t === 'then'){
    const now = Date.now(); burst = burst.filter(b => now - b < 2000); if(burst.length > 24) return; burst.push(now);
    try { act(n, x); } catch(e){ console.error('rule', e); }
    runFrom(id, 'out', x, seen);
  } else if(n.t === 'if') runFrom(id, condOk(n, x) ? 'yes' : 'no', x, seen);
  else if(n.t === 'x'){
    if(n.k === 'delay'){ const xx = {...x}, sn = new Set(seen); setTimeout(() => { try { runFrom(id, 'out', xx, sn); } catch(e){} }, Math.max(0, num(n.v, 10)) * 1000); }
    else if(n.k === 'chance') runFrom(id, Math.random() * 100 < num(n.v, 50) ? 'yes' : 'no', x, seen);
    else if(n.k === 'count'){ nrun[id] = (nrun[id] || 0) + 1; runFrom(id, nrun[id] % Math.max(1, num(n.v, 3)) === 0 ? 'yes' : 'no', x, seen); }
    else if(n.k === 'once'){ const day = new Date().toDateString(), first = nrun['once' + id] !== day; if(first) nrun['once' + id] = day; runFrom(id, first ? 'yes' : 'no', x, seen); }
    else if(n.k === 'cool'){ const now = Date.now(), ok = !nrun['cool' + id] || now - nrun['cool' + id] >= num(n.v, 10) * 60000; if(ok) nrun['cool' + id] = now; runFrom(id, ok ? 'yes' : 'no', x, seen); }
  }
}
function runGraph(kind, x){
  const g = UI.graph; if(!g || !g.nodes || !g.nodes.length) return;
  g.nodes.forEach(n => { if(n.t === 'when' && n.k === kind && n.on !== false && whenOk(n, x)) runFrom(n.id, 'out', x, new Set([n.id])); });
}
function vtxt(n){   // a card in plain words
  const d = nodeDef(n), v = n.v, ty = d[1]; if(!d[0].includes('{}')) return d[0];
  let s = v;
  if(ty === 'pl') s = ((data.playlists || []).find(p => p.id === v) || {}).name || '…';
  else if(ty === 'eq') s = (EQS.find(e => e[0] === v) || [])[1] || v;
  else if(ty === 'wd') s = (WD.find(e => e[0] === v) || [])[1] || v;
  else if(ty === 'mix') s = ((typeof MIXES !== 'undefined' && MIXES.find(m => m.k === v)) || {}).n || v;
  else if(ty === 'range'){ const [a, b] = String(v || '22-6').split('-'); s = String(a).padStart(2, '0') + ':00 and ' + String(b).padStart(2, '0') + ':00'; }
  else if(ty === 'text') s = '“' + (v || '') + '”';
  else if(ty === 'cmp' || ty === 'kv' || ty === 'kvn'){ const a = Array.isArray(v) ? v : []; s = ty === 'cmp' ? `${a[0] || '?'} ${a[1] || '>'} ${a[2] ?? ''}` : ty === 'kv' ? `${a[0] || '?'} to ${a[1] ?? ''}` : `${a[0] || '?'} by ${a[1] ?? 1}`; }
  return d[0].replace('{}', s);
}
function mkNode(t, k, x, y){
  const n = {id: nid(), t, k, x, y}, d = pdc(nodeT({t}), k); if(d !== undefined) n.v = d; if(t === 'when') n.on = true;
  G().nodes.push(n); return n;
}
function ruleToFlow(r){   // an old sentence rule (or a preset) becomes a chain of cards; returns its top
  const g = G(); let x = 40, prev = null, pp = 'out'; const y = g.nodes.length ? Math.max(...g.nodes.map(n => n.y)) + 150 : 40;
  const add = (t, o) => { const n = {id: nid(), t, k: o.k, x, y}; if(o.v !== undefined) n.v = o.v; if(t === 'when') n.on = r.on !== false; g.nodes.push(n); if(prev) g.edges.push({a: prev, p: pp, b: n.id}); prev = n.id; pp = t === 'if' ? 'yes' : 'out'; x += 290; };
  add('when', r.when); (r.ifs || []).forEach(c => add('if', c)); (r.then || []).forEach(a => add('then', a));
  return y;
}
function flowsHtml(){
  const g = G(), tr = g.nodes.filter(n => n.t === 'when');
  if(!tr.length) return '<p class="hint">No node flows yet. Open the editor and pick a preset, or make your own.</p>';
  return tr.map(w => {
    const seen = new Set([w.id]), q = [w.id], out = [];
    while(q.length && out.length < 10){ const id = q.shift(); g.edges.filter(e => e.a === id).forEach(e => { if(!seen.has(e.b)){ seen.add(e.b); const n = nodeById(e.b); if(n && !isNote(n)){ out.push(n); q.push(n.id); } } }); }
    return `<div class="nflow${w.on === false ? ' off' : ''}"><b>When ${esc(vtxt(w))}</b>${out.map(n => ` → <span>${n.t === 'if' ? 'if' : n.t === 'then' ? 'then' : ''} ${esc(vtxt(n))}</span>`).join('')}</div>`;
  }).join('');
}

/* ---------- the editor ---------- */
const ne = {z: 1, px: 24, py: 16, root: null, swallow: 0, drag: null};
const NT_LABEL = n => n.t === 'when' ? 'When' : n.t === 'if' ? 'If' : n.t === 'then' ? 'Then' : n.k === 'note' ? 'Note' : n.k === 'delay' ? 'Wait' : n.k === 'chance' ? 'Chance' : 'Counter';
function nedHtml(){
  const easy = G().easy !== false;
  return `<div class="ned${easy ? ' easy' : ''}">
    <div class="nbar"><b>Rule nodes</b>
      <span class="nseg"><button data-nb="easy" class="${easy ? 'on' : ''}">Easy</button><button data-nb="exp" class="${easy ? '' : 'on'}">Experimental</button></span>
      <button class="pill sm primary" data-nb="add-when">+ New flow</button>
      <button class="pill sm" data-nb="presets">Presets</button>
      ${easy ? '' : '<button class="pill sm" data-nb="add-if">+ If</button><button class="pill sm" data-nb="add-then">+ Then</button><button class="pill sm" data-nb="add-delay">+ Wait</button><button class="pill sm" data-nb="add-chance">+ Chance</button><button class="pill sm" data-nb="add-count">+ Counter</button><button class="pill sm" data-nb="add-note">+ Note</button>'}
      <button class="pill sm" data-nb="tidy">Tidy up</button>
      <span class="nz"><button data-nb="zo" title="Zoom out">&minus;</button><button data-nb="z1" title="Normal size">100%</button><button data-nb="zi" title="Zoom in">+</button></span></div>
    <p class="nhelp">${easy
      ? 'A flow starts at a blue <b>When</b> card. Press the <b>+</b> at the right of a card to add the next step: a yellow <b>If</b> (the flow only goes on when it fits) or a green <b>Then</b> (do something). Press <b>▶ Try</b> on a When card to test it. Drag a card by its colored top. <b>Right-click</b> a card or a line to delete it (Ctrl+Z undoes). Drag the empty background to move around, mouse wheel to zoom. In a “say …” message you can write {title}, {author} or {vol}.'
      : 'Drag from the round dot at the right of a card to the dot at the left of another card. Click a line to cut it. <b>If</b>, <b>Chance</b> and <b>Counter</b> cards have a green <b>yes</b> and a red <b>no</b> exit. Several lines into one card work like <b>OR</b>; a chain of If cards works like <b>AND</b>. A card runs once per event. <b>Right-click</b> a card or a line to delete it (Ctrl+Z undoes). Advanced: the “variable” cards let a flow remember a number or word (a counter, for example).'}</p>
    <div class="nview" id="nview"><div class="nvars" id="nvars" hidden></div><div class="nempty" id="nempty">No flows yet.<br>Press “+ New flow”.</div><div class="nworld" id="nworld"><svg class="nwires" id="nwires" width="4000" height="3000"></svg><div id="nnodes"></div></div></div></div>`;
}
function ndHtml(n, easy){
  const T = nodeT(n), d = nodeDef(n), a = `data-nid="${n.id}"`;
  let body;
  if(isNote(n)) body = `<textarea class="wb nnote" ${a} data-f="v" rows="3" placeholder="Write a note…">${esc(n.v || '')}</textarea>`;
  else body = kindSelG(T, n.k, a + ' data-f="k"', GROUPS[n.t]) + (d[0].includes('{}') ? '<div class="nval">' + boxHtml(d, n.v, a + ' data-f="v"') + '</div>' : '');
  const outs = outPorts(n).filter(p => !(easy && p === 'no')), yn = outPorts(n).length === 2 && !easy;
  return `<div class="nd t-${n.t}${n.on === false ? ' off' : ''}${yn ? ' yn' : ''}" data-id="${n.id}" style="left:${n.x}px;top:${n.y}px">
    <div class="nh"><span class="nt">${NT_LABEL(n)}</span>${n.t === 'when' ? `<label class="rsw" title="Switch this flow on or off"><input type="checkbox" ${a} data-f="on"${n.on === false ? '' : ' checked'}><i></i></label><button class="ntry" data-nb="try" ${a} title="Run this flow now, for real">▶ Try</button>` : ''}<button class="ndel" data-nb="del" ${a} title="Delete this card">&times;</button></div>
    <div class="nb">${body}</div>
    ${hasIn(n) ? '<i class="pt pin"></i>' : ''}
    <div class="npo">${outs.map(p => `<span class="pto ${p}">${p === 'out' ? '' : `<em>${p}</em>`}<i class="pt pout" data-pout="${p}"></i><button class="nplus" data-nb="plus" data-p="${p}" ${a} title="Add the next step">+</button></span>`).join('')}</div></div>`;
}
function nedRender(){
  const g = G(), easy = g.easy !== false, w = $('#nnodes'); if(!w) return;
  w.innerHTML = g.nodes.map(n => ndHtml(n, easy)).join('');
  const em = $('#nempty'); if(em) em.hidden = g.nodes.length > 0;
  nedVars(); nedXform(); nedWires(); requestAnimationFrame(() => nedWires());
}
function nedXform(){ const w = $('#nworld'); if(w) w.style.transform = `translate(${ne.px}px,${ne.py}px) scale(${ne.z})`; }
function nedWires(tmp){
  const svg = $('#nwires'), world = $('#nworld'); if(!svg || !world) return;
  const wr = world.getBoundingClientRect(), s = wr.width / world.offsetWidth || 1;
  const P = el => { const r = el.getBoundingClientRect(); return [(r.left + r.width / 2 - wr.left) / s, (r.top + r.height / 2 - wr.top) / s]; };
  let h = '';
  G().edges.forEach((e, i) => {
    const a = world.querySelector(`.nd[data-id="${e.a}"] .pout[data-pout="${e.p}"]`), b = world.querySelector(`.nd[data-id="${e.b}"] .pin`);
    if(!a || !b) return;
    const [x1, y1] = P(a), [x2, y2] = P(b), dx = Math.max(50, Math.abs(x2 - x1) / 2), d = `M${x1} ${y1}C${x1 + dx} ${y1} ${x2 - dx} ${y2} ${x2} ${y2}`;
    h += `<path class="wr ${e.p}" d="${d}"/><path class="wh" data-edge="${i}" d="${d}"><title>Click to cut this line</title></path>`;
  });
  if(typeof tmp === 'string') h += `<path class="wr tmp" d="${tmp}"/>`;
  svg.innerHTML = h;
}
function nedSpot(){   // a free place in the middle of what you see
  const v = $('#nview'), vr = v.getBoundingClientRect(), s = $('#nworld').getBoundingClientRect().width / $('#nworld').offsetWidth || 1, k = G().nodes.length % 6;
  return [Math.max(10, (vr.width / s / 2 - ne.px / ne.z) - 115 + k * 14), Math.max(10, (vr.height / s / 2 - ne.py / ne.z) - 60 + k * 14)];
}
/* undo: every delete keeps a copy first (Ctrl+Z in the editor brings it back) */
function snap(){ ne.undo = ne.undo || []; ne.undo.push(JSON.stringify({nodes: G().nodes, edges: G().edges})); if(ne.undo.length > 30) ne.undo.shift(); }
function delNode(id){ snap(); const g = G(); g.nodes = g.nodes.filter(x => x.id !== id); g.edges = g.edges.filter(x => x.a !== id && x.b !== id); keep(); nedRender(); toast('Card deleted (Ctrl+Z brings it back)'); }
function nedUndo(){ const s = ne.undo && ne.undo.pop(); if(!s) return; const g = G(), o = JSON.parse(s); g.nodes = o.nodes; g.edges = o.edges; keep(); nedRender(); }
function nedVars(){
  const el = $('#nvars'); if(!el) return; const v = V(), ks = Object.keys(v); el.hidden = !ks.length;
  el.innerHTML = '<b title="Numbers and words your flows remember. They are made by the Set / Change variable cards.">Remembered values</b>' + ks.map(k => `<span class="nvr"><em>${esc(k)}</em> = ${esc(v[k])}<button data-nb="varx" data-vk="${esc(k)}" title="Forget this variable">&times;</button></span>`).join('');
}
function nedTidy(){
  const g = G(), kids = id => g.edges.filter(e => e.a === id).map(e => e.b), placed = new Set(), pos = {}; let base = 0;
  g.nodes.filter(n => n.t === 'when').sort((a, b) => a.y - b.y).forEach(tr => {
    const rows = [], q = [[tr.id, 0]];
    while(q.length){ const [id, d] = q.shift(); if(placed.has(id)) continue; placed.add(id); const r = rows[d] = rows[d] || 0; rows[d]++; pos[id] = [40 + d * 290, 30 + (base + r) * 150]; kids(id).forEach(k => q.push([k, d + 1])); }
    base += Math.max(1, ...rows.map(v => v || 0));
  });
  g.nodes.filter(n => !placed.has(n.id)).forEach((n, i) => { pos[n.id] = [40 + i * 250, 30 + base * 150]; });
  g.nodes.forEach(n => { const p = pos[n.id]; if(p){ n.x = p[0]; n.y = p[1]; } });
}
function nedMenu(btn, n, p){
  const old = $('#nmenu'); if(old) old.remove();
  const easy = G().easy !== false, root = ne.root.querySelector('.ned'), rr = root.getBoundingClientRect(), br = btn.getBoundingClientRect();
  const m = document.createElement('div'); m.id = 'nmenu'; m.className = 'nmenu';
  const items = [['if', 'liked', 'Check something (If)'], ['then', 'toast', 'Do something (Then)']];
  if(!easy) items.push(['x', 'delay', 'Wait a bit'], ['x', 'chance', 'Only sometimes (Chance)'], ['x', 'count', 'Every Nth time (Counter)']);
  m.innerHTML = items.map((it, i) => `<button data-nm="${i}">${esc(it[2])}</button>`).join('');
  m.style.left = Math.max(6, br.left - rr.left) + 'px'; m.style.top = (br.bottom - rr.top + 4) + 'px';
  root.appendChild(m);
  m.addEventListener('click', e => {
    const b = e.target.closest('[data-nm]'); if(!b) return; const it = items[+b.dataset.nm], g = G();
    const sib = g.edges.filter(x => x.a === n.id).length, c = mkNode(it[0], it[1], n.x + 290, n.y + sib * 130);
    g.edges.push({a: n.id, p, b: c.id}); m.remove(); keep(); nedRender();
  });
}
/* ---------- the designed picker: it replaces the grey Windows drop-down list inside the editor ---------- */
function pickSearch(el){
  const inp = el.querySelector('.spsearch'); if(!inp) return; inp.focus();
  inp.addEventListener('input', () => {
    const q = inp.value.toLowerCase().trim();
    el.querySelectorAll('.spg').forEach(g => {
      const head = ((g.querySelector('.sph') || {}).textContent || '').toLowerCase(); let any = false;
      g.querySelectorAll('.spo,.spcard').forEach(b => { const m = !q || head.includes(q) || b.textContent.toLowerCase().includes(q); b.hidden = !m; if(m) any = true; });
      g.hidden = !any;
    });
  });
}
function closePick(){ const p = $('#spick'); if(p) p.remove(); }
function pickOpen(sel){
  closePick(); const root = ne.root && ne.root.querySelector('.ned'); if(!root) return;
  const groups = [];
  [...sel.children].forEach(ch => {
    if(ch.tagName === 'OPTGROUP') groups.push([ch.label, [...ch.children].map(o => [o.value, o.textContent])]);
    else { let g = groups[groups.length - 1]; if(!g || g[0] !== '') { g = ['', []]; groups.push(g); } g[1].push([ch.value, ch.textContent]); }
  });
  const nd = sel.closest('.nd'), head = nd && nd.querySelector('.nh'), accent = head ? getComputedStyle(head).backgroundColor : '';
  const title = nd ? ({when: 'When this happens…', if: 'Only if…', then: 'Then do…', x: 'Special card'}[(nd.className.match(/t-(\w+)/) || [])[1]] || 'Choose') : 'Choose';
  const el = document.createElement('div'); el.className = 'spick'; el.id = 'spick';
  el.innerHTML = `<div class="spbox"${accent ? ` style="--pa:${accent}"` : ''}><div class="sphead"><b class="sptitle">${esc(title)}</b><input class="spsearch" type="search" placeholder="Search…" autocomplete="off"><button class="spx" data-sp="close" title="Close">&times;</button></div>
    <div class="splist">${groups.map(([name, items]) => `<div class="spg">${name ? `<div class="sph">${esc(name)}</div>` : ''}${items.map(([v, t]) => `<button class="spo${v === sel.value ? ' on' : ''}" data-v="${esc(v)}">${esc(t)}</button>`).join('')}</div>`).join('')}</div></div>`;
  root.appendChild(el); el._sel = sel; pickSearch(el);
  const on = el.querySelector('.spo.on'); if(on) on.scrollIntoView({block: 'center'});
}
document.addEventListener('keydown', e => {   // Esc closes the presets panel first (not the whole editor)
  if(ne.root && e.key === 'Escape' && $('#spick')){ e.stopPropagation(); e.preventDefault(); closePick(); }
}, true);

/* ---------- presets, inside the editor ---------- */
const TCAT = ['Games', 'Games', 'Your taste', 'Time', 'Your taste', 'Your taste', 'Links', 'Time', 'Friends', 'Your taste'];
const PRESETS = [
  ...TEMPLATES.map((t, i) => ({c: TCAT[i] || 'More', n: t[0], d: t[1], rules: t[2]})),
  {c: 'Time', n: 'Hourly chime', d: 'Every full hour a message tells you what time it is.', rules: [{when: {k: 'hourly'}, ifs: [], then: [{k: 'toast', v: 'It is {hour}:00'}]}]},
  {c: 'Time', n: 'Stretch break', d: 'Every 30 minutes a reminder to get up for a minute.', rules: [{when: {k: 'every_min', v: 30}, ifs: [], then: [{k: 'toast', v: 'Time to stretch! You have been listening for a while.'}]}]},
  {c: 'Time', n: 'Pause when I leave', d: 'Nothing touched for 15 minutes: the music pauses.', rules: [{when: {k: 'idle', v: 15}, ifs: [{k: 'playing'}], then: [{k: 'pause'}, {k: 'toast', v: 'Paused: you were away'}]}]},
  {c: 'Time', n: 'Quiet evening', d: 'At 21:00 the volume goes down and the softer equalizer starts.', rules: [{when: {k: 'time', v: '21:00'}, ifs: [], then: [{k: 'vol', v: 40}, {k: 'eq', v: 'night'}]}]},
  {c: 'Time', n: 'Good morning', d: 'When the app starts in the morning, the Morning mix plays.', rules: [{when: {k: 'app_start'}, ifs: [{k: 'hours', v: '6-11'}], then: [{k: 'toast', v: 'Good morning!'}, {k: 'mixplay', v: 'morning'}]}]},
  {c: 'Start', n: 'Welcome back', d: 'A friendly message when MsCH.mp3 opens.', rules: [{when: {k: 'app_start'}, ifs: [], then: [{k: 'toast', v: 'Welcome back!'}]}]},
  {c: 'Start', n: 'Shuffle from the start', d: 'Shuffle is switched on every time the app opens.', rules: [{when: {k: 'app_start'}, ifs: [], then: [{k: 'shuffle_set', v: 'on'}]}]},
  {c: 'Your taste', n: 'Soft ending', d: 'The last 30 seconds of a song are quieter, then the volume returns.', rules: [{when: {k: 'left30'}, ifs: [], then: [{k: 'vol_down', v: 15}]}, {when: {k: 'end'}, ifs: [], then: [{k: 'vol_back'}]}]},
  {c: 'Your taste', n: 'Water reminder', d: 'Every 5th song: a message to drink some water.', rules: [{when: {k: 'every', v: 5}, ifs: [], then: [{k: 'toast', v: 'Five songs done. Drink some water!'}]}]},
  {c: 'Your taste', n: 'Loved songs louder', d: 'Songs you liked play a bit louder, then the volume comes back.', rules: [{when: {k: 'start'}, ifs: [{k: 'liked'}], then: [{k: 'vol_up', v: 10}]}, {when: {k: 'end'}, ifs: [], then: [{k: 'vol_back'}]}]},
  {c: 'Your taste', n: 'Copy what I like', d: 'When you like a song, its name is copied (to paste anywhere).', rules: [{when: {k: 'like'}, ifs: [], then: [{k: 'copy'}]}]},
  {c: 'Friends', n: 'Friend joins: lower the music', d: 'The volume goes down a little when someone joins your Jam.', rules: [{when: {k: 'join'}, ifs: [], then: [{k: 'vol_down', v: 20}, {k: 'toast', v: 'A friend joined: volume lowered'}]}]},
  {c: 'Advanced', n: 'Surprise break', d: 'Every 20 minutes, half of the time you get a nudge to try a new mix.',
    graph: {nodes: [['when', 'every_min', 20, 0, 0], ['x', 'chance', 50, 1, 0], ['then', 'toast', 'New mix? Open Home and pick a genre.', 2, 0]], edges: [[0, 'out', 1], [1, 'yes', 2]]}},
  {c: 'Advanced', n: 'Greeting once a day', d: 'The first start of the day says hello, later starts say welcome back.',
    graph: {nodes: [['when', 'app_start', undefined, 0, 0], ['x', 'once', undefined, 1, 0], ['then', 'toast', 'First time today: have a great day!', 2, 0], ['then', 'toast', 'Welcome back again!', 2, 1]], edges: [[0, 'out', 1], [1, 'yes', 2], [1, 'no', 3]]}},
  {c: 'Advanced', n: 'Song counter', d: 'Counts the songs you play (a remembered value) and cheers at ten, then starts again.',
    graph: {nodes: [['when', 'start', undefined, 0, 0], ['then', 'var_add', ['songs', 1], 1, 0], ['if', 'var_cmp', ['songs', '≥', '10'], 2, 0], ['then', 'toast', 'Ten songs in a row!', 3, 0], ['then', 'var_set', ['songs', '0'], 4, 0]], edges: [[0, 'out', 1], [1, 'out', 2], [2, 'yes', 3], [3, 'out', 4]]}},
];
function addPreset(p){
  const g = G(), top = g.nodes.length ? Math.max(...g.nodes.map(n => n.y)) + 150 : 40;
  if(p.graph){
    const ids = p.graph.nodes.map(([t, k, v, c, r]) => { const n = {id: nid(), t, k, x: 40 + c * 290, y: top + r * 150}; if(v !== undefined) n.v = JSON.parse(JSON.stringify(v)); if(t === 'when') n.on = true; g.nodes.push(n); return n.id; });
    p.graph.edges.forEach(([a, pt, b]) => g.edges.push({a: ids[a], p: pt, b: ids[b]}));
  } else p.rules.forEach(r => ruleToFlow({on: true, ...JSON.parse(JSON.stringify(r))}));
  keep(); ne.px = 24; ne.py = Math.min(16, 30 - top * ne.z); nedRender();
  toast('Added: ' + p.n);
}
function presetsOpen(){
  closePick(); const root = ne.root && ne.root.querySelector('.ned'); if(!root) return;
  const cats = [...new Set(PRESETS.map(p => p.c))];
  const el = document.createElement('div'); el.className = 'spick'; el.id = 'spick';
  el.innerHTML = `<div class="spbox wide"><div class="sphead"><b class="sptitle">Presets: click one to add it as a flow</b><input class="spsearch" type="search" placeholder="Search…" autocomplete="off"><button class="spx" data-sp="close" title="Close">&times;</button></div>
    <div class="splist">${cats.map(c => `<div class="spg"><div class="sph">${esc(c)}</div><div class="spgrid">${PRESETS.map((p, i) => p.c === c ? `<button class="spcard" data-pr="${i}"><b>${esc(p.n)}</b><small>${esc(p.d)}</small></button>` : '').join('')}</div></div>`).join('')}</div></div>`;
  root.appendChild(el); pickSearch(el);
}
document.addEventListener('click', e => {
  const p = $('#spick'); if(!p || !p.contains(e.target)) return;
  const o = e.target.closest('.spo'), c = e.target.closest('.spcard');
  if(o){ const s = p._sel; if(s){ s.value = o.dataset.v; s.dispatchEvent(new Event('change', {bubbles: true})); } closePick(); return; }
  if(c){ const pr = PRESETS[+c.dataset.pr]; closePick(); if(pr) addPreset(pr); return; }
  if(e.target.closest('[data-sp=close]') || e.target === p) closePick();
});
function nedOpen(easy){
  const g = G(); if(easy !== undefined) g.easy = easy; keep();
  const box = modal(nedHtml(), 'nodeed'); ne.root = box;
  const back = $('#mxBack'); if(back) back._close = () => { ne.root = null; if(typeof renderSettings === 'function' && document.querySelector('.setpane')) renderSettings(); };
  if(g.nodes.length && g.nodes.every(n => n.x === undefined)) nedTidy();
  ne.z = 1; ne.px = 24; ne.py = 16; ne.undo = []; nedRender();
  clearInterval(ne.vt); ne.vt = setInterval(() => { if(!ne.root){ clearInterval(ne.vt); return; } nedVars(); }, 1000);   // counters move while it is open
}
window.addEventListener('contextmenu', e => {   // right-click anywhere on a card: delete the whole card. Right-click a line: cut it.
  const r = ne.root; if(!r || !r.contains(e.target) || !$('#nview') || !$('#nview').contains(e.target)) return;
  e.preventDefault(); e.stopImmediatePropagation(); closePick();
  const wh = e.target.closest('.wh'), nd = e.target.closest('.nd');
  if(wh){ snap(); G().edges.splice(+wh.dataset.edge, 1); keep(); nedWires(); }
  else if(nd) delNode(nd.dataset.id);
}, true);
document.addEventListener('keydown', e => {
  if(!ne.root || !(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'z') return;
  const t = e.target; if(t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT')) return;
  e.preventDefault(); nedUndo();
});
document.addEventListener('click', e => { if(ne.root && Date.now() - ne.swallow < 350){ e.stopPropagation(); e.preventDefault(); } }, true);   // (letting go of a drag outside the window must not close it)
document.addEventListener('click', e => {
  const r = ne.root; if(!r || !r.contains(e.target)) return;
  const wh = e.target.closest && e.target.closest('.wh');
  if(wh){ snap(); G().edges.splice(+wh.dataset.edge, 1); keep(); nedWires(); return; }
  const mn = $('#nmenu'); if(mn && !e.target.closest('#nmenu') && !e.target.closest('[data-nb=plus]')) mn.remove();
  const b = e.target.closest('[data-nb]'); if(!b) return;
  const k = b.dataset.nb, g = G(), n = b.dataset.nid ? nodeById(b.dataset.nid) : null;
  const rerender = () => { const box = r.querySelector('.ned'); box.outerHTML = nedHtml(); nedRender(); };
  if(k === 'easy' || k === 'exp'){ g.easy = k === 'easy'; keep(); rerender(); return; }
  if(k.startsWith('add-')){
    const [x, y] = nedSpot(), t = k.slice(4), c = t === 'when' ? mkNode('when', 'start', x, y) : (t === 'if' ? mkNode('if', 'liked', x, y) : t === 'then' ? mkNode('then', 'toast', x, y) : mkNode('x', t, x, y));
    if(t === 'note') c.v = ''; keep(); nedRender(); return;
  }
  if(k === 'tidy'){ nedTidy(); ne.px = 24; ne.py = 16; keep(); nedRender(); return; }
  if(k === 'zi' || k === 'zo'){ ne.z = Math.max(.4, Math.min(1.6, ne.z * (k === 'zi' ? 1.15 : 1 / 1.15))); nedXform(); nedWires(); return; }
  if(k === 'z1'){ ne.z = 1; ne.px = 24; ne.py = 16; nedXform(); nedWires(); return; }
  if(k === 'del' && n){ delNode(n.id); return; }
  if(k === 'varx'){ delete V()[b.dataset.vk]; keep(); nedVars(); return; }
  if(k === 'presets'){ presetsOpen(); return; }
  if(k === 'try' && n){ runFrom(n.id, 'out', {track: cur, n: startN, plays: cur && typeof playCount === 'function' ? playCount(cur) : 0}, new Set([n.id])); toast('Tried this flow'); return; }
  if(k === 'plus' && n){ nedMenu(b, n, b.dataset.p); return; }
});
document.addEventListener('change', e => {
  const t = e.target, r = ne.root; if(!r || !t.closest || !t.closest('.ned') || !t.dataset.nid) return;
  const n = nodeById(t.dataset.nid); if(!n) return;
  if(t.dataset.f === 'on'){ n.on = t.checked; keep(); nedRender(); return; }
  if(t.dataset.f === 'k'){ n.k = t.value; const d = pdc(nodeT(n), n.k); if(d !== undefined) n.v = d; else delete n.v; }
  else if(t.dataset.rg){ const [a, b] = String(n.v || '22-6').split('-'); n.v = t.dataset.rg === 'a' ? t.value + '-' + b : a + '-' + t.value; }
  else if(t.dataset.pp !== undefined){ const a = Array.isArray(n.v) ? n.v : []; a[+t.dataset.pp] = t.type === 'number' ? num(t.value) : t.value; n.v = a; }
  else n.v = t.type === 'number' ? num(t.value) : t.value;
  keep(); nedRender();
});
document.addEventListener('input', e => {   // typing: keep it, without redrawing (so the cursor stays)
  const t = e.target; if(!ne.root || !t.closest || !t.closest('.ned') || !t.dataset.nid || !(t.type === 'text' || t.tagName === 'TEXTAREA')) return;
  const n = nodeById(t.dataset.nid); if(!n) return;
  if(t.dataset.pp !== undefined){ const a = Array.isArray(n.v) ? n.v : []; a[+t.dataset.pp] = t.value; n.v = a; } else n.v = t.value;
  clearTimeout(t._s); t._s = setTimeout(keep, 500);
});
document.addEventListener('pointerdown', e => {
  const r = ne.root; if(!r || !r.contains(e.target) || e.button !== 0) return;
  const view = $('#nview'), world = $('#nworld'); if(!view || !view.contains(e.target)) return;
  const s = world.getBoundingClientRect().width / world.offsetWidth || 1, easy = G().easy !== false;
  const out = e.target.closest('.pout'), head = e.target.closest('.nh'), nd = e.target.closest('.nd');
  let d = null;
  if(out && !easy){ const n = nodeById(out.closest('.nd').dataset.id); d = {k: 'wire', n, p: out.dataset.pout, s}; }
  else if(out && easy){ return; }
  else if(head && !e.target.closest('button,label,input')){ const n = nodeById(nd.dataset.id); d = {k: 'node', n, s, x0: e.clientX, y0: e.clientY, nx: n.x, ny: n.y, el: nd}; }
  else if(!nd && !e.target.closest('.wh')){ d = {k: 'pan', x0: e.clientX, y0: e.clientY, px: ne.px, py: ne.py}; view.classList.add('pan'); }
  if(!d) return;
  e.preventDefault(); ne.drag = d; d.moved = false;
  const mv = ev => {
    d.moved = true;
    if(d.k === 'pan'){ ne.px = d.px + ev.clientX - d.x0; ne.py = d.py + ev.clientY - d.y0; nedXform(); }
    else if(d.k === 'node'){ d.n.x = Math.max(0, Math.round(d.nx + (ev.clientX - d.x0) / d.s)); d.n.y = Math.max(0, Math.round(d.ny + (ev.clientY - d.y0) / d.s)); d.el.style.left = d.n.x + 'px'; d.el.style.top = d.n.y + 'px'; nedWires(); }
    else if(d.k === 'wire'){
      const wr = world.getBoundingClientRect(), a = world.querySelector(`.nd[data-id="${d.n.id}"] .pout[data-pout="${d.p}"]`).getBoundingClientRect();
      const x1 = (a.left + a.width / 2 - wr.left) / d.s, y1 = (a.top + a.height / 2 - wr.top) / d.s, x2 = (ev.clientX - wr.left) / d.s, y2 = (ev.clientY - wr.top) / d.s, dx = Math.max(50, Math.abs(x2 - x1) / 2);
      nedWires(`M${x1} ${y1}C${x1 + dx} ${y1} ${x2 - dx} ${y2} ${x2} ${y2}`);
    }
  };
  const up = ev => {
    document.removeEventListener('pointermove', mv); document.removeEventListener('pointerup', up); view.classList.remove('pan');
    if(d.k === 'wire'){
      const el = document.elementFromPoint(ev.clientX, ev.clientY), tn = el && el.closest && el.closest('.nd');
      if(tn){ const to = nodeById(tn.dataset.id), g = G(); if(to && to.id !== d.n.id && hasIn(to) && !g.edges.some(x => x.a === d.n.id && x.p === d.p && x.b === to.id)){ g.edges.push({a: d.n.id, p: d.p, b: to.id}); keep(); } }
      nedWires();
    } else if(d.k === 'node' && d.moved) keep();
    if(d.moved) ne.swallow = Date.now(); ne.drag = null;
  };
  document.addEventListener('pointermove', mv); document.addEventListener('pointerup', up);
});
document.addEventListener('wheel', e => {   // wheel over the editor: zoom the canvas (not the whole app)
  const v = ne.root && $('#nview'); if(!v || !v.contains(e.target)) return;
  e.preventDefault(); e.stopPropagation();
  const vr = v.getBoundingClientRect(), s = $('#nworld').getBoundingClientRect().width / $('#nworld').offsetWidth / ne.z || 1, cx = (e.clientX - vr.left) / s, cy = (e.clientY - vr.top) / s;
  const z = Math.max(.4, Math.min(1.6, ne.z * (e.deltaY < 0 ? 1.1 : 1 / 1.1))), wx = (cx - ne.px) / ne.z, wy = (cy - ne.py) / ne.z;
  ne.px = cx - wx * z; ne.py = cy - wy * z; ne.z = z; nedXform(); nedWires();
}, {passive: false, capture: true});

MM.tab('rules', 'Rules', () => {
  const L = rules(), nflows = G().nodes.filter(n => n.t === 'when').length;
  return `<p>Make the app do things by itself. Build <b>flows</b> from cards: a blue <b>When</b> (something happens), yellow <b>If</b> cards (it has to fit), green <b>Then</b> cards (do something), joined by lines.</p>
    <div class="fadd"><button class="pill primary sm" data-nopen="easy">Open the node editor</button> <button class="pill sm" data-nopen="presets" title="Ready-made flows, inside the editor">Presets</button> <button class="pill sm" data-nopen="exp" title="Free canvas: yes/no exits, Wait, Chance, Counter, Note, OR / AND">Experimental editor</button></div>
    <div class="lbl">Your flows${nflows ? ' (' + nflows + ')' : ''}</div>
    ${flowsHtml()}
    <details class="oldrules"${L.length ? ' open' : ''}><summary>Older sentence rules (${L.length})</summary>
      <p class="hint">These still work. You can turn them into flows and keep editing them as cards.</p>
      ${L.map(ruleHtml).join('') || '<p class="hint">None.</p>'}
      <div class="fadd"><button class="pill sm" data-rl="new">+ New sentence rule</button>${L.length ? ' <button class="pill primary sm" data-nopen="conv">Turn all into flows</button>' : ''}</div></details>`;
});
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('#setPanel [data-nopen]'); if(!b) return;
  if(b.dataset.nopen === 'conv'){ const L = rules(); const n = L.length; L.forEach(ruleToFlow); L.length = 0; keep(); toast('Turned ' + n + ' sentence rules into flows'); nedOpen(true); return; }
  if(b.dataset.nopen === 'presets'){ nedOpen(true); presetsOpen(); return; }
  nedOpen(b.dataset.nopen === 'easy');
});
function paramDefault(T, k){ const d = def(T, k); return d.length > 2 ? d[2] : undefined; }
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('#setPanel [data-rl]'); if(!b || b.tagName === 'INPUT') return;
  const k = b.dataset.rl, i = +b.dataset.ri, L = rules();
  if(k === 'new') L.push({id: rid(), on: true, when: {k: 'start'}, ifs: [], then: [{k: 'skip'}]});
  else if(k === 'tpl'){ TEMPLATES[+b.dataset.i][2].forEach(r => ruleToFlow({on: true, ...JSON.parse(JSON.stringify(r))})); toast('Added as a flow: ' + TEMPLATES[+b.dataset.i][0]); }
  else if(k === 'del') L.splice(i, 1);
  else if(k === 'dup') L.splice(i + 1, 0, {...JSON.parse(JSON.stringify(L[i])), id: rid()});
  else if(k === 'addif') L[i].ifs.push({k: 'liked'});
  else if(k === 'addthen') L[i].then.push({k: 'toast', v: 'Hello!'});
  else if(k === 'rmif') L[i].ifs.splice(+b.dataset.j, 1);
  else if(k === 'rmthen'){ L[i].then.splice(+b.dataset.j, 1); if(!L[i].then.length) L[i].then.push({k: 'skip'}); }
  else return;
  keep(); renderSettings();
});
document.addEventListener('change', e => {
  const t = e.target; if(!t.closest || !t.closest('#setPanel')) return;
  if(t.dataset.rl === 'on'){ rules()[+t.dataset.ri].on = t.checked; keep(); renderSettings(); return; }
  if(t.dataset.ri === undefined) return;
  const r = rules()[+t.dataset.ri]; if(!r) return;
  const role = t.dataset.role, j = +t.dataset.j, o = role === 'when' ? r.when : role === 'if' ? r.ifs[j] : r.then[j], T = role === 'when' ? WHEN : role === 'if' ? IFS : THEN;
  if(t.dataset.f === 'k'){ o.k = t.value; const d = paramDefault(T, o.k); if(d !== undefined) o.v = d; else delete o.v; }
  else if(t.dataset.rg){ const [a, b] = String(o.v || '22-6').split('-'); o.v = t.dataset.rg === 'a' ? t.value + '-' + b : a + '-' + t.value; }
  else o.v = t.type === 'number' ? num(t.value) : t.value;
  keep(); renderSettings();
});
document.addEventListener('input', e => {   // typing in a word box: keep it without redrawing (so the cursor stays)
  const t = e.target; if(!t.closest || !t.closest('#setPanel') || t.dataset.ri === undefined || t.type !== 'text') return;
  const r = rules()[+t.dataset.ri]; if(!r) return;
  const role = t.dataset.role, j = +t.dataset.j, o = role === 'when' ? r.when : role === 'if' ? r.ifs[j] : r.then[j]; o.v = t.value; clearTimeout(t._s); t._s = setTimeout(keep, 500);
});

MM.tab('smart', 'Auto-save & links', () => {
  const A = {on: false, n: 3, ...(UI.auto || {})}, C = {on: true, ...(UI.clip || {})}, hk = UI.hotkey || 'ctrl+shift+m';
  return `<div class="lbl">Auto-save</div>
    <p class="hint">A song you keep coming back to is saved on this PC as an MP3, so it plays even without internet.</p>
    <label class="jopt"><input type="checkbox" data-sm="auto"${A.on ? ' checked' : ''}> Save a song as an MP3 when I have played it</label>
    <div class="vrow"><span>Plays</span><input type="range" min="2" max="15" value="${A.n}" data-smr="n"><b id="smN" style="min-width:60px;text-align:right">${A.n} times</b></div>
    <p class="hint">${(Object.keys((UI.auto || {}).saved || {})).length} songs saved this way so far.</p>
    <div class="lbl">Link catcher</div>
    <label class="jopt"><input type="checkbox" data-sm="clip"${C.on ? ' checked' : ''}> When I copy a YouTube link (anywhere), offer to play it</label>
    <p class="hint">A small card shows the song: play it now, play it next or add it to the queue. It only looks at the clipboard while the desktop app is open, and only for YouTube links.</p>
    <div class="lbl">Game overlay</div>
    <p class="hint">A key dims your game and opens a panel on top of it, like the Steam overlay: search, library, queue and every button of the phone remote. The same key (or Esc) closes it. It works over games in a window or borderless full screen, not over exclusive full screen.</p>
    <div class="vrow"><span>Key</span><select data-sm="hk">${opt(HK, hk)}</select><button class="pill sm" data-sm="ov">Show it now</button></div>
    <p class="hint">Working key right now: <b id="hkNow">${esc(hkActive ? hkActive.split('+').map(x => x[0].toUpperCase() + x.slice(1)).join(' + ') : 'only in the desktop app')}</b>. If another program already owns the key you pick, the next free one is used.</p>
    <div class="lbl">Recommendations</div>
    <label class="jopt"><input type="checkbox" data-yo="rnp"${UI.recNoPlay ? ' checked' : ''}> Do not recommend songs that are playing now or in my queue</label>
    <p class="hint">Recommendations also leave out songs that look like reactions, interviews, podcasts and other videos that are not songs (in English, Russian and Ukrainian), do not repeat what you were already shown, and show at most two songs of one author.</p>
    <div class="lbl">Game mode</div>
    <p class="hint">The app notices when a full-screen game runs. Add the ready-made "Game mode" ideas in Rules and change them as you like.</p>
    <div class="fadd"><button class="pill sm" data-settab="rules">Open Rules</button></div>`;
});
document.addEventListener('change', e => {
  const t = e.target; if(!t.closest || !t.closest('#setPanel') || !t.dataset.sm) return;
  if(t.dataset.sm === 'auto'){ UI.auto = {n: 3, ...(UI.auto || {}), on: t.checked}; keep(); }
  else if(t.dataset.sm === 'clip'){ UI.clip = {on: t.checked}; keep(); }
  else if(t.dataset.sm === 'hk'){ UI.hotkey = t.value; keep(); sendHotkey(); toast('The overlay key is now ' + t.options[t.selectedIndex].text); }
});
document.addEventListener('input', e => { const t = e.target; if(t.dataset && t.dataset.smr === 'n' && t.closest('#setPanel')){ UI.auto = {on: false, ...(UI.auto || {}), n: +t.value}; $('#smN').textContent = t.value + ' times'; keep(); } });
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('#setPanel [data-sm=ov]'); if(b) overlayToggle(); });

document.addEventListener('change', e => {
  const t = e.target; if(!t.dataset || t.dataset.yo !== 'rnp') return;
  UI.recNoPlay = t.checked; keep(); if(typeof recPrune === 'function' && recPrune()) renderCenter();
  toast(t.checked ? 'Playing songs are left out of recommendations' : 'Recommendations can include any song again');
});

MM.tab('recap', 'Weekly recap', () => {
  const r = recapData(7);
  return `<p>A look back at your last 7 days of listening. A song counts only when you listened to at least 85% of it, so skipped songs stay out. It fills up as you listen.</p>
    <div class="fadd"><button class="pill primary sm" data-mxopen="recap">Open the recap</button></div>
    <label class="jopt"><input type="checkbox" data-rc="mon"${(UI.recapMon) ? ' checked' : ''}> Show it by itself on Mondays</label>
    <div class="rcprev">${recapHtml(r)}</div>`;
});
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('[data-mxopen]'); if(!b) return;
  settingsClose(); openRecap();
});
document.addEventListener('change', e => { if(e.target.dataset && e.target.dataset.rc === 'mon'){ UI.recapMon = e.target.checked; keep(); } });
setTimeout(() => {   // Mondays: the recap shows itself once (if you asked for it)
  const wk = (() => { const d = new Date(); const j = new Date(d.getFullYear(), 0, 1); return d.getFullYear() + '-' + Math.ceil(((d - j) / DAY + j.getDay() + 1) / 7); })();
  if(UI.recapMon && new Date().getDay() === 1 && UI.recapSeen !== wk && (UI.wlog || []).length > 10){ UI.recapSeen = wk; keep(); setTimeout(openRecap, 3500); }
}, 4000);
window.openRecap = openRecap; window.overlayToggle = overlayToggle;
})();
