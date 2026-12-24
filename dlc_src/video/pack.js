/* Video player add-on: the Play video button next to Mix, and the video view inside My Music. */
(function(){
  IC.video = 'M17 10.5V7a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3.5l4 4v-11l-4 4z';
  const btn = document.createElement('button');
  btn.className = 'cb'; btn.id = 'videoBtn'; btn.dataset.ic = 'video'; btn.title = "Play video: watch this song's video in its own little window"; btn.innerHTML = ic('video');
  $('#authorMixBtn').insertAdjacentElement('afterend', btn);
  $('.cmid').insertAdjacentHTML('beforeend', "<div id=\"vwin\" hidden>  <div class=\"wtitle\" id=\"vTitleBar\"><span id=\"vTitle\">Video</span><span class=\"wbtns\"><select id=\"vQ\" title=\"Video quality\"><option value=\"auto\">Auto</option><option value=\"360\">360p</option><option value=\"480\">480p</option><option value=\"720\">720p HD</option><option value=\"1080\">1080p Full HD</option><option value=\"1440\">1440p 2K</option><option value=\"2160\">2160p 4K</option></select><b id=\"vFull\" title=\"Full screen (F)\">&#9974;</b><b id=\"vClose\" title=\"Close\">&times;</b></span></div>  <div class=\"vbody\"><video id=\"vid\" muted playsinline preload=\"auto\"></video><div class=\"vmsg\" id=\"vMsg\"></div></div></div>");
})();
/* the video window: only the picture; the sound stays in the player */
const vwin = $('#vwin'); let vid = $('#vid');   // (vid: the picture that is shown; a sharper one takes its place when it is ready)
/* the video always runs at its own speed, in time with the sound (the old BPM speed mode was removed in 1.14.98) */
let bpmMode = false;
let vidBpm = 0, vidFeel = 0, bpmFor = '';
let feelMode = true; try { feelMode = localStorage.getItem('mm_vfeel') !== '0'; } catch(e){}
const bpmRate = () => bpmMode && vidBpm ? Math.max(.6, Math.min(2.2, ((feelMode && vidFeel) || vidBpm) / 120)) : 1;
if(0) $('#vFull').insertAdjacentHTML('beforebegin', '<b id="vFeelB" title="A busy song (many hits a second, like breakcore) counts as faster than its BPM. Click to switch on or off" style="cursor:pointer;width:auto;padding:0 5px">feel</b><b id="vBpm" title="Video speed follows the tempo of the song (BPM). Click to switch on or off" style="cursor:pointer;width:auto;padding:0 5px">BPM</b>');
function bpmPaint(){ const b = $('#vBpm'); if(!b) return; b.textContent = (vidBpm ? Math.round(vidBpm) + (feelMode && vidFeel > vidBpm * 1.03 ? '→' + Math.round(vidFeel) : '') + ' ' : '') + 'BPM' + (bpmMode ? '' : ' off'); b.classList.toggle('on', bpmMode); $('#vFeelB').classList.toggle('on', feelMode); }
async function bpmLoad(){ return;
  if(!cur || cur.local){ vidBpm = 0; vidFeel = 0; bpmFor = ''; bpmPaint(); return; }
  const id = cur.id; if(bpmFor === id) return; bpmFor = id; vidBpm = 0; vidFeel = 0; bpmPaint(); vid.playbackRate = 1;
  try { const r = await api('/api/bpm/' + encodeURIComponent(id)); if(cur && cur.id === id && r.bpm){ vidBpm = r.bpm; vidFeel = r.feel || 0; } } catch(e){}
  bpmPaint(); vidApplyRate();
}
function vidApplyRate(){ const r = bpmRate(); try { vid.playbackRate = r; vid.loop = r !== 1; } catch(e){} }
if(0) $('#vFeelB').onclick = () => { feelMode = !feelMode; try { localStorage.setItem('mm_vfeel', feelMode ? '1' : '0'); } catch(e){} bpmPaint(); vidApplyRate(); };
if(0) $('#vBpm').onclick = () => { bpmMode = !bpmMode; try { localStorage.setItem('mm_vbpm', bpmMode ? '1' : '0'); } catch(e){} bpmPaint(); vidApplyRate(); vidSync(true); };
bpmPaint();
let videoOn = false, vidFor = null;
/* quality: Auto = 480p in the window and 1080p in full screen; or a fixed choice (the picture is a separate file from the sound, so a higher quality only costs bandwidth) */
let vidQ = 'auto'; try { vidQ = localStorage.getItem('mm_vq') || 'auto'; } catch(e){}
/* Auto: a light picture starts at once, the sharpest one that fits this window and this internet loads behind it and is faded in */
let vidTop = 2160, vidNext = null, vidStall = [], vidT = 0;
const vidBest = () => { const need = vwin.clientHeight * (devicePixelRatio || 1) * (parseFloat(document.documentElement.style.zoom) || 1); return Math.min(vidTop, need > 1500 ? 2160 : need > 1100 ? 1440 : 1080); };   // (how fast the internet is shows itself: a sharper picture is only taken when it really came in time)
const vidH = () => vidQ === 'auto' ? Math.min(480, vidBest()) : (+vidQ || 480);
$('#vQ').value = vidQ;
$('#vQ').addEventListener('change', e => { vidQ = e.target.value; try { localStorage.setItem('mm_vq', vidQ); } catch(x){} e.target.blur(); vidTop = 2160; vidFor = null; videoLoad(); });
let vidOther = false, vidId = '';   // the clip has another length than the song: it runs beside it
const vidSay = (t, again) => { const m = $('#vMsg'); m.innerHTML = t ? `<div class="${again ? '' : 'vwait'}">${esc(t)}${again ? '<br><button class="pill sm" data-vagain>Try again</button>' : ''}</div>` : ''; };
function vidDrop(v){ if(!v) return; v.onerror = null; try { v.pause(); } catch(e){} v.removeAttribute('src'); v.load(); }
function vidFail(key){ if(vidFor !== key || !videoOn) return; clearTimeout(vidT); vidFor = null; vidDrop(vid); vid.classList.remove('on'); vidSay("Couldn't load this video", true); }
async function videoLoad(){
  if(!videoOn) return;
  clearTimeout(vidT);
  if(!cur || cur.local){ vidDrop(vid); vid.classList.remove('on'); vidFor = null; $('#vTitle').textContent = 'Video'; vidSay(cur ? 'Saved songs on this PC have no video.' : 'Play a song first.'); return; }
  const key = cur.id + '|' + vidQ; if(vidFor === key) return;
  vidFor = key; $('#vTitle').textContent = cur.title; vidSay('Loading the video…'); vid.classList.remove('on'); if(vidNext){ vidDrop(vidNext); vidNext.remove(); vidNext = null; }
  let id = cur.id; if(window.clipIdFor){ try { id = await clipIdFor(cur); } catch(e){} } if(vidFor !== key || !videoOn) return; if(!id) id = cur.id;
  vidOther = id !== cur.id; vidId = id; vid.src = '/api/video/' + id + '?h=' + vidH(); vid.load();   // (it jumps to the sound's position when it is loaded: see vidSync)
  vidT = setTimeout(() => vidFail(key), 25000);
}
function vidWire(v){
  v.addEventListener('loadeddata', () => { if(v !== vid) return; clearTimeout(vidT); vidSay(''); vidSync(true); requestAnimationFrame(() => v.classList.add('on')); setTimeout(vidSharper, 1200); });
  v.addEventListener('error', () => { if(v === vid && v.getAttribute('src')) vidFail(vidFor); });
  v.addEventListener('waiting', () => {   // it stops to load again and again: this internet is too slow for so sharp a picture
    if(v !== vid || !videoOn || vidQ !== 'auto' || v.seeking) return; const n = performance.now(); vidStall = [...vidStall.filter(t => n - t < 25000), n]; const h = +(/h=(\d+)/.exec(v.src) || [0, 480])[1];
    if(vidStall.length >= 3 && h > 360){ vidStall = []; vidTop = h > 1080 ? 1080 : h > 720 ? 720 : h > 480 ? 480 : 360; vidSwap(vidTop); } });
}
function vidSharper(){ if(videoOn && vidQ === 'auto'){ const h = vidBest(), now = +(/h=(\d+)/.exec(vid.src) || [0, 0])[1]; if(h > now && now) vidSwap(h); } }
function vidSwap(h){   // the same clip in another sharpness: loaded unseen, put on the same moment, faded in over the old one
  if(vidNext || !vid.getAttribute('src')) return; const old = vid, id = vidId, v = document.createElement('video'); v.muted = v.defaultMuted = true; v.playsInline = true; v.preload = 'auto'; vidNext = v; old.insertAdjacentElement('afterend', v);
  const off = () => { if(vidNext === v) vidNext = null; clearTimeout(t); vidDrop(v); v.remove(); }, t = setTimeout(off, 30000); v.onerror = off;
  v.addEventListener('loadedmetadata', () => { try { v.currentTime = Math.min((v.duration || 1e9) - .5, old.currentTime + .7); } catch(e){} }, {once: true});
  v.addEventListener('canplaythrough', () => { if(vidNext !== v || vidId !== id || !videoOn){ off(); return; } clearTimeout(t); v.onerror = null; vidNext = null; v.loop = old.loop; try { v.currentTime = old.currentTime + .06; } catch(e){} if(!audio.paused) v.play().catch(() => {});
    const show = () => { vid = v; vidWire(v); v.classList.add('on'); setTimeout(() => { vidDrop(old); old.remove(); v.id = 'vid'; }, 520); }; v.addEventListener('seeked', show, {once: true}); }, {once: true});
  v.src = '/api/video/' + id + '?h=' + h; v.load();
}
function vidSync(force){
  if(!videoOn || !vid.getAttribute('src') || vid.readyState < 2) return;
  if(vidOther && vid.duration && isFinite(audio.duration) && Math.abs(vid.duration - audio.duration) > 4){ if(force) try { vid.currentTime = audio.currentTime % Math.max(1, vid.duration - 1); } catch(e){} vid.loop = true; if(audio.paused || audio.ended){ if(!vid.paused) vid.pause(); } else if(vid.paused) vid.play().catch(() => {}); return; }
  const free = bpmRate() !== 1;   // at the song's tempo the picture is not tied to the second any more: it only jumps along when the song jumps
  if(force || Math.abs(vid.currentTime - audio.currentTime) > (free ? 1e9 : .6)){ try { vid.currentTime = free ? audio.currentTime % (vid.duration || 1e9) : audio.currentTime; } catch(e){} }
  vidApplyRate();
  if(audio.paused || audio.ended){ if(!vid.paused) vid.pause(); } else if(vid.paused) vid.play().catch(() => {});
}
vidWire(vid);
$('#vMsg').addEventListener('click', e => { if(e.target.closest('[data-vagain]')){ vidFor = null; videoLoad(); } });
['play', 'pause', 'seeked', 'playing'].forEach(ev => audio.addEventListener(ev, () => vidSync(ev === 'seeked')));
setInterval(() => vidSync(false), 500);
/* full screen: the video window covers the whole app, and the desktop window itself goes full screen (Esc, F or a double click on the picture leaves it) */
let vwHome = null, vwNext = null, vwIdle;
function videoFull(on){
  const is = vwin.classList.contains('full'); if(on === undefined) on = !is; if(on === is) return;
  if(on){ vwHome = vwin.parentNode; vwNext = vwin.nextSibling; document.body.appendChild(vwin); }   // (out of the app layout, so nothing can clip it)
  else if(vwHome){ vwHome.insertBefore(vwin, vwNext && vwNext.parentNode === vwHome ? vwNext : null); }
  vwin.classList.toggle('full', on); vwin.classList.remove('idle'); clearTimeout(vwIdle);
  const a = window.pywebview && window.pywebview.api;
  if(a && a.set_fullscreen) a.set_fullscreen(on); else if(on && document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(() => {}); else if(!on && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  $('#vFull').innerHTML = on ? '&#10006;' : '&#9974;'; $('#vFull').title = on ? 'Leave full screen (Esc)' : 'Full screen (F)';
  if(vidQ === 'auto') setTimeout(vidSharper, 400);   // (Auto: a sharper picture in full screen)
}
vwin.addEventListener('mousemove', () => { if(!vwin.classList.contains('full')) return; vwin.classList.remove('idle'); clearTimeout(vwIdle); vwIdle = setTimeout(() => vwin.classList.add('idle'), 2500); });   // (the title bar and the cursor hide when you do not move the mouse)
$('#vFull').onclick = () => videoFull();
vwin.querySelector('.vbody').addEventListener('dblclick', e => { if(!e.target.closest('button')) videoFull(); });
window.addEventListener('keydown', e => {   // Space plays and pauses the song, also when a button of this window has the focus (it must not "click" that button)
  if(!videoOn || e.code !== 'Space' || e.ctrlKey || e.altKey || e.metaKey) return;
  if(e.target.closest && e.target.closest('input,textarea,select,[contenteditable]')) return;
  e.preventDefault(); e.stopImmediatePropagation();
  if(typeof togglePlay === 'function') togglePlay();
}, true);
$('#vFull').addEventListener('click', e => e.currentTarget.blur());
document.addEventListener('keydown', e => {
  if(!videoOn || e.target.closest && e.target.closest('input,textarea,select,[contenteditable]')) return;
  if(e.key === 'Escape' && vwin.classList.contains('full')){ videoFull(false); e.preventDefault(); }
  else if((e.key === 'f' || e.key === 'F') && !e.ctrlKey && !e.altKey && !e.metaKey){ videoFull(); e.preventDefault(); }
});
document.addEventListener('fullscreenchange', () => { if(!document.fullscreenElement && vwin.classList.contains('full') && !(window.pywebview && window.pywebview.api && window.pywebview.api.set_fullscreen)) videoFull(false); });
let vidView = null, vidLy = false, vidOutT = 0;
function videoToggle(on){
  on = typeof on === 'boolean' ? on : !videoOn; if(on === videoOn) return;
  videoOn = on; $('#videoBtn').classList.toggle('on', on); clearTimeout(vidOutT);
  const still = document.documentElement.matches('.mnone,.lite,.calm') || !vwin.animate, ease = 'cubic-bezier(.2,.9,.25,1)';
  if(on){ vidView = view; vidLy = ly.open; vwin.hidden = false; if(!still) vwin.animate([{opacity: 0, transform: 'translateY(26px) scale(.965)'}, {opacity: 1, transform: 'none'}], {duration: 420, easing: ease}); videoLoad(); bpmLoad(); }
  else { videoFull(false); clearTimeout(vidT); vidFor = null; const end = () => { if(videoOn) return; vwin.hidden = true; vidDrop(vid); vid.classList.remove('on'); if(vidNext){ vidDrop(vidNext); vidNext.remove(); vidNext = null; } vidSay(''); };
    if(still) end(); else { vwin.animate([{opacity: 1, transform: 'none'}, {opacity: 0, transform: 'translateY(18px) scale(.975)'}], {duration: 220, easing: 'ease-in', fill: 'forwards'}).onfinish = e => { end(); e.target.cancel(); }; } }
}
/* you open something on the main page (a playlist, an author, the lyrics): the video makes room for it */
const vidRoom = () => { if(videoOn && !vwin.classList.contains('full') && (view !== vidView || ly.open && !vidLy)) videoToggle(false); };
document.addEventListener('click', e => { if(videoOn && !(e.target.closest && e.target.closest('#vwin,#videoBtn'))) [40, 350].forEach(t => setTimeout(vidRoom, t)); }, true);
addEventListener('keydown', () => { if(videoOn) setTimeout(vidRoom, 120); });
$('#videoBtn').onclick = () => videoToggle();
$('#vClose').onclick = () => videoToggle(false);
MM.on('trackstart', () => { videoLoad(); if(videoOn) bpmLoad(); });
