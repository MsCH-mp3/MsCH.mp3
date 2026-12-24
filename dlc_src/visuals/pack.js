/* Visual extras add-on: big equalizer, song frames, poster, floating notes,
   the glossy title picture, and switches for the left panel decorations. */
$('.cmid').insertAdjacentHTML('afterbegin', "<div class=\"bigviz\" id=\"bigviz\" aria-hidden=\"true\"></div><div id=\"notes\" aria-hidden=\"true\"></div>" + "<div id=\"poster\" aria-hidden=\"true\"><img id=\"posterImg\" class=\"pimg\" alt=\"\"><div class=\"pcap\" id=\"posterCap\"></div></div>");
/* visual clutter: on/off switches and the big equalizer's looks */
const VIS_DEFAULT = {bigviz:true, bigvizH:40, bigvizO:45, bigvizN:48, bigvizC:'classic', smallviz:true, ticker:true, icons:true, banner:true, status:true,
  frame:'none', frameLists:true, framePlayer:true, frameTiles:true, poster:false, posterS:45, posterO:90, posterPos:'right', posterMode:'beside',
  notes:false, notesN:14, pol:true, polR:1, polV:2, polGlow:true, polAnim:true, polAurora:true, polGlass:true, blurOn:true, blurN:12, wash:65, dim:58, tone:2};
let visual = {...VIS_DEFAULT};
let bigBars = [], bigH = [];
function paintTitle(){}
function applyBlur(){   // one choice for every style: the blur behind opened panels, its strength, and how much of your color lies on the windows
  const r = document.documentElement; r.classList.toggle('noblur', !visual.blurOn);
  [['--blurpx', visual.blurN + 'px'], ['--washa', visual.wash + '%'], ['--bgdim', String(visual.dim / 100)]].forEach(([k, v]) => { if(r.style.getPropertyValue(k) !== v) r.style.setProperty(k, v); });
}
function applyPolish(){ const r = document.documentElement; r.classList.toggle('xv3', !!visual.pol && r.dataset.style !== 'win95'); }   // Windows 95 stays square and grey
new MutationObserver(() => { applyBlur(); applyPolish(); }).observe(document.documentElement, {attributes: true, attributeFilter: ['data-style']});
function applyVisual(){
  const r = document.documentElement; paintTitle(); applyBlur();
  ['bigviz', 'smallviz', 'ticker', 'icons', 'banner', 'status'].forEach(k => r.classList.toggle('hide-' + k, !visual[k]));
  const b = $('#bigviz'); if(!b) return;
  ['poster', 'notes'].forEach(k => r.classList.toggle('fx-' + k, !!visual[k]));
  applyPolish();
  ['r0', 'r1', 'r2'].forEach((c, i) => r.classList.toggle('xv3-' + c, i === +visual.polR));
  r.classList.toggle('xv3-glow', !!visual.polGlow); r.classList.toggle('xv3-anim', !!visual.polAnim);
  r.classList.toggle('xv3-aurora', !!visual.polAurora); r.classList.toggle('xv3-glass', !!visual.polGlass);
  ['Lists', 'Player', 'Tiles'].forEach(k => r.classList.toggle('fr-' + k.toLowerCase(), !!visual['frame' + k]));
  if(visual.frame && visual.frame !== 'none') r.dataset.frame = visual.frame; else delete r.dataset.frame;
  const po = $('#poster');
  po.style.setProperty('--phn', visual.posterS / 100); po.style.setProperty('--po', visual.posterO / 100); po.classList.toggle('left', visual.posterPos === 'left');
  r.dataset.pmode = visual.posterMode || 'beside'; r.dataset.ppos = visual.posterPos;
  r.style.setProperty('--phn', visual.posterS / 100);
  buildNotes(); updatePoster();
  b.style.setProperty('--bvh', visual.bigvizH + '%'); b.style.setProperty('--bvo', visual.bigvizO / 100); b.dataset.c = visual.bigvizC;
  if(bigBars.length !== visual.bigvizN){
    b.innerHTML = '<i></i>'.repeat(visual.bigvizN); bigBars = [...b.children]; bigH = bigBars.map(() => 2);
  }
  try { localStorage.setItem('mm_visual', JSON.stringify(visual)); } catch(e){}
}
function loadVisual(saved){
  let v = saved; try { if(!v) v = JSON.parse(localStorage.getItem('mm_visual') || 'null'); } catch(e){}
  visual = {...VIS_DEFAULT, ...(v || {})};
  if(v && v.tone !== 2){ Object.assign(visual, {tone: 2, wash: VIS_DEFAULT.wash, dim: VIS_DEFAULT.dim}); setTimeout(saveVisual, 900); }   // the darker look is given once to settings saved before it
  if(v && v.polV !== 2){ visual.polV = 2; if(!+visual.polR) visual.polR = 1; setTimeout(saveVisual, 900); }   // the square corners of one build are undone once
  applyVisual();
}
let visSaveT;
function saveVisual(){ applyVisual(); clearTimeout(visSaveT); visSaveT = setTimeout(() => call('/api/settings', {visual}), 250); }
/* ---------- visual extras: floating notes, poster ---------- */
function buildNotes(){
  const box = $('#notes'), n = visual.notes ? visual.notesN : 0;
  if(box.childElementCount === n && box.dataset.n === String(n)) return;
  box.dataset.n = n;
  box.innerHTML = Array.from({length: n}, () => `<i style="left:${Math.random() * 96}%;font-size:${14 + Math.random() * 20}px;animation-duration:${7 + Math.random() * 11}s;animation-delay:-${Math.random() * 14}s">${['♪', '♫', '♬', '♩'][Math.floor(Math.random() * 4)]}</i>`).join('');
}
function updatePoster(){
  const po = $('#poster'), t = cur, root = document.documentElement;
  if(!t || !t.thumb){ po.classList.remove('has'); root.classList.remove('poster-on'); return; }
  root.classList.toggle('poster-on', !!visual.poster);
  const src = t.thumb.replace('mqdefault', 'hqdefault');
  if($('#posterImg').getAttribute('src') !== src) $('#posterImg').src = src;
  $('#posterCap').textContent = t.title; po.classList.add('has');
}
/* every visual choice of the app in one place: the style, the brightness, the player design and the look of each window */
const SKIN_SVG = {
  classic: '<rect x="6" y="9" width="26" height="26" rx="3" fill="var(--sel)"/><rect x="38" y="12" width="40" height="5" rx="2.5" fill="currentColor" opacity=".8"/><rect x="38" y="21" width="26" height="4" rx="2" fill="currentColor" opacity=".4"/><circle cx="50" cy="32" r="3" fill="currentColor"/><circle cx="60" cy="32" r="3.6" fill="var(--sel)"/><circle cx="70" cy="32" r="3" fill="currentColor"/><rect x="84" y="31" width="12" height="3" rx="1.5" fill="currentColor" opacity=".5"/>',
  compact: '<rect x="6" y="16" width="14" height="14" rx="2" fill="var(--sel)"/><rect x="25" y="18" width="30" height="4" rx="2" fill="currentColor" opacity=".8"/><rect x="25" y="25" width="62" height="3" rx="1.5" fill="currentColor" opacity=".3"/><rect x="25" y="25" width="26" height="3" rx="1.5" fill="var(--sel)"/><circle cx="64" cy="20" r="2.6" fill="currentColor"/><circle cx="72" cy="20" r="3.2" fill="var(--sel)"/><circle cx="80" cy="20" r="2.6" fill="currentColor"/>',
  bigcover: '<rect x="6" y="5" width="34" height="34" rx="3" fill="var(--sel)"/><path d="M6 39 L40 5 V39 Z" fill="#000" opacity=".18"/><rect x="48" y="12" width="40" height="5" rx="2.5" fill="currentColor" opacity=".8"/><rect x="48" y="21" width="26" height="4" rx="2" fill="currentColor" opacity=".4"/><circle cx="54" cy="32" r="3" fill="currentColor"/><circle cx="64" cy="32" r="3.6" fill="var(--sel)"/><circle cx="74" cy="32" r="3" fill="currentColor"/>',
  vinyl: '<circle cx="34" cy="22" r="18" fill="#161616"/><circle cx="34" cy="22" r="13" fill="none" stroke="#444" stroke-width=".8"/><circle cx="34" cy="22" r="9" fill="none" stroke="#444" stroke-width=".8"/><circle cx="34" cy="22" r="5.2" fill="var(--sel)"/><circle cx="34" cy="22" r="1.4" fill="#111"/><path d="M82 6 L70 28" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" opacity=".75"/><circle cx="83" cy="5" r="3" fill="currentColor" opacity=".75"/><rect x="58" y="34" width="34" height="3" rx="1.5" fill="currentColor" opacity=".35"/>',
  cassette: '<rect x="10" y="6" width="80" height="32" rx="4" fill="#efe6cf" stroke="#b8a77a"/><rect x="20" y="10" width="60" height="11" rx="2" fill="#fff" stroke="#b8a77a" stroke-width=".8"/><circle cx="34" cy="28" r="6" fill="#2a2a2a"/><circle cx="66" cy="28" r="6" fill="#2a2a2a"/><circle cx="34" cy="28" r="2.4" fill="#efe6cf"/><circle cx="66" cy="28" r="2.4" fill="#efe6cf"/><rect x="26" y="14" width="40" height="3" rx="1.5" fill="#c33"/>',
  lcd: '<rect x="4" y="4" width="92" height="36" rx="2" fill="#0c180c"/><rect x="12" y="24" width="5" height="10" fill="#42ff7d" opacity=".9"/><rect x="20" y="16" width="5" height="18" fill="#42ff7d" opacity=".9"/><rect x="28" y="10" width="5" height="24" fill="#42ff7d" opacity="1"/><rect x="36" y="20" width="5" height="14" fill="#42ff7d" opacity=".9"/><rect x="44" y="12" width="5" height="22" fill="#42ff7d" opacity="1"/><rect x="52" y="6" width="5" height="28" fill="#42ff7d" opacity="1"/><rect x="60" y="18" width="5" height="16" fill="#42ff7d" opacity=".9"/><rect x="68" y="25" width="5" height="9" fill="#42ff7d" opacity=".8"/><rect x="12" y="8" width="30" height="3" fill="#42ff7d" opacity=".6"/>',
  glass3d: '<rect x="4" y="4" width="92" height="36" rx="8" fill="currentColor" opacity=".12"/><rect x="10" y="9" width="40" height="5" rx="2.5" fill="currentColor" opacity=".8"/><circle cx="18" cy="23" r="4" fill="var(--sel)" opacity=".8"/><circle cx="30" cy="23" r="4.6" fill="var(--sel)"/><circle cx="42" cy="23" r="4" fill="var(--sel)" opacity=".8"/><rect x="10" y="31" width="42" height="3" rx="1.5" fill="currentColor" opacity=".4"/><path d="M64 8 L88 12 V32 L64 36 Z" fill="var(--sel)"/><path d="M64 36 L88 32 V38 L64 42 Z" fill="var(--sel)" opacity=".3"/>',
  clay: '<rect x="4" y="3" width="92" height="38" rx="14" fill="currentColor" opacity=".1"/><circle cx="50" cy="11" r="6" fill="var(--sel)"/><rect x="34" y="19" width="32" height="3" rx="1.5" fill="currentColor" opacity=".7"/><circle cx="34" cy="29" r="4" fill="currentColor" opacity=".25"/><circle cx="50" cy="29" r="5" fill="currentColor" opacity=".25"/><circle cx="66" cy="29" r="4" fill="currentColor" opacity=".25"/><rect x="16" y="37" width="68" height="2.5" rx="1.2" fill="currentColor" opacity=".35"/>',
  neonbox: '<rect x="3" y="3" width="94" height="38" fill="#07070d" stroke="var(--sel)" stroke-width="1.6"/><rect x="6" y="6" width="88" height="32" fill="var(--sel)" opacity=".18"/><rect x="30" y="10" width="40" height="5" rx="2.5" fill="#fff"/><circle cx="36" cy="24" r="4" fill="none" stroke="var(--sel)" stroke-width="1.4"/><circle cx="50" cy="24" r="5" fill="none" stroke="var(--sel)" stroke-width="1.6"/><circle cx="64" cy="24" r="4" fill="none" stroke="var(--sel)" stroke-width="1.4"/><rect x="12" y="33" width="76" height="2.4" rx="1.2" fill="var(--sel)"/>',
  hifi: '<rect x="3" y="3" width="94" height="38" rx="2" fill="#a9aeb5"/><rect x="8" y="6" width="58" height="9" fill="#17120c"/><rect x="11" y="9" width="30" height="3" fill="#ffb347"/><rect x="70" y="6" width="22" height="9" fill="#17120c"/><rect x="8" y="19" width="14" height="14" fill="#333"/><circle cx="40" cy="26" r="5" fill="#eee" stroke="#555"/><circle cx="54" cy="26" r="6.5" fill="#eee" stroke="#555"/><circle cx="68" cy="26" r="5" fill="#eee" stroke="#555"/><rect x="78" y="21" width="5" height="4" fill="#ddd"/><rect x="85" y="21" width="5" height="4" fill="#ddd"/><rect x="8" y="36" width="84" height="2.5" fill="#ffb347"/>',
  arcade: '<rect x="3" y="3" width="94" height="38" rx="7" fill="#26284f"/><g fill="var(--sel)"><rect x="9" y="12" width="7" height="7" rx="2"/><rect x="19" y="12" width="7" height="7" rx="2"/><rect x="29" y="12" width="7" height="7" rx="2"/><rect x="9" y="23" width="7" height="7" rx="2"/><rect x="19" y="23" width="9" height="9" rx="2"/><rect x="31" y="23" width="7" height="7" rx="2"/></g><rect x="46" y="12" width="26" height="4" rx="2" fill="#fff"/><rect x="46" y="22" width="26" height="3" rx="1.5" fill="#ffd23f"/><rect x="78" y="10" width="16" height="22" rx="3" fill="#fff" opacity=".85"/>',
  paperfold: '<rect x="3" y="4" width="94" height="36" fill="#f6f2e8" stroke="#cfc6b2"/><rect x="8" y="8" width="24" height="28" fill="var(--sel)"/><path d="M36 6 V38" stroke="#b7ae98" stroke-dasharray="2 2"/><rect x="62" y="9" width="30" height="4" rx="2" fill="#2a2620" opacity=".4"/><rect x="42" y="16" width="36" height="5" rx="2" fill="#2a2620"/><rect x="42" y="25" width="10" height="6" fill="#fff" stroke="#cfc6b2"/><rect x="55" y="25" width="12" height="6" fill="#fff" stroke="#cfc6b2"/><rect x="70" y="25" width="10" height="6" fill="#fff" stroke="#cfc6b2"/><rect x="42" y="34" width="50" height="2" fill="#d9d1bd"/>',
  minimal: '<circle cx="30" cy="22" r="6" fill="currentColor" opacity=".8"/><circle cx="50" cy="22" r="9" fill="var(--sel)"/><path d="M47 18 L47 26 L54 22 Z" fill="#fff"/><circle cx="70" cy="22" r="6" fill="currentColor" opacity=".8"/>'
};
const SKIN_INFO = {classic:['▭', 'The usual player'], compact:['▬', 'A thin bar'], bigcover:['◩', 'Big cover on the left'], vinyl:['◉', 'A spinning record'],
  cassette:['▤', 'Two turning reels'], lcd:['▦', 'Green LCD stereo'], minimal:['·', 'Just the buttons'],
  glass3d:['◨', 'Tilted cover on the right'], clay:['◯', 'One soft centred column'], neonbox:['▣', 'Cover glows behind'], hifi:['▬', 'Receiver with knobs'], arcade:['◧', 'Game pad on the left'], paperfold:['▭', 'A paper ticket']};
function designSection(){
  const has = typeof PLAYER_SKINS !== 'undefined' && typeof layout !== 'undefined';
  if(!has) return '<p class="hint">The player designs come with the Layout Studio add-on, which is installed by itself with this one. Restart the app if you do not see them yet.</p>';
  const cur = layout.skin || 'classic';
  return `<div class="lbl">Player design</div>
      <p class="hint">Each design builds the player differently. The same choice is in Color mode, under “Windows &amp; player”.</p>
      <div class="vskins">${PLAYER_SKINS.map(([v, n]) => `<button class="vskin${cur === v ? ' on' : ''}" data-vskin="${v}"><span class="vsk" data-k="${v}"><svg viewBox="0 0 100 44" aria-hidden="true">${SKIN_SVG[v] || ''}</svg></span><b>${n}</b><small>${(SKIN_INFO[v] || ['', ''])[1]}</small></button>`).join('')}</div>
      <div class="lbl" style="margin-top:12px">Decorations</div>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('[data-vskin],[data-vstyle],[data-vmode]'); if(!b || !$('#setPanel').contains(b)) return;
  if(b.dataset.vskin) setSkin(b.dataset.vskin);
  else if(b.dataset.vstyle) saveLook(b.dataset.vstyle, undefined);
  else saveLook(undefined, b.dataset.vmode);
  setTimeout(() => renderSettings(), 30);
});
MM.tab('visual', 'Visuals', () => {
  let h = '';
    const chk = (k, n) => `<label class="jopt"><input type="checkbox" data-vis="${k}"${visual[k] ? ' checked' : ''}> ${n}</label>`;
    h += `<p>Everything visual in one place. It is remembered next time.</p>${designSection()}
      <p>Switch the decorations on or off.</p>
      <div class="lbl">Background behind the windows</div>
      ${chk('blurOn', 'Blur what is behind Settings and Jam while they are open')}
      <div class="vrow"><span>Blur strength</span><input type="range" min="1" max="30" value="${visual.blurN}" data-visr="blurN"><b data-visv="blurN" style="min-width:48px;text-align:right">${visual.blurN} px</b></div>
      <div class="vrow"><span>Color layer on the windows</span><input type="range" min="0" max="95" step="5" value="${visual.wash}" data-visr="wash"><b data-visv="wash" style="min-width:48px;text-align:right">${visual.wash}%</b></div>
      <div class="vrow"><span>Dark color over the background</span><input type="range" min="0" max="90" step="2" value="${visual.dim}" data-visr="dim"><b data-visv="dim" style="min-width:48px;text-align:right">${visual.dim}%</b></div>
      <p class="hint">Lower: more of the picture shows through. Higher: more of your color. For the styles with a background picture.</p>
      <div class="lbl">Big equalizer</div>
      ${chk('bigviz', 'Big equalizer at the bottom of the middle window')}
      <div class="vrow"><span>Height</span><input type="range" min="15" max="80" value="${visual.bigvizH}" data-visr="bigvizH"></div>
      <div class="vrow"><span>Strength</span><input type="range" min="10" max="100" value="${visual.bigvizO}" data-visr="bigvizO"></div>
      <div class="vrow"><span>Bars</span><input type="range" min="12" max="96" value="${visual.bigvizN}" data-visr="bigvizN"></div>
      <div class="vrow"><span>Colors</span><select data-viss="bigvizC">${[['classic', 'Red, yellow, green'], ['accent', 'Theme color'], ['mono', 'Grey']].map(([v, n]) => `<option value="${v}"${visual.bigvizC === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>
      <div class="lbl" style="margin-top:12px">Other decorations</div>
      ${chk('smallviz', 'Small equalizer in the player')}${chk('ticker', 'Scrolling text in the left panel')}
      ${chk('icons', 'Desktop icons in the left panel')}${chk('banner', 'Title picture in the left panel')}${chk('status', 'Status bar with tips')}
      <div class="lbl" style="margin-top:12px">Song frames</div>
      <div class="vrow"><span>Frame</span><select data-viss="frame">${[['none', 'No frame'], ['gold', 'Gold, like a painting'], ['polaroid', 'Polaroid'], ['film', 'Film strip'], ['neon', 'Neon'], ['wood', 'Wood'], ['poster', 'Poster']].map(([v, n]) => `<option value="${v}"${visual.frame === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>
      ${chk('frameLists', 'On song lists and the queue')}${chk('framePlayer', 'On the player cover')}${chk('frameTiles', 'On playlist and album covers')}
      <div class="lbl" style="margin-top:12px">Poster</div>
      ${chk('poster', 'Show the playing song as a framed poster in the middle window')}
      <div class="vrow"><span>Size</span><input type="range" min="20" max="80" value="${visual.posterS}" data-visr="posterS"></div>
      <div class="vrow"><span>Strength</span><input type="range" min="20" max="100" value="${visual.posterO}" data-visr="posterO"></div>
      <div class="vrow"><span>Songs list</span><select data-viss="posterMode">${[['beside', 'Makes room for the poster'], ['front', 'Poster on top of the list'], ['behind', 'Poster behind the list']].map(([v, n]) => `<option value="${v}"${visual.posterMode === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>
      <div class="vrow"><span>Side</span><select data-viss="posterPos">${[['right', 'Bottom right'], ['left', 'Bottom left']].map(([v, n]) => `<option value="${v}"${visual.posterPos === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>
      <div class="lbl" style="margin-top:12px">Floating notes</div>
      ${chk('notes', 'Floating music notes in the middle window')}
      <div class="vrow"><span>How many</span><input type="range" min="3" max="60" value="${visual.notesN}" data-visr="notesN"></div>
      <div class="lbl" style="margin-top:12px">Polish</div>
      <p class="hint">Rounded glass windows, soft light and smooth motion for every style. It uses the colors you picked.</p>
      ${chk('pol', 'Polished look')}
      <div class="vrow"><span>Corners</span><select data-viss="polR">${['Sharp', 'Soft', 'Round'].map((n, i) => `<option value="${i}"${+visual.polR === i ? ' selected' : ''}>${n}</option>`).join('')}</select></div>
      ${chk('polGlow', 'Glow on buttons')}${chk('polAnim', 'Smooth motion')}${chk('polAurora', 'Color glow on the desktop')}${chk('polGlass', 'Frosted glass menus')}
      `;
  return h;
});
$('#setPanel').addEventListener('input', e => {
  const k = e.target.dataset.visr; if(!k) return;
  visual[k] = +e.target.value; saveVisual();
  const v = $('#setPanel [data-visv="' + k + '"]'); if(v) v.textContent = visual[k] + (k === 'blurN' ? ' px' : '%');
});
$('#setPanel').addEventListener('change', e => {
  if(e.target.dataset.vis){ visual[e.target.dataset.vis] = e.target.checked; saveVisual(); return; }
  if(e.target.dataset.viss){ const k = e.target.dataset.viss; visual[k] = k === 'polR' ? +e.target.value : e.target.value; saveVisual(); return; }
  if(e.target.dataset.visr) return;
});
MM.on('viztick', on => {
  if(visual.bigviz){
    const n = bigBars.length, fl = freqLevels(n);
    bigBars.forEach((b, i) => {
      const env = 1 - Math.abs(i - (n - 1) / 2) / (n * .8);
      bigH[i] = on ? Math.max(4, Math.min(100, bigH[i] * .4 + (fl ? fl[i] : Math.random() * 100 * env) * .6)) : bigH[i] * .85;
      b.style.transform = 'scaleY(' + (Math.max(2, bigH[i]) / 100).toFixed(4) + ')';   // (a height made the whole page be laid out again on every frame)
    });
  }
});
MM.on('init', s => loadVisual(s.visual));

/* ====================== Song intro (was its own add-on) ====================== */
/* Song intro add-on: the name and author slide in when a song starts, then the duration. In the app, or in a window on your desktop. */
document.body.insertAdjacentHTML('beforeend', "<div id=\"intro\" class=\"intro\" aria-hidden=\"true\"><div class=\"in-card\">\n  <div class=\"in-k\">Now playing</div><div class=\"in-title\" id=\"inTitle\"></div><div class=\"in-author\" id=\"inAuthor\"></div>\n  <div class=\"in-extra\" id=\"inExtra\"></div><div class=\"in-hp\"><i></i></div>\n</div></div>");
/* ---------- song intro: the name and author slide in from the right, then the duration and other details ---------- */
const INTRO_DEFAULT = {enabled:true, where:'app', style:'boss', every:1, pos:'middle', secs:6, size:100, dur:true, queue:true, liked:true, next:false, sound:true, onlyLooking:true};
const INTRO_STYLES = [['boss', 'Boss name plate'], ['arcade', 'Arcade'], ['anime', 'Anime title card'], ['neon', 'Neon sign'], ['broadcast', 'TV lower third']];
let intro = {...INTRO_DEFAULT}, introCount = 0, introT1, introT2, introT3;
function introParts(t){
  const author = authorOf(t); let title = t.title || '';
  if(author && title.toLowerCase().startsWith(author.toLowerCase() + ' - ')) title = title.slice(author.length + 3);
  title = title.replace(/\s*[\(\[][^\)\]]*(official|audio|video|lyrics?|visuali[sz]er|explicit)[^\)\]]*[\)\]]/ig, '').trim() || t.title || '';
  return {title, author: author || t.channel || ''};
}
function introExtra(t){
  const bits = [];
  if(intro.dur){ const d = t.duration || (isFinite(audio.duration) ? audio.duration : 0); if(d) bits.push(fmt(d)); }
  if(intro.queue && queue.length > 1 && queue[qi] && queue[qi].id === t.id) bits.push('Track ' + (qi + 1) + ' of ' + queue.length);
  if(intro.liked && !t.local && isFav(t.id)) bits.push('♥ in your favorites');
  if(intro.next && queue[qi + 1]) bits.push('Next: ' + introParts(queue[qi + 1]).title);
  return bits.join('   ·   ');
}
function introShow(t){
  if(!t) return;
  const box = $('#intro'), p = introParts(t);
  clearTimeout(introT1); clearTimeout(introT2); clearTimeout(introT3);
  if(intro.where !== 'app'){   // also (or only) on the desktop, in the see-through window outside the app
    if(window.pywebview && pywebview.api && pywebview.api.intro_show){
      buddyApi('intro_show', {title:p.title, author:p.author, style:intro.style, pos:intro.pos, size:intro.size, secs:intro.secs});
      introT3 = setTimeout(() => buddyApi('intro_extra', introExtra(t)), 1100);
    }
    if(intro.where === 'desktop'){ if(intro.sound){ blip(110, 420, 'triangle', 1.4, true); setTimeout(() => blip(330, 160, 'triangle', 1, true), 160); } return; }
  }
  box.className = `intro st-${intro.style} pos-${intro.pos}`;
  box.style.setProperty('--is', intro.size / 100); box.style.setProperty('--hold', intro.secs + 's');
  $('#inTitle').textContent = p.title; $('#inAuthor').textContent = p.author; $('#inExtra').textContent = '';
  void box.offsetWidth;   // so the slide-in starts from the right edge every time
  box.classList.add('show');
  if(intro.sound){ blip(110, 420, 'triangle', 1.4, true); setTimeout(() => blip(330, 160, 'triangle', 1, true), 160); }
  introT1 = setTimeout(() => { $('#inExtra').textContent = introExtra(t); }, 1100);   // the second part: duration and the rest
  introT2 = setTimeout(() => box.classList.remove('show'), 700 + intro.secs * 1000);
}
function introOnStart(t){
  if(MINI || !intro.enabled || t.local) return;
  introCount++;
  if(introCount % Math.max(1, intro.every)) return;
  if(intro.onlyLooking && intro.where === 'app' && !userLooking()) return;   // on the desktop it is meant for when you are NOT looking at the app
  setTimeout(() => { if(cur && cur.id === t.id) introShow(t); }, 700);
}
function introSync(){   // open or close the desktop window to match the setting
  if(MINI) return;
  if(window.pywebview && pywebview.api) buddyApi(intro.enabled && intro.where !== 'app' ? 'intro_open' : 'intro_close');
  else if(intro.enabled && intro.where !== 'app' && !window.pywebview) toast('The desktop song intro only works in the MsCH.mp3 desktop app');
}
window.addEventListener('pywebviewready', () => introSync());
// ---- inside the desktop window (/introwin): slide the banner in, ask for a place on screen, hide the window again
function introWinPlace(pos){
  const box = $('#intro'), h = Math.ceil(box.getBoundingClientRect().height);
  buddyApi('intro_place', parseFloat(box.style.width) || 720, h, pos);
}
let introWinPos = 'middle';
function introWinShow(p){
  api('/api/mini/state').then(st => { try { miRender(st); } catch(e){} }).catch(() => {});   // the look of the app, once per banner (this window never polls)
  clearTimeout(introT1); clearTimeout(introT2); clearTimeout(introT3);
  const box = $('#intro'), W = Math.round((p.style === 'broadcast' ? 580 : 720) * p.size / 100);
  introWinPos = p.pos;
  document.documentElement.dataset.ist = p.style;
  box.className = 'intro show st-' + p.style; box.style.setProperty('--is', p.size / 100); box.style.setProperty('--hold', p.secs + 's'); box.style.width = W + 'px';
  $('#inTitle').textContent = p.title; $('#inAuthor').textContent = p.author; $('#inExtra').textContent = '';
  introWinPlace(p.pos);
  void box.offsetWidth;
  introT3 = setTimeout(() => buddyApi('intro_leave'), 700 + p.secs * 1000);   // slides back out of the screen, then hides
}
function introWinExtra(text){ $('#inExtra').textContent = text; introWinPlace(introWinPos); }
let introSaveT;
function saveIntro(){
  try { localStorage.setItem('mm_intro', JSON.stringify(intro)); } catch(e){}
  clearTimeout(introSaveT); introSaveT = setTimeout(() => call('/api/settings', {intro}), 300);
}
function loadIntro(saved){
  let s = saved; try { if(!s) s = JSON.parse(localStorage.getItem('mm_intro') || 'null'); } catch(e){}
  intro = {...INTRO_DEFAULT, ...(s || {})};
}
MM.tab('intro', 'Song intro', () => {
  let h = '';
    const sel = (k, opts) => `<select data-ins="${k}">${opts.map(([v, n]) => `<option value="${v}"${String(intro[k]) === String(v) ? ' selected' : ''}>${n}</option>`).join('')}</select>`;
    const chk = (k, n) => `<label class="jopt"><input type="checkbox" data-inb="${k}"${intro[k] ? ' checked' : ''}> ${n}</label>`;
    h += `<p>When a song starts, a banner slides in from the right. First the name and the author, then a moment later the duration and other details. Pick one of five looks.</p>
      ${chk('enabled', 'Show the banner')}
      <div class="vrow"><span>Look</span>${sel('style', INTRO_STYLES)}</div>
      <div class="vrow"><span>How often</span>${sel('every', [[1, 'Every song'], [2, 'Every 2nd song'], [3, 'Every 3rd song'], [5, 'Every 5th song']])}</div>
      <div class="vrow"><span>Show it</span>${sel('where', [['app', 'Inside the app'], ['desktop', 'Outside the app, on my desktop'], ['both', 'Both']])}</div>
      <div class="vrow"><span>Height</span>${sel('pos', [['top', 'Near the top'], ['middle', 'In the middle'], ['bottom', 'Near the bottom']])}</div>
      <div class="vrow"><span>Size</span><input type="range" min="60" max="160" step="10" value="${intro.size}" data-inr="size"></div>
      <div class="vrow"><span>Stays for</span><input type="range" min="3" max="15" value="${intro.secs}" data-inr="secs"></div>
      <div class="lbl" style="margin-top:8px">Second line shows</div>
      ${chk('dur', 'How long the song is')}${chk('queue', 'Its place in the queue ("Track 3 of 12")')}${chk('liked', 'A heart if it is in your favorites')}${chk('next', 'Which song is next')}
      ${chk('sound', 'A short whoosh sound')}${chk('onlyLooking', 'Only when you are looking at the screen')}
      <div class="fadd"><button class="pill primary sm" data-set="introtest">Preview</button></div>`;
  return h;
});
$('#setPanel').addEventListener('input', e => {
  if(e.target.dataset.inr){ intro[e.target.dataset.inr] = +e.target.value; saveIntro(); return; }
});
$('#setPanel').addEventListener('change', e => {
  if(e.target.dataset.inb){ intro[e.target.dataset.inb] = e.target.checked; saveIntro(); if(e.target.dataset.inb === 'enabled') introSync(); return; }
  if(e.target.dataset.ins){ const k = e.target.dataset.ins; intro[k] = ['every'].includes(k) ? +e.target.value : e.target.value; if(k === 'where' && intro.where !== 'app' && !intro.enabled){ intro.enabled = true; renderSettings(); }   // choosing a place switches the banner on
  saveIntro(); if(k === 'where') introSync(); if(k === 'style' || k === 'pos' || k === 'where') introShow(cur || {id:'preview', title:'Daft Punk - One More Time (Official Video)', channel:'Daft Punk', duration:320}); return; }
  if(e.target.dataset.inr){ introShow(cur || {id:'preview', title:'Daft Punk - One More Time (Official Video)', channel:'Daft Punk', duration:320}); return; }
});
MM.on('init', s => { loadIntro(s.intro); introSync(); });
MM.on('trackstart', t => introOnStart(t));
$('#setPanel').addEventListener('click', e => { const b = e.target.closest('[data-set]'); if(!b) return; if(false){}
  else if(b.dataset.set === 'introtest') introShow(cur || {id:'preview', title:'Daft Punk - One More Time (Official Video)', channel:'Daft Punk', duration:320});
});

/* ---------- 3D (Settings > Look > 3D): the cover of an open playlist or album is a thin slab with the picture on its face.
   It turns toward the mouse, can be grabbed and turned (only so far), and springs back. New 3D things go here. ---------- */
(() => {
  const KEY = 'mm_3d2', root = document.documentElement;
  const DEF = {on: true, follow: true, enter: true, depth: 16, angle: 70, turn: 25, gloss: true, edge: false, side: '', show: 'tv', tx: 100, ty: 50};
  const cfg = () => { try { return {...DEF, ...JSON.parse(localStorage.getItem(KEY) || '{}')}; } catch(e){ return {...DEF}; } };
  try { const old = JSON.parse(localStorage.getItem(KEY) || '{}'); if(!old.t25){ if(old.turn === 34) delete old.turn; old.t25 = 1; localStorage.setItem(KEY, JSON.stringify(old)); } } catch(e){}   // (the old default turn, 34, becomes 25)
  const save = c => { try { localStorage.setItem(KEY, JSON.stringify({...cfg(), ...c})); } catch(e){} };
  const clamp = (v, m) => Math.max(-m, Math.min(m, v));
  const still = () => ['calm', 'mpause', 'mnone'].some(c => root.classList.contains(c));
  let mouse = null, drag = null, seen = '', raf = 0;
  const slab = () => document.querySelector('#center .cov3d');
  function look(el){   // the vars the slab is drawn from
    const c = cfg();
    el.style.setProperty('--d3d', c.depth + 'px'); el.classList.toggle('gloss', c.gloss); el.classList.toggle('edge', c.edge);
    if(c.side) el.style.setProperty('--d3side', c.side); else el.style.removeProperty('--d3side');
  }
  function pose(el, x, y){ const b = el.firstElementChild; b.style.setProperty('--ry', x.toFixed(1) + 'deg'); b.style.setProperty('--rx', y.toFixed(1) + 'deg'); el.style.setProperty('--gx', (50 - x * 1.4).toFixed(0) + '%'); }
  function aim(){
    raf = 0; const el = slab(); if(!el || drag) return;
    const c = cfg(); if(!c.follow || !mouse || still()) return pose(el, -c.turn, 6);
    const r = el.getBoundingClientRect();
    pose(el, clamp((mouse.x - r.left - r.width / 2) / 420, 1) * c.turn, clamp((r.top + r.height / 2 - mouse.y) / 320, 1) * c.turn * .7);
  }
  const soon = () => { if(!raf) raf = requestAnimationFrame(aim); };
  function wrap(){
    const cov = document.querySelector('#center .dhead > .cov.big:not(.round)');
    if(!cov || !cfg().on) return;
    const el = document.createElement('div'); el.className = 'cov3d'; el.title = 'Hold and turn';
    el.innerHTML = '<div class="box3"><i class="f3 l"></i><i class="f3 r"></i><i class="f3 t"></i><i class="f3 b"></i><i class="f3 back"></i><i class="f3 shine"></i></div>';
    cov.parentNode.insertBefore(el, cov); el.firstElementChild.prepend(cov); look(el);
    el.classList.add('wait');   // nothing is shown until every picture of the cover really has its pixels
    const born = Date.now();
    const ready = () => [...cov.querySelectorAll('img')].every(i => i.complete && (i.naturalWidth > 1 || !i.getAttribute('src')));   // (with the rest of the page, not after it)
    cov.querySelectorAll('img').forEach(i => { i.loading = 'eager'; i.decoding = 'sync'; });
    [...document.querySelectorAll('#center .row img')].slice(0, 8).forEach(i => { i.loading = 'eager'; });
    const check = () => {
      if(!el.isConnected) return;
      if(!ready() && Date.now() - born < 9000) return setTimeout(check, 80);
      Promise.all([...cov.querySelectorAll('img')].map(i => i.decode().catch(() => {}))).then(() => requestAnimationFrame(() => requestAnimationFrame(() => {
        if(!el.isConnected) return; el.classList.remove('wait');
        if(key !== seen){ seen = key; if(cfg().enter && !still()) el.classList.add('enter'); }
        soon();
      })));
    };
    const key = (view.type || '') + '|' + (view.id || view.title || '');
    setTimeout(check, 30);
  }
  function unwrap(){ document.querySelectorAll('#center .cov3d').forEach(el => { const cov = el.querySelector('.cov.big'); if(cov) el.parentNode.insertBefore(cov, el); el.remove(); }); }
  new MutationObserver(wrap).observe(document.querySelector('#center'), {childList: true, subtree: true});
  addEventListener('pointermove', e => {
    mouse = {x: e.clientX, y: e.clientY};
    if(drag){ const c = cfg(); drag.x = clamp(drag.x0 + (e.clientX - drag.sx) * .45, c.angle); drag.y = clamp(drag.y0 - (e.clientY - drag.sy) * .35, c.angle * .65); pose(drag.el, drag.x, drag.y); }
    else if(slab()) soon();
  }, {passive: true});
  document.addEventListener('pointerdown', e => {
    const el = e.target.closest && e.target.closest('.cov3d'); if(!el || e.button) return;
    e.preventDefault(); const b = el.firstElementChild, x = parseFloat(b.style.getPropertyValue('--ry')) || 0, y = parseFloat(b.style.getPropertyValue('--rx')) || 0;
    el.classList.remove('enter'); el.classList.add('grab'); drag = {el, sx: e.clientX, sy: e.clientY, x0: x, y0: y, x, y};
  });
  const drop = () => { if(!drag) return; drag.el.classList.remove('grab'); drag = null; soon(); };
  addEventListener('pointerup', drop); addEventListener('pointercancel', drop); addEventListener('blur', drop);
  const range = (k, label, min, max, unit) => `<div class="vrow"><span>${label}</span><input type="range" min="${min}" max="${max}" step="1" value="${cfg()[k]}" data-d3="${k}"><b data-d3v="${k}" style="min-width:52px;text-align:right">${cfg()[k]}${unit}</b></div>`;
  const box = (k, label) => `<label class="jopt"><input type="checkbox" data-d3="${k}"${cfg()[k] ? ' checked' : ''}> ${label}</label>`;
  MM.tab('d3', '3D', () => `<div class="lbl">Playlist and album covers</div>
      ${box('on', 'Show the cover as a 3D object')}
      ${box('follow', 'It turns toward the mouse')}
      ${box('enter', 'It swings in when you open a playlist')}
      ${box('gloss', 'Glossy face (a light that slides over it)')}
      ${range('depth', 'Thickness', 4, 44, ' px')}
      ${range('turn', 'How far it turns by itself', 0, 55, '°')}
      ${range('angle', 'Limit when you turn it by hand', 10, 85, '°')}
      ${box('edge', 'Colored edges around the cover')}
      <div class="vrow"><span>Color of the edges</span><input type="color" value="${cfg().side || '#6a7bd0'}" data-d3="side"><button class="pill sm" data-d3reset="side">Theme color</button></div>
      <p class="hint">Open a playlist, then hold the cover and move the mouse to turn it.</p>
      <div class="lbl">When a new song starts</div>
      <div class="vrow"><span>Show</span><select data-tvshow>${SHOWS.map(([v, n]) => `<option value="${v}"${showOf() === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>
      ${showOf() === 'off' ? '' : spotBox() + `<label class="jopt"><input type="checkbox" data-tvdesk${cfg().desk ? ' checked' : ''}> Outside the app, on my desktop</label><p class="hint">It lands on the screen over your other windows, also when MsCH.mp3 is minimized. Not over a full-screen game.</p>`}
      <div class="fadd"><button class="pill sm" data-tvtest>Show it now</button><button class="pill sm" data-d3reset="all">Reset 3D</button></div>`);

  /* ---- a new song arrives (Settings > Look > 3D): a wooden television or a gramophone with a brass horn lands in the app. The scenes are in tv.js. ---- */
  const SHOWS = [['tv', 'A television with a cassette'], ['gram', 'A gramophone with a record'], ['both', 'They take turns'], ['off', 'Nothing']];
  const showOf = () => cfg().show || 'tv';
  let scene = null, tvLast = '', turns = 0, ready3d = null;
  const load3d = () => ready3d || (ready3d = Promise.all([loadAsset('link', {rel: 'stylesheet', href: '/dlc/visuals/tv.css?v=' + Date.now()}), loadAsset('script', {src: '/dlc/visuals/tv.js?v=' + Date.now()})]));
  function tvGone(){ if(scene){ scene.stop(); scene = null; } }
  async function showSong(t, test){
    let kind = showOf(); if(kind === 'off' && !test) return;
    if(kind === 'both') kind = turns++ % 2 ? 'gram' : 'tv'; else if(kind === 'off') kind = 'tv';
    await load3d(); tvGone(); if(!window.MsTV) return;
    const c = cfg(), z = parseFloat(root.style.zoom) || 1;
    const quiet = ['mnone', 'lite'].some(n => root.classList.contains(n)) || matchMedia('(prefers-reduced-motion: reduce)').matches;
    if(!test && quiet) return;
    if(document.querySelector('#tut')) return;
    if(!test && document.querySelector('#lyFull.on,#restBox.on')) return;   // (full screen lyrics and rest mode stay clean)
    if(c.desk){
      if(inApp()){ if(await deskShow(kind, t, c)) return; }
      else if(test) toast('Outside the app only works in the MsCH.mp3 desktop app');
    }
    if(!test && (['calm', 'mini'].some(n => root.classList.contains(n)) || document.hidden)) return;
    scene = MsTV.show(kind, {title: t.title, channel: t.channel, thumb: t.thumb}, {w: innerWidth / z, h: innerHeight / z, mount: document.body, sound: n => p3Sound(n), px: c.tx / 100, py: c.ty / 100});
  }
  /* outside the app: the desktop app draws the same scene in a window of its own, cut to the outline of the set */
  const inApp = () => !!(window.pywebview && pywebview.api && pywebview.api.tv_play);
  let deskSounds = [];
  async function deskShow(kind, t, c){
    const css = getComputedStyle(root);
    let ok = false; try { ok = await pywebview.api.tv_play({kind, song: {title: t.title, channel: t.channel, thumb: t.thumb}, px: c.tx / 100, py: c.ty / 100, sel: css.getPropertyValue('--sel').trim(), sel2: css.getPropertyValue('--sel2').trim()}); } catch(e){}
    if(!ok) return false;
    deskSounds.forEach(clearTimeout); deskSounds = MsTV.sounds(kind).map(([n, at]) => setTimeout(() => p3Sound(n), at + 150));
    return true;
  }
  function deskSync(){   // the window is made ahead of time (and closed when the choice is off)
    if(!inApp()) return;
    try { if(cfg().desk && showOf() !== 'off') pywebview.api.tv_open(); else pywebview.api.tv_close(); } catch(e){}
  }
  addEventListener('pywebviewready', deskSync); MM.on('init', () => setTimeout(deskSync, 1500));
  document.addEventListener('change', e => { if(!e.target.dataset || e.target.dataset.tvdesk === undefined) return; save({desk: e.target.checked}); deskSync(); });
  audio.addEventListener('play', () => { if(!cur || cur.id === tvLast) return; tvLast = cur.id; showSong(cur); });
  document.addEventListener('click', e => { if(e.target.closest && e.target.closest('[data-tvtest]')) showSong(cur || data.history[0] || {title: 'Song name', channel: 'Author', thumb: ''}, true); });
  function spotBox(){   // where it lands: click or drag on a little copy of the screen
    const c = cfg();
    return `<div class="vrow"><span>Where it lands</span><div class="tvspot" data-tvspot title="Click or drag"><i style="left:${c.tx}%;top:${c.ty}%;transform:translate(-${c.tx}%,-${c.ty}%)"></i></div><button class="pill sm" data-tvspot0>Right, middle</button></div>`;
  }
  const spotPut = (box, tx, ty) => { save({tx, ty}); const d = box.firstElementChild; d.style.left = tx + '%'; d.style.top = ty + '%'; d.style.transform = `translate(-${tx}%,-${ty}%)`; };
  const spotSet = (box, e) => { const r = box.getBoundingClientRect(), f = v => Math.round(Math.max(0, Math.min(1, v)) * 100); spotPut(box, f((e.clientX - r.left) / r.width), f((e.clientY - r.top) / r.height)); };
  let spotDrag = null;
  document.addEventListener('pointerdown', e => { const b = e.target.closest && e.target.closest('[data-tvspot]'); if(b){ e.preventDefault(); spotDrag = b; spotSet(b, e); } });
  addEventListener('pointermove', e => { if(spotDrag) spotSet(spotDrag, e); }, {passive: true});
  addEventListener('pointerup', () => { spotDrag = null; });
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-tvspot0]'); if(b) spotPut(b.parentNode.querySelector('[data-tvspot]'), 100, 50); });
  document.addEventListener('change', e => { if(!e.target.dataset || e.target.dataset.tvshow === undefined) return; save({show: e.target.value}); tvGone(); deskSync(); if(typeof renderSettings === 'function') renderSettings(); });

  const apply = () => { const c = cfg(); if(!c.on) return unwrap(); wrap(); const el = slab(); if(el){ look(el); soon(); } };
  document.addEventListener('input', e => {
    const t = e.target, k = t.dataset && t.dataset.d3; if(!k) return;
    save({[k]: t.type === 'checkbox' ? t.checked : t.type === 'range' ? +t.value : t.value});
    const v = document.querySelector(`[data-d3v="${k}"]`); if(v) v.textContent = t.value + (k === 'depth' ? ' px' : '°');
    apply();
  });
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-d3reset]'); if(!b) return;
    if(b.dataset.d3reset === 'all'){ try { localStorage.removeItem(KEY); } catch(err){} } else save({side: ''});
    unwrap(); apply(); if(typeof renderSettings === 'function') renderSettings();
  });
  wrap();
})();
