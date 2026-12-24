/* Layout Studio add-on: drag and resize the windows (layout mode, splitters), a look for each window, and seven player designs. */
document.body.insertAdjacentHTML('beforeend', "<div id=\"lmbar\" hidden>\n  <b id=\"lmDrag\" title=\"Drag this bar out of the way\">\u283f Layout mode</b>\n  <span class=\"cchint2\">Drag a window by its title bar. Drag its edges or corners to resize it.</span>\n  <label class=\"jopt\" style=\"margin:0\"><input type=\"checkbox\" id=\"lmSnap\" checked> Snap to edges</label>\n  <button class=\"pill sm\" data-lm=\"reset\">Reset layout</button>\n  <button class=\"pill sm primary\" data-lm=\"done\">Done</button>\n</div>\n<div id=\"lmtip\" hidden></div>");
/* ---------- resizable panels: drag the edges between them ---------- */
const layout = {};   // wl = left panel width, wr = right panel width, hp = player height (px); missing = default size
const rootStyle = document.documentElement.style;
const winBase = el => { try { return wgRoomRect(el); } catch(e){ return el.getBoundingClientRect(); } };   // a window's place without the widgets that took a strip of it
// Which window sits in which column, and where the player is: layout.order = [left, middle, right] of 'side' | 'mid' | 'queue',
// layout.pslot = 'col1' | 'col2' | 'col3' (under that column) | 'full' (the whole bottom). Column widths belong to the columns.
const WINS = {side:'.side', mid:'.cwin', queue:'.queue'};
const WIN_NAMES = {side:'Search', mid:'Home', queue:'Queue'};
const layoutOrder = () => Array.isArray(layout.order) && layout.order.length === 3 && ['side', 'mid', 'queue'].every(k => layout.order.includes(k)) ? layout.order : ['side', 'mid', 'queue'];
const layoutPslot = () => ['col1', 'col2', 'col3', 'full'].includes(layout.pslot) ? layout.pslot : 'col2';
const elAtCol = n => $(WINS[layoutOrder()[n - 1]]);
function placeWindows(){
  const order = layoutOrder(), ps = layoutPslot();
  order.forEach((k, i) => {
    const el = $(WINS[k]);
    el.style.gridColumn = String(i + 1);
    el.style.gridRow = ps === 'full' || ps === 'col' + (i + 1) ? '1' : '1 / 3';   // a window above the player leaves its second row for it
  });
  const p = $('.player'); p.style.gridColumn = ps === 'full' ? '1 / 4' : ps.slice(3); p.style.gridRow = '2';
}
function applyLayout(){
  if(!layout.hp) rootStyle.removeProperty('--hp-row'); else rootStyle.setProperty('--hp-row', 'minmax(min-content,' + Math.max(120, Math.min(layout.hp, innerHeight / (parseFloat(document.documentElement.style.zoom) || 1) * .3)) + 'px)');   // (the player row is never smaller than what is inside it)
  [['wl', '--wl'], ['wr', '--wr'], ['hp', '--hp']].forEach(([k, v]) => layout[k] ? rootStyle.setProperty(v, (k === 'hp' ? Math.max(120, Math.min(layout[k], innerHeight / (parseFloat(document.documentElement.style.zoom) || 1) * .3)) : Math.max(230, Math.min(layout[k], innerWidth / (parseFloat(document.documentElement.style.zoom) || 1) * .4))) + 'px') : rootStyle.removeProperty(v));   // (side windows never too thin or too wide)
  if(!applyFree()) placeWindows();   // a free layout (made in layout mode) replaces the columns
  applyLooks(); placeSplits();
  if(typeof wgPlaceSoon === 'function') setTimeout(() => wgPlaceSoon(), 0);
}
// A design for the player and a look for each window. Both are kept in the layout.
const PLAYER_SKINS = [['classic', 'Classic'], ['compact', 'Compact bar'], ['bigcover', 'Big cover'], ['vinyl', 'Vinyl record'], ['cassette', 'Cassette deck'], ['lcd', 'Retro LCD stereo'], ['minimal', 'Minimal'],
  ['glass3d', 'Glass slab (3D)'], ['clay', 'Soft clay (3D)'], ['neonbox', 'Neon box'], ['hifi', 'Hi-fi receiver (3D)'], ['arcade', 'Arcade keys (3D)'], ['paperfold', 'Folded paper (3D)']];
const WINDOW_LOOKS = [['', 'Same as the app'], ['glass', 'Glass'], ['brass', 'Brass'], ['neon', 'Neon'], ['flat', 'Flat'], ['rounded', 'Rounded'], ['borderless', 'No title bar'], ['transparent', 'Transparent']];
function applyLooks(){
  const looks = layout.looks || {};
  ['side', 'mid', 'queue', 'player'].forEach(k => { const el = k === 'player' ? $('.player') : $(WINS[k]); if(looks[k]) el.dataset.wlook = looks[k]; else delete el.dataset.wlook; });
  const p = $('.player'); if(layout.skin && layout.skin !== 'classic') p.dataset.skin = layout.skin; else delete p.dataset.skin;
  if(layout.cside) p.dataset.cside = layout.cside; else delete p.dataset.cside;
}
function loadLayout(saved){
  let l = saved; try { if(!l) l = JSON.parse(localStorage.getItem('mm_layout') || 'null'); } catch(e){}
  Object.keys(layout).forEach(k => delete layout[k]); Object.assign(layout, l || {}); applyLayout();
}
function saveLayout(){
  try { localStorage.setItem('mm_layout', JSON.stringify(layout)); } catch(e){}
  call('/api/settings', {layout: {wl: layout.wl || 0, wr: layout.wr || 0, hp: layout.hp || 0, order: layout.order || [], pslot: layout.pslot || '', free: layout.free || {}, skin: layout.skin || '', cside: layout.cside || '', looks: layout.looks || {}}});
}
const SPLITS = [
  {id:'spL', cls:'v', key:'wl', title:'Drag to resize (double-click to reset)', pos: () => { const r = winBase(elAtCol(1)); return {left: r.right - 2, top: r.top, height: r.height}; },
   size: e => Math.max(240, Math.min(e.clientX - 4, innerWidth * .4))},
  {id:'spR', cls:'v', key:'wr', title:'Drag to resize (double-click to reset)', pos: () => { const r = winBase(elAtCol(3)); return {left: r.left - 6, top: r.top, height: r.height}; },
   size: e => Math.max(200, Math.min(innerWidth - e.clientX - 4, innerWidth * .4))},
  {id:'spH', cls:'h', key:'hp', title:'Drag to resize (double-click to reset)', pos: () => { const r = winBase($('.player')); return {left: r.left, top: r.top - 6, width: r.width}; },
   size: e => Math.max(160, Math.min($('.app').getBoundingClientRect().bottom - 4 - e.clientY, innerHeight * .6))}
];
SPLITS.forEach(s => {
  const el = document.createElement('div'); el.id = s.id; el.className = 'split ' + s.cls; el.title = s.title; document.body.appendChild(el);
  el.addEventListener('pointerdown', e => {
    e.preventDefault(); try { el.setPointerCapture(e.pointerId); } catch(err){} el.classList.add('drag');
    document.body.style.userSelect = 'none';
  });
  el.addEventListener('pointermove', e => {
    if(!el.classList.contains('drag')) return;
    layout[s.key] = Math.round(s.size(e)); applyLayout();
  });
  const stop = () => { if(!el.classList.contains('drag')) return; el.classList.remove('drag'); document.body.style.userSelect = ''; saveLayout(); };
  el.addEventListener('pointerup', stop); el.addEventListener('pointercancel', stop);
  el.addEventListener('dblclick', () => { delete layout[s.key]; applyLayout(); saveLayout(); });
});
function placeSplits(){
  const free = $('.app').classList.contains('free');   // free windows are resized by their own edges, not by splitters
  SPLITS.forEach(s => {
    const el = $('#' + s.id);
    el.style.display = free ? 'none' : '';
    if(free) return;
    const p = s.pos();
    ['left', 'top', 'width', 'height'].forEach(k => el.style[k] = p[k] != null ? p[k] + 'px' : '');
  });
}
let resizeT = 0;
addEventListener('resize', () => { placeSplits(); clearTimeout(resizeT); resizeT = setTimeout(() => { if(layout.free && !lmOn){ applyFree(); if(!$('.app').classList.contains('free')) placeWindows(); placeSplits(); } }, 120); });
setInterval(placeSplits, 1500);

/* ---------- layout mode: drag windows by the title bar, resize from the edges, put them anywhere ---------- */
const LM_KEYS = ['side', 'mid', 'queue', 'player'];
const LM_NAMES = {side:'Search', mid:'Home', queue:'Queue', player:'Now Playing'};
const lmEl = k => k === 'player' ? $('.player') : $(WINS[k]);
const lmKeyOf = el => el.closest('.side') ? 'side' : el.closest('.cwin') ? 'mid' : el.closest('.queue') ? 'queue' : el.closest('.player') ? 'player' : null;
let lmOn = false, lmDrag = null, lmOrder = [], lmMoved = false;   // lmMoved: did you really move or resize a window this time
let lmHadFree = false, lmBase = null;   // was there a free layout before layout mode; where the windows were before the first drag
function lmGetFree(){   // where every window is right now, as fractions of the app area
  const a = $('.app').getBoundingClientRect(), f = {};
  LM_KEYS.forEach(k => { const r = lmEl(k).getBoundingClientRect(); f[k] = {x:(r.left - a.left) / a.width, y:(r.top - a.top) / a.height, w:r.width / a.width, h:r.height / a.height}; });
  return f;
}
function applyFree(){
  const fr = layout.free, app = $('.app');
  // a free layout made on a big screen would squeeze the windows in a small one: below 1150 px wide the normal columns are used instead
  let ok = !!fr && !document.documentElement.classList.contains('tiled') && app.clientWidth >= 1150 && LM_KEYS.every(k => fr[k] && ['x', 'y', 'w', 'h'].every(c => typeof fr[k][c] === 'number'));
  if(ok){   // a layout made in a big window: every window must still be big enough in pixels here, or the normal columns are used
    const W = app.clientWidth, H = app.clientHeight;
    ok = fr.side.w * W >= 215 && fr.queue.w * W >= 215 && fr.mid.w * W >= 420 && fr.player.h * H >= 150 && fr.player.w * W >= 420 && fr.mid.h * H >= 260;
  }
  app.classList.toggle('free', ok);
  LM_KEYS.forEach(k => {
    const el = lmEl(k);
    if(ok){ const r = fr[k]; el.style.left = r.x * 100 + '%'; el.style.top = r.y * 100 + '%'; el.style.width = r.w * 100 + '%'; el.style.height = r.h * 100 + '%'; el.style.gridColumn = ''; el.style.gridRow = ''; }
    else ['left', 'top', 'width', 'height', 'zIndex'].forEach(p => { el.style[p] = ''; });
  });
  lmRaise();
  return ok;
}
function lmRaise(key){   // the window you touched goes in front
  if(key) lmOrder = [...lmOrder.filter(k => k !== key), key];
  if($('.app').classList.contains('free')) lmOrder.forEach((k, i) => { lmEl(k).style.zIndex = 5 + i; });
}
function lmEnsureFree(){ if(!layout.free){ layout.free = lmGetFree(); applyFree(); placeSplits(); } if(!lmBase) lmBase = JSON.parse(JSON.stringify(layout.free)); }
/* "Windows stick together" stays on after layout mode: what you moved is fitted back into the columns (order, widths, player height and place) */
function lmToColumns(f, base){
  const app = $('.app'), changed = (k, c) => !base || Math.abs(f[k][c] - base[k][c]) > .005;
  const mid = k => f[k].x + f[k].w / 2, order = ['side', 'mid', 'queue'].sort((a, b) => mid(a) - mid(b));
  const was = lmBase ? ['side', 'mid', 'queue'].sort((a, b) => (lmBase[a].x + lmBase[a].w / 2) - (lmBase[b].x + lmBase[b].w / 2)) : order;
  layout.order = order;
  [['wl', 0], ['wr', 2]].forEach(([key, i]) => { const k = order[i]; if(changed(k, 'w') || was[i] !== k) layout[key] = Math.round(f[k].w * app.clientWidth); });
  if(changed('player', 'h')) layout.hp = Math.round(f.player.h * app.clientHeight);
  if(changed('player', 'x') || changed('player', 'w')){
    if(f.player.w > .8) layout.pslot = 'full';
    else { let best = 1; order.forEach((k, i) => { if(Math.abs(mid(k) - mid('player')) < Math.abs(mid(order[best]) - mid('player'))) best = i; }); layout.pslot = 'col' + (best + 1); }
  }
}
/* the widgets that sat above Search or the Queue (guessed from the old layout) are given their real place first, so changing the windows never loses them */
function wgFreeze(){
  let ch = false;
  widgets.forEach(w => {
    const dk = wgDock(w); if(dk !== 'qtop' && dk !== 'stop') return;
    const el = wgLayer.querySelector('.wgt[data-id="' + w.id + '"]'); if(!el) return;
    const r = el.getBoundingClientRect(); if(!r.width) return;
    w.x = r.left / innerWidth; w.y = r.top / innerHeight; w.w = r.width / innerWidth; w.h = r.height / innerHeight; w.dock = ''; w.free = true; ch = true;
  });
  if(ch){ wgSave(); wgRender(); }
}
function lmEnter(){
  lmMoved = false; lmBase = null;
  const tiled = typeof UI !== 'undefined' && UI.tiled !== false;
  if(tiled) delete layout.free;   // with "stick together" on, layout mode always starts from the columns you see
  lmHadFree = !!layout.free;
  if(document.documentElement.classList.contains('tiled')){ document.documentElement.classList.remove('tiled'); if(typeof applyLayout === 'function') applyLayout(); }   // (only for the time of layout mode: nothing is saved)
  if(!tiled) wgFreeze();
  settingsClose(); lmOn = true;
  document.documentElement.classList.add('layoutmode');
  LM_KEYS.forEach(k => ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw'].forEach(d => {
    const h = document.createElement('i'); h.className = 'lmh'; h.dataset.h = d; h.dataset.lk = k; h.title = 'Resize ' + LM_NAMES[k]; lmEl(k).appendChild(h);
  }));
  LM_KEYS.forEach(k => {   // a button on each window to change its look (and the player's design)
    const b = document.createElement('button'); b.className = 'lmstyle'; b.dataset.lk = k; b.innerHTML = '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M10.8 2.2l3 3L6.6 12.4l-3.9 .9 .9-3.9z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>Shape'; b.title = 'Give ' + LM_NAMES[k] + ' the shape of another style'; lmEl(k).appendChild(b);
  });
  const bar = $('#lmbar'); bar.hidden = false; bar.style.left = '50%'; bar.style.top = '8px'; bar.style.transform = '';
  if(typeof UI !== 'undefined' && !bar.querySelector('[data-dock]')){   // which side the lyrics panel and the Discover previews sit on
    const s = document.createElement('span'); s.className = 'lmdock';
    const sel = k => `<select data-dock="${k}" aria-label="${k === 'lyd' ? 'Lyrics side' : 'Previews side'}"><option value="right">Right</option><option value="left">Left</option></select>`;
    s.innerHTML = `Lyrics ${sel('lyd')} Previews ${sel('pvd')}`; bar.insertBefore(s, bar.querySelector('[data-lm=reset]'));
  }
  if(typeof UI !== 'undefined'){ const a = bar.querySelector('[data-dock=lyd]'), b = bar.querySelector('[data-dock=pvd]'); if(a) a.value = UI.lyd === 'left' ? 'left' : 'right'; if(b) b.value = pvCfg().side; }
  toast('Layout mode: drag windows by their title bar');
}
function lmExit(){
  lmOn = false; lmDrag = null; document.documentElement.classList.remove('layoutmode');
  document.querySelectorAll('.lmh,.lmstyle').forEach(h => h.remove()); closeMenu(); $('#lmbar').hidden = true; $('#lmtip').hidden = true;
  if(typeof UI !== 'undefined' && UI.tiled !== false){   // "Windows stick together" is yours to switch: layout mode never turns it off
    if(lmMoved && layout.free){ lmToColumns(layout.free, lmBase); toast('"Windows stick together" stays on, so your changes were fitted into the columns. Switch it off for windows anywhere.'); }
    delete layout.free; if(typeof applyTiled === 'function') applyTiled();
  } else if(!lmMoved && !lmHadFree){ delete layout.free; applyLayout(); }   // nothing was moved: the columns stay
  saveLayout(); placeSplits(); setTab = 'look'; settingsOpen();
}
function lmReset(){
  lmMoved = false; lmBase = null; lmHadFree = false; ['free', 'order', 'pslot', 'wl', 'wr', 'hp'].forEach(k => delete layout[k]);
  applyLayout(); saveLayout(); toast('Windows are back in their columns');
}
function lmSnap(v, cands, a){   // stick to a nearby edge (fractions in, fractions out)
  if(!$('#lmSnap').checked) return v;
  let best = v, d = 10 / a;
  cands.forEach(c => { if(Math.abs(c - v) < d){ d = Math.abs(c - v); best = c; } });
  return best;
}
function lmStart(e, key, mode){
  lmEnsureFree(); lmRaise(key);
  if(!$('.app').classList.contains('free')){ toast('The windows are too small for a free layout here (about 1150 px wide are needed). Make the window bigger, or use the Spotify layout.'); return; }
  lmDrag = {key, mode, sx:e.clientX, sy:e.clientY, a:$('.app').getBoundingClientRect(), r:{...layout.free[key]}};
}
function lmMove(e){
  if(!lmDrag) return;
  if(Math.abs(e.clientX - lmDrag.sx) + Math.abs(e.clientY - lmDrag.sy) > 4) lmMoved = true;
  const d = lmDrag, a = d.a, r = {...d.r}, dx = (e.clientX - d.sx) / a.width, dy = (e.clientY - d.sy) / a.height;
  const minW = 170 / a.width, minH = 90 / a.height;
  const others = LM_KEYS.filter(k => k !== d.key).map(k => layout.free[k]).concat(   // widgets are windows too: the windows stick to them
    [...wgLayer.querySelectorAll('.wgt')].map(x => x.getBoundingClientRect()).filter(b => b.width > 20).map(b => ({x: (b.left - a.left) / a.width, y: (b.top - a.top) / a.height, w: b.width / a.width, h: b.height / a.height})));
  const g = roomGap(), gx = g / a.width, gy = g / a.height;   // next to another window the usual gap stays between them
  const xl = [0, ...others.flatMap(o => [o.x, o.x + o.w + gx])], xr = [1, ...others.flatMap(o => [o.x + o.w, o.x - gx])];
  const yt = [0, ...others.flatMap(o => [o.y, o.y + o.h + gy])], yb = [1, ...others.flatMap(o => [o.y + o.h, o.y - gy])];
  if(d.mode === 'move'){
    r.x = Math.max(0, Math.min(1 - r.w, r.x + dx)); r.y = Math.max(0, Math.min(1 - r.h, r.y + dy));
    const sx1 = lmSnap(r.x, xl, a.width), sx2 = lmSnap(r.x + r.w, xr, a.width);
    r.x = sx1 !== r.x ? sx1 : sx2 !== r.x + r.w ? sx2 - r.w : r.x;
    const sy1 = lmSnap(r.y, yt, a.height), sy2 = lmSnap(r.y + r.h, yb, a.height);
    r.y = sy1 !== r.y ? sy1 : sy2 !== r.y + r.h ? sy2 - r.h : r.y;
    r.x = Math.max(0, Math.min(1 - r.w, r.x)); r.y = Math.max(0, Math.min(1 - r.h, r.y));
  } else {
    const m = d.mode;
    if(m.includes('e')){ const right = lmSnap(Math.min(1, d.r.x + d.r.w + dx), xr, a.width); r.w = Math.max(minW, right - d.r.x); }
    if(m.includes('w')){ const left = lmSnap(Math.max(0, d.r.x + dx), xl, a.width), right = d.r.x + d.r.w; r.x = Math.min(left, right - minW); r.w = right - r.x; }
    if(m.includes('s')){ const bottom = lmSnap(Math.min(1, d.r.y + d.r.h + dy), yb, a.height); r.h = Math.max(minH, bottom - d.r.y); }
    if(m.includes('n')){ const top = lmSnap(Math.max(0, d.r.y + dy), yt, a.height), bottom = d.r.y + d.r.h; r.y = Math.min(top, bottom - minH); r.h = bottom - r.y; }
  }
  layout.free[d.key] = r; applyFree();
  const tip = $('#lmtip'); tip.hidden = false; tip.textContent = LM_NAMES[d.key] + '  ' + Math.round(r.w * a.width) + ' × ' + Math.round(r.h * a.height);
  tip.style.left = Math.min(innerWidth - 150, e.clientX + 14) + 'px'; tip.style.top = Math.min(innerHeight - 30, e.clientY + 14) + 'px';
}
function lmEnd(){ if(!lmDrag) return; lmDrag = null; $('#lmtip').hidden = true; saveLayout(); }
document.addEventListener('pointerdown', e => {
  if(!lmOn){   // outside layout mode a free window still comes to the front when you click it
    const k = layout.free && e.target.closest && lmKeyOf(e.target); if(k) lmRaise(k); return;
  }
  if(e.target.closest('#lmbar, #menu, #wgCfg, .wgt, input[type=file]')) return;   // widgets are handled by their own code
  const sb = e.target.closest('.lmstyle');
  if(sb){ e.preventDefault(); e.stopPropagation(); return; }   // (its menu opens with the click)
  const h = e.target.closest('.lmh');
  if(h){ e.preventDefault(); e.stopPropagation(); lmStart(e, h.dataset.lk, h.dataset.h); return; }
  const t = e.target.closest('.wtitle'), k = t && lmKeyOf(t);
  if(k && t.parentElement === lmEl(k)){ e.preventDefault(); e.stopPropagation(); lmStart(e, k, 'move'); return; }
  e.stopPropagation();   // in layout mode clicks only arrange windows, they do not press anything
}, true);
document.addEventListener('pointermove', lmMove);
document.addEventListener('pointerup', lmEnd);
document.addEventListener('pointercancel', lmEnd);
document.addEventListener('click', e => {
  if(!lmOn || e.target.closest('#lmbar, #menu, #wgCfg, .wgt, input[type=file]')) return;   // a file picker must be allowed to open (adding a video)
  e.preventDefault(); e.stopPropagation();
  const sb = e.target.closest('.lmstyle'); if(!sb){ closeMenu(); return; }
  const b = sb.getBoundingClientRect(); lmStyleMenu(sb.dataset.lk, b.left, b.bottom + 6);
}, true);
function lmStyleMenu(key, x, y){
  const cur = (layout.looks || {})[key] || '', S = window.MM_SHAPES, sel = {side: '.side', mid: '.cwin', queue: '.queue', player: '.player'}[key];
  if(S && sel){   // Color Studio is there: the whole window (its frame, title bar, buttons, covers) wears another style
    const now = S.get(sel), old = WINDOW_LOOKS.filter(([v]) => v === 'borderless' || v === 'transparent');
    const list = [['', 'As the style'], ...Object.entries(S.names)].map(([v, n]) => ({label: (now === v ? '✓ ' : '    ') + n, fn: () => S.set(sel, v)}));
    old.forEach(([v, n]) => list.push({label: (cur === v ? '✓ ' : '    ') + n, fn: () => setLook(key, cur === v ? '' : v)}));
    if(key === 'player'){ list.push({label: '— Player design —'}); PLAYER_SKINS.forEach(([v, n]) => list.push({label: ((layout.skin || 'classic') === v ? '✓ ' : '    ') + n, fn: () => setSkin(v)})); }
    openMenu(x, y, list); return;
  }
  const items = WINDOW_LOOKS.map(([v, n]) => ({label: (cur === v ? '✓ ' : '    ') + n, fn: () => setLook(key, v)}));
  if(key === 'player'){
    items.push({label: '— Player design —'});
    PLAYER_SKINS.forEach(([v, n]) => items.push({label: ((layout.skin || 'classic') === v ? '✓ ' : '    ') + n, fn: () => setSkin(v)}));
  }
  openMenu(x, y, items);
}
function setLook(key, v){
  layout.looks = {...(layout.looks || {})}; if(v) layout.looks[key] = v; else delete layout.looks[key];
  applyLooks(); saveLayout(); if(!$('#setPanel').hidden) renderSettings();
}
function setSkin(v){ layout.skin = v === 'classic' ? '' : v; applyLooks(); saveLayout(); if(!$('#setPanel').hidden) renderSettings(); }
$('#lmbar').addEventListener('click', e => {
  const b = e.target.closest('[data-lm]'); if(!b) return;
  if(b.dataset.lm === 'done') lmExit(); else if(b.dataset.lm === 'reset') lmReset();
});
$('#lmDrag').addEventListener('pointerdown', e => {   // the bar can be dragged out of the way
  e.preventDefault(); const bar = $('#lmbar'), r = bar.getBoundingClientRect(), ox = e.clientX - r.left, oy = e.clientY - r.top;
  bar.style.transform = 'none';
  const mv = ev => { bar.style.left = Math.max(0, Math.min(innerWidth - 60, ev.clientX - ox)) + 'px'; bar.style.top = Math.max(0, Math.min(innerHeight - 30, ev.clientY - oy)) + 'px'; };
  const up = () => { document.removeEventListener('pointermove', mv); document.removeEventListener('pointerup', up); };
  document.addEventListener('pointermove', mv); document.addEventListener('pointerup', up);
});
function swapColumns(a, b){
  if(a === b || a < 0 || b < 0 || a > 2 || b > 2) return;
  const o = [...layoutOrder()]; [o[a], o[b]] = [o[b], o[a]];
  layout.order = o; applyLayout(); saveLayout(); renderSettings();
}
$('#setPanel').addEventListener('dragstart', e => {   // drag a window block onto another column to swap them
  const w = e.target.closest && e.target.closest('[data-lwin]'); if(!w) return;
  e.dataTransfer.setData('text/plain', w.dataset.lwin); e.dataTransfer.effectAllowed = 'move';
});
$('#setPanel').addEventListener('dragover', e => { const c = e.target.closest && e.target.closest('[data-lcol]'); if(c){ e.preventDefault(); c.classList.add('over'); } });
$('#setPanel').addEventListener('dragleave', e => { const c = e.target.closest && e.target.closest('[data-lcol]'); if(c) c.classList.remove('over'); });
$('#setPanel').addEventListener('drop', e => {
  const c = e.target.closest && e.target.closest('[data-lcol]'); if(!c) return;
  e.preventDefault(); swapColumns(+e.dataTransfer.getData('text/plain'), +c.dataset.lcol);
});
/* Window positions are set in Layout mode only (the old column swapper is gone from Appearance); the player design and the look of each window live with Color mode */
/* Player design + the look of each window: a panel inside Color mode (button "Windows & player" on the Color mode bar) */
function ccPlayHtml(){
  return `<div class="wtitle" id="ccplayT"><b>Windows &amp; player</b><button class="ib" data-ccp="close" title="Close">×</button></div>
    <div class="ccp-body"><div class="lbl">Player design</div>
    <div class="ccp-skins">${PLAYER_SKINS.map(([v, n]) => `<button class="pill sm${(layout.skin || 'classic') === v ? ' primary' : ''}" data-ccp-skin="${v}">${n}</button>`).join('')}</div>
    <div class="vrow"><span>Cover on the</span><select data-ccp-side><option value=""${!layout.cside ? ' selected' : ''}>design's own side</option><option value="left"${layout.cside === 'left' ? ' selected' : ''}>left</option><option value="right"${layout.cside === 'right' ? ' selected' : ''}>right</option></select></div>
    <div class="lbl" style="margin-top:10px">Look of each window</div>
    ${LM_KEYS.map(k => `<div class="vrow"><span>${LM_NAMES[k]}</span><select data-ccp-look="${k}">${WINDOW_LOOKS.map(([v, n]) => `<option value="${v}"${((layout.looks || {})[k] || '') === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>`).join('')}</div>`;
}
function ccPlayToggle(force){
  let p = document.getElementById('ccplay');
  if(!p){
    p = document.createElement('div'); p.id = 'ccplay'; p.className = 'ccplay'; document.body.appendChild(p);
    p.addEventListener('click', e => {
      if(e.target.closest('[data-ccp="close"]')){ p.hidden = true; return; }
      const s = e.target.closest('[data-ccp-skin]'); if(s){ setSkin(s.dataset.ccpSkin); p.innerHTML = ccPlayHtml(); }
    });
    p.addEventListener('change', e => { const k = e.target.dataset.ccpLook; if(k){ setLook(k, e.target.value); } if(e.target.hasAttribute('data-ccp-side')){ layout.cside = e.target.value; applyLooks(); saveLayout(); } });
    p.addEventListener('pointerdown', e => {   // drag by the title; the page may be zoomed (Settings > Size), so positions are in zoomed pixels
      if(e.button || !e.target.closest('#ccplayT') || e.target.closest('button')) return;
      e.preventDefault();
      const z = parseFloat(document.documentElement.style.zoom) || 1, r = p.getBoundingClientRect(), sx = e.clientX, sy = e.clientY, ox = r.left / z, oy = r.top / z;
      const mv = ev => { p.style.right = 'auto'; p.style.left = Math.max(0, Math.min(innerWidth / z - p.offsetWidth, ox + (ev.clientX - sx) / z)) + 'px'; p.style.top = Math.max(0, Math.min(innerHeight / z - 40, oy + (ev.clientY - sy) / z)) + 'px'; };
      const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); };
      addEventListener('pointermove', mv); addEventListener('pointerup', up); addEventListener('pointercancel', up);
    });
  }  p.hidden = force === undefined ? !p.hidden : !force;
  if(!p.hidden){ p.innerHTML = ccPlayHtml(); const z = parseFloat(document.documentElement.style.zoom) || 1; p.style.right = 'auto'; p.style.left = Math.max(0, (innerWidth / z - p.offsetWidth) / 2) + 'px'; p.style.top = Math.max(40, (innerHeight / z - p.offsetHeight) / 2) + 'px'; }   // opens in the middle of the screen
}
(function addCcPlayBtn(n){
  const save = document.querySelector('#ccbar [data-cc="save"]');
  if(save && !document.querySelector('#ccbar [data-cc="winplay"]')){
    save.insertAdjacentHTML('beforebegin', '<button class="pill sm" data-cc="winplay" title="Player design and the look of each window">Windows &amp; player</button>');
    document.querySelector('#ccbar [data-cc="winplay"]').addEventListener('click', () => ccPlayToggle());
    return;
  }
  if(n < 40) setTimeout(() => addCcPlayBtn(n + 1), 400);
})(0);
$('#setPanel').addEventListener('change', e => {
  if(e.target.hasAttribute('data-lskin')){ setSkin(e.target.value); return; }
  if(e.target.dataset.llook){ setLook(e.target.dataset.llook, e.target.value); return; }
  if(e.target.hasAttribute('data-lps')){ layout.pslot = e.target.value; applyLayout(); saveLayout(); renderSettings(); return; }
});
$('#setPanel').addEventListener('click', e => { const b = e.target.closest('[data-set]'); if(!b) return; if(false){}
  else if(b.dataset.set === 'layoutmode') lmEnter();
  else if(b.dataset.set === 'ccplayopen'){ if(typeof ccEnter === 'function'){ ccEnter(); setTimeout(() => ccPlayToggle(true), 50); } }
  else if(b.dataset.set === 'lmove'){ swapColumns(+b.dataset.i, +b.dataset.i + +b.dataset.d); }
  else if(b.dataset.set === 'lreset'){ ['free', 'order', 'pslot', 'wl', 'wr', 'hp'].forEach(k => delete layout[k]); applyLayout(); saveLayout(); renderSettings(); }
});
MM.on('init', s => loadLayout(s.layout));

/* ---------- widgets: extra windows you put anywhere ---------- */
// A visualizer window (docked to the left of the Search window, or floating), your own videos, and the two preset videos
// (Preset videos add-on). They are edited in layout mode: drag by the title bar, pull the corner, and pick loop / stretch /
// width / height / watermark size in the panel. Positions are fractions of the window, so they scale with it.
let widgets = [], wgSel = null, wgSaveT, wgTimer = null, wgEdit = false;
const WG_VS = [['bars', 'Bars'], ['wave', 'Wave'], ['ring', 'Pulse ring'], ['dots', 'Dot matrix']];
const WG_PRESET = {preset1: {name: 'Preset 1', src: '/dlc/layout/preset1.mp4', mark: ''}, preset2: {name: 'Preset 2', src: '/dlc/layout/preset2.mp4', mark: 'RomancePlanet'}};
const wgOf = id => widgets.find(w => w.id === id);
/* The video is drawn onto a canvas, one picture for every picture of the video. Shown directly it now and then tied the whole page to half the screen's
   speed and made it stumble (the lyrics showed it most). */
function wgVidCanvas(v){
  if(!v.requestVideoFrameCallback) return; const c = document.createElement('canvas'), g = c.getContext('2d', {alpha: false}); c.className = 'wgcv'; v.after(c); v.classList.add('wgsrc');
  const step = () => {
    if(!v.isConnected) return; const W0 = c.clientWidth, H0 = c.clientHeight, vw = v.videoWidth, vh = v.videoHeight;
    if(W0 && H0 && vw && vh && !document.hidden){
      const q = Math.min(devicePixelRatio || 1, 1.5) * Math.min(1, 1100 / Math.max(W0, H0)), W = Math.round(W0 * q), H = Math.round(H0 * q); if(c.width !== W || c.height !== H){ c.width = W; c.height = H; }
      const fit = v.style.objectFit, k = fit === 'contain' ? Math.min(W / vw, H / vh) : Math.max(W / vw, H / vh), w = fit === 'fill' ? W : vw * k, h = fit === 'fill' ? H : vh * k;
      if(fit === 'contain') g.fillRect(0, 0, W, H); g.drawImage(v, (W - w) / 2, (H - h) / 2, w, h);
    }
    v.requestVideoFrameCallback(step);
  }; v.requestVideoFrameCallback(step);
}
/* tempo: a video widget runs faster for a fast song and slower for a slow one (120 BPM = normal speed; "Tempo effect" says how much) */
let wgBpm = 0, wgFeel = 0, wgBpmFor = '';
const wgIsVid = w => w.type === 'video' || !!WG_PRESET[w.type];
const wgTempo = w => w.feel === false ? wgBpm : (wgFeel || wgBpm);   // "feel": a busy song (many hits a second) counts as faster than its BPM
const wgRate = w => (w.bpm === false || !wgBpm) ? 1 : Math.max(.5, Math.min(2.4, 1 + (wgTempo(w) / 120 - 1) * ((w.bpmk == null ? 100 : w.bpmk) / 100)));
function wgApplyRates(){ widgets.forEach(w => { if(!wgIsVid(w)) return; const v = wgLayer.querySelector('.wgt[data-id="' + w.id + '"] video'); if(v){ try { v.playbackRate = wgRate(w); } catch(e){} } }); }
async function wgBpmLoad(){
  if(!widgets.some(w => wgIsVid(w) && w.bpm !== false)){ if(wgBpm){ wgBpm = 0; wgFeel = 0; wgApplyRates(); } return; }
  if(!cur || cur.local){ wgBpm = 0; wgFeel = 0; wgBpmFor = ''; wgApplyRates(); return; }
  const id = cur.id; if(wgBpmFor === id) return; wgBpmFor = id; wgBpm = 0; wgFeel = 0; wgApplyRates();
  try { const r = await api('/api/bpm/' + encodeURIComponent(id)); if(cur && cur.id === id && r.bpm){ wgBpm = r.bpm; wgFeel = r.feel || 0; } } catch(e){}
  wgApplyRates(); if(typeof wgCfgRender === 'function') wgCfgRender();
}
MM.on('trackstart', () => { wgBpmFor = ''; wgBpmLoad(); });
// docked widgets are sized in pixels: in a small window they get smaller too (never more than about a third of the width / half of the height)
const wgDW = w => Math.round(Math.min(w.dw || 230, Math.max(130, innerWidth * .3)));
const wgDH = w => Math.round(Math.min(w.dh || 220, Math.max(100, innerHeight * .5)));
const wgName = w => w.name || (WG_PRESET[w.type] ? WG_PRESET[w.type].name : w.type === 'viz' ? 'Visual' : w.type === 'posters' ? 'Posters' : 'Video');
function wgSave(){ clearTimeout(wgSaveT); wgSaveT = setTimeout(() => call('/api/settings', {widgets}), 400); }
function wgLoad(list){
  if(MINI) return;
  widgets = Array.isArray(list) ? list.filter(w => w && w.id && w.type) : [];
  wgRender();
}
function wgAdd(type, file, label){
  if(widgets.length >= 12){ toast('Up to 12 widgets. Remove one first.'); return; }
  const sq = innerWidth / innerHeight, n = widgets.length, w = {id: 'g' + Math.random().toString(36).slice(2, 9), type, loop: true, fit: 'fill', vs: 'bars', wm: 14, file: file || '', name: label || '',
    dock: type === 'viz' ? 'left' : '', dw: 230, dh: 220, x: .5 + n * .02, y: .12 + n * .03, w: type === 'viz' ? .2 : type === 'posters' ? .16 : .24, h: (type === 'viz' ? .5 : type === 'posters' ? .6 : .24 * sq), sp: 30, pause: false};
  if(w.dock && widgets.some(x => x.dock === w.dock)) w.dock = '';   // only one window fits on each side
  widgets.push(w); wgSel = w.id; wgRender(); wgSave(); wgCfgRender();
}
function wgRemove(id){
  const w = wgOf(id); if(!w) return;
  widgets = widgets.filter(x => x.id !== id); if(wgSel === id) wgSel = null;
  if(w.file) call('/api/widget/delete', {file: w.file}).catch(() => {});
  wgRender(); wgSave(); wgCfgRender();
}
/* Where a widget sits. In a free layout (made in layout mode) a floating widget keeps its place as fractions of the screen. When the window is too small
   for the free layout, the app falls back to columns, and a widget that sat exactly above the Queue (or above Search) in the free layout goes
   "above the Queue" (or "above Search") by itself: as wide as that window, instead of staying a thin box that hangs over it. */
function wgDock(w){
  if(w.dock) return w.dock;
  if(w.free) return '';   // it was put in a free place (layout mode): it keeps that place, it is not guessed to be above a window
  const fr = layout.free, app = document.querySelector('.app');
  if(!fr || !app || app.classList.contains('free')) return '';
  const near = (a, b) => Math.abs(a - b) < .03;
  for(const [k, win] of [['qtop', fr.queue], ['stop', fr.side]]){
    if(win && near(w.x, win.x) && near(w.x + w.w, win.x + win.w) && w.y + w.h <= win.y + .04) return k;
  }
  return '';
}
/* a widget "above the Queue" / "above Search" sits in the same column as that window and pushes it down, so they line up like one group */
function wgPlaceStacks(){
  const root = document.documentElement, app = document.querySelector('.app'); if(!app) return;
  const free = app.classList.contains('free');
  [['qtop', '.queue', '--wqh', 'wdockQ'], ['stop', '.side', '--wsh', 'wdockS']].forEach(([kind, sel, v, cls]) => {
    const w = free ? null : widgets.find(x => wgDock(x) === kind);
    root.classList.toggle(cls, !!w);
    if(!w){ root.style.removeProperty(v); return; }
    root.style.setProperty(v, wgDH(w) + 'px');
    const el = wgLayer.querySelector('.wgt[data-id="' + w.id + '"]'), col = document.querySelector(sel); if(!el || !col) return;
    const r = col.getBoundingClientRect(), a = app.getBoundingClientRect(), pad = parseFloat(getComputedStyle(app).paddingTop) || 4;
    el.style.cssText = '--dw:' + r.width + 'px;left:' + r.left + 'px;top:' + (a.top + pad) + 'px;width:' + r.width + 'px;height:' + wgDH(w) + 'px';
  });
  if(typeof wgRoom === 'function' && roomReady) wgRoom();
}
let roomReady = false; setTimeout(() => { roomReady = true; wgPlaceStacks(); }, 0);   // (after the whole add-on is in)
let wgPlaceT = 0; const wgPlaceSoon = () => { clearTimeout(wgPlaceT); wgPlaceT = setTimeout(wgPlaceStacks, 30); };
window.addEventListener('resize', wgPlaceSoon);
let wgRT = 0; window.addEventListener('resize', () => { if(wgRT) return; wgRT = requestAnimationFrame(() => { wgRT = 0; if(typeof wgRender === 'function') wgRender(); }); });   // (follows the window at once, once per frame)
new MutationObserver(wgPlaceSoon).observe(document.documentElement, {attributes: true, attributeFilter: ['style', 'class']});
if(window.ResizeObserver){ const ro = new ResizeObserver(wgPlaceSoon); setTimeout(() => ['.queue', '.side', '.cwin', '.player'].forEach(s => { const e = document.querySelector(s); if(e) ro.observe(e); }), 0); }
const wgLayer = document.createElement('div'); wgLayer.id = 'wgtLayer'; document.body.appendChild(wgLayer);
function wgRender(){
  const root = document.documentElement, ids = new Set(widgets.map(w => w.id));
  wgLayer.querySelectorAll('.wgt').forEach(el => { if(!ids.has(el.dataset.id)){ const v = el.querySelector('video'); if(v) v.pause(); el.remove(); } });
  const dock = widgets.find(w => w.dock === 'left'), dockR = widgets.find(w => w.dock === 'right');
  root.classList.toggle('wdockL', !!dock); root.style.setProperty('--wdl', dock ? (wgDW(dock) + 4) + 'px' : '0px');
  root.classList.toggle('wdockR', !!dockR); root.style.setProperty('--wdr', dockR ? (wgDW(dockR) + 4) + 'px' : '0px');
  widgets.forEach(w => {
    let el = wgLayer.querySelector('.wgt[data-id="' + w.id + '"]');
    if(!el){
      el = document.createElement('div'); el.className = 'wgt'; el.dataset.id = w.id;
      el.innerHTML = '<div class="wtitle wt"><span class="wtn"></span></div><div class="wb"></div><i class="wh" data-h="n"></i><i class="wh" data-h="s"></i><i class="wh" data-h="e"></i><i class="wh" data-h="w"></i><i class="wh" data-h="ne"></i><i class="wh" data-h="nw"></i><i class="wh" data-h="se"></i><i class="wh" data-h="sw"></i><i class="wrd" title="Drag to resize"></i><button type="button" class="wgx" title="Remove this widget" aria-label="Remove this widget"><svg viewBox="0 0 16 16" width="11" height="11"><path d="M3.5 3.5l9 9m0-9l-9 9" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button>';
      wgLayer.appendChild(el);
    }
    const dk = wgDock(w);
    el.classList.toggle('dock', !!dk); el.classList.toggle('dockr', dk === 'right'); el.classList.toggle('stack', dk === 'qtop' || dk === 'stop'); el.classList.toggle('sel', w.id === wgSel);
    if(dk){ el.style.cssText = '--dw:' + wgDW(w) + 'px'; }
    else {
      w.w = Math.min(Math.max(w.w || .2, .05), 1); w.h = Math.min(Math.max(w.h || .2, .05), 1);   // a widget always stays inside the window
      w.x = Math.min(Math.max(w.x || 0, 0), 1 - w.w); w.y = Math.min(Math.max(w.y || 0, 0), 1 - w.h);
      el.style.removeProperty('--dw'); el.style.width = (w.w * 100) + '%'; el.style.height = (w.h * 100) + '%';
      // never past the right or bottom edge, also when its smallest size (or a zoomed app) makes it bigger than its share of the window
      el.style.left = 'max(0px, min(' + (w.x * 100) + '%, calc(100% - ' + el.offsetWidth + 'px)))'; el.style.top = 'max(0px, min(' + (w.y * 100) + '%, calc(100% - ' + el.offsetHeight + 'px)))'; }
    el.classList.remove('room'); delete el.dataset.room;
    el.querySelector('.wtn').textContent = wgName(w);
    const body = el.querySelector('.wb');
    if(w.type === 'viz'){
      if(!body.querySelector('canvas')) body.innerHTML = '<canvas></canvas>';
    } else if(w.type === 'posters'){
      if(!body.querySelector('.wps')) body.innerHTML = '<div class="wps"><div class="wpl"></div></div><div class="wpc"><button class="wpp" title="Stop / start the scrolling"></button><span>Speed</span><input type="range" class="wpv" min="4" max="160" title="Scrolling speed"></div>';
      const pp = body.querySelector('.wpp'), pv = body.querySelector('.wpv');
      pp.textContent = w.pause ? '▶' : '❚❚'; if(document.activeElement !== pv) pv.value = w.sp || 30;
      body.classList.toggle('stopped', !!w.pause);
      wgPosterFill(w, body);
    } else {
      const src = WG_PRESET[w.type] ? WG_PRESET[w.type].src : '/widget/' + w.file;
      let v = body.querySelector('video');
      if(!v){
        body.innerHTML = '<video muted playsinline autoplay></video><span class="wm"><i class="wmh" title="Drag to make the name bigger or smaller"></i></span>';
        v = body.querySelector('video');
        v.addEventListener('error', () => { body.dataset.err = '1'; }); wgVidCanvas(v);
      }
      if(v.getAttribute('src') !== src){ v.setAttribute('src', src); v.play().catch(() => {}); }
      v.loop = w.loop || !!WG_PRESET[w.type];   // the preset videos always loop
      try { v.playbackRate = wgRate(w); } catch(e){}
      v.style.objectFit = w.fit === 'contain' ? 'contain' : w.fit === 'stretch' ? 'fill' : 'cover';   // (owner: a stretched picture looked squashed; it now fills the window without bending, cut at the edges)
      const wm = body.querySelector('.wm'), mark = WG_PRESET[w.type] ? WG_PRESET[w.type].mark : '';
      wm.style.display = mark ? '' : 'none';
      wm.firstChild && wm.firstChild.nodeType === 3 ? (wm.firstChild.nodeValue = mark) : wm.insertBefore(document.createTextNode(mark), wm.firstChild);
      wm.style.fontSize = (w.wm || 14) + 'px';
    }
  });
  if(typeof colWidgets === 'function') colWidgets();
  wgPlaceStacks(); wgBpmLoad();
  if(widgets.some(w => w.type === 'posters')) wgPosterStart();
  if(widgets.some(w => w.type === 'viz')){ if(!wgTimer) wgTimer = setInterval(wgDraw, 70); } else if(wgTimer){ clearInterval(wgTimer); wgTimer = null; }
}
/* ---------- a widget counts as a window: the app windows make room for it and stick to it ----------
   A floating widget that sits against an edge of a window takes that strip: the window gets smaller and the widget fills the strip
   (with the same gap the windows have between them). A widget in the middle of a window (it would take more than half), or one with
   "Float over the windows", stays on top. In layout mode everything shows where you really put it. */
const ROOM_MIN = {side: [200, 170], mid: [340, 220], queue: [200, 170], player: [360, 110]};
var roomCuts = new Map();   // window element -> {l, r, t, b} (screen pixels taken off it) and the free-layout styles it had
const roomZoom = () => parseFloat(document.documentElement.style.zoom) || 1;
function wgRoomRect(el){   // where a window would be without the widgets
  const r = el.getBoundingClientRect(), c = roomCuts.get(el);
  if(!c) return r;
  const left = r.left - c.l, top = r.top - c.t, width = r.width + c.l + c.r, height = r.height + c.t + c.b;
  return {left, top, width, height, right: left + width, bottom: top + height};
}
const roomGap = () => { if(document.documentElement.classList.contains('tiled')) return 0; const g = parseFloat(getComputedStyle(document.querySelector('.app')).columnGap); return (isNaN(g) ? 4 : g) * roomZoom(); };
const roomHit = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
const roomBox = (left, top, right, bottom) => ({left, top, right, bottom, width: right - left, height: bottom - top});
function roomBest(win, box, key, gap){   // the cheapest side of a window to give up for a box that lies on it
  const z = roomZoom(), min = ROOM_MIN[key], opts = [];
  if(key !== 'player') opts.push(['t', box.bottom + gap - win.top, win.height], ['b', win.bottom - box.top + gap, win.height]);
  opts.push(['l', box.right + gap - win.left, win.width], ['r', win.right - box.left + gap, win.width]);
  return opts.map(([s, take, all]) => ({s, take, part: take / all, left: all - take}))
    .filter(o => o.take > 0 && o.part <= .55 && o.left >= ((o.s === 'l' || o.s === 'r') ? min[0] : min[1]) * z).sort((a, b) => a.part - b.part)[0] || null;
}
function wgRoom(){
  const app = document.querySelector('.app'); if(!app || MINI) return;
  const root = document.documentElement, editing = root.classList.contains('layoutmode'), free = app.classList.contains('free');
  const wins = LM_KEYS.map(k => ({k, el: lmEl(k)})).filter(w => w.el);
  wins.forEach(w => { w.base = wgRoomRect(w.el); w.cut = {l: 0, r: 0, t: 0, b: 0}; w.now = w.base; });
  const gap = roomGap(), shown = new Map();
  if(!editing) widgets.forEach(wg => {
    if(wg.over || wgDock(wg)) return;
    const el = wgLayer.querySelector('.wgt[data-id="' + wg.id + '"]'); if(!el || el.classList.contains('colhid')) return;   // (a widget hidden with a folded side takes no room)
    let box = roomBox(wg.x * innerWidth, wg.y * innerHeight, (wg.x + wg.w) * innerWidth, (wg.y + wg.h) * innerHeight);
    const hits = wins.map(w => ({w, area: roomHit(w.now, box)})).filter(h => h.area > 120).sort((a, b) => b.area - a.area);
    if(!hits.length) return;
    const host = hits[0].w, o = roomBest(host.now, box, host.k, gap); if(!o) return;   // (in the middle of a window: it floats)
    const h = host.now;
    box = o.s === 't' ? roomBox(h.left, h.top, h.right, h.top + o.take - gap) : o.s === 'b' ? roomBox(h.left, h.bottom - o.take + gap, h.right, h.bottom)
      : o.s === 'l' ? roomBox(h.left, h.top, h.left + o.take - gap, h.bottom) : roomBox(h.right - o.take + gap, h.top, h.right, h.bottom);
    wins.forEach(w => {
      if(roomHit(w.now, box) < 1) return;
      const c = w === host ? o : roomBest(w.now, box, w.k, gap); if(!c) return;
      w.cut[c.s] += c.take; const n = w.now;
      w.now = roomBox(n.left + (c.s === 'l' ? c.take : 0), n.top + (c.s === 't' ? c.take : 0), n.right - (c.s === 'r' ? c.take : 0), n.bottom - (c.s === 'b' ? c.take : 0));
    });
    shown.set(el, box);
  });
  const z = roomZoom();
  wins.forEach(w => {
    const el = w.el, c = w.cut, any = c.l || c.r || c.t || c.b, had = roomCuts.get(el);
    if(!any && !had) return;
    const sig = [c.l, c.r, c.t, c.b, free].map(v => Math.round(v)).join();
    if(had && had.sig === sig && el.style.marginLeft === had.ml && el.style.marginTop === had.mt && el.style.width === had.wd && el.style.height === had.ht) return;
    ['Left', 'Right', 'Top', 'Bottom'].forEach(s => { el.style['margin' + s] = c[s[0].toLowerCase()] ? (c[s[0].toLowerCase()] / z) + 'px' : ''; });
    if(free){   // windows of a free layout have their own width and height: those shrink too
      const f = layout.free && layout.free[w.k];
      if(f){ el.style.width = c.l + c.r ? 'calc(' + f.w * 100 + '% - ' + (c.l + c.r) / z + 'px)' : f.w * 100 + '%'; el.style.height = c.t + c.b ? 'calc(' + f.h * 100 + '% - ' + (c.t + c.b) / z + 'px)' : f.h * 100 + '%'; }
    }
    if(any) roomCuts.set(el, {...c, sig, ml: el.style.marginLeft, mt: el.style.marginTop, wd: el.style.width, ht: el.style.height}); else roomCuts.delete(el);
  });
  wgLayer.querySelectorAll('.wgt').forEach(el => {
    const b = shown.get(el);
    if(b){
      el.classList.add('room');
      const css = [b.left / z, b.top / z, b.width / z, b.height / z].map(v => Math.round(v * 10) / 10);
      if(el.dataset.room !== css.join()){ el.dataset.room = css.join(); Object.assign(el.style, {left: css[0] + 'px', top: css[1] + 'px', width: css[2] + 'px', height: css[3] + 'px'}); }
    } else if(el.classList.contains('room')){ el.classList.remove('room'); delete el.dataset.room; }
  });
}
function wgRoomTake(w, el){   // you start to resize a widget that fills a strip: from here on that strip is its real size
  if(!el.classList.contains('room')) return;
  const r = el.getBoundingClientRect(); w.x = r.left / innerWidth; w.y = r.top / innerHeight; w.w = r.width / innerWidth; w.h = r.height / innerHeight;
}

// ---- the visualizer
let wgT = 0, wgPrev = {};
function wgDraw(){
  if(document.hidden) return;
  const on = !audio.paused && !audio.ended; wgT += .22;
  widgets.filter(w => w.type === 'viz').forEach(w => {
    const el = wgLayer.querySelector('.wgt[data-id="' + w.id + '"] canvas'); if(!el) return;
    const r = el.getBoundingClientRect(), W = Math.max(40, Math.round(r.width)), H = Math.max(40, Math.round(r.height));
    if(el.width !== W) el.width = W; if(el.height !== H) el.height = H;
    const g = el.getContext('2d'), mode = w.vs || 'bars', N = mode === 'wave' ? 48 : mode === 'dots' ? 10 : mode === 'ring' ? 32 : 16;
    const fl = on ? freqLevels(N) : null, pv = wgPrev[w.id] = wgPrev[w.id] || [];
    const lv = Array.from({length: N}, (_, i) => { const v = fl ? fl[i] : on ? 38 + 28 * Math.sin(wgT + i * 1.3) : 14 + 9 * Math.sin(wgT * .5 + i * .6); pv[i] = (pv[i] || 0) * .5 + v * .5; return pv[i]; });
    const cs = getComputedStyle(document.documentElement), c1 = cs.getPropertyValue('--sel').trim() || '#2766b8', c2 = cs.getPropertyValue('--sel2').trim() || '#6aa6e9';
    g.fillStyle = cs.getPropertyValue('--field').trim() || '#000'; g.fillRect(0, 0, W, H);
    const gr = g.createLinearGradient(0, H, 0, 0); gr.addColorStop(0, c1); gr.addColorStop(1, c2); g.fillStyle = gr; g.strokeStyle = gr; g.lineCap = 'round';
    if(mode === 'bars'){
      const bw = W / N; lv.forEach((v, i) => { const h = Math.max(6, v / 100 * (H - 10)); g.fillRect(i * bw + 3, H - h - 4, Math.max(2, bw - 6), h); });
    } else if(mode === 'wave'){
      g.lineWidth = Math.max(3, H / 40); g.beginPath();
      lv.forEach((v, i) => { const x = 6 + i / (N - 1) * (W - 12), y = H / 2 + Math.sin(i * .5 + wgT) * (v / 100) * (H / 2 - 12); i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke();
    } else if(mode === 'ring'){
      const bass = (lv[0] + lv[1] + lv[2] + lv[3]) / 400, R = Math.min(W, H) * (.16 + bass * .2);
      g.lineWidth = Math.max(3, R / 7); g.beginPath(); g.arc(W / 2, H / 2, R, 0, 7); g.stroke();
      lv.forEach((v, i) => { const a = i / N * Math.PI * 2 + wgT * .1, r0 = R + 10, r1 = r0 + v / 100 * Math.min(W, H) * .22; g.lineWidth = 3; g.beginPath(); g.moveTo(W / 2 + Math.cos(a) * r0, H / 2 + Math.sin(a) * r0); g.lineTo(W / 2 + Math.cos(a) * r1, H / 2 + Math.sin(a) * r1); g.stroke(); });
    } else {
      const rows = Math.max(6, Math.round(H / 22)), cw = W / N, rh = H / rows, rad = Math.max(3, Math.min(cw, rh) * .32);
      lv.forEach((v, i) => { const lit = Math.round(v / 100 * rows); for(let k = 0; k < rows; k++){ g.globalAlpha = k < lit ? 1 : .13; g.beginPath(); g.arc(i * cw + cw / 2, H - k * rh - rh / 2, rad, 0, 7); g.fill(); } }); g.globalAlpha = 1;
    }
  });
}
// ---- the posters window: covers of recommended songs that drift down by themselves (stop button + speed slider on the window)
let wgPosterRaf = 0, wgPosterLast = 0;
function wgPosterTracks(){
  if(rec.tracks && rec.tracks.length) return rec.tracks.slice(0, 40);
  const seen = new Set(), out = [];
  [...data.favorites, ...data.history].forEach(t => { if(t && !t.local && t.thumb && !seen.has(t.id)){ seen.add(t.id); out.push(t); } });
  return out.slice(0, 40);
}
function wgPosterFill(w, body){
  if(!rec.loaded && !rec.loading && !rec.err) loadRecs(false, true);   // the covers come from your recommendations
  const tr = wgPosterTracks(), sig = tr.map(t => t.id).join(',');
  if(body.dataset.sig === sig) return;
  body.dataset.sig = sig; body._tracks = tr;
  const one = tr.map((t, i) => `<div class="wpo" data-i="${i}" title="${esc(t.title)}"><img src="${esc(t.thumb)}" alt="" loading="lazy"><span>${esc(t.title)}</span></div>`).join('');
  body.querySelector('.wpl').innerHTML = tr.length ? one + one : '<div class="wpe">Posters of songs for you will appear here.</div>';   // twice, so the end joins the start
}
function wgPosterStart(){ if(!wgPosterRaf){ wgPosterLast = performance.now(); wgPosterRaf = requestAnimationFrame(wgPosterStep); } }
function wgPosterStep(now){
  wgPosterRaf = 0;
  const posters = widgets.filter(w => w.type === 'posters'); if(!posters.length) return;
  const dt = Math.min(.1, (now - wgPosterLast) / 1000); wgPosterLast = now;
  if(!document.hidden) posters.forEach(w => {
    const body = wgLayer.querySelector('.wgt[data-id="' + w.id + '"] .wb'); if(!body) return;
    const list = body.querySelector('.wpl'); if(!list || !body._tracks || !body._tracks.length) return;
    if(!w.pause && !body._hover) body._y = (body._y || 0) + (w.sp || 30) * dt;
    const half = list.scrollHeight / 2;
    if(half > 0){ body._y = ((body._y || 0) % half + half) % half; list.style.transform = 'translate3d(0,' + (-body._y).toFixed(1) + 'px,0)'; }
  });
  wgPosterRaf = requestAnimationFrame(wgPosterStep);
}
wgLayer.addEventListener('click', e => {
  const p = e.target.closest('.wpp');
  if(p && wgEdit) return;   // in layout mode a click only picks the widget (it used to stop the posters by accident)
  if(p){ const w = wgOf(p.closest('.wgt').dataset.id); if(w){ w.pause = !w.pause; wgRender(); wgSave(); wgCfgRender(); } return; }
  const o = e.target.closest('.wpo');
  if(o && !wgEdit){ const body = o.closest('.wb'); if(body._tracks){ queue = [...body._tracks]; playAt(+o.dataset.i); } }
});
wgLayer.addEventListener('input', e => {
  if(!e.target.classList.contains('wpv')) return;
  const w = wgOf(e.target.closest('.wgt').dataset.id); if(w){ w.sp = +e.target.value; wgSave(); }
});
wgLayer.addEventListener('wheel', e => {   // the mouse wheel moves them by hand too
  const body = e.target.closest('.wgt .wb'); if(!body || !body._tracks) return;
  body._y = (body._y || 0) + e.deltaY * .6; e.preventDefault();
}, {passive: false});
document.addEventListener('visibilitychange', () => wgLayer.querySelectorAll('video').forEach(v => document.hidden ? v.pause() : v.play().catch(() => {})));   // nothing runs while the window is hidden
// ---- editing (layout mode)
const wgCfg = document.createElement('div'); wgCfg.id = 'wgCfg'; wgCfg.hidden = true; document.body.appendChild(wgCfg);
const wgLineUp = w => `<label>Line up <select data-wg="dock"><option value=""${!w.dock ? ' selected' : ''}>Free (anywhere)</option><option value="left"${w.dock === 'left' ? ' selected' : ''}>Left of Search</option><option value="right"${w.dock === 'right' ? ' selected' : ''}>Right of Queue</option><option value="qtop"${w.dock === 'qtop' ? ' selected' : ''}>Above Queue (same column)</option><option value="stop"${w.dock === 'stop' ? ' selected' : ''}>Above Search (same column)</option></select></label>`;
function wgCfgRender(){
  const w = wgOf(wgSel);
  if(!wgEdit || !w){ wgCfg.hidden = !wgEdit; wgCfg.innerHTML = wgEdit ? '<div class="wcn">Widgets</div><p>Click a widget to change it. Add one with the buttons in the bar above.</p>' : ''; return; }
  const isP = !!WG_PRESET[w.type], pct = v => Math.round(v * 100);
  wgCfg.hidden = false;
  wgCfg.innerHTML = `<div class="wcn">${esc(wgName(w))}</div>` +
    (w.type === 'viz' ? `<label>Look <select data-wg="vs">${WG_VS.map(([v, n]) => `<option value="${v}"${w.vs === v ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
      ${wgLineUp(w)}`
    : w.type === 'posters' ? `<label class="wchk"><input type="checkbox" data-wg="pause"${w.pause ? ' checked' : ''}> Stopped</label>
      <label>Speed <input type="range" min="4" max="160" value="${w.sp || 30}" data-wg="sp"> <b data-wgv="sp">${w.sp || 30}</b></label>
      <p>Posters of the songs recommended for you. Click one to play it. The stop button and speed slider are on the window itself, and the mouse wheel moves them by hand.</p>`
    : `<label class="wchk"><input type="checkbox" data-wg="loop"${w.loop || isP ? ' checked' : ''}${isP ? ' disabled' : ''}> Loop${isP ? ' (presets always loop)' : ''}</label>
      <label class="wchk"><input type="checkbox" data-wg="fit"${w.fit !== 'contain' ? ' checked' : ''}> Stretch to the window (width and height on their own)</label>
      <label class="wchk"><input type="checkbox" data-wg="bpm"${w.bpm !== false ? ' checked' : ''}> Speed follows the song's tempo (BPM)</label>
      ${w.bpm !== false ? `<label class="wchk"><input type="checkbox" data-wg="feel"${w.feel !== false ? ' checked' : ''}> Count a busy song as faster (many hits a second, like breakcore)</label>
      <label>Tempo effect <input type="range" min="0" max="200" step="5" value="${w.bpmk == null ? 100 : w.bpmk}" data-wg="bpmk"> <b data-wgv="bpmk">${w.bpmk == null ? 100 : w.bpmk}%</b></label>
      <p>${wgBpm ? 'This song: ' + Math.round(wgBpm) + ' BPM' + (w.feel !== false && wgFeel > wgBpm * 1.03 ? ', it feels like ' + Math.round(wgFeel) : '') + ', so this video runs at ' + wgRate(w).toFixed(2) + '× speed.' : 'The tempo of the song is measured when it starts (a few seconds). 120 BPM is normal speed.'}</p>` : ''}
      ${isP ? `<label>Name size <input type="range" min="9" max="26" value="${w.wm || 14}" data-wg="wm"></label>` : ''}`) +
    (w.type !== 'viz' ? wgLineUp(w) : '') +
    (!w.dock ? `<label class="wchk"><input type="checkbox" data-wg="over"${w.over ? ' checked' : ''}> Float over the windows (they do not make room for it)</label>` : '') +
    ((w.dock === 'qtop' || w.dock === 'stop') ? `<label>Height <input type="range" min="100" max="600" value="${w.dh || 220}" data-wg="dh"> <b data-wgv="dh">${w.dh || 220}px</b></label>`
      : w.dock ? `<label>Width <input type="range" min="140" max="520" value="${w.dw}" data-wg="dw"> <b data-wgv="dw">${w.dw}px</b></label>`
      : `<label>Width <input type="range" min="4" max="100" value="${pct(w.w)}" data-wg="w"> <b data-wgv="w">${pct(w.w)}%</b></label><label>Height <input type="range" min="4" max="100" value="${pct(w.h)}" data-wg="h"> <b data-wgv="h">${pct(w.h)}%</b></label>
        <label class="wchk"><input type="checkbox" data-wg="keep"${w.keep ? ' checked' : ''}> Keep the shape (width and height change together)</label>
        <p>Pull an edge to stretch it one way, or a corner to make it bigger or smaller${w.keep ? ' in the same shape' : ''}.</p>`) +
    `<button class="pill sm danger" data-wg="del">Remove this widget</button>`;
}
function wgSetEdit(on){
  if(on === wgEdit) return;   // (<html> changes its classes many times a second: the settings were written anew each time, so no click or switch in them ever arrived)
  wgEdit = on; document.documentElement.classList.toggle('wgedit', on); wgCfgRender();
  if(on){ const b = $('#lmbar'); if(b && !b.querySelector('[data-wgadd]')){
    const done = b.querySelector('[data-lm="done"]');
    done.insertAdjacentHTML('beforebegin', '<span class="wgadd"><button class="pill sm" data-wgadd="viz">+ Visual</button><button class="pill sm" data-wgadd="posters">+ Posters</button><button class="pill sm" data-wgadd="video">+ Video…</button>' +
      '<button class="pill sm" data-wgadd="preset1">Preset 1</button><button class="pill sm" data-wgadd="preset2">Preset 2</button>' + '</span>');
  } }
}
new MutationObserver(() => wgSetEdit(document.documentElement.classList.contains('layoutmode'))).observe(document.documentElement, {attributes: true, attributeFilter: ['class']});
const wgFile = document.createElement('input'); wgFile.type = 'file'; wgFile.accept = 'video/*,.mov,.mkv,.avi,.webm,.mp4'; wgFile.hidden = true; document.body.appendChild(wgFile);
wgFile.addEventListener('change', async () => {
  const f = wgFile.files[0]; wgFile.value = ''; if(!f) return;
  toast('Converting the video… (a few seconds)');
  try {
    const r = await fetch('/api/widget/upload', {method: 'POST', body: f}), j = await r.json();
    if(j.error){ toast(j.error); return; }
    wgAdd('video', j.file, f.name.replace(/\.[^.]+$/, '').slice(0, 24)); toast('Video added: drag it where you want it');
  } catch(e){ toast('Could not add that video'); }
});
function wgAddType(type){
  if(type === 'video') wgFile.click();
  else if(type === 'preset1' || type === 'preset2'){ wgAdd(type); }
  else if(type === 'posters') wgAdd('posters');
  else wgAdd('viz');
}
document.addEventListener('click', e => {
  const a = e.target.closest('[data-wgadd]'); if(a){ wgAddType(a.dataset.wgadd); if(!$('#setPanel').hidden) setTimeout(renderSettings, 50); return; }
  const d = e.target.closest('[data-wgdel]'); if(d){ wgRemove(d.dataset.wgdel); if(!$('#setPanel').hidden) renderSettings(); }
});
const wgShape = w => (w.w * innerWidth) / Math.max(1, w.h * innerHeight);   // width : height on screen
wgCfg.addEventListener('input', e => {
  const w = wgOf(wgSel), k = e.target.dataset.wg; if(!w || !k) return;
  if(e.target.type === 'range'){   // a slider: change the widget at once, and only the number next to the slider (redrawing the panel would drop the slider you hold)
    const v = +e.target.value, ar = wgShape(w);
    if(k === 'w' || k === 'h'){
      w[k] = v / 100;
      if(w.keep){ if(k === 'w') w.h = Math.min(1, w.w * innerWidth / ar / innerHeight); else w.w = Math.min(1, w.h * innerHeight * ar / innerWidth); }   // keep the shape: the other side follows
    } else w[k] = v;
    const pct = x => Math.round(x * 100), out = {w: pct(w.w) + '%', h: pct(w.h) + '%', dw: v + 'px', dh: v + 'px', sp: v, bpmk: v + '%'};
    wgCfg.querySelectorAll('[data-wgv]').forEach(b => { if(b.dataset.wgv === k || (w.keep && (b.dataset.wgv === 'w' || b.dataset.wgv === 'h'))) b.textContent = out[b.dataset.wgv]; });
    if(w.keep && (k === 'w' || k === 'h')){ const o = wgCfg.querySelector('[data-wg="' + (k === 'w' ? 'h' : 'w') + '"]'); if(o) o.value = pct(k === 'w' ? w.h : w.w); }
    wgRender(); wgSave(); return;
  }
  if(k === 'keep') w.keep = e.target.checked;
  else if(k === 'pause') w.pause = e.target.checked;
  else if(k === 'over') w.over = e.target.checked;
  else if(k === 'vs') w.vs = e.target.value;
  else if(k === 'loop') w.loop = e.target.checked;
  else if(k === 'bpm' || k === 'feel'){ w[k] = e.target.checked; wgCfgRender(); }
  else if(k === 'bpmk') w.bpmk = +e.target.value;
  else if(k === 'fit') w.fit = e.target.checked ? 'fill' : 'contain';
  else if(k === 'dock'){ w.dock = e.target.value; if(w.dock){ widgets.forEach(x => { if(x !== w && x.dock === w.dock) x.dock = ''; }); } }
  wgRender(); wgSave(); if(['dock', 'keep'].includes(k)) wgCfgRender();
});
wgCfg.addEventListener('click', e => { if(e.target.closest('[data-wg="del"]')) wgRemove(wgSel); });
/* every widget can be removed where it is: the cross on it, or a right click */
function wgMenu(id, x, y){
  const w = wgOf(id); if(!w) return;
  openMenu(x, y, [{label: 'Settings of this widget', fn: () => { if(!lmOn) lmEnter(); wgSel = id; wgRender(); setTimeout(() => { wgSetEdit(true); wgCfgRender(); }, 30); }}, {label: 'Remove ' + wgName(w), fn: () => wgRemove(id)}]);
}
wgLayer.addEventListener('click', e => { const x = e.target.closest('.wgx'); if(x){ e.preventDefault(); e.stopPropagation(); wgRemove(x.closest('.wgt').dataset.id); } }, true);
wgLayer.addEventListener('pointerdown', e => { if(e.target.closest('.wgx')) e.stopImmediatePropagation(); }, true);
wgLayer.addEventListener('contextmenu', e => { const g = e.target.closest('.wgt'); if(g){ e.preventDefault(); e.stopPropagation(); wgMenu(g.dataset.id, e.clientX, e.clientY); } });
wgLayer.addEventListener('pointerdown', e => {
  const live = !wgEdit && document.documentElement.classList.contains('tiled');   // "Windows stick together": widgets are resized by their edges at any time (moving them is layout mode)
  if(!wgEdit && !live) return;
  const el = e.target.closest('.wgt'); if(!el) return;
  const w = wgOf(el.dataset.id); if(!w) return;
  const hh = e.target.closest('.wh'), stacked = el.classList.contains('stack');
  const kind = hh ? (stacked ? 'stackh' : 'resize') : e.target.closest('.wrd') ? 'dock' : live ? null : e.target.closest('.wmh') ? 'wm' : e.target.closest('.wt') ? 'move' : null;
  if(live && !kind) return;
  e.preventDefault(); e.stopPropagation();
  if(wgEdit && wgSel !== w.id){ wgSel = w.id; wgLayer.querySelectorAll('.wgt').forEach(x => x.classList.toggle('sel', x === el)); wgCfgRender(); }
  if(!kind) return;
  if(kind === 'resize') wgRoomTake(w, el);
  const W = innerWidth, H = innerHeight, sx = e.clientX, sy = e.clientY, zm = parseFloat(document.documentElement.style.zoom) || 1, o = {x: w.x, y: w.y, w: w.w, h: w.h, dw: wgDW(w), dh: wgDH(w), wm: w.wm || 14};
  // snap to edges (the same "Snap to edges" switch as the windows): the screen, the taskbar, the app's windows and the other widgets
  const rects = [...document.querySelectorAll('.side,.cwin,.queue,.player')].map(x => x.getBoundingClientRect()).filter(r => r.width > 20)
    .concat(widgets.filter(x => x !== w).map(x => wgLayer.querySelector('.wgt[data-id="' + x.id + '"]')).filter(Boolean).map(x => x.getBoundingClientRect()));
  const g = roomGap();
  const xl = [0, ...rects.flatMap(r => [r.left / W, (r.right + g) / W])], xr = [1, ...rects.flatMap(r => [r.right / W, (r.left - g) / W])];
  const yt = [0, ...rects.flatMap(r => [r.top / H, (r.bottom + g) / H])], yb = [(H - 30) / H, 1, ...rects.flatMap(r => [r.bottom / H, (r.top - g) / H])];
  const snap = (v, c, total) => { if(!$('#lmSnap') || !$('#lmSnap').checked) return v; let best = v, d = 10 / total; c.forEach(x => { if(Math.abs(x - v) < d){ d = Math.abs(x - v); best = x; } }); return best; };
  const minW = 60 / W, minH = 40 / H, dx0 = ev => (ev.clientX - sx) / W, dy0 = ev => (ev.clientY - sy) / H;
  const mv = ev => {
    const dx = dx0(ev), dy = dy0(ev);
    if(kind === 'move' && !w.dock){
      let x = Math.max(0, Math.min(1 - o.w, o.x + dx)), y = Math.max(0, Math.min(1 - o.h, o.y + dy));
      const a1 = snap(x, xl, W), a2 = snap(x + o.w, xr, W), b1 = snap(y, yt, H), b2 = snap(y + o.h, yb, H);
      x = a1 !== x ? a1 : a2 !== x + o.w ? a2 - o.w : x; y = b1 !== y ? b1 : b2 !== y + o.h ? b2 - o.h : y;
      w.x = Math.max(0, Math.min(1 - o.w, x)); w.y = Math.max(0, Math.min(1 - o.h, y));
    } else if(kind === 'resize'){
      const m = hh.dataset.h;
      if(m.includes('e')){ const right = snap(Math.min(1, o.x + o.w + dx), xr, W); w.w = Math.max(minW, right - o.x); }
      if(m.includes('w')){ const left = snap(Math.max(0, o.x + dx), xl, W), right = o.x + o.w; w.x = Math.min(left, right - minW); w.w = right - w.x; }
      if(m.includes('s')){ const bottom = snap(Math.min(1, o.y + o.h + dy), yb, H); w.h = Math.max(minH, bottom - o.y); }
      if(m.includes('n')){ const top = snap(Math.max(0, o.y + dy), yt, H), bottom = o.y + o.h; w.y = Math.min(top, bottom - minH); w.h = bottom - w.y; }
      if(m.length === 2 && (w.keep || ev.shiftKey)){   // a corner with "Keep the shape" (or Shift held): the height follows the width
        const ar = (o.w * W) / Math.max(1, o.h * H); let nh = w.w * W / ar / H;
        if(m.includes('n')){ nh = Math.min(nh, o.y + o.h); w.y = o.y + o.h - nh; } else nh = Math.min(nh, 1 - o.y);
        w.h = Math.max(minH, nh); w.w = Math.min(w.w, w.h * H * ar / W); if(m.includes('w')) w.x = o.x + o.w - w.w;
      }
      const tip = $('#lmtip'); if(tip){ tip.hidden = false; tip.textContent = wgName(w) + '  ' + Math.round(w.w * W) + ' × ' + Math.round(w.h * H); tip.style.left = Math.min(innerWidth - 150, ev.clientX + 14) + 'px'; tip.style.top = Math.min(innerHeight - 30, ev.clientY + 14) + 'px'; }
    }
    else if(kind === 'dock'){ w.dw = Math.round(Math.max(140, Math.min(520, W * .3, o.dw + (w.dock === 'right' ? -1 : 1) * (ev.clientX - sx) / zm))); }
    else if(kind === 'stackh'){ w.dh = Math.round(Math.max(100, Math.min(600, H * .5, o.dh + (ev.clientY - sy) / zm))); }
    else if(kind === 'wm'){ w.wm = Math.round(Math.max(9, Math.min(26, o.wm + (ev.clientX - sx) / 4 - (ev.clientY - sy) / 4))); }
    wgRender();
  };
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); const tip = $('#lmtip'); if(tip) tip.hidden = true; wgSave(); wgCfgRender(); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
}, true);
MM.section('look', () => `<div class="lbl" style="margin-top:12px">Widgets</div>
  <p>Extra windows you can put anywhere: a visualizer window to the left of Search, your own videos, and the preset videos. Arrange them in Layout mode: drag, resize, loop, stretch. The videos run at the tempo (BPM) of the song, faster for fast songs and slower for slow ones; you can change or switch that off for each video in Layout mode.</p>
  <div class="fadd"><button class="pill primary sm" data-wgadd="viz">Add visualizer window</button><button class="pill sm" data-wgadd="video">Add video…</button><button class="pill sm" data-wgadd="preset1">Preset 1</button><button class="pill sm" data-wgadd="preset2">Preset 2</button></div>
  ${widgets.map(w => `<div class="frow"><span>${esc(wgName(w))}</span><small>${w.type === 'viz' ? 'visualizer' : WG_PRESET[w.type] ? 'preset' : 'video'}</small><button class="pill sm danger" data-wgdel="${esc(w.id)}" title="Remove">×</button></div>`).join('')}`);
MM.on('init', s => wgLoad(s.widgets));
/* big-cover and vinyl players: the cover is as big as the player is tall (so nothing is cut off and nothing scrolls) */
function fitSkin(){
  const pl = document.querySelector('.player'); if(!pl) return;
  pl.style.setProperty('--skin-cv', Math.max(84, Math.min(132, pl.clientHeight - 62)) + 'px');
}
(function(){
  const pl = document.querySelector('.player'); if(!pl) return;
  let t = 0; const later = () => { clearTimeout(t); t = setTimeout(fitSkin, 40); };
  if(window.ResizeObserver) new ResizeObserver(later).observe(pl);
  window.addEventListener('resize', later);
  const old = setSkin; setSkin = function(v){ old(v); later(); setTimeout(fitSkin, 300); };
  later();
})();

/* ---------- swap windows by dragging: pull a window's title bar onto another window and they trade places ---------- */
// (works any time, not only in layout mode). A column window dropped on another column window swaps the two columns.
// The player dropped on a column window moves under that column.
(function(){
  const KEY = {side:'.side', mid:'.cwin', queue:'.queue', player:'.player'};
  const keyOf = el => el && Object.keys(KEY).find(k => el.matches(KEY[k]));
  let d = null, ghost = null;
  const NAME = {side:'Search', mid:'Home', queue:'Queue', player:'Now Playing'};
  document.addEventListener('pointerdown', e => {
    if(e.button !== 0 || (typeof lmOn !== 'undefined' && lmOn) || layout.free) return;
    const bar = e.target.closest('.wtitle'); if(!bar || e.target.closest('.wbtns')) return;
    const win = bar.parentElement, k = keyOf(win); if(!k || win.parentElement !== document.querySelector('.app')) return;
    d = {k, win, x:e.clientX, y:e.clientY, on:false, over:null};
  });
  document.addEventListener('pointermove', e => {
    if(!d) return;
    if(!d.on){
      if(Math.hypot(e.clientX - d.x, e.clientY - d.y) < 9) return;
      d.on = true; document.documentElement.classList.add('dragwin');
      ghost = document.createElement('div'); ghost.id = 'dragGhost'; ghost.textContent = NAME[d.k]; document.body.appendChild(ghost);
      getSelection().removeAllRanges();
    }
    ghost.style.left = e.clientX + 'px'; ghost.style.top = e.clientY + 'px';
    const el = document.elementFromPoint(e.clientX, e.clientY), over = el && Object.values(KEY).map(s => el.closest(s)).find(Boolean);
    if(over !== d.over){ if(d.over) d.over.classList.remove('dropwin'); d.over = over && over !== d.win ? over : null; if(d.over) d.over.classList.add('dropwin'); }
  });
  const end = () => {
    if(!d) return;
    if(d.on){
      document.documentElement.classList.remove('dragwin'); if(ghost) ghost.remove(); ghost = null;
      if(d.over){
        d.over.classList.remove('dropwin');
        const a = d.k, b = keyOf(d.over), order = layoutOrder();
        if(a !== 'player' && b !== 'player'){ swapColumns(order.indexOf(a), order.indexOf(b)); toast(NAME[a] + ' and ' + NAME[b] + ' swapped places'); }
        else if(a === 'player' && b !== 'player'){ layout.pslot = 'col' + (order.indexOf(b) + 1); applyLayout(); saveLayout(); renderSettings && !$('#setPanel').hidden && renderSettings(); toast('The player is now under ' + NAME[b]); }
      }
      const stop = ev => { ev.stopPropagation(); ev.preventDefault(); };   // the drop is not a click
      document.addEventListener('click', stop, {capture:true, once:true});
      setTimeout(() => document.removeEventListener('click', stop, true), 50);
    }
    d = null;
  };
  document.addEventListener('pointerup', end); document.addEventListener('pointercancel', end);
  // layout mode: say how it works
  if(typeof lmEnter === 'function'){
    const old = lmEnter;
    lmEnter = function(){ old.apply(this, arguments); toast('Layout mode: drag a window by its title bar to move it, pull its edges to resize. Outside layout mode, dragging one title bar onto another swaps them.'); };
  }
})();
