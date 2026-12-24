/* Color Studio add-on: Color mode (a color wheel for every part of the app, presets) and your own photos as free layers. */
document.body.insertAdjacentHTML('beforeend', "<div id=\"ccbar\" hidden>\n  <b>Color mode</b><span id=\"ccChips\"></span>\n  <select id=\"ccPreset\" aria-label=\"Presets\"></select>\n  <button class=\"pill sm\" data-cc=\"save\">Save preset</button>\n  <button class=\"pill sm\" data-cc=\"photos\">Photos\u2026</button>\n  <button class=\"pill sm\" data-cc=\"reset\">Reset colors</button>\n  <button class=\"pill sm primary\" data-cc=\"done\">Done</button>\n  <span class=\"cchint\" id=\"ccHint\"></span>\n</div>\n<div id=\"ccwheel\" hidden>\n  <div class=\"wtitle\"><span id=\"ccwTitle\">Color</span><span class=\"wbtns\"><b data-ccw=\"close\" title=\"Close\">&times;</b></span></div>\n  <div class=\"ccwbody\">\n    <canvas id=\"ccCanvas\" width=\"160\" height=\"160\"></canvas>\n    <input type=\"range\" id=\"ccV\" min=\"0\" max=\"100\" value=\"100\" aria-label=\"Brightness\">\n    <div class=\"ccrow\"><span id=\"ccSw\"></span><input id=\"ccHex\" type=\"text\" maxlength=\"7\" value=\"#ffffff\" aria-label=\"Color code\"><button class=\"pill sm\" data-ccw=\"clear\">Default</button><button class=\"pill sm\" data-ccw=\"orig\" title=\"The logo in its own original colors\" hidden>Original</button></div>\n  </div>\n</div>\n<div id=\"ccimg\" hidden>\n  <div class=\"wtitle\"><span>Photos on layers</span><span class=\"wbtns\"><b data-cci=\"close\" title=\"Close\">&times;</b></span></div>\n  <div class=\"ccimgbody\">\n    <p>Add photos as layers. Drag one on the screen to place it, pull its corner to resize it. Give each an opacity and a color mask. The last one in the list is on top.</p>\n    <button class=\"pill sm primary\" data-cci=\"add\">Add photo\u2026</button><input type=\"file\" id=\"ccFile\" accept=\"image/*\" multiple hidden>\n    <div id=\"ccimgList\"></div>\n  </div>\n</div>");
/* ---------- colour mode: colour any part of the app with a colour wheel ---------- */
const CC_PARTS = [{k:'desk', n:'Desktop'}, {k:'face', n:'Windows'}, {k:'field', n:'Lists & text areas'}, {k:'text', n:'Text'},
  {k:'title', n:'Title bars & highlight'}, {k:'btn', n:'Buttons'}, {k:'task', n:'Taskbar'}, {k:'eq', n:'Equalizer'}, {k:'logo', n:'Logo: MsCH'}, {k:'logo2', n:'Logo: .COM'}];
const CC_SEL = [['task', '#taskbar'], ['title', '.wtitle'], ['logo', '.logo2'],
  ['btn', '.stab,.pill,.jambtn,.arr,.cb,.ib,.menubar button,.icons95 button'],
  ['field', '.center,.sidelist,.qlist,.searchbox input,.banner95,.icons95,.statusbar,.cmid,.bubble'],
  ['face', '.side,.queue,.player,.cwin,.qmid'], ['desk', '.app,body,html']];
const CC_PRESETS = [
  {name:'Ocean', colors:{desk:'#0b3d5c', face:'#cfe6f2', field:'#f4fbff', text:'#0a2a3c', title:'#0b6fa4', btn:'#b9dcee', task:'#0b4f77', eq:'#1fb7d4', jack:'#e6f4fb'}},
  {name:'Sunset', colors:{desk:'#5a1f3d', face:'#f6d9c8', field:'#fff4ec', text:'#3b1a14', title:'#d9534f', btn:'#f2b9a0', task:'#7a2e3f', eq:'#ff9f43', jack:'#ffe9dc'}},
  {name:'Mint', colors:{desk:'#1d4d3f', face:'#d6efe3', field:'#f4fffa', text:'#0f3328', title:'#1f9d62', btn:'#bfe3d1', task:'#226b52', eq:'#2ecc71', jack:'#e8fff3'}},
  {name:'Candy', colors:{desk:'#5b2a86', face:'#fbd5ec', field:'#fff0f8', text:'#4a1048', title:'#ff4fa3', btn:'#f7b2d9', task:'#7b3fb5', eq:'#ffd23f', jack:'#ffe3f3'}},
  {name:'Midnight', colors:{desk:'#05060f', face:'#1b1f33', field:'#0e1120', text:'#dfe6ff', title:'#3b4cca', btn:'#2a3050', task:'#0a0c1a', eq:'#5cc8ff', jack:'#222845'}},
  {name:'Hacker', colors:{desk:'#000000', face:'#0c150c', field:'#020a02', text:'#33ff66', title:'#0a7a2a', btn:'#123012', task:'#000000', eq:'#33ff66', jack:'#0c150c'}},
  {name:'Paper', colors:{desk:'#8c7b64', face:'#efe6d2', field:'#fffaf0', text:'#2d2418', title:'#8a5a2b', btn:'#e2d6bb', task:'#6b5a43', eq:'#b8860b', jack:'#f7efdc'}}
];
let colors = {}, myPresets = [], ccPart = null, ccV = 1, ccPos = {h:0, s:0}, ccHover = null, ccSaveT;
const allPresets = () => [...CC_PRESETS, ...myPresets.map(p => ({...p, mine:true}))];
/* four presets made from YOUR colours: it looks at what is on screen (the colours you chose, or the style's accent), finds the main hue and how
   colourful it is, and builds White and Dark versions that keep it, plus "Not white" and "Not dark" ones in the middle */
function hsl2hex(h, s, l){
  s = Math.max(0, Math.min(1, s)); l = Math.max(0, Math.min(1, l));
  const a = s * Math.min(l, 1 - l), f = n => { const k = (n + h * 12) % 12; return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
  return rgb2hex(f(0) * 255, f(8) * 255, f(4) * 255);
}
function hex2hsl(hex){
  const [r, g, b] = hex2rgb(hex).map(v => v / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  let h = 0, s = 0;
  if(d){ s = d / (1 - Math.abs(2 * l - 1)); h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h /= 6; if(h < 0) h += 1; }
  return [h, s, l];
}
function userAccent(){
  const src = ['title', 'desk', 'task', 'btn', 'face', 'eq'].map(k => colors[k]).filter(Boolean);
  if(!src.length) src.push(defaultOf('title'));
  let x = 0, y = 0, sat = 0, n = 0;
  src.forEach((hex, i) => {
    const [h, s, l] = hex2hsl(hex), w = s * (1 - Math.abs(2 * l - 1)) * (i === 0 ? 2 : 1) + .02;   // strong, mid-light colours count most (the title colour twice)
    x += Math.cos(h * 6.2832) * w; y += Math.sin(h * 6.2832) * w; sat += s * w; n += w;
  });
  let h = Math.atan2(y, x) / 6.2832; if(h < 0) h += 1;
  return {h, s: Math.max(.25, Math.min(.85, n ? sat / n : .5))};
}
function relLum(hex){ const [r, g, b] = hex2rgb(hex).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * r + .7152 * g + .0722 * b; }
const contrast = (a, b) => { const x = relLum(a), y = relLum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
/* every preset also comes as a White and a Dark version: they keep the preset's own colour (hue and strength) and rebuild everything else around it */
function scheme(h, s, dark, eqHex){
  const c = (S, L) => hsl2hex(h, Math.max(0, Math.min(1, S)), L);
  const o = dark ? [c(s * .4, .015), c(s * .25, .055), c(s * .2, .03), 0, c(s, .4), c(s * .25, .1), c(s * .35, .025), c(s, .58)]
                 : [c(s * .6, .3), c(s * .18, .93), c(s * .1, .985), 0, c(s, .42), c(s * .2, .86), c(s * .6, .25), c(s, .5)];
  const ink = (...bgs) => { const d = c(s * .5, .08), l = c(s * .2, .96); return Math.min(...bgs.map(b => contrast(d, b))) >= Math.min(...bgs.map(b => contrast(l, b))) ? d : l; };   // whichever reads better
  return {desk:o[0], face:o[1], field:o[2], text:ink(o[1], o[2], o[5]), title:o[4], btn:o[5], task:o[6], eq:eqHex || o[7], jack:o[1]};
}
/* White / Dark (Settings > Configuration > Brightness): the colours you have now are rebuilt as a light or a dark version, keeping their main colour */
MM.on('brightness', mode => {
  if(scOwns()){ scMode = mode; scApply(); if(!$('#scBox').hidden) scRender(); return; }   // set up with Simpler configuration: that side's own sliders
  if(!colors.title) return;   // no custom colours: the style's own white / dark applies
  /* each brightness remembers its own colours: light > dark > light brings back exactly the colours you had (they are not rebuilt twice) */
  let st = {}; try { st = JSON.parse(localStorage.getItem('mm_cc_modes') || '{}'); } catch(e){}
  const fits = c => (relLum(c.face || c.title) < .2) === (mode === 'dark');   // (a remembered set of the wrong brightness would leave a black style washed out)
  if(fits(colors)) return;   // already of this brightness: nothing to rebuild
  /* the set from before comes back only when the colors on screen are still the ones made from it: anything older is a
     set of ANOTHER color, and must never replace the color you have now */
  const before = {...colors};
  if(st.back && st.back.title && st.made && ccSame(colors, st.made) && fits(st.back)) colors = {...st.back};
  else { const [h, s] = hex2hsl(colors.title); colors = {...scheme(h, Math.max(.3, s), mode === 'dark', colors.eq), ...(colors.logo ? {logo: colors.logo} : {}), ...(colors.logo2 ? {logo2: colors.logo2} : {})}; }
  try { localStorage.setItem('mm_cc_modes', JSON.stringify({made: colors, back: before})); } catch(e){}
  applyColors(); saveColors(); if(typeof renderCcBar === 'function') renderCcBar();
});/* Randomized Freedom: every part gets its own random colour, the text is picked so it can be read, and the mood (light or dark) is a coin toss */
function randomColors(){
  const dark = Math.random() < .5, rnd = (a, b) => a + Math.random() * (b - a), h0 = Math.random();
  const part = (L1, L2, S1 = .25, S2 = .85) => hsl2hex((h0 + (Math.random() < .5 ? 0 : rnd(-.3, .3)) + 1) % 1, rnd(S1, S2), rnd(L1, L2));
  const col = dark ? {desk:part(.01, .08), face:part(.05, .13), field:part(.02, .07), title:part(.3, .5, .4, .9), btn:part(.08, .18), task:part(.02, .08), eq:part(.5, .65, .6, 1)}
                   : {desk:part(.25, .4), face:part(.82, .94), field:part(.94, .99, .1, .5), title:part(.35, .5, .4, .9), btn:part(.75, .88), task:part(.2, .35), eq:part(.4, .55, .6, 1)};
  const d = '#0b0b10', l = '#f6f6fa', pick = (...bgs) => Math.min(...bgs.map(b => contrast(d, b))) >= Math.min(...bgs.map(b => contrast(l, b))) ? d : l;
  return {...col, text:pick(col.face, col.field, col.btn), jack:col.face};
}
function randomizeColors(){ applyPreset({name:'Randomized Freedom', colors:randomColors()}); if(typeof toast === 'function') toast('Randomized Freedom: new colors. Press it again for more.'); }const hex2rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const rgb2hex = (r, g, b) => '#' + [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
const mixHex = (a, b, t) => { const x = hex2rgb(a), y = hex2rgb(b); return rgb2hex(...x.map((v, i) => v + (y[i] - v) * t)); };
function hsv2rgb(h, s, v){ const f = (n, k = (n + h * 6) % 6) => v - v * s * Math.max(Math.min(k, 4 - k, 1), 0); return [f(5) * 255, f(3) * 255, f(1) * 255]; }
function rgb2hsv(r, g, b){
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), d = mx - Math.min(r, g, b); let h = 0;
  if(d){ h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h /= 6; if(h < 0) h += 1; }
  return [h, mx ? d / mx : 0, mx];
}
function cssToHex(v){   // any css colour (also a mix of colours) -> #rrggbb
  const e = document.createElement('i'); e.style.color = v; document.body.appendChild(e);
  const c = getComputedStyle(e).color; e.remove();
  const m = (c.match(/[\d.]+/g) || [0, 0, 0]).map(Number), k = c.startsWith('color(') ? 255 : 1;
  return rgb2hex(m[0] * k, m[1] * k, m[2] * k);
}
function defaultOf(k){
  const v = {desk:'--desk', face:'--face', field:'--field', text:'--ink', title:'--sel', btn:'--face', task:'--face', jack:'--face', logo:'--sel', logo2:'--sel2'}[k];
  const cs = getComputedStyle(document.documentElement), own = k === 'btn' ? cs.getPropertyValue('--btn').trim() : '';
  return v ? cssToHex(own || cs.getPropertyValue(v).trim() || '#c0c0c0') : '#33dd55';
}
/* When is a color painted on top of the style, flat and exact? A part you pick on the wheel: always, in every style.
   A ready set (preset, Simpler configuration): only in styles that would hardly show it by themselves. Windows 95/7 and
   Frutiger Aero follow colors on their own, so there a set keeps their glass and shine. One-click looks are always left to the style. */
const CCM_KEY = 'mm_ccmarks', CC_NATIVE = ['win95', 'win7', 'aero', 'aeros', 'metro', 'solar', 'liner', 'liquid', 'orbit', 'persona', 'desk'];
function ccMarks(){ try { const m = JSON.parse(localStorage.getItem(CCM_KEY) || 'null'); if(m && Array.isArray(m.hand)) return {hand: m.hand, set: !!m.set}; } catch(e){} return {hand: [], set: false}; }
function ccMarksPut(m){ try { localStorage.setItem(CCM_KEY, JSON.stringify(m)); } catch(e){} }
const ccWholeSet = on => ccMarksPut({hand: [], set: on});   // a whole new set of colors replaces what was picked by hand
function ccHandPick(k, on){ const m = ccMarks(); m.hand = m.hand.filter(x => x !== k); if(on) m.hand.push(k); ccMarksPut(m); }
/* the writing never melts into what is behind it: a text colour (yours, or the style's own on a part you coloured) that is too
   close to the windows or the lists keeps its hue and gets darker or lighter until it can be read */
function ccReadable(r){
  if(!colors.text && !colors.face && !colors.field) return;
  if(!colors.text){ r.style.removeProperty('--cc-text'); r.classList.remove('cc-text'); }
  const bgs = [colors.face || defaultOf('face'), colors.field || defaultOf('field')], ink = colors.text || defaultOf('text');
  const worst = c => Math.min(...bgs.map(b => contrast(c, b)));
  if(worst(ink) >= 4) return;
  const [h, s, l] = hex2hsl(ink), up = worst('#ffffff') > worst('#000000');
  let out = up ? '#f8f8fb' : '#0b0b10';
  for(let k = 1; k <= 24; k++){ const c = hsl2hex(h, s, Math.max(0, Math.min(1, l + (up ? .04 : -.04) * k))); if(worst(c) >= 4.5){ out = c; break; } }
  r.style.setProperty('--cc-text', out); r.classList.add('cc-text');
}
function applyColors(){
  const r = document.documentElement, m = ccMarks(), onTop = m.set && !CC_NATIVE.includes(r.dataset.style || 'win95');
  CC_PARTS.forEach(p => {
    /* MsCH Signature draws its shapes from your color itself: a flat paint over them would hide the bevel and the bites,
       and the dark button and text colors of a ready set would not fit its shapes. Only the highlight reaches the rest. */
    const own = r.dataset.style !== 'bite' || ['title', 'eq', 'logo', 'logo2'].includes(p.k);
    const c = colors[p.k]; r.classList.toggle('cc-' + p.k, !!c && own); r.classList.toggle('cch-' + p.k, !!c && r.dataset.style !== 'bite' && (onTop || m.hand.includes(p.k))); r.classList.toggle('cchand-' + p.k, m.hand.includes(p.k));
    if(c) r.style.setProperty('--cc-' + p.k, c); else r.style.removeProperty('--cc-' + p.k);
  });
  /* the writing on a part you colored: your text color, or whichever of dark and light reads better on it */
  ['face', 'field', 'title', 'btn', 'task'].forEach(k => {
    if(colors[k]) r.style.setProperty('--cc-' + k + 'ink', colors.text && contrast(colors.text, colors[k]) >= 3 ? colors.text : (contrast('#101014', colors[k]) >= contrast('#f6f6fa', colors[k]) ? '#101014' : '#f6f6fa'));   // your text color, unless it cannot be read on this part
    else r.style.removeProperty('--cc-' + k + 'ink');
  });
  if(colors.title) r.style.setProperty('--cc-titleink', contrast('#ffffff', colors.title) >= 3 ? '#ffffff' : '#101014');   // writing on your title colour: white while it can be read, dark otherwise
  ccReadable(r);
  H('paintTitle');
  if(colors.title){ r.style.setProperty('--cc-title2', mixHex(colors.title, '#ffffff', .3)); r.style.setProperty('--cc-title3', mixHex(colors.title, '#000000', .25)); }
}
/* the last 8 color sets you used (kept when you stop changing for a few seconds), to switch back to them.
   Kept with your settings (mymusic.json), so they stay after a restart or a cleared cache; going back to one does not reorder the list. */
let ccRecT = 0, ccRecList = null;
const ccSame = (a, b) => { const ka = Object.keys(a || {}).filter(k => a[k]).sort(), kb = Object.keys(b || {}).filter(k => b[k]).sort(); return ka.join() === kb.join() && ka.every(k => String(a[k]).toLowerCase() === String(b[k]).toLowerCase()); };
const ccRecent = () => { if(!ccRecList){ try { ccRecList = JSON.parse(localStorage.getItem('mm_cc_recent') || '[]') || []; } catch(e){ ccRecList = []; } } return ccRecList; };
function ccRecentSave(r){
  ccRecList = r.filter(x => x && typeof x === 'object' && Object.keys(x).length).slice(0, 8);
  try { localStorage.setItem('mm_cc_recent', JSON.stringify(ccRecList)); } catch(e){}
  call('/api/settings', {ccRecent: ccRecList});
}
function ccPushRecent(){
  if(!colors || !Object.values(colors).some(Boolean)) return;
  const r = ccRecent(); if(r.some(x => ccSame(x, colors))) return;   // (already in the list: it keeps its place)
  ccRecentSave([{...colors}, ...r]);
}
function saveColors(fromRecent){
  clearTimeout(ccRecT); if(!fromRecent) ccRecT = setTimeout(ccPushRecent, 3000);
  try { localStorage.setItem('mm_colors', JSON.stringify({colors, myPresets})); } catch(e){}
  clearTimeout(ccSaveT); ccSaveT = setTimeout(() => call('/api/settings', {colors, presets: myPresets, ccMarks: ccMarks()}), 300);
}
function loadColors(c, p){
  let s = null;
  if(!c && !p){ try { s = JSON.parse(localStorage.getItem('mm_colors') || 'null'); } catch(e){} }
  colors = {...(c || (s && s.colors) || {})}; myPresets = p || (s && s.myPresets) || []; applyColors();
}
function applyPreset(p){ ccBlend(cssToHex((p.colors && (p.colors.title || p.colors.desk)) || '#888888'), () => applyPresetNow(p)); }   // (a preset flows in like a picked colour)
function applyPresetNow(p){ colors = {...p.colors};
  if(CC_PRESETS.some(x => x.name === p.name) && p.colors.title && p.colors.face){   // a stock preset follows White / Dark (Settings > Configuration > Brightness)
    const native = relLum(p.colors.face) < .2;
    if(native !== dark()){ const [h, s] = hex2hsl(p.colors.title); colors = {...scheme(h, Math.max(.3, s), dark(), p.colors.eq)}; }
  } ccWholeSet(true); applyColors(); saveColors(); renderCcBar(); if(!$('#setPanel').hidden) renderSettings(); }
function partAt(el, x){ for(const [k, sel] of CC_SEL){ const m = el.closest && el.closest(sel); if(m){ if(k === 'logo' && x != null){ const r = m.getBoundingClientRect(); if(x > r.left + r.width * .58) return {k:'logo2', el:m}; } return {k, el:m}; } } return null; }
/* the logo: it follows the theme color by itself; here it can get its own colors, or the original picture back */
const ccIsLogo = k => k === 'logo' || k === 'logo2';
function ccLogoOrig(on){ if(typeof UI === 'undefined' || !!UI.logoOrig === on) return; UI.logoOrig = on; applyLogo(); saveUI(); }
function ccLogoButtons(){
  const logo = ccIsLogo(ccPart), o = $('#ccwheel [data-ccw="orig"]'), d = $('#ccwheel [data-ccw="clear"]');
  o.hidden = !logo; o.classList.toggle('primary', logo && !!UI.logoOrig); d.textContent = logo ? 'Theme' : 'Default';
  d.title = logo ? 'The logo follows the theme color' : 'The color of the style';
}
function renderCcBar(){
  $('#ccChips').innerHTML = CC_PARTS.map(p => `<button class="ccchip${ccPart === p.k ? ' on' : ''}" data-ccchip="${p.k}"><i style="background:${colors[p.k] || defaultOf(p.k)}"></i>${p.n}</button>`).join('');
  const sel = $('#ccPreset'), keep = sel.value;
  sel.innerHTML = '<option value="">Presets…</option>' + allPresets().map((p, i) => `<option value="${i}">${p.mine ? '★ ' : ''}${esc(p.name)}</option>`).join('');
  sel.value = keep && allPresets()[keep] ? keep : '';
}
function ccEnter(){
  settingsClose(); ccOn = true; ccPart = null;
  document.documentElement.classList.add('colormode'); $('#ccbar').hidden = false; renderCcBar(); ccPlace($('#ccbar'));
  $('#ccHint').textContent = 'Click anything: a color wheel opens, with the looks of other styles under it. Presets are in the list.';
}
function ccExit(){
  ccOn = false; ccPart = null; document.documentElement.classList.remove('colormode');
  $('#ccbar').hidden = true; $('#ccwheel').hidden = true; $('#ccimg').hidden = true; { const q = document.getElementById('ccplay'); if(q) q.hidden = true; } document.documentElement.classList.remove('pledit');
  if(ccHover){ ccHover.el.classList.remove('cc-hover'); ccHover = null; }
  saveColors(); setTab = 'look'; settingsOpen();
}
function ccDraw(){
  const cv = $('#ccCanvas'), g = cv.getContext('2d'), s = cv.width, r = s / 2, img = g.createImageData(s, s);
  for(let y = 0; y < s; y++) for(let x = 0; x < s; x++){
    const dx = x + .5 - r, dy = y + .5 - r, d = Math.hypot(dx, dy), i = (y * s + x) * 4;
    if(d > r) continue;
    const [R, G, B] = hsv2rgb((Math.atan2(dy, dx) / (2 * Math.PI) + 1) % 1, d / r, Math.max(ccV, .86));   // the wheel itself stays bright, or there is nothing to pick from
    img.data[i] = R; img.data[i + 1] = G; img.data[i + 2] = B; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const a = ccPos.h * 2 * Math.PI, px = r + Math.cos(a) * ccPos.s * r, py = r + Math.sin(a) * ccPos.s * r;
  g.lineWidth = 2; g.strokeStyle = '#000'; g.beginPath(); g.arc(px, py, 6, 0, 7); g.stroke();
  g.strokeStyle = '#fff'; g.beginPath(); g.arc(px, py, 7.5, 0, 7); g.stroke();
}
function ccSet(hex, fromInput){
  if(!ccPart) return;
  if(elcActive()){ elcSet(hex); $('#ccSw').style.background = hex; if(!fromInput) $('#ccHex').value = hex; return; }
  if(ccIsLogo(ccPart)){ ccLogoOrig(false); ccLogoButtons(); }
  colors[ccPart] = hex; ccHandPick(ccPart, true); applyColors(); saveColors(); $('#ccSw').style.background = hex;
  if(!fromInput) $('#ccHex').value = hex; renderCcBar();
}
function ccFromWheel(){ const [r, g, b] = hsv2rgb(ccPos.h, ccPos.s, ccV); ccSet(rgb2hex(r, g, b)); }
function ccLoadPart(){
  const hex = (elcActive() && elcGet()) || colors[ccPart] || defaultOf(ccPart), [r, g, b] = hex2rgb(hex), [h, s, v] = rgb2hsv(r, g, b);
  ccPos = {h, s}; ccV = v; $('#ccV').value = Math.round(v * 100); $('#ccHex').value = hex; $('#ccSw').style.background = hex; ccDraw();
}
function openWheel(part, x, y, thing){
  elPanel(thing !== undefined ? thing : EL_CHIP[part] ? {...EL_CHIP[part], s: '', group: ''} : null);
  ccPart = part; $('#ccwTitle').textContent = 'Color: ' + CC_PARTS.find(p => p.k === part).n; ccLoadPart();
  ccLogoButtons(); const w = $('#ccwheel'); w.hidden = false;
  if(!ccPlace(w)){   // never dragged: it opens beside what was clicked
    w.style.left = Math.max(8, Math.min(x + 14, innerWidth - w.offsetWidth - 8)) + 'px';
    w.style.top = Math.max(50, Math.min(y + 10, innerHeight - w.offsetHeight - 40)) + 'px';
  }
  renderCcBar();
}
/* the Color mode bar, the color wheel and the Photos window: drag them anywhere, they stay there (double-click the title: back) */
const CCW_KEY = 'mm_ccwin';
const ccWins = () => { try { return JSON.parse(localStorage.getItem(CCW_KEY) || '{}') || {}; } catch(e){ return {}; } };
const ccZoom = () => parseFloat(document.documentElement.style.zoom) || 1;
function ccPut(b, x, y){
  const z = ccZoom(), W = innerWidth / z, H = innerHeight / z;
  b.style.transform = 'none'; b.style.right = 'auto';
  b.style.left = Math.max(0, Math.min(W - b.offsetWidth, x)) + 'px'; b.style.top = Math.max(0, Math.min(H - 40, y)) + 'px';
}
function ccPlace(b){ const p = ccWins()[b.id]; if(!p || b.hidden) return false; ccPut(b, p[0], p[1]); return true; }
function ccKeep(id, p){ const o = ccWins(); if(p) o[id] = p; else delete o[id]; try { localStorage.setItem(CCW_KEY, JSON.stringify(o)); } catch(e){} }
const ccGrip = (b, t) => !t.closest('button,select,input,canvas,.wbtns') && (b.id === 'ccbar' ? (t === b || !!t.closest('#ccbar>b,#ccHint')) : !!t.closest('.wtitle'));
['ccbar', 'ccwheel', 'ccimg'].forEach(id => {
  const b = document.getElementById(id);
  b.addEventListener('pointerdown', e => {
    if(e.button || !ccGrip(b, e.target)) return;
    e.preventDefault();
    const z = ccZoom(), r = b.getBoundingClientRect(), sx = e.clientX, sy = e.clientY, ox = r.left / z, oy = r.top / z; let moved = false;
    const mv = ev => { if(!moved && Math.hypot(ev.clientX - sx, ev.clientY - sy) < 3) return; moved = true; ccPut(b, ox + (ev.clientX - sx) / z, oy + (ev.clientY - sy) / z); };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); if(moved) ccKeep(id, [b.offsetLeft, b.offsetTop]); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  });
  b.addEventListener('dblclick', e => { if(ccGrip(b, e.target)){ ccKeep(id, null); b.style.left = b.style.top = b.style.right = b.style.transform = ''; } });
});
addEventListener('resize', () => ['ccbar', 'ccwheel', 'ccimg'].forEach(id => ccPlace(document.getElementById(id))));
// while colour mode is on, clicks colour things instead of doing what they normally do
document.addEventListener('click', e => {
  if(!ccOn || e.target.closest('#ccbar, #ccwheel, #ccimg, #ccplay, .pl')) return;
  e.preventDefault(); e.stopPropagation();
  const p = partAt(e.target, e.clientX); if(p) openWheel(p.k, e.clientX, e.clientY, thingAt(e.target));
}, true);
document.addEventListener('pointerdown', e => { if(ccOn && !e.target.closest('#ccbar, #ccwheel, #ccimg, #ccplay, .pl')) e.stopPropagation(); }, true);
document.addEventListener('mousemove', e => {
  if(!ccOn) return;
  let p = e.target.closest('#ccbar, #ccwheel, #ccimg, #ccplay, .pl') ? null : partAt(e.target, e.clientX);
  const th = p ? thingAt(e.target) : null; if(th) p = {k: p.k, el: th.el, th: th.k};
  if((p && ccHover && p.el === ccHover.el && p.k === ccHover.k) || (!p && !ccHover)) return;
  if(ccHover) ccHover.el.classList.remove('cc-hover');
  ccHover = p; if(p) p.el.classList.add('cc-hover');
  $('#ccHint').textContent = p ? (p.th ? EL_KINDS[p.th] + ': click to color it or give it the look of another style' : 'Click to color: ' + CC_PARTS.find(q => q.k === p.k).n) : 'Click anything on the screen to color it, or pick a part above.';
});
const ccWheelPick = e => {
  if(e.type === 'pointermove' && !e.buttons) return;
  const cv = $('#ccCanvas'), b = cv.getBoundingClientRect(), r = b.width / 2, dx = e.clientX - b.left - r, dy = e.clientY - b.top - r;
  ccPos = {h: (Math.atan2(dy, dx) / (2 * Math.PI) + 1) % 1, s: Math.min(1, Math.hypot(dx, dy) / r)};
  if(e.type === 'pointerdown' && ccV < .4){ ccV = ccPart === 'text' ? .95 : .62; $('#ccV').value = Math.round(ccV * 100); }   // a near black part: the color you point at must show
  ccDraw(); ccFromWheel();
};
$('#ccCanvas').addEventListener('pointerdown', e => { try { e.currentTarget.setPointerCapture(e.pointerId); } catch(err){} ccWheelPick(e); });
$('#ccCanvas').addEventListener('pointermove', ccWheelPick);
$('#ccV').addEventListener('input', e => { ccV = e.target.value / 100; ccDraw(); ccFromWheel(); });
$('#ccHex').addEventListener('input', e => {
  let v = e.target.value.trim(); if(v[0] !== '#') v = '#' + v;
  if(/^#[0-9a-f]{6}$/i.test(v)){ ccSet(v.toLowerCase(), true); const [r, g, b] = hex2rgb(v), [h, s, vv] = rgb2hsv(r, g, b); ccPos = {h, s}; ccV = vv; $('#ccV').value = Math.round(vv * 100); ccDraw(); }
});
$('#ccwheel').addEventListener('click', e => {
  const b = e.target.closest('[data-ccw]'); if(!b) return;
  if(b.dataset.ccw === 'close') $('#ccwheel').hidden = true;
  else if(b.dataset.ccw === 'clear' && elcActive()){ try { localStorage.setItem(ELC_KEY, JSON.stringify(elcLoad().filter(x => x.s !== elNow.s))); } catch(err){} elcPut(); ccLoadPart(); }
  else if(b.dataset.ccw === 'clear'){ if(ccIsLogo(ccPart)) ccLogoOrig(false); delete colors[ccPart]; ccHandPick(ccPart, false); applyColors(); saveColors(); ccLoadPart(); renderCcBar(); ccLogoButtons(); }
  else if(b.dataset.ccw === 'orig'){ delete colors.logo; delete colors.logo2; ccHandPick('logo', false); ccHandPick('logo2', false); ccLogoOrig(true); applyColors(); saveColors(); ccLoadPart(); renderCcBar(); ccLogoButtons(); }
});
$('#ccbar').addEventListener('click', e => {
  const chip = e.target.closest('[data-ccchip]');
  if(chip){ const r = chip.getBoundingClientRect(); openWheel(chip.dataset.ccchip, r.left, r.bottom); return; }
  const b = e.target.closest('[data-cc]'); if(!b) return;
  if(b.dataset.cc === 'done') ccExit();
  else if(b.dataset.cc === 'reset'){ colors = {}; ccWholeSet(false); ccLogoOrig(false); applyColors(); saveColors(); renderCcBar(); if(ccPart){ ccLoadPart(); ccLogoButtons(); } }
  else if(b.dataset.cc === 'save') savePreset();
  else if(b.dataset.cc === 'photos'){ const p = $('#ccimg'); p.hidden = !p.hidden; ccPlace(p); document.documentElement.classList.toggle('pledit', !p.hidden); if(!p.hidden) renderLayerPanel(); }
});
$('#ccPreset').addEventListener('change', e => { const p = allPresets()[e.target.value]; if(p){ applyPreset(p); if(ccPart) ccLoadPart(); } });
function savePreset(){
  const name = (prompt('Name your color preset:') || '').trim().slice(0, 24); if(!name) return;
  myPresets = [...myPresets.filter(p => p.name !== name), {name, colors:{...colors}}].slice(-20);
  saveColors(); renderCcBar(); if(!$('#setPanel').hidden) renderSettings(); toast('Preset “' + name + '” saved');
}

/* ---------- photo layers (Color mode): your own pictures, placed anywhere, each with an opacity and a color mask ---------- */
// Every photo is its own layer: drag it, pull its corner to resize it, set its opacity, tint it with a color mask,
// and choose whether it sits behind the windows or on top of them. Positions are fractions of the window, so they scale with it.
let layers = [], layerBake = {}, layerSaveT, layerSel = null;
function loadLayers(l){ layers = Array.isArray(l) ? l.filter(x => x && typeof x.x === 'number') : []; paintLayers(); }
function saveLayers(){
  paintLayers(); clearTimeout(layerSaveT); layerSaveT = setTimeout(() => call('/api/settings', {layers}), 500);
}
function layerUrl(l){   // the photo with its color mask baked in (cached); the mask keeps the photo's own shape
  if(!l.mask || !l.ms) return Promise.resolve(l.src);
  const k = l.id + ':' + l.mask + ':' + l.ms + ':' + l.src.length;
  if(layerBake[k]) return Promise.resolve(layerBake[k]);
  return new Promise(res => {
    const im = new Image();
    im.onload = () => {
      const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
      const g = c.getContext('2d'); g.drawImage(im, 0, 0);
      g.globalCompositeOperation = 'source-atop'; g.globalAlpha = l.ms / 100; g.fillStyle = l.mask; g.fillRect(0, 0, c.width, c.height);
      res(layerBake[k] = c.toDataURL('image/png'));
    };
    im.onerror = () => res(l.src); im.src = l.src;
  });
}
function layerBox(side){
  let b = document.getElementById('plyr' + side);
  if(!b){ b = document.createElement('div'); b.id = 'plyr' + side; b.className = 'plbox'; document.body.insertBefore(b, document.body.firstChild); }
  return b;
}
async function paintLayers(){
  if(typeof MINI !== 'undefined' && MINI) return;
  const boxes = {Back: layerBox('Back'), Front: layerBox('Front')};
  const seen = new Set();
  for(const l of layers){
    seen.add(l.id);
    const box = boxes[l.z === 'back' ? 'Back' : 'Front'];
    let el = document.querySelector('.pl[data-id="' + l.id + '"]');
    if(!el){
      el = document.createElement('div'); el.className = 'pl'; el.dataset.id = l.id;
      el.innerHTML = '<img alt="" draggable="false"><i class="plh" title="Drag to resize"></i>';
    }
    box.appendChild(el);   // keeps the list order = stacking order
    el.style.left = (l.x * 100) + '%'; el.style.top = (l.y * 100) + '%'; el.style.width = (l.w * 100) + '%'; el.style.opacity = l.op / 100;
    el.classList.toggle('sel', l.id === layerSel);
    const im = el.firstChild, u = await layerUrl(l); if(im.getAttribute('src') !== u) im.src = u;
  }
  document.querySelectorAll('.pl').forEach(el => { if(!seen.has(el.dataset.id)) el.remove(); });
}
function layerImport(file){
  if(!file || !/^image\//.test(file.type)) return;
  if(layers.length >= 8){ toast('Up to 8 photos. Remove one first.'); return; }
  const rd = new FileReader();
  rd.onload = () => {
    const im = new Image();
    im.onload = () => {
      const png = /png|gif|webp/.test(file.type);
      let k = Math.min(1, 1280 / Math.max(im.naturalWidth, im.naturalHeight)), src = '';
      for(let i = 0; i < 5; i++){
        const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(im.naturalWidth * k)); c.height = Math.max(1, Math.round(im.naturalHeight * k));
        c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
        src = png ? c.toDataURL('image/png') : c.toDataURL('image/jpeg', .82);
        if(src.length < 1300000) break; k *= .7;
      }
      if(src.length >= 1300000){ toast('That photo is too big'); return; }
      const n = layers.length, id = Math.random().toString(36).slice(2, 10);
      layers.push({id, x:.25 + n * .03, y:.2 + n * .03, w:.3, op:100, mask:'#ff4fa3', ms:0, z:'front', src});
      layerSel = id; saveLayers(); renderLayerPanel();
    };
    im.onerror = () => toast('Could not read that picture'); im.src = rd.result;
  };
  rd.readAsDataURL(file);
}
function renderLayerPanel(){
  $('#ccimgList').innerHTML = layers.length ? layers.map((l, i) => `<div class="lyr${l.id === layerSel ? ' on' : ''}" data-i="${i}">
    <img src="${esc(l.src)}" alt=""><div class="lyr-c">
      <label>Opacity <input type="range" min="5" max="100" value="${l.op}" data-lo></label>
      <label>Color mask <input type="color" value="${l.mask || '#ff4fa3'}" data-lm><input type="range" min="0" max="100" value="${l.ms || 0}" data-ls title="Mask strength"></label>
      <select data-lz><option value="front"${l.z !== 'back' ? ' selected' : ''}>On top of the windows</option><option value="back"${l.z === 'back' ? ' selected' : ''}>Behind the windows</option></select></div>
    <div class="lyr-b"><button class="pill sm" data-ly="up" title="Bring forward">▲</button><button class="pill sm" data-ly="down" title="Send back">▼</button><button class="pill sm danger" data-ly="del" title="Remove">×</button></div></div>`).join('')
    : '<p>No photos yet. Add one, then drag it on the screen and pull its corner to resize.</p>';
}
$('#ccimg').addEventListener('click', e => {
  if(e.target.closest('[data-cci="close"]')){ $('#ccimg').hidden = true; document.documentElement.classList.remove('pledit'); return; }
  if(e.target.closest('[data-cci="add"]')){ $('#ccFile').click(); return; }
  const row = e.target.closest('.lyr'); if(!row) return;
  const b = e.target.closest('[data-ly]');
  if(!b){ if(e.target.closest('input, select')) return; layerSel = layers[+row.dataset.i].id; paintLayers(); renderLayerPanel(); return; }
  const i = +row.dataset.i;
  if(b.dataset.ly === 'del') layers.splice(i, 1);
  else { const j = b.dataset.ly === 'up' ? i + 1 : i - 1; if(j < 0 || j >= layers.length) return; [layers[i], layers[j]] = [layers[j], layers[i]]; }
  saveLayers(); renderLayerPanel();
});
$('#ccimg').addEventListener('input', e => {
  const row = e.target.closest('.lyr'); if(!row) return; const l = layers[+row.dataset.i]; if(!l) return;
  if(e.target.hasAttribute('data-lo')) l.op = +e.target.value;
  else if(e.target.hasAttribute('data-lm')){ l.mask = e.target.value; if(!l.ms){ l.ms = 60; row.querySelector('[data-ls]').value = 60; } }
  else if(e.target.hasAttribute('data-ls')) l.ms = +e.target.value;
  else if(e.target.hasAttribute('data-lz')) l.z = e.target.value;
  saveLayers();
});
$('#ccFile').addEventListener('change', e => { [...e.target.files].forEach(layerImport); e.target.value = ''; });
// drag a photo to move it, pull its corner to resize it (only while the Photos panel is open)
document.addEventListener('pointerdown', e => {
  const el = e.target.closest('.pl'); if(!el || !document.documentElement.classList.contains('pledit')) return;
  const l = layers.find(x => x.id === el.dataset.id); if(!l) return;
  e.preventDefault(); e.stopPropagation();
  layerSel = l.id; document.querySelectorAll('.pl').forEach(p => p.classList.toggle('sel', p === el)); renderLayerPanel();
  const W = innerWidth, H = innerHeight, sx = e.clientX, sy = e.clientY, ox = l.x, oy = l.y, ow = l.w, resize = !!e.target.closest('.plh');
  const mv = ev => {
    if(resize) l.w = Math.max(.03, Math.min(1.5, ow + (ev.clientX - sx) / W));
    else { l.x = ox + (ev.clientX - sx) / W; l.y = oy + (ev.clientY - sy) / H; }
    el.style.left = (l.x * 100) + '%'; el.style.top = (l.y * 100) + '%'; el.style.width = (l.w * 100) + '%';
  };
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); saveLayers(); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
}, true);
new MutationObserver(() => { applyColors(); if(typeof elPut === 'function') try { elPut(); } catch(e){} }).observe(document.documentElement, {attributes: true, attributeFilter: ['data-style', 'data-theme']});
MM.section('lookpresets', () => {
  const sw = p => ['title', 'face', 'field', 'task'].map(k => `<i style="background:${p.colors[k] || '#888'}"></i>`).join('');
  return `      <div class="lbl" style="margin-top:8px">Your own colors</div>
      <p>Color mode colors any part you click, with a color wheel, and dresses it in the look of another style. Simpler configuration takes one color and sliders: how much of it goes into the background, the windows, the buttons and more.</p>
      <div class="fadd"><button class="pill primary sm" data-set="ccwheel" title="A colour wheel opens right here: the whole app flows into the colour you pick">Colour wheel…</button><button class="pill primary sm" data-set="colormode">Color mode…</button><button class="pill primary sm" data-set="simplecolor">Simpler configuration…</button><button class="pill sm" data-set="resetcolors">Reset colors</button><button class="pill sm" data-set="savepreset">Save as preset</button></div>
      ${(() => { const r = ccRecent(); return r.length ? `<div class="lbl" style="margin-top:12px">Recent colors</div>
        <div class="opts">${r.map((p, i) => `<button class="pill sm${ccSame(p, colors) ? ' primary' : ''}" data-set="recent" data-i="${i}" title="Go back to these colors"><span class="ccrec">${sw({colors: p})}</span>${i === 0 ? 'Latest' : '#' + (i + 1)}</button>`).join('')}
        <button class="pill sm" data-set="recentclear" title="Forget the recent colors">Clear</button></div>` : ''; })()}`;
});
$('#setPanel').addEventListener('click', e => { const b = e.target.closest('[data-set]'); if(!b) return; if(false){}
  else if(b.dataset.set === 'colormode') ccEnter();
  else if(b.dataset.set === 'resetcolors'){ colors = {}; ccWholeSet(false); ccLogoOrig(false); applyColors(); saveColors(); renderSettings(); }
  else if(b.dataset.set === 'savepreset') savePreset();
  else if(b.dataset.set === 'recent'){ const p = ccRecent()[+b.dataset.i]; if(p) ccBlend(cssToHex(p.title || p.desk || '#888888'), () => { colors = {...p}; ccWholeSet(true); try { localStorage.removeItem('mm_cc_modes'); } catch(e){} applyColors(); saveColors(true); renderCcBar(); renderSettings(); }); }
  else if(b.dataset.set === 'recentclear'){ ccRecentSave([]); renderSettings(); }
  else if(b.dataset.set === 'preset'){ const p = allPresets()[+b.dataset.i]; if(p) applyPreset(p); }
  else if(b.dataset.set === 'delpreset'){ const p = allPresets()[+b.dataset.i]; if(p){ myPresets = myPresets.filter(x => x.name !== p.name); saveColors(); renderSettings(); } }
});
MM.on('init', s => { if(s.ccMarks && Array.isArray(s.ccMarks.hand)) ccMarksPut(s.ccMarks); loadColors(s.colors, s.presets); loadLayers(s.layers); if(Array.isArray(s.ccRecent) && s.ccRecent.length) ccRecList = s.ccRecent; });

/* ---------- Simpler configuration: one colour and a few percentages build every colour of the app (white and black remember their own) ---------- */
const SC_KEY = 'mm_simple';
const SC_DEF = {desk: 30, face: 25, field: 18, btn: 30, task: 22, text: 8, bright: 0, sat: 100, title: 40, eq: 58, lift: 40};
const SC_SHAPE = {round: -1, edge: 0, glow: 0};
const SC_ROWS = [['How much of your colour', [['desk', 'Desktop (background)'], ['face', 'Windows'], ['field', 'Lists & text areas'], ['btn', 'Buttons'], ['task', 'Taskbar'], ['text', 'Text']]],
  ['Light and strength', [['bright', 'Darker / lighter', -50, 50], ['sat', 'Colour strength', 0, 160], ['lift', 'Buttons stand out'], ['title', 'Title bars brightness', 12, 75], ['eq', 'Equalizer brightness', 25, 85]]],
  ['Shape', [['round', 'Corners of windows and lists (-1 = the style\'s own; Frutiger buttons stay round)', -1, 24, ' px'], ['edge', 'Edge line in your colour'], ['glow', 'Glow around windows']]]];
const SC_SETS = {'Nearly black': {desk: 8, face: 8, field: 5, btn: 12, task: 6, text: 0}, 'Hint of colour': SC_DEF, 'Deep colour': {desk: 85, face: 60, field: 45, btn: 55, task: 70, text: 14, bright: 4, sat: 105},
  'All in': {desk: 100, face: 100, field: 85, btn: 90, task: 100, text: 25, bright: 8, sat: 125, lift: 55}};
let scMode = 'dark';
const scLoad = () => { try { return JSON.parse(localStorage.getItem(SC_KEY) || '{}') || {}; } catch(e){ return {}; } };
const scStore = o => { try { localStorage.setItem(SC_KEY, JSON.stringify(o)); } catch(e){} };
const scCfg = (mode = scMode) => ({...SC_DEF, ...(scLoad()[mode] || {})});
const scShape = () => ({...SC_SHAPE, ...(scLoad().shape || {})});
const scColor = () => scLoad().color || colors.title || defaultOf('title');
function scBuild(hex, c, isDark){
  const [h, s0, l0] = hex2hsl(hex), s = Math.min(1, s0 * c.sat / 100), b = c.bright / 100 * (isDark ? .3 : .24) + (l0 - .5) * (isDark ? .22 : .18);   // (the lightness you picked counts too)
  const part = (k, plain, full, extra = 0) => { const t = c[k] / 100; return hsl2hex(h, Math.min(1, s * Math.min(1, t * 1.25)), Math.max(0, Math.min(1, plain + (full - plain) * t + b + extra))); };
  const lift = (c.lift - 40) / 100 * (isDark ? .22 : -.22);
  const o = isDark ? {desk: part('desk', .025, .2), face: part('face', .065, .18), field: part('field', .035, .12), btn: part('btn', .115, .25, lift), task: part('task', .035, .17)}
                   : {desk: part('desk', .66, .5), face: part('face', .92, .8), field: part('field', .985, .9), btn: part('btn', .85, .68, lift), task: part('task', .8, .42)};
  const t = c.text / 100;
  o.text = hsl2hex(h, s * Math.min(1, t * 2), isDark ? .95 - t * .22 : .08 + t * .2);
  if(Math.min(contrast(o.text, o.face), contrast(o.text, o.btn)) < 3.2) o.text = contrast('#f6f6fa', o.face) > contrast('#0b0b10', o.face) ? '#f6f6fa' : '#0b0b10';   // it must stay readable
  o.title = c.exact ? hex : hsl2hex(h, s, c.title / 100);   // (the colour wheel gives exactly the colour you picked) o.eq = hsl2hex(h, Math.min(1, s * 1.15), c.eq / 100); o.jack = o.face;
  return o;
}
function scPaintShape(){
  const c = scShape(), col = scLoad().color || 'var(--sel)', W = 'html:not(#x):not(#y):not(#z) :is(.side,.queue,.player,.cwin,.wgt,#taskbar)';
  let el = document.getElementById('scStyle'); if(!el){ el = document.createElement('style'); el.id = 'scStyle'; document.head.appendChild(el); }
  /* corners reach windows, rows, lists and fields; buttons only in styles whose buttons are not round by design (Frutiger Aero and Metro keep round buttons, owner) */
  const RB = ':not([data-style=aero]):not([data-style=aeros]):not([data-style=metro]):not([data-style=orbit])';
  el.textContent = (c.round >= 0 ? `${W},html:not(#x):not(#y):not(#z) :is(.row,.tile .cov,.wtitle,.sidelist,.qlist,input[type=text],input[type=search],.searchbox input){border-radius:${c.round}px!important}`
    + `html${RB}:not(#x):not(#y):not(#z) :is(.pill,.stab,.jambtn,.cb,.ib):not(.xl):not(#play){border-radius:${c.round}px!important}` : '')
    + (c.edge > 0 ? `${W}{outline:${(1 + c.edge / 60).toFixed(1)}px solid color-mix(in srgb,${col} ${c.edge}%,transparent)!important;outline-offset:-1px}` : '')
    + (c.glow > 0 ? `${W}{box-shadow:0 0 ${Math.round(c.glow / 3)}px color-mix(in srgb,${col} ${c.glow}%,transparent)!important}` : '');
}
let scExact = false;
function scApply(){
  const built = scBuild(scColor(), {...scCfg(), exact: scExact}, scMode === 'dark');
  colors = {...built, ...(colors.logo ? {logo: colors.logo} : {}), ...(colors.logo2 ? {logo2: colors.logo2} : {})};
  scStore({...scLoad(), color: scColor(), sig: JSON.stringify(built)});
  ccWholeSet(true); applyColors(); saveColors(); scPaintShape();
}
const scOwns = () => { const g = scLoad().sig; if(!g) return false; try { const o = JSON.parse(g); return Object.keys(o).every(k => String(colors[k]).toLowerCase() === o[k]); } catch(e){ return false; } };
function scRender(){
  const box = $('#scBox'), c = {...scCfg(), ...scShape()}, keep = box.querySelector('.scbody') ? box.querySelector('.scbody').scrollTop : 0;
  box.innerHTML = `<div class="wtitle"><span>Simpler configuration (${scMode === 'dark' ? 'black' : 'white'})</span><span class="wbtns"><b data-sc="done" title="Close">&times;</b></span></div>
    <div class="scbody">
      <label class="screw"><span>Your colour</span><input type="color" data-sccolor value="${cssToHex(scColor())}"><b></b></label>
      <div class="opts">${Object.keys(SC_SETS).map(n => `<button class="pill sm" data-scset="${n}">${n}</button>`).join('')}</div>
      ${SC_ROWS.map(([head, rows]) => `<div class="lbl">${head}</div>` + rows.map(([k, n, lo = 0, hi = 100, u = '%']) => `<label class="screw"><span>${n}</span><input type="range" min="${lo}" max="${hi}" value="${c[k]}" data-sck="${k}" data-u="${u}"><b>${c[k]}${u}</b></label>`).join('')).join('')}
    </div>
    <div class="scfoot"><button class="pill sm" data-sc="mode">${scMode === 'dark' ? 'Set up white' : 'Set up black'}</button><button class="pill sm" data-sc="reset">Reset</button><button class="pill sm primary" data-sc="done">Done</button></div>`;
  box.querySelector('.scbody').scrollTop = keep;
}
function scSetMode(m){ if(dark() !== (m === 'dark')) saveLook(undefined, m); }
let scFromSettings = false;
function scOpen(){
  scFromSettings = !!($('#setPanel') && !$('#setPanel').hidden);
  if(ccOn) ccExit(); settingsClose();
  scMode = dark() ? 'dark' : 'light';
  if(!scOwns()) scStore({...scLoad(), color: cssToHex(colors.title || defaultOf('title')), sig: ''});   // start from the colour you have now
  scRender(); $('#scBox').hidden = false; scPlace(scLoad().pos);
}
function scClose(){ $('#scBox').hidden = true; if(scFromSettings){ setTab = 'look'; settingsOpen(); } }
document.body.insertAdjacentHTML('beforeend', '<div id="scBox" hidden></div>');
$('#ccbar [data-cc="save"]').insertAdjacentHTML('beforebegin', '<button class="pill sm" data-cc="simple">Simpler configuration</button>');
$('#ccbar').addEventListener('click', e => { if(e.target.closest('[data-cc="simple"]')){ scFromSettings = false; scOpen(); scFromSettings = true; } });
$('#scBox').addEventListener('input', e => {
  const t = e.target;
  if(t.matches('[data-sccolor]')){ scStore({...scLoad(), color: t.value}); scApply(); return; }
  const k = t.dataset.sck; if(!k) return;
  const o = scLoad(); t.nextElementSibling.textContent = t.value + t.dataset.u;
  if(k in SC_SHAPE){ o.shape = {...scShape(), [k]: +t.value}; scStore(o); scPaintShape(); }
  else { o[scMode] = {...scCfg(), [k]: +t.value}; scStore(o); scApply(); }
});
$('#scBox').addEventListener('click', e => {
  const p = e.target.closest('[data-scset]');
  if(p){ const o = scLoad(); o[scMode] = {...SC_DEF, ...SC_SETS[p.dataset.scset]}; scStore(o); scApply(); scRender(); return; }
  const b = e.target.closest('[data-sc]'); if(!b) return;
  if(b.dataset.sc === 'done') scClose();
  else if(b.dataset.sc === 'reset'){ scStore({}); colors = {}; ccWholeSet(false); try { localStorage.removeItem('mm_cc_modes'); } catch(e){} applyColors(); saveColors(); scPaintShape(); scStore({color: cssToHex(defaultOf('title'))}); scRender(); }
  else if(b.dataset.sc === 'mode'){ const m = scMode === 'dark' ? 'light' : 'dark'; scMode = m; scSetMode(m); scApply(); scRender(); }
});
$('#setPanel').addEventListener('click', e => { if(e.target.closest('[data-set="simplecolor"]')) scOpen(); });
scPaintShape();
function scPlace(pos){   // kept inside the screen, wherever it was dragged
  const b = $('#scBox'); if(!pos){ b.style.left = b.style.top = b.style.right = ''; return; }
  const z = parseFloat(document.documentElement.style.zoom) || 1, W = innerWidth / z, H = innerHeight / z;
  b.style.right = 'auto'; b.style.left = Math.max(0, Math.min(W - b.offsetWidth, pos[0])) + 'px'; b.style.top = Math.max(0, Math.min(H - 44, pos[1])) + 'px';
}
$('#scBox').addEventListener('pointerdown', e => {
  if(e.button || !e.target.closest('.wtitle') || e.target.closest('.wbtns')) return;
  e.preventDefault();
  const b = $('#scBox'), z = parseFloat(document.documentElement.style.zoom) || 1, sx = e.clientX, sy = e.clientY, ox = b.offsetLeft, oy = b.offsetTop; let at = null;
  const mv = ev => { at = [ox + (ev.clientX - sx) / z, oy + (ev.clientY - sy) / z]; scPlace(at); };
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); if(at) scStore({...scLoad(), pos: [b.offsetLeft, b.offsetTop]}); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up); addEventListener('pointercancel', up);
});
$('#scBox').addEventListener('dblclick', e => { if(e.target.closest('.wtitle')){ const o = scLoad(); delete o.pos; scStore(o); scPlace(); } });
addEventListener('resize', () => { if(!$('#scBox').hidden) scPlace(scLoad().pos); });

/* ---------- the button surfaces of every style ---------- */
const BT_B = 'var(--cc-btn,var(--face))', BT_LIT = p => `color-mix(in srgb,${BT_B},#fff ${p}%)`, BT_DIM = p => `color-mix(in srgb,${BT_B},#000 ${p}%)`;
const BT_SEL = p => `color-mix(in srgb,var(--sel) ${p}%,transparent)`;
const BT_LOOKS = {
  win95: {n: 'Windows 95', r: '0', bg: BT_B, sh: `inset -1px -1px ${BT_DIM(80)},inset 1px 1px ${BT_LIT(75)},inset -2px -2px ${BT_DIM(42)},inset 2px 2px ${BT_LIT(30)}`,
    down: `inset 1px 1px ${BT_DIM(80)},inset -1px -1px ${BT_LIT(75)},inset 2px 2px ${BT_DIM(42)}`, on: 'var(--sel)'},
  win7: {n: 'Windows 7', r: '4px', bg: `linear-gradient(${BT_LIT(30)},${BT_LIT(8)} 48%,${BT_DIM(8)} 50%,${BT_DIM(2)})`, sh: `inset 0 0 0 1px color-mix(in srgb,var(--ink) 28%,transparent),inset 0 0 0 2px ${BT_LIT(35)},0 1px 2px rgba(0,0,0,.25)`,
    hover: `inset 0 0 0 1px var(--sel),inset 0 0 10px ${BT_SEL(55)}`, on: `linear-gradient(color-mix(in srgb,var(--sel),#fff 35%),var(--sel) 50%,color-mix(in srgb,var(--sel),#000 18%))`},
  glossy: {n: 'Glossy Aero', r: '999px', bg: `linear-gradient(rgba(255,255,255,.5),rgba(255,255,255,.14) 48%,rgba(255,255,255,0) 50%,rgba(255,255,255,.2)),linear-gradient(color-mix(in srgb,${BT_B},var(--sel) 38%),color-mix(in srgb,${BT_B},var(--sel) 58%))`,
    sh: `inset 0 1px 0 rgba(255,255,255,.75),inset 0 -3px 7px rgba(255,255,255,.22),0 0 0 1px color-mix(in srgb,var(--sel),#000 25%),0 3px 8px rgba(0,0,0,.3)`, hover: `inset 0 1px 0 rgba(255,255,255,.9),0 0 0 1px var(--sel),0 0 14px ${BT_SEL(75)}`,
    on: `linear-gradient(rgba(255,255,255,.55),rgba(255,255,255,.12) 48%,rgba(255,255,255,0) 50%,rgba(255,255,255,.28)),linear-gradient(var(--sel),color-mix(in srgb,var(--sel),#fff 22%))`, ts: '0 1px 2px rgba(0,0,0,.45)'},
  cyber: {n: 'Cyberpunk', r: '0', clip: 'polygon(7px 0,100% 0,100% calc(100% - 7px),calc(100% - 7px) 100%,0 100%,0 7px)', bg: `linear-gradient(135deg,color-mix(in srgb,${BT_B},var(--sel) 22%),${BT_B} 60%)`,
    sh: `inset 0 0 0 1px ${BT_SEL(75)},inset 3px 0 0 var(--sel)`, hover: `inset 0 0 0 1px var(--sel),inset 0 0 14px ${BT_SEL(65)}`, on: 'var(--sel)'},
  sticker: {n: 'Metro sticker', r: '999px', ir: '13px', bg: '#fff', ink: '#061018', sh: '0 0 0 2px #05080b,2px 3px 0 2px color-mix(in srgb,var(--sel) 70%,#05080b)',
    hover: '0 0 0 2px #05080b,3px 5px 0 2px var(--sel)', down: '0 0 0 2px #05080b', on: 'var(--sel)', onsh: '0 0 0 2px #fff,0 0 0 4px #05080b,3px 4px 0 4px rgba(5,8,11,.45)', ts: 'none'},
  keys: {n: 'Cassette keys', r: '5px', bg: `linear-gradient(${BT_LIT(26)},${BT_LIT(6)} 70%,${BT_B})`, sh: `inset 0 1px 0 rgba(255,255,255,.42),0 3px 0 ${BT_DIM(55)},0 5px 7px rgba(0,0,0,.38),0 0 0 1px rgba(0,0,0,.55)`,
    down: `inset 0 2px 5px rgba(0,0,0,.45),0 1px 0 ${BT_DIM(55)},0 0 0 1px rgba(0,0,0,.6)`, on: `linear-gradient(color-mix(in srgb,var(--sel),#fff 32%),var(--sel) 60%)`},
  bevel: {n: 'Metalheart', r: '4px', bg: `repeating-linear-gradient(0deg,rgba(255,255,255,.045) 0 1px,transparent 1px 3px),linear-gradient(155deg,${BT_DIM(30)},${BT_B} 52%,color-mix(in srgb,${BT_B},var(--sel) 30%))`,
    sh: `inset 1.5px 2.5px 3px color-mix(in srgb,var(--sel) 30%,rgba(255,255,255,.3)),inset -1.5px -2.5px 3px rgba(0,0,0,.6),0 0 0 1px rgba(0,0,0,.65),0 3px 6px rgba(0,0,0,.4)`,
    down: 'inset 2px 3px 6px rgba(0,0,0,.65),0 0 0 1px rgba(0,0,0,.65)', hover: `inset 1.5px 2.5px 3px rgba(255,255,255,.3),inset -1.5px -2.5px 3px rgba(0,0,0,.6),0 0 0 1px var(--sel),0 0 12px ${BT_SEL(60)}`,
    on: `linear-gradient(155deg,color-mix(in srgb,var(--sel),#000 45%),var(--sel) 60%,color-mix(in srgb,var(--sel),#fff 28%))`},
  glass: {n: 'Night glass', r: '999px', bg: `linear-gradient(160deg,${BT_SEL(30)},${BT_SEL(10)})`, sh: `inset 0 0 0 1px ${BT_SEL(55)},inset 0 1px 0 rgba(255,255,255,.18)`, hover: `inset 0 0 0 1px var(--sel),0 0 16px ${BT_SEL(60)}`, on: `linear-gradient(160deg,var(--sel),color-mix(in srgb,var(--sel),#000 25%))`},
  liquid: {n: 'Liquid', r: '999px', bg: `linear-gradient(170deg,rgba(255,255,255,.34),rgba(255,255,255,.06) 46%,rgba(255,255,255,.16)),color-mix(in srgb,${BT_B} 62%,transparent)`, sh: 'inset 0 1px 1px rgba(255,255,255,.6),inset 0 -2px 5px rgba(255,255,255,.14),0 0 0 1px rgba(255,255,255,.2),0 4px 12px rgba(0,0,0,.28)', on: `linear-gradient(170deg,color-mix(in srgb,var(--sel),#fff 42%),var(--sel) 58%)`},
  solar: {n: 'Solarpunk', r: '16px 5px 16px 5px', bg: `linear-gradient(160deg,${BT_LIT(16)},${BT_B} 60%,color-mix(in srgb,${BT_B},var(--sel) 26%))`, sh: `inset 0 0 0 1.5px color-mix(in srgb,var(--sel) 62%,transparent),0 3px 8px rgba(0,0,0,.24)`, on: 'linear-gradient(160deg,color-mix(in srgb,var(--sel),#fff 30%),var(--sel))'},
  flap: {n: 'Flap Board', r: '3px', bg: 'linear-gradient(#24221f 0 calc(50% - .5px),#000 calc(50% - .5px) calc(50% + .5px),#191715 calc(50% + .5px))', sh: 'inset 0 0 0 1px #000,inset 0 1px 0 1px rgba(255,255,255,.12),0 2px 0 rgba(0,0,0,.55)', ink: '#f4f1e8', on: 'linear-gradient(color-mix(in srgb,var(--sel),#fff 12%) 0 calc(50% - .5px),#000 calc(50% - .5px) calc(50% + .5px),var(--sel) calc(50% + .5px))'},
  modern: {n: 'Modern', r: '12px', bg: `color-mix(in srgb,${BT_B},var(--ink) 9%)`, sh: 'none', hover: 'none', on: 'var(--sel)', ts: 'none'},
  pointy: {n: 'Pointy', r: '0', clip: 'polygon(7px 0,100% 3px,calc(100% - 7px) 100%,0 calc(100% - 3px))', bg: '#0b0b0d', sh: 'inset 0 0 0 2px #f6f6fa', ink: '#f6f6fa', on: 'var(--sel)', onsh: 'inset 0 0 0 2px #f6f6fa'},
  flat: {n: 'Flat', r: '8px', bg: BT_B, sh: `inset 0 0 0 1px color-mix(in srgb,var(--ink) 16%,transparent)`, hover: 'inset 0 0 0 2px var(--sel)', on: 'var(--sel)'},
};
/* styles that draw the four big icons as little tiles of their own: a look from another style dresses the tile, its shape stays */
const icoOrb = () => /^(aero|aeros|solar|liner|liquid|orbit|persona|desk)$/.test(document.documentElement.dataset.style || '');
function icoCss(L, sel){
  return `${sel}{background:${L.bg}!important;box-shadow:${L.sh}!important;color:${L.ink || 'var(--ink)'}!important;border:0!important}${sel} svg{color:${L.ink || 'var(--ink)'}!important;filter:none!important}${sel}:hover{filter:brightness(1.12)}`;
}
function btCss(L, base){   // base(selector list) -> the full selector
  const orb = icoOrb();
  const all = base(':is(button.pill,button.stab,.jambtn,.arr,.cb,.ib,.pchip,' + (orb ? '' : '.icons95 button,') + '#taskbar button,#outBar .outchip,#outBar .outph,#outBar .outtr button,#outBar .outq button)'), on = base(':is(button.pill.primary,button.stab.active,.pchip.on,.cb.on,.cb.xl,.ib.on,#outBar .outtr button.opl)');
  const solid = `border:0!important;outline:0;border-radius:${L.r}!important;clip-path:${L.clip || 'none'}!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important`;
  return `${all}{background:${L.bg}!important;box-shadow:${L.sh}!important;color:${L.ink || 'var(--ink)'}!important;text-shadow:none!important;${solid}}`
    + `${all} svg{color:inherit;filter:none!important}`
    + (L.ir && !orb ? `${base(':is(.icons95 button,#outBar .outq button#zz,.icons95 button#zz)')}{border-radius:${L.ir}!important}` : '')
    + `${all}:hover{box-shadow:${L.hover || L.sh}!important;filter:brightness(1.12)}`
    + `${all}:active{box-shadow:${L.down || L.sh}!important;filter:brightness(.94)}`
    + `${on}{background:${L.on}!important;color:#fff!important;text-shadow:${L.ts || '0 1px 2px rgba(0,0,0,.5)'}!important;${L.onsh ? `box-shadow:${L.onsh}!important;` : ''}${solid}}`;
}
/* ---------- Looks of other styles, part by part (Color mode): click a button, a window, a title bar, a list, a row, a field,
   a cover or the taskbar and give it the surface of another style: just that one, its group, or all of its kind.
   Only the surface changes (never size or place), and the colors are those of the style that is on, so nothing clashes. ---------- */
const EL_KEY = 'mm_el';
const EL_NAMES = {win95:'Windows 95', win7:'Windows 7', glossy:'Frutiger Aero', cyber:'Cyberpunk', sticker:'Frutiger Metro', keys:'Cassette Futurism', bevel:'Metalheart', glass:'Northern Lights', liquid:'Liquid', solar:'Solarpunk', flap:'Flap Board', modern:'Modern', pointy:'Pointy', flat:'Minimal'};
const EL_KINDS = {btn:'Button', title:'Title bar', win:'Window', area:'Area', field:'Text field', row:'Song row', cover:'Cover', bar:'Taskbar'};
const F = 'var(--lk-face)', FI = 'var(--lk-field)', LI = p => `color-mix(in srgb,${F},#fff ${p}%)`, DI = p => `color-mix(in srgb,${F},#000 ${p}%)`, SE = p => `color-mix(in srgb,var(--sel) ${p}%,transparent)`;
const NIGHT = '--ink:#f2f6ff;--ink2:rgba(242,246,255,.68);color:#f2f6ff';   // a surface that is always dark brings its own writing
const BRUSH = 'repeating-linear-gradient(0deg,rgba(255,255,255,.045) 0 1px,transparent 1px 3px)';
const EL_SURF = {
  win95: {panel: {bg: F, r: '0', sh: `inset -1px -1px #0a0a0a,inset 1px 1px ${LI(70)},inset -2px -2px ${DI(40)},inset 2px 2px ${LI(30)}`},
    title: {bg: 'linear-gradient(90deg,color-mix(in srgb,var(--sel),#000 30%),var(--sel) 55%,color-mix(in srgb,var(--sel),#fff 38%))', r: '0', x: 'color:#fff'},
    field: {bg: FI, r: '0', sh: `inset 1px 1px #0a0a0a,inset -1px -1px ${LI(60)},inset 2px 2px ${DI(45)}`}},
  win7: {panel: {bg: `linear-gradient(${LI(18)},${F} 120px)`, bd: '1px solid color-mix(in srgb,var(--lk-ink) 28%,transparent)', r: '8px', sh: `inset 0 0 0 1px ${LI(30)},0 6px 18px rgba(0,0,0,.3)`},
    title: {bg: 'linear-gradient(color-mix(in srgb,var(--sel),#fff 45%),color-mix(in srgb,var(--sel),#fff 12%) 48%,var(--sel) 50%,color-mix(in srgb,var(--sel),#000 12%))', r: '6px 6px 0 0', x: 'color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.45)'},
    field: {bg: FI, bd: '1px solid color-mix(in srgb,var(--lk-ink) 25%,transparent)', r: '4px', sh: 'inset 0 1px 3px rgba(0,0,0,.18)'}},
  glossy: {panel: {bg: `linear-gradient(165deg,rgba(255,255,255,.36),transparent 38%),linear-gradient(color-mix(in srgb,${F} 74%,transparent),color-mix(in srgb,${F},var(--sel) 24%))`, bd: '2px solid rgba(255,255,255,.7)', r: '18px', sh: 'inset 0 1px 0 rgba(255,255,255,.8),0 8px 24px rgba(0,30,80,.34)', bf: 'blur(14px)'},
    title: {bg: 'linear-gradient(rgba(255,255,255,.62),rgba(255,255,255,.16) 48%,rgba(255,255,255,0) 50%,rgba(255,255,255,.22)),var(--sel)', r: '14px 14px 4px 4px', x: 'color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.45)'},
    field: {bg: `linear-gradient(rgba(255,255,255,.3),transparent 45%),color-mix(in srgb,${FI} 86%,transparent)`, bd: '1px solid rgba(255,255,255,.65)', r: '14px', sh: `inset 0 2px 6px rgba(0,30,80,.2),0 0 0 1px ${SE(35)}`}},
  cyber: {panel: {bg: 'linear-gradient(160deg,color-mix(in srgb,var(--sel) 20%,#07040f),#07040f 62%)', bd: '1px solid var(--sel)', r: '0', clip: 'polygon(0 0,calc(100% - 18px) 0,100% 18px,100% 100%,18px 100%,0 calc(100% - 18px))', sh: `inset 0 0 26px ${SE(34)}`, x: NIGHT},
    title: {bg: 'linear-gradient(90deg,var(--sel) 0 6px,color-mix(in srgb,var(--sel) 28%,#07040f) 6px 55%,#07040f)', r: '0', clip: 'polygon(0 0,100% 0,100% 40%,calc(100% - 12px) 100%,0 100%)', x: 'color:#fff;text-shadow:0 0 8px var(--sel)'},
    field: {bg: '#07040f', bd: `1px solid ${SE(70)}`, r: '0', clip: 'polygon(8px 0,100% 0,100% calc(100% - 8px),calc(100% - 8px) 100%,0 100%,0 8px)', sh: `inset 3px 0 0 var(--sel),inset 0 0 12px ${SE(30)}`, x: NIGHT}},
  sticker: {panel: {bg: F, bd: '2px solid var(--lk-ink)', r: '12px', sh: '5px 6px 0 color-mix(in srgb,var(--sel) 80%,transparent)'},
    title: {bg: 'radial-gradient(circle,rgba(255,255,255,.45) 0 1.4px,transparent 1.9px) right top/8px 8px,linear-gradient(90deg,var(--sel),color-mix(in srgb,var(--sel),#000 20%))', r: '10px 10px 0 0', x: 'color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.45);border-bottom:2px solid var(--lk-ink)'},
    field: {bg: FI, bd: '2px solid var(--lk-ink)', r: '10px', sh: `3px 3px 0 ${SE(65)}`}},
  keys: {panel: {bg: `linear-gradient(${LI(16)},${F} 34%,${DI(16)})`, bd: '1px solid rgba(0,0,0,.55)', r: '10px', sh: 'inset 0 1px 0 rgba(255,255,255,.35),inset 0 -4px 0 rgba(0,0,0,.28),0 10px 20px rgba(0,0,0,.4)'},
    title: {bg: `linear-gradient(transparent 62%,var(--sel) 62% 72%,transparent 72% 78%,${SE(65)} 78% 87%,transparent 87%),linear-gradient(${LI(14)},${DI(10)})`, r: '8px 8px 2px 2px', x: 'color:var(--lk-ink);text-shadow:none;font-family:Consolas,monospace;text-transform:uppercase;letter-spacing:.12em'},
    field: {bg: 'repeating-linear-gradient(0deg,transparent 0 2px,rgba(255,255,255,.04) 2px 3px),#0b0906', bd: '3px solid rgba(0,0,0,.65)', r: '8px', sh: `inset 0 0 18px ${SE(34)},0 1px 0 rgba(255,255,255,.25)`, x: '--ink:color-mix(in srgb,var(--sel),#fff 55%);--ink2:color-mix(in srgb,var(--sel),#fff 25%);color:var(--ink);font-family:Consolas,monospace'}},
  bevel: {panel: {bg: `${BRUSH},linear-gradient(155deg,${LI(10)},${F} 45%,color-mix(in srgb,${F},var(--sel) 24%))`, bd: '0', r: '4px', sh: `inset 2px 3px 4px color-mix(in srgb,var(--sel) 22%,rgba(255,255,255,.26)),inset -2px -3px 5px rgba(0,0,0,.55),0 0 0 1px rgba(0,0,0,.7),0 8px 18px rgba(0,0,0,.45)`},
    title: {bg: `${BRUSH},linear-gradient(155deg,color-mix(in srgb,var(--sel),#fff 24%),var(--sel) 42%,color-mix(in srgb,var(--sel),#000 48%))`, r: '3px', x: 'color:#fff;text-shadow:0 -1px 1px rgba(0,0,0,.7);box-shadow:inset 1px 2px 2px rgba(255,255,255,.35),inset -1px -2px 3px rgba(0,0,0,.55)'},
    field: {bg: FI, bd: '0', r: '3px', sh: `inset 2px 3px 6px rgba(0,0,0,.55),inset -1px -1px 2px rgba(255,255,255,.18),0 0 0 1px rgba(0,0,0,.6)`}},
  glass: {panel: {bg: 'linear-gradient(160deg,color-mix(in srgb,var(--sel) 24%,rgba(6,14,32,.8)),rgba(6,14,32,.82) 60%)', bd: `1px solid ${SE(55)}`, r: '16px', sh: `0 0 24px ${SE(30)},inset 0 1px 0 rgba(255,255,255,.16)`, bf: 'blur(12px)', x: NIGHT},
    title: {bg: `linear-gradient(90deg,${SE(70)},${SE(14)})`, r: '14px 14px 4px 4px', x: 'color:#fff;text-shadow:0 0 10px var(--sel)'},
    field: {bg: 'rgba(6,14,32,.8)', bd: `1px solid ${SE(50)}`, r: '999px', sh: `inset 0 0 14px ${SE(28)}`, x: NIGHT}},
  liquid: {panel: {bg: `linear-gradient(165deg,rgba(255,255,255,.2),rgba(255,255,255,.03) 40%,rgba(255,255,255,.1)),color-mix(in srgb,${F} 72%,transparent)`, bd: '1px solid rgba(255,255,255,.26)', r: '26px', sh: 'inset 0 1px 1px rgba(255,255,255,.5),inset 0 -10px 24px rgba(255,255,255,.06),0 12px 30px rgba(0,0,0,.34)', bf: 'blur(16px) saturate(1.3)'},
    title: {bg: 'linear-gradient(rgba(255,255,255,.4),rgba(255,255,255,.06) 60%),color-mix(in srgb,var(--sel) 72%,transparent)', r: '999px', x: 'color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.4)'},
    field: {bg: `linear-gradient(170deg,rgba(255,255,255,.12),transparent 50%),color-mix(in srgb,${FI} 70%,transparent)`, bd: '1px solid rgba(255,255,255,.2)', r: '20px', sh: 'inset 0 1px 1px rgba(255,255,255,.3)'}},
  solar: {panel: {bg: `radial-gradient(120% 90% at 100% 0,color-mix(in srgb,var(--sel) 34%,transparent),transparent 60%),${F}`, bd: `2px solid ${SE(60)}`, r: '34px 10px 34px 10px', sh: `0 10px 24px rgba(0,0,0,.26),inset 0 0 0 4px ${SE(14)}`},
    title: {bg: 'linear-gradient(100deg,var(--sel),color-mix(in srgb,var(--sel),#fff 34%))', r: '20px 6px 20px 6px', x: 'color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.4)'},
    field: {bg: FI, bd: `1.5px solid ${SE(48)}`, r: '20px 6px 20px 6px', sh: 'none'}},
  flap: {panel: {bg: 'repeating-linear-gradient(0deg,transparent 0 47px,rgba(0,0,0,.6) 47px 49px),linear-gradient(#211f1c,#161412)', bd: '2px solid #000', r: '6px', sh: 'inset 0 1px 0 rgba(255,255,255,.12),0 8px 18px rgba(0,0,0,.45)', x: NIGHT},
    title: {bg: 'linear-gradient(#2a2724 0 calc(50% - .5px),#000 calc(50% - .5px) calc(50% + .5px),#1c1a17 calc(50% + .5px))', r: '3px', x: 'color:#f4f1e8;text-shadow:none;font-family:Consolas,monospace;text-transform:uppercase;letter-spacing:.16em'},
    field: {bg: '#12100e', bd: '1px solid #000', r: '3px', sh: 'inset 0 2px 6px rgba(0,0,0,.6)', x: NIGHT}},
  modern: {panel: {bg: F, r: '18px', sh: 'none'}, title: {bg: 'transparent', r: '0', x: 'color:var(--lk-ink);text-shadow:none;font-weight:700'}, field: {bg: `color-mix(in srgb,${FI},var(--lk-ink) 6%)`, r: '14px', sh: 'none'}},
  pointy: {panel: {bg: 'linear-gradient(115deg,color-mix(in srgb,var(--sel) 42%,#0b0b0d) 0 18%,#0b0b0d 18.2%)', bd: '3px solid #f6f6fa', r: '0', clip: 'polygon(0 10px,100% 0,calc(100% - 12px) 100%,10px calc(100% - 8px))', sh: 'none', x: NIGHT},
    title: {bg: 'var(--sel)', r: '0', clip: 'polygon(0 0,100% 0,calc(100% - 14px) 100%,6px 100%)', x: 'color:#fff;text-shadow:none;font-weight:900;font-style:italic;text-transform:uppercase'},
    field: {bg: '#0b0b0d', bd: '2px solid #f6f6fa', r: '0', clip: 'polygon(6px 0,100% 3px,calc(100% - 6px) 100%,0 calc(100% - 3px))', x: NIGHT}},
  flat: {panel: {bg: F, bd: '1px solid color-mix(in srgb,var(--lk-ink) 14%,transparent)', r: '8px', sh: 'none'},
    title: {bg: F, r: '8px 8px 0 0', x: 'color:var(--lk-ink);text-shadow:none;border-bottom:2px solid var(--sel)'},
    field: {bg: FI, bd: '1px solid color-mix(in srgb,var(--lk-ink) 16%,transparent)', r: '6px', sh: 'none'}},
};
const EL_COVER = {win95: ['0', `0 0 0 1px #0a0a0a,0 0 0 3px ${LI(55)}`], win7: ['3px', '0 0 0 1px rgba(0,0,0,.35),0 3px 8px rgba(0,0,0,.35)'], glossy: ['16px', '0 0 0 2px rgba(255,255,255,.85),0 4px 12px rgba(0,30,80,.4)'],
  cyber: ['0', `0 0 14px ${SE(60)}`, 'polygon(0 0,calc(100% - 9px) 0,100% 9px,100% 100%,9px 100%,0 calc(100% - 9px))'], sticker: ['8px', '0 0 0 2px var(--lk-ink),5px 5px 0 2px var(--sel)'], keys: ['6px', '0 0 0 3px rgba(0,0,0,.65),0 5px 0 3px rgba(0,0,0,.25)'],
  bevel: ['3px', '0 0 0 2px rgba(0,0,0,.7),0 0 0 3px color-mix(in srgb,var(--sel) 60%,#fff),0 6px 12px rgba(0,0,0,.5)'], glass: ['14px', `0 0 0 1px ${SE(70)},0 0 18px ${SE(55)}`], flat: ['8px', 'none'],
  liquid: ['22px', '0 0 0 1px rgba(255,255,255,.35),0 8px 20px rgba(0,0,0,.35)'], solar: ['22px 6px 22px 6px', `0 0 0 2px ${SE(70)}`], flap: ['3px', '0 0 0 2px #000,0 3px 0 2px rgba(0,0,0,.4)'], modern: ['12px', 'none'],
  pointy: ['0', 'none', 'polygon(6% 0,100% 4%,94% 100%,0 96%)']};
const EL_WIN = '.side,.queue,.player,.cwin,.wgt,.jbox', EL_AREA = 'cmid,sidelist,qlist,menubar,statusbar,icons95,banner95,ticker,outrow'.split(',');
const elLoad = () => { try { const l = JSON.parse(localStorage.getItem(EL_KEY) || '[]'); const old = localStorage.getItem('mm_btns');
  if(old){ localStorage.removeItem('mm_btns'); if(BT_LOOKS[old]){ l.push({k:'btn', sc:'all', s:'', l:old}); localStorage.setItem(EL_KEY, JSON.stringify(l)); } }   // (the old "buttons from another style" choice)
  return Array.isArray(l) ? l.filter(e => e && EL_KINDS[e.k] && BT_LOOKS[e.l] && typeof e.s === 'string' && !/[{}<;]/.test(e.s)) : []; } catch(e){ return []; } };
function elPath(el){   // where this very element is, written so that it is found again after the screen is redrawn
  const parts = []; let n = el;
  while(n && n !== document.body && n !== document.documentElement){
    if(n.id){ parts.unshift('#' + CSS.escape(n.id)); break; }
    const cl = [...n.classList].filter(c => !/^(cc-|on$|active$|primary$|playing$|sel$|picked$|hover|open$|show|is-)/.test(c));
    let s = n.tagName.toLowerCase() + cl.map(c => '.' + CSS.escape(c)).join('');
    const d = [...n.attributes].find(a => /^data-(m|out|set|cc|stab|tab|act|view|k|cmd|go)$/.test(a.name));
    if(d) s += `[${d.name}="${d.value.replace(/[^\w:. -]/g, '')}"]`;
    else if(n.parentNode){ const sib = [...n.parentNode.children].filter(x => x.tagName === n.tagName); if(sib.length > 1) s += `:nth-of-type(${sib.indexOf(n) + 1})`; }
    parts.unshift(s);
    if(['side', 'queue', 'player', 'center'].some(c => cl.includes(c))) break;
    n = n.parentNode;
  }
  return parts.join('>');
}
function thingAt(t){   // what was clicked, as a thing that can wear another style
  if(!t || !t.closest) return null;
  const make = (k, el, extra) => ({k, el, s: elPath(el), ...extra});
  let el;
  if((el = t.closest('button,.cb,.ib,.stab,.pill,.jambtn,.arr,.pchip,.outq button'))){
    const g = el.parentElement && el.parentElement.closest('.player,.icons95,.btns,#outBar,#taskbar,.menubar,.side,.queue,.center,.jbox');
    return make('btn', el, {group: g ? (g.id ? '#' + g.id : '.' + [...g.classList].find(c => ['player', 'icons95', 'btns', 'menubar', 'side', 'queue', 'center', 'jbox'].includes(c))) : ''});
  }
  if((el = t.closest('.wtitle'))) return make('title', el, {all: '.wtitle'});
  if((el = t.closest('input:not([type=range]):not([type=checkbox]),select,textarea'))) return make('field', el, {all: ':is(input:not([type=range]):not([type=checkbox]),select,textarea)'});
  if((el = t.closest('.tile .cov,.row .th,.player .cover,.dhead .cov'))) return make('cover', el, {all: ':is(.tile .cov,.row .th,.player .cover,.dhead .cov)'});
  if((el = t.closest('.row'))) return make('row', el, {all: '.row'});
  if((el = t.closest('#taskbar'))) return make('bar', el, {all: '#taskbar'});
  if((el = t.closest(EL_AREA.map(c => '.' + c).join(',')))){ const c = EL_AREA.find(c => el.classList.contains(c)); return make('area', el, {all: '.' + c}); }
  if((el = t.closest(EL_WIN))) return make('win', el, {all: `:is(${EL_WIN})`});
  return null;
}
const EL_CHIP = {btn: {k:'btn'}, title: {k:'title', all:'.wtitle'}, face: {k:'win', all:`:is(${EL_WIN})`}, field: {k:'area', all:':is(.cmid,.sidelist,.qlist)'}, task: {k:'bar', all:'#taskbar'}};
const elSel = (t, sc) => sc === 'one' ? t.s : sc === 'group' ? t.group : t.k === 'btn' ? '' : t.all;
function elCss(e, i){
  const L = e.l, S = 'html:not(#a):not(#b):not(#c):not(#d):not(#e):not(#f):not(#g):not(#h):not(#i):not(#j)' + (e.sc === 'group' ? ':not(#k)' : e.sc === 'one' ? ':not(#k):not(#l):not(#m):not(#n)' : '');
  if(e.k === 'btn'){
    if(icoOrb() && e.s.includes('icons95') && e.sc !== 'all') return icoCss(BT_LOOKS[L], `${S} body ${e.s} ${e.sc === 'group' ? 'button ' : ''}.ico`);
    if(e.sc === 'one') return btCss(BT_LOOKS[L], list => /\.primary/.test(list) ? `${S} body ${e.s}:is(.primary,.active,.on,.xl,.opl)` : `${S} body ${e.s}`);
    const G = e.sc === 'group' ? e.s + ' ' : '';
    return btCss(BT_LOOKS[L], list => `${S} body ${G}${list}`) + (icoOrb() && e.sc !== 'group' ? icoCss(BT_LOOKS[L], `${S} body .icons95 button .ico`) : '') + `${S} body ${G}.row .ib:not(.on):not(:hover){background:transparent!important;box-shadow:none!important}`;
  }
  const sel = `${S} body ${e.s}`, imp = d => d.filter(Boolean).join('!important;') + '!important';
  if(e.k === 'cover'){ const [r, sh, clip] = EL_COVER[L]; return `${sel}:not([data-skin=vinyl] .cover){${imp(['border:0', `border-radius:${r}`, `box-shadow:${sh}`, `clip-path:${clip || 'none'}`, 'outline:0'])}}`; }
  const kind = e.k === 'title' ? 'title' : e.k === 'field' || e.k === 'row' || e.k === 'area' ? 'field' : 'panel', u = EL_SURF[L][kind];
  const d = [`background:${u.bg}`, `border:${u.bd || '0'}`, `border-radius:${e.k === 'bar' ? '0' : u.r}`, `clip-path:${e.k === 'bar' ? 'none' : u.clip || 'none'}`, `-webkit-backdrop-filter:${u.bf || 'none'}`, `backdrop-filter:${u.bf || 'none'}`];
  if(u.sh) d.push(`box-shadow:${u.sh}`);
  const night = u.x && /--ink:/.test(u.x);
  if(kind !== 'title' && !night) d.push('--ink:var(--lk-ink)', '--ink2:color-mix(in srgb,var(--lk-ink) 66%,transparent)', 'color:var(--lk-ink)');   // the surface comes with writing that can be read on it
  if(kind === 'panel') d.push('--face:var(--lk-face)');
  if(u.x) d.push(...u.x.split(';'));
  return `${sel}{${imp(d)}}` + (kind === 'panel' ? `${sel}::before{background-color:transparent!important}` : '') + (kind === 'title' ? `${sel} :is(span,b){color:inherit!important;background:transparent!important}` : `${sel} :is(b,span,p,label,small,h2,h3){color:inherit!important}`) + (e.k === 'row' ? `${sel}:hover{filter:brightness(1.1)}` : '');
}
function elPut(){
  const list = elLoad(), rank = {all: 0, group: 1, one: 2};
  let el = document.getElementById('elStyle'); if(!el){ el = document.createElement('style'); el.id = 'elStyle'; document.head.appendChild(el); }
  el.textContent = '@layer ccone,cclook,ccpaint;:root:root{--lk-face:var(--cc-face,var(--face));--lk-ink:var(--cc-text,var(--ink));--lk-field:var(--cc-field,var(--field))}'
    + '@layer cclook{' + list.sort((a, b) => rank[a.sc] - rank[b.sc]).map(elCss).join('\n') + '}';   // (a layer: no style can shut it out)
}
let elNow = null, elScope = 'one';
function elPanel(t){   // the part of the color wheel that dresses what was clicked
  let box = $('#ccLook');
  if(!box){ box = document.createElement('div'); box.id = 'ccLook'; $('#ccwheel').appendChild(box); }
  elNow = t || null; box.hidden = !t; if(!t) return;
  const scopes = t.s ? [['one', 'Only this one'], t.k === 'btn' && t.group ? ['group', 'Its group'] : null, ['all', t.k === 'btn' ? 'All buttons' : 'All like it']].filter(Boolean) : [['all', t.k === 'btn' ? 'All buttons' : 'All like it']];
  if(!scopes.some(s => s[0] === elScope)) elScope = scopes[0][0];
  const cur = (elLoad().find(e => e.k === t.k && e.sc === elScope && e.s === elSel(t, elScope)) || {}).l || '';
  box.innerHTML = `<div class="cclh">Color applies to:</div><div class="ccscope">${t.s ? `<button type="button" data-elcs="one" class="${elcMode === 'one' ? 'on' : ''}">Only this one</button>` : ''}<button type="button" data-elcs="part" class="${elcMode === 'part' || !t.s ? 'on' : ''}">Whole part</button></div>
    <div class="cclh">Style of this: <b>${EL_KINDS[t.k]}</b></div>
    <div class="ccscope">${scopes.map(([k, n]) => `<button type="button" data-elsc="${k}" class="${k === elScope ? 'on' : ''}">${n}</button>`).join('')}</div>
    <div class="cclooks">${[['', 'As the style'], ...Object.entries(EL_NAMES)].map(([k, n]) => `<button type="button" data-ellook="${k}" class="${k === cur ? 'on' : ''}">${n}</button>`).join('')}</div>`;
}
function elSet(look){
  if(!elNow) return;
  const s = elSel(elNow, elScope), list = elLoad().filter(e => !(e.k === elNow.k && e.sc === elScope && e.s === s));
  if(look) list.push({k: elNow.k, sc: elScope, s, l: look});
  try { localStorage.setItem(EL_KEY, JSON.stringify(list.slice(-80))); } catch(e){}
  elPut(); elPanel(elNow);
}
function elReset(){ try { localStorage.removeItem(EL_KEY); } catch(e){} elPut(); if(elNow) elPanel(elNow); if(typeof toast === 'function') toast('Every part wears its own style again'); }
$('#ccwheel').addEventListener('click', e => {
  const a = e.target.closest('[data-elsc]'), b = e.target.closest('[data-ellook]');
  const c = e.target.closest('[data-elcs]');
  if(c){ elcMode = c.dataset.elcs; elPanel(elNow); ccLoadPart(); return; }
  if(a){ elScope = a.dataset.elsc; elPanel(elNow); } else if(b) elSet(b.dataset.ellook);
});
$('#ccbar [data-cc="reset"]').insertAdjacentHTML('afterend', '<button class="pill sm" data-cc="looks" title="Take the borrowed looks off every part">Reset looks</button>');
$('#ccbar [data-cc="looks"]').addEventListener('click', elReset);
elPut();
/* colour of ONE element: kept by its path (mm_elc), laid over what the style draws with multiply, so the texture stays; never touches other elements */
const ELC_KEY = 'mm_elc';
let elcMode = 'one';
const elcLoad = () => { try { const l = JSON.parse(localStorage.getItem(ELC_KEY) || '[]'); return Array.isArray(l) ? l.filter(e => e && typeof e.s === 'string' && /^#[0-9a-f]{6}$/i.test(e.c) && !/[{}<;]/.test(e.s)) : []; } catch(e){ return []; } };
const elcActive = () => !!(elNow && elNow.s && elcMode === 'one');
const elcGet = () => (elcLoad().find(e => e.s === elNow.s) || {}).c || '';
function elcPut(){
  let el = document.getElementById('elcStyle'); if(!el){ el = document.createElement('style'); el.id = 'elcStyle'; document.head.appendChild(el); }
  const S = 'html:not(#a):not(#b):not(#c):not(#d):not(#e):not(#f):not(#g):not(#h):not(#i):not(#j):not(#k):not(#l)';
  el.textContent = '@layer ccone,cclook,ccpaint;@layer ccone{' + elcLoad().map(e => `${S} body ${e.s}{background-color:color-mix(in srgb,${e.c} 92%,transparent)!important;background-blend-mode:multiply!important}`).join('\n') + '}';
}
function elcSet(hex){
  const list = elcLoad().filter(e => e.s !== elNow.s); list.push({s: elNow.s, c: hex});
  try { localStorage.setItem(ELC_KEY, JSON.stringify(list.slice(-120))); } catch(e){}
  elcPut();
}
$('#ccbar [data-cc="looks"]').addEventListener('click', () => { try { localStorage.removeItem(ELC_KEY); } catch(e){} elcPut(); });
elcPut();
/* ---------- The colour wheel (owner): it opens right inside Settings with a spring, the windows around it turn see-through in a
   circle a little wider than the wheel (only the background stays), and the colour you confirm flows over the whole app
   (a colour wash fades in, the new colours are put under it, the wash fades out). Presets and recent colours use the same flow. ---------- */
function ccBlend(hex, apply){   // the old colours melt into the new ones (a slow cross-fade of the whole app, nothing painted on top)
  const calm = document.documentElement.matches('.mnone,.lite') || matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(calm || !document.startViewTransition || document.hidden){ apply(); return; }
  const r = document.documentElement; r.classList.add('ccvt');
  try { const vt = document.startViewTransition(() => { apply(); }); vt.finished.finally(() => r.classList.remove('ccvt')).catch(() => {}); }
  catch(e){ r.classList.remove('ccvt'); apply(); }
}
/* 4.0: a ring of hues with a disc inside. In the disc: left to right = grey to full colour, bottom to top = dark to light; a square of colours is
   bent into the circle without corners (the elliptical grid mapping), so every colour is there once. Under it: colours that go with yours. */
const ccSq2Disc = (x, y) => [x * Math.sqrt(1 - y * y / 2), y * Math.sqrt(1 - x * x / 2)];
const ccDisc2Sq = (u, v) => { const q = 2 * Math.SQRT2, a = 2 + u * u - v * v, b = 2 - u * u + v * v, r = z => Math.sqrt(Math.max(0, z)); return [(r(a + q * u) - r(a - q * u)) / 2, (r(b + q * v) - r(b - q * v)) / 2].map(z => Math.max(-1, Math.min(1, z))); };
function ccWheel(){
  if(document.getElementById('ccw')) return;
  const host = (document.getElementById('setPanel') && document.getElementById('setPanel').querySelector('.jbox,.setbox,.setpane')) || document.getElementById('setPanel') || document.body;
  if(getComputedStyle(host).position === 'static') host.style.position = 'relative';
  const D = 300, ringW = 30, inR = D / 2 - ringW - 14, start = hex2hsl(cssToHex(scColor())), was = hsl2hex(...start);
  let H = start[0], S = start[1], L = Math.min(.92, Math.max(.08, start[2])), drag = '';
  const o = document.createElement('div'); o.id = 'ccw'; o.className = 'ccw4'; o.innerHTML = `<div class="ccwring" style="width:${D}px"><div class="ccwpad" style="width:${D}px;height:${D}px"><u class="ccwaura"></u><div class="ccwhue" tabindex="0" role="slider" aria-label="Colour" aria-valuemin="0" aria-valuemax="359"></div><canvas width="${inR * 2}" height="${inR * 2}" style="width:${inR * 2}px;height:${inR * 2}px"></canvas><i class="ccwh"></i><i class="ccwdot"></i></div>
    <div class="ccwbar"><div class="ccwgo"></div><div class="ccwrow"><button class="ccwold" title="The colour you have now"></button><input class="ccwhex" spellcheck="false" maxlength="7" aria-label="Colour code"><button class="ccwok" title="Use this colour">Use it</button></div></div></div>`;
  host.appendChild(o); o.style.top = host.scrollTop + 'px'; o.style.height = host.clientHeight + 'px';   // (over the part of Settings you see)
  const q = n => o.querySelector(n), pad = q('.ccwpad'), cv = q('canvas'), g = cv.getContext('2d'), dot = q('.ccwdot'), hd = q('.ccwh'), hue = q('.ccwhue'), hx = q('.ccwhex'), go = q('.ccwgo'); q('.ccwold').style.background = was;
  const N = 88, small = document.createElement('canvas'); small.width = small.height = N; const sg = small.getContext('2d'), img = sg.createImageData(N, N);
  const rgb = (h, s, l) => { const a = s * Math.min(l, 1 - l), f = n => { const k = (n + h * 12) % 12; return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); }; return [f(0) * 255, f(8) * 255, f(4) * 255]; };
  const draw = () => { const d = img.data;   // drawn small and enlarged softly: 7 700 points, not 360 000 (the old wheel stuttered while the lightness moved)
    for(let y = 0; y < N; y++) for(let x = 0; x < N; x++){ let u = (x + .5) / N * 2 - 1, v = 1 - (y + .5) / N * 2; const r = Math.hypot(u, v); if(r > 1){ u /= r; v /= r; } const [a, b] = ccDisc2Sq(u, v), c = rgb(H, (a + 1) / 2, .04 + (b + 1) / 2 * .92), i = (y * N + x) * 4; d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; d[i + 3] = 255; }
    sg.putImageData(img, 0, 0); g.imageSmoothingQuality = 'high'; g.drawImage(small, 0, 0, cv.width, cv.height); };
  const cur = () => hsl2hex(H, S, L), wrap = x => ((x % 1) + 1) % 1;
  const kin = () => [[H, S, Math.min(.86, L + .18)], [wrap(H - 1 / 12), S, L], [wrap(H + 1 / 12), S, L], [wrap(H + 5 / 12), S, L], [wrap(H + .5), S, L], [wrap(H + 7 / 12), S, L]];
  const place = () => { const R = D / 2, a = H * 2 * Math.PI, rr = R - ringW / 2, hex = cur(), [u, v] = ccSq2Disc(S * 2 - 1, (L - .04) / .92 * 2 - 1);
    hd.style.transform = `translate(${(R + Math.cos(a) * rr).toFixed(1)}px,${(R + Math.sin(a) * rr).toFixed(1)}px)`; hd.style.background = hsl2hex(H, 1, .5); dot.style.transform = `translate(${(R + u * (inR - 6)).toFixed(1)}px,${(R - v * (inR - 6)).toFixed(1)}px)`; dot.style.background = hex;
    o.style.setProperty('--ccp', hex); o.style.setProperty('--cci', L > .58 ? '#111' : '#fff'); hue.setAttribute('aria-valuenow', Math.round(H * 360)); if(document.activeElement !== hx) hx.value = hex;
    go.innerHTML = kin().map(c => { const x = hsl2hex(...c); return `<button data-x="${x}" style="background:${x}" title="${x}: goes with your colour"></button>`; }).join(''); };
  const set = hex => { const [h, s, l] = hex2hsl(hex); if(s > .01) H = h; S = s; L = Math.min(.96, Math.max(.04, l)); draw(); place(); };
  draw(); place(); requestAnimationFrame(() => o.classList.add('on'));
  let frame = 0; const later = d => { if(!frame) frame = requestAnimationFrame(() => { frame = 0; if(d) draw(); place(); }); };
  const pick = e => { const b = pad.getBoundingClientRect(), x = (e.clientX - b.left) / b.width * 2 - 1, y = (e.clientY - b.top) / b.height * 2 - 1, r = Math.hypot(x, y); if(!drag) drag = r > 1 - (ringW + 7) * 2 / D ? 'h' : 's';
    if(drag === 'h'){ H = wrap(Math.atan2(y, x) / (2 * Math.PI)); if(S < .08){ S = .85; if(L < .15 || L > .85) L = .5; } later(true); } else { let u = x * D / 2 / inR, v = -y * D / 2 / inR; const k = Math.hypot(u, v); if(k > 1){ u /= k; v /= k; } const [a, c] = ccDisc2Sq(u, v); S = (a + 1) / 2; L = .04 + (c + 1) / 2 * .92; later(false); } };
  pad.addEventListener('pointerdown', e => { drag = ''; try { pad.setPointerCapture(e.pointerId); } catch(x){} pad.classList.add('held'); pick(e); });
  pad.addEventListener('pointermove', e => { if(pad.classList.contains('held')) pick(e); });
  ['pointerup', 'pointercancel'].forEach(n => pad.addEventListener(n, () => { drag = ''; pad.classList.remove('held'); }));
  pad.addEventListener('wheel', e => { e.preventDefault(); H = wrap(H + Math.sign(e.deltaY) / 120); later(true); }, {passive: false});
  hue.addEventListener('keydown', e => { const k = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1}[e.key]; if(k){ e.preventDefault(); H = wrap(H + k / 180); later(true); } });
  hx.addEventListener('input', () => { const m = /^#?([0-9a-f]{6})$/i.exec(hx.value.trim()); if(m) set('#' + m[1].toLowerCase()); });
  const esc = e => { if(e.key === 'Escape'){ e.stopPropagation(); close(); } }; addEventListener('keydown', esc, true);
  const close = picked => { removeEventListener('keydown', esc, true); o.classList.remove('on'); o.classList.add(picked ? 'picked' : 'off'); setTimeout(() => o.remove(), 620); };
  o.addEventListener('click', e => { const b = e.target.closest('button'); if(!b) return; if(b.dataset.x){ set(b.dataset.x); return; } if(b.classList.contains('ccwold')){ set(was); return; }
    if(b.classList.contains('ccwok')){ const hex = cur(); close(true); ccBlend(hex, () => { scStore({...scLoad(), color: hex}); scExact = true; scApply(); scExact = false; if(typeof renderSettings === 'function') renderSettings(); }); } });
  o.addEventListener('pointerdown', e => { if(!e.target.closest('.ccwring')) close(); });
}
document.addEventListener('click', e => { if(e.target.closest && e.target.closest('[data-set="ccwheel"]')) ccWheel(); });
/* the shape of a whole window (its frame, title bar, buttons and covers) from another style: used by layout mode */
window.MM_SHAPES = {names: EL_NAMES,
  get: sel => (elLoad().find(e => e.k === 'win' && e.s === sel) || {}).l || '',
  set(sel, look){
    const mine = e => e.s === sel || e.s === sel + '>.wtitle' || e.s === sel + ' .cover', list = elLoad().filter(e => !mine(e));
    if(look) list.push({k: 'win', sc: 'all', s: sel, l: look}, {k: 'title', sc: 'group', s: sel + '>.wtitle', l: look}, {k: 'btn', sc: 'group', s: sel, l: look}, {k: 'cover', sc: 'group', s: sel + ' .cover', l: look});
    try { localStorage.setItem(EL_KEY, JSON.stringify(list.slice(-80))); } catch(e){} elPut();
  }};
