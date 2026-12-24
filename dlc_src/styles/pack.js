/* More styles: adds Cyberpunk, Metalheart, Northern Lights, Frutiger Aero and Minimal to Settings > Appearance. The look itself is in pack.css. */
STYLES.push({k:'cyber', n:'Cyberpunk', bg:true}, {k:'metro', n:'Frutiger Metro', bg:true}, {k:'deck', n:'Cassette Futurism', bg:true}, {k:'forge', n:'Metalheart', bg:true}, {k:'aero', n:'Frutiger Aero', bg:true}, {k:'aeros', n:'Frutiger Aero (solid color)'}, {k:'liquid', n:'Liquid', bg:true}, {k:'liner', n:'Modern'});
window.MM_STYLES = true; newStylesSync();   // Northern Lights, Minimal and Solarpunk are picked in the New UI Styles add-on

/* The background picture of Cyberpunk: drawn here (no files, no downloads), tinted with the color you chose in Color Studio,
   with moving effects over them (like the bubbles of Frutiger Aero). The picture can be refused under the style in Settings > Appearance;
   for Frutiger Aero the same box switches between the picture and the solid color. */
(() => {
  const KEY = 'mm_stylebg', FXKEY = 'mm_stylefx2', root = document.documentElement, HEX = /^#[0-9a-f]{6}$/i;
  const read = k => { try { return JSON.parse(localStorage.getItem(k) || '{}'); } catch(e){ return {}; } };
  const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify({...read(k), ...v})); } catch(e){} };
  const rnd = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;   // the same picture every time
  let LIVE = false;   // the moving layer is on: what it moves is left out of the still picture

  /* ---- the chosen color pulls the whole picture to its hue ---- */
  const toHsl = hex => { if(hex.length === 4) hex = '#' + [...hex.slice(1)].map(c => c + c).join('');
    const r = parseInt(hex.substr(1, 2), 16) / 255, g = parseInt(hex.substr(3, 2), 16) / 255, b = parseInt(hex.substr(5, 2), 16) / 255, mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, l = (mx + mn) / 2;
    let h = 0; if(d){ h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h *= 60; if(h < 0) h += 360; }
    return [h, d ? d / (1 - Math.abs(2 * l - 1)) : 0, l]; };
  const css = (h, s, l) => `hsl(${Math.round((h + 360) % 360)},${Math.round(Math.max(0, Math.min(1, s)) * 100)}%,${Math.round(Math.max(0, Math.min(1, l)) * 100)}%)`;
  const whiteReads = ([h, s, l]) => {   // is white writing clear enough on this color (contrast 3 or better)?
    const f = n => { const k = (n + h / 30) % 12, v = l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); };
    return 1.05 / (.2126 * f(0) + .7152 * f(8) + .0722 * f(4) + .05) >= 3; };
  const chosen = () => { for(const k of typeof ccMarks === 'function' && ccMarks().hand.includes('desk') ? ['desk', 'title', 'btn'] : ['title', 'desk', 'btn']){ const v = (root.style.getPropertyValue('--cc-' + k) || '').trim(); if(HEX.test(v)) return v; } return ''; };
  const painter = (base, tint, light, keep) => {
    const t = tint ? toHsl(tint) : null;
    return hex => { let [h, s, l] = toHsl(hex);
      if(t && keep){ const d = ((t[0] - h + 540) % 360) - 180; h += d * .22; s *= .86 + .14 * Math.min(1.2, t[1] / .72); }   // stained glass: only leans toward your color
      else if(t){ const d = ((h - base + 540) % 360) - 180; h = t[0] + d * .05; s *= Math.max(0, Math.min(1.2, t[1] / .72)); }
      if(light === 'day'){ if(l < .5){ l = .965 - l * .93; s *= .88; } }   // a night picture turned into day: dark becomes pale, the neon stays
      else if(light) l = .36 + l * .62;
      return css(h, s, l); };
  };

  const grad = (id, stops) => `<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">${stops.map(s => `<stop offset="${s[0]}" stop-color="${s[1]}" stop-opacity="${s[2] == null ? 1 : s[2]}"/>`).join('')}</linearGradient>`;
  const halo = (id, c, a) => `<radialGradient id="${id}"><stop offset="0" stop-color="${c}" stop-opacity="${a}"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></radialGradient>`;
  const stars = (r, n, h, c) => Array.from({length: n}, () => `<circle cx="${(r() * 1600) | 0}" cy="${(r() * h) | 0}" r="${(.5 + r() * 1.4).toFixed(1)}" fill="${c}" opacity="${(.25 + r() * .7).toFixed(2)}"/>`).join('');
  function cyber(){   // a neon city under a striped sun, wire mountains, a glowing grid running to the horizon
    const r = rnd(77);
    const city = (base, fill, lo, hi, lit) => { let x = -20, s = ''; while(x < 1620){ const w = 40 + r() * 90, mid = Math.min(1, Math.abs(x - 800) / 520), h = (lo + r() * (hi - lo)) * (.45 + .55 * mid); s += `<rect x="${x | 0}" y="${(base - h) | 0}" width="${w | 0}" height="${h | 0}" fill="${fill}"/>`;
      if(lit) s += `<rect x="${x | 0}" y="${(base - h) | 0}" width="${w | 0}" height="2" fill="${r() > .5 ? '#05d9e8' : '#ff2a6d'}" opacity=".8"/>`;
      if(r() > .72) s += `<rect x="${(x + w / 2) | 0}" y="${(base - h - 34) | 0}" width="2" height="34" fill="${fill}"/><circle cx="${(x + w / 2 + 1) | 0}" cy="${(base - h - 36) | 0}" r="3" fill="#ff2a6d"/>`;
      if(lit) for(let wy = base - h + 12; wy < base - 10; wy += 16) for(let wx = x + 8; wx < x + w - 10; wx += 14) if(r() > .76) s += `<rect x="${wx | 0}" y="${wy | 0}" width="5" height="7" fill="${r() > .5 ? '#05d9e8' : '#ff2a6d'}" opacity="${(.4 + r() * .6).toFixed(2)}"/>`;
      x += w + r() * 10; } return s; };
    const peaks = (from, to) => { let d = `M${from} 620`; for(let x = from; x <= to; x += 70) d += `L${x} ${(620 - 40 - r() * 190) | 0}`; return `<path d="${d}L${to} 620Z" fill="#14063a" stroke="#ff2a6d" stroke-width="1.5" stroke-opacity=".7"/>`; };
    const sun = '<circle cx="800" cy="430" r="470" fill="url(#aura)"/><circle cx="800" cy="440" r="235" fill="url(#sun)"/>' + Array.from({length: 8}, (_, i) => `<rect x="555" y="${440 + i * 30}" width="490" height="${3 + i * 2}" fill="#3a0d5e"/>`).join('');
    const grid = Array.from({length: 33}, (_, i) => `<path d="M800 620L${-2400 + i * 200} 900"/>`).join('') + Array.from({length: 11}, (_, i) => `<path d="M0 ${(620 + Math.pow(i / 10, 2) * 280) | 0}H1600"/>`).join('');
    const shine = Array.from({length: 26}, () => { const w = 30 + r() * 150; return `<rect x="${(800 - w / 2 + (r() - .5) * 190) | 0}" y="${(628 + r() * 250) | 0}" width="${w | 0}" height="3" fill="#ff6a9d" opacity="${(.15 + r() * .45).toFixed(2)}"/>`; }).join('');
    return `<defs>${grad('sky', [[0, '#05021a'], [.4, '#260a5c'], [.62, '#7a1470'], [.7, '#d0367a']])}${grad('sun', [[0, '#ffe45e'], [.5, '#ff7a6a'], [1, '#ff2a9d']])}${halo('aura', '#ff4fa0', .55)}${grad('floor', [[0, '#2a0b52'], [1, '#05021a']])}</defs>
      <rect width="1600" height="900" fill="url(#sky)"/>${stars(r, 170, 360, '#cfefff')}${sun}${peaks(0, 560)}${peaks(1050, 1610)}${city(628, '#2a1262', 70, 270, false)}${city(640, '#0b0426', 50, 360, true)}
      <rect y="620" width="1600" height="280" fill="url(#floor)"/>${shine}<g stroke="#05d9e8" stroke-width="1.7" opacity=".7" fill="none">${grid}</g><rect y="612" width="1600" height="14" fill="#ff2a6d" opacity=".28"/><rect y="617" width="1600" height="4" fill="#ff8ab4"/>`;
  }
  /* ---- Metalheart (the chrome-and-thorns look of the early 2000s): brushed steel, bevelled blades that curl out of a
          burning core, rivets, hairline circles and lens glints. Every metal is lit like Photoshop's Bevel & Emboss. ---- */
  function forge(light){
    const r = rnd(2003);
    const bg = light ? ['#e7eaee', '#9aa2ac', '#c9ced6'] : ['#0b0c0e', '#1b1e23', '#050506'];
    let s = `<defs>${grad('fbg', [[0, bg[0]], [.55, bg[1]], [1, bg[2]]])}${halo('core', '#e0202f', light ? .5 : .75)}${halo('white', '#ffffff', .95)}
      <linearGradient id="chrome" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f4f6f8"/><stop offset=".22" stop-color="#7b828c"/><stop offset=".38" stop-color="#15171a"/><stop offset=".52" stop-color="#d9dde3"/><stop offset=".68" stop-color="#4a1015"/><stop offset=".84" stop-color="#e0202f"/><stop offset="1" stop-color="#101114"/></linearGradient>
      <filter id="bevel" x="-10%" y="-10%" width="120%" height="130%"><feGaussianBlur in="SourceAlpha" stdDeviation="5" result="b"/><feSpecularLighting in="b" surfaceScale="9" specularConstant="1.15" specularExponent="22" lighting-color="#ffffff" result="l"><feDistantLight azimuth="235" elevation="38"/></feSpecularLighting><feComposite in="l" in2="SourceAlpha" operator="in" result="s"/><feOffset in="SourceAlpha" dy="14" result="o"/><feGaussianBlur in="o" stdDeviation="12" result="sh"/><feMerge><feMergeNode in="sh"/><feMergeNode in="SourceGraphic"/><feMergeNode in="s"/></feMerge></filter></defs>
      <rect width="1600" height="900" fill="url(#fbg)"/>`;
    for(let i = 0; i < 260; i++){ const y = r() * 900, x = r() * 1700 - 100, w = 80 + r() * 520; s += `<rect x="${x | 0}" y="${y.toFixed(1)}" width="${w | 0}" height="${(.4 + r() * 1.2).toFixed(1)}" fill="${r() > .5 ? '#ffffff' : '#000000'}" opacity="${(.03 + r() * .09).toFixed(3)}"/>`; }
    s += `<circle cx="800" cy="520" r="520" fill="url(#core)"/>`;
    for(const [R, w, op] of [[150, 2, .6], [232, 1, .42], [240, 5, .16], [356, 1, .3], [505, 1, .18]]) s += `<circle cx="800" cy="520" r="${R}" fill="none" stroke="${light ? '#20242a' : '#dfe5ee'}" stroke-width="${w}" opacity="${op}"/>`;
    for(let i = 0; i < (LIVE ? 0 : 72); i++){ const a = i / 72 * 6.2832, R = i % 6 ? 250 : 268; s += `<path d="M${(800 + Math.cos(a) * 240) | 0} ${(520 + Math.sin(a) * 240) | 0}L${(800 + Math.cos(a) * R) | 0} ${(520 + Math.sin(a) * R) | 0}" stroke="${light ? '#20242a' : '#dfe5ee'}" opacity=".4"/>`; }
    const blade = (p0, c1, c2, p1, w) => { const L = [], R = [];
      for(let i = 0; i <= 26; i++){ const t = i / 26, a = 1 - t, at = k => a * a * a * p0[k] + 3 * a * a * t * c1[k] + 3 * a * t * t * c2[k] + t * t * t * p1[k], d = k => 3 * a * a * (c1[k] - p0[k]) + 6 * a * t * (c2[k] - c1[k]) + 3 * t * t * (p1[k] - c2[k]);
        const dx = d(0), dy = d(1), l = Math.hypot(dx, dy) || 1, h = w * Math.pow(1 - t, .85) * (1 + .35 * Math.sin(t * 3.1416)); L.push(`${(at(0) - dy / l * h).toFixed(1)} ${(at(1) + dx / l * h).toFixed(1)}`); R.unshift(`${(at(0) + dy / l * h * .55).toFixed(1)} ${(at(1) - dx / l * h * .55).toFixed(1)}`); }
      return `M${L.join('L')}L${R.join('L')}Z`; };
    const side = [[[800, 640], [560, 700], [330, 520], [40, 600], 46], [[690, 620], [520, 560], [430, 300], [150, 200], 30], [[760, 700], [600, 860], [330, 760], [180, 900], 34],
      [[500, 600], [380, 640], [300, 470], [330, 330], 20], [[300, 560], [200, 480], [180, 380], [20, 330], 16], [[610, 520], [560, 380], [600, 250], [500, 90], 14],
      [[420, 745], [300, 690], [190, 720], [60, 800], 13], [[230, 250], [190, 190], [210, 120], [130, 40], 9]];
    let blades = ''; for(const b of side){ const d = blade(...b); blades += `<path d="${d}"/><path d="${d}" transform="matrix(-1 0 0 1 1600 0)"/>`; }
    blades += `<path d="${blade([800, 560], [770, 420], [830, 300], [800, 70], 26)}"/><path d="${blade([800, 600], [830, 720], [780, 800], [800, 905], 22)}"/>`;
    s += `<g fill="url(#chrome)" filter="url(#bevel)" opacity=".78">${blades}<path d="M800 440L866 520L800 622L734 520Z"/></g><circle cx="800" cy="522" r="34" fill="#e0202f"/><circle cx="788" cy="508" r="12" fill="#ffffff" opacity=".85"/>`;
    for(let x = 60; x < 1600; x += 148) for(const y of [30, 868]) s += `<circle cx="${x}" cy="${y}" r="9" fill="url(#chrome)"/><circle cx="${x - 2}" cy="${y - 2}" r="2.6" fill="#fff" opacity=".9"/>`;
    const glint = (x, y, k) => `<circle cx="${x}" cy="${y}" r="${22 * k}" fill="url(#white)"/><path d="M${x - 95 * k} ${y}L${x} ${y - 2.2}L${x + 95 * k} ${y}L${x} ${y + 2.2}Z M${x} ${y - 70 * k}L${x + 2.2} ${y}L${x} ${y + 70 * k}L${x - 2.2} ${y}Z" fill="#ffffff" opacity=".85"/>`;
    s += `<rect width="1600" height="900" fill="#e0202f" opacity="${light ? .34 : .42}" style="mix-blend-mode:color"/>`;   // the steel takes your colour too
    s += glint(430, 300, .8) + glint(1255, 596, .55) + glint(800, 92, .4);
    return s;
  }
  /* ---- Cassette Futurism (the hardware of the 1970s-80s as the future saw itself): a moulded casing, supergraphic stripes,
          tape reels, a wire-frame scope, vents, lamps and stencilled labels ---- */
  function deck(light){
    const r = rnd(1979), ink = light ? '#2b2418' : '#f0e4c8', bg = light ? ['#ece3cf', '#cfc2a4'] : ['#26211a', '#100e0a'], amber = ['#5c3a0c', '#8d5a12', '#c07c18', '#f0a22c', '#ffcd7a'];
    let s = `<defs>${grad('dbg', [[0, bg[0]], [1, bg[1]]])}${halo('lamp', '#ffb440', .85)}</defs><rect width="1600" height="900" fill="url(#dbg)"/>`;
    for(let x = 0; x <= 1600; x += 40) s += `<path d="M${x} 0V900" stroke="${ink}" opacity="${x % 200 ? .035 : .09}"/>`;
    for(let y = 0; y <= 900; y += 40) s += `<path d="M0 ${y}H1600" stroke="${ink}" opacity="${y % 200 ? .035 : .09}"/>`;
    amber.forEach((c, i) => { const o = i * 38; s += `<path d="M-40 ${610 + o}H${690 - o * .42}Q${770 - o * .42} ${610 + o} ${830 - o * .42} ${550 + o}L${1290 - o * .42} ${90 + o}Q${1350 - o * .42} ${30 + o} ${1430 - o * .42} ${30 + o}H1660" fill="none" stroke="${c}" stroke-width="27"/>`; });
    const reel = (x, y, R) => { let q = `<circle cx="${x}" cy="${y}" r="${R}" fill="${bg[1]}" stroke="${ink}" stroke-width="3" opacity=".95"/><circle cx="${x}" cy="${y}" r="${R * .8}" fill="#5c3a0c"/>`; for(let k = 1; k < 7; k++) q += `<circle cx="${x}" cy="${y}" r="${R * (.8 - k * .055)}" fill="none" stroke="#000" opacity=".22"/>`; q += `<circle cx="${x}" cy="${y}" r="${R * .36}" fill="${ink}"/><circle cx="${x}" cy="${y}" r="${R * .13}" fill="${bg[1]}"/>`; for(let k = 0; k < 6; k++){ const a = k * 1.0472 + .3; q += `<circle cx="${(x + Math.cos(a) * R * .245).toFixed(0)}" cy="${(y + Math.sin(a) * R * .245).toFixed(0)}" r="${R * .052}" fill="${bg[1]}"/>`; } return q; };
    s += reel(1180, 640, 150) + reel(1470, 640, 96) + `<path d="M1180 790Q1330 826 1470 736" fill="none" stroke="#5c3a0c" stroke-width="5"/>`;
    s += `<rect x="86" y="86" width="520" height="360" rx="26" fill="#0c0a06" stroke="${ink}" stroke-width="4"/>`;
    s += `<clipPath id="dscr"><rect x="90" y="90" width="512" height="352" rx="22"/></clipPath>`;
    for(let i = 0; i <= 12; i++){ const x = 346 + (i - 6) * 22; s += `<path d="M${x} 280L${346 + (i - 6) * 120} 440" stroke="#f0a22c" opacity=".55" clip-path="url(#dscr)"/>`; }
    for(const y of [282, 296, 316, 344, 384, 440]) s += `<path d="M96 ${y}H596" stroke="#f0a22c" opacity=".55"/>`;
    let wave = 'M100 200'; for(let x = 100; x <= 590; x += 7) wave += `L${x} ${(200 + Math.sin(x / 23) * 44 * Math.sin(x / 130) + (r() - .5) * 16).toFixed(0)}`;
    s += `<path d="${wave}" fill="none" stroke="#ffcd7a" stroke-width="3"/><circle cx="346" cy="196" r="86" fill="none" stroke="#c07c18" stroke-width="2" opacity=".7"/>`;
    const label = (x, y, text, size, o = .8) => `<text x="${x}" y="${y}" font-family="Consolas,monospace" font-weight="700" font-size="${size}" letter-spacing="4" fill="${ink}" opacity="${o}">${text}</text>`;
    s += label(88, 72, 'MsCH SYSTEM 79 / SIDE A', 24) + label(110, 124, 'SIGNAL', 17, .55).replace(ink, '#ffcd7a') + label(1060, 862, 'TAPE C-90  TYPE II', 22) + label(1100, 440, '04', 120, .16);
    for(let i = 0; i < 18; i++){ const lit = r() > .55; s += `<rect x="${670 + i * 26}" y="96" width="16" height="16" rx="3" fill="${lit ? '#ffcd7a' : '#5c3a0c'}"/>${lit ? `<circle cx="${678 + i * 26}" cy="104" r="22" fill="url(#lamp)" opacity=".5"/>` : ''}`; }
    for(let i = 0; i < 11; i++) s += `<rect x="670" y="${150 + i * 17}" width="${300 - i * 9}" height="7" rx="3.5" fill="#000" opacity="${light ? .22 : .5}"/>`;
    let bx = 90; for(let i = 0; i < 46; i++){ const w = 2 + (r() * 3 | 0) * 2; s += `<rect x="${bx}" y="800" width="${w}" height="54" fill="${ink}" opacity=".6"/>`; bx += w + 3; }
    for(const [x, y] of [[28, 28], [1572, 28], [28, 872], [1572, 872]]) s += `<circle cx="${x}" cy="${y}" r="13" fill="${bg[0]}" stroke="${ink}" stroke-width="2"/><path d="M${x - 7} ${y - 7}l14 14M${x + 7} ${y - 7}l-14 14" stroke="${ink}" stroke-width="2.5"/>`;
    return s;
  }
  /* ---- Frutiger Metro (Vectordelia, 2004-2012): flat vector shapes piled up around music: target circles, curls,
          outline stars, a record, a boombox, halftone dots, paint drips. Drawn here straight from your color; white is
          a bright poster, black is the same poster lit at night. The two wallpapers that can be picked instead are
          other people's work (see CREDITS.md): metro-boombox.webp by NezukoRempaDeviart07, metro-rings.webp by
          selene switchblade. ---- */
  function metro(light, tint){
    const r = rnd(2008), [h, s, l0] = tint || [203, .96, .49], l = Math.max(.34, Math.min(.62, l0)), f = n => n.toFixed(1);
    const main = css(h, s, l), pale = css(h, s, Math.min(.84, l + .27)), soft = css(h, s * .85, .9), deep = css(h, s, l * .55);
    const K = light ? '#0a1118' : '#000000', Wt = light ? '#ffffff' : css(h, s * .9, .9), edge = light ? K : pale;
    let a = `<defs>${grad('mbg', light ? [[0, '#ffffff'], [.62, soft], [1, pale]] : [[0, css(h, s * .6, .045)], [.65, css(h, s * .75, .13)], [1, css(h, s * .8, .07)]])}${halo('mglow', main, light ? .55 : .62)}</defs><rect width="1600" height="900" fill="url(#mbg)"/>`;
    for(let i = 0; i < 18; i++){ const A = i / 18 * 6.2832, B = A + .15; a += `<path d="M470 560L${f(470 + Math.cos(A) * 1500)} ${f(560 + Math.sin(A) * 1500)}L${f(470 + Math.cos(B) * 1500)} ${f(560 + Math.sin(B) * 1500)}Z" fill="${light ? main : pale}" opacity="${light ? .1 : .055}"/>`; }
    a += `<circle cx="470" cy="560" r="520" fill="url(#mglow)"/><circle cx="1330" cy="320" r="430" fill="url(#mglow)"/>`;
    const dots = (x0, y0, cols, rows, fade) => { let q = ''; for(let j = 0; j < rows; j++) for(let i = 0; i < cols; i++){ const R = 4.6 * Math.max(0, 1 - fade(i / cols, j / rows)); if(R > .7) q += `<circle cx="${x0 + i * 15 + (j % 2) * 7}" cy="${y0 + j * 14}" r="${f(R)}"/>`; } return q; };
    a += `<g fill="${light ? main : pale}" opacity="${light ? .75 : .4}">${dots(600, 8, 40, 20, (u, v) => v * 1.05 + Math.abs(u - .5) * .9)}${dots(1180, 640, 28, 19, (u, v) => (1 - u) * .8 + (1 - v) * .75)}</g>`;
    a += `<path d="M0 712Q420 640 840 706T1600 668V900H0Z" fill="${light ? main : deep}"/>`;
    for(let y = 724; y < 900; y += 15) a += `<rect y="${y}" width="1600" height="5" fill="${K}" opacity="${light ? .22 : .5}"/>`;
    a += `<path d="M0 712Q420 640 840 706T1600 668" fill="none" stroke="${light ? '#ffffff' : pale}" stroke-width="7"/>`;
    a += `<path d="M0 0H150L0 150Z" fill="${Wt}"/><path d="M178 0H300L0 300V178Z" fill="${main}"/><path d="M328 0H410L0 410V328Z" fill="${light ? K : deep}"/>`;
    const target = (x, y, R) => `<circle cx="${x + R * .09}" cy="${y + R * .11}" r="${R}" fill="${K}" opacity="${light ? .22 : .55}"/>` +
      [[1, edge], [.93, light ? '#ffffff' : css(h, s * .6, .09)], [.72, main], [.52, light ? '#ffffff' : css(h, s * .6, .09)], [.33, light ? K : pale], [.17, light ? main : K]].map(([k, c]) => `<circle cx="${x}" cy="${y}" r="${f(R * k)}" fill="${c}"/>`).join('');
    const ghost = (x, y, R, o) => `<g fill="none" stroke="${light ? main : pale}" opacity="${o}"><circle cx="${x}" cy="${y}" r="${R}" stroke-width="${f(R * .14)}"/><circle cx="${x}" cy="${y}" r="${f(R * .64)}" stroke-width="${f(R * .07)}"/><circle cx="${x}" cy="${y}" r="${f(R * .34)}" stroke-width="${f(R * .1)}"/></g>`;
    a += ghost(1090, 150, 118, .45) + ghost(720, 520, 96, .35) + ghost(1560, 470, 150, .4) + ghost(230, 410, 70, .45) + ghost(930, 300, 52, .5);
    const curl = (x, y, R, turn, dir, w, c, o = 1) => { let d = '', px = x, py = y; for(let i = 0; i <= 70; i++){ const t = i / 70, A = turn + dir * t * 8.4, q = R * (1 - t * .86); px = x + Math.cos(A) * q; py = y + Math.sin(A) * q; d += (i ? 'L' : 'M') + f(px) + ' ' + f(py); }
      const sx = x + Math.cos(turn) * R, sy = y + Math.sin(turn) * R, tx = sx + Math.sin(turn) * dir * R * 2.1, ty = sy - Math.cos(turn) * dir * R * 2.1;
      return `<g fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" opacity="${o}"><path d="M${f(tx)} ${f(ty + R * .5)}Q${f((tx + sx) / 2 + Math.cos(turn) * R)} ${f((ty + sy) / 2 + Math.sin(turn) * R)} ${f(sx)} ${f(sy)}"/><path d="${d}"/></g>` + `<circle cx="${f(px)}" cy="${f(py)}" r="${w * .95}" fill="${c}" opacity="${o}"/>`; };
    a += curl(640, 240, 92, 2.4, 1, 13, Wt) + curl(1050, 520, 74, -.6, -1, 11, Wt) + curl(150, 600, 66, .9, -1, 10, Wt) + curl(1270, 110, 56, 3.4, 1, 9, light ? K : main) + curl(880, 640, 48, 4.4, 1, 8, light ? K : pale);
    const blot = (x, y, R, c) => { let q = `<g fill="${c}"><circle cx="${x}" cy="${y}" r="${R}"/>`; for(let i = 0; i < 26; i++){ const A = r() * 6.2832, d = R * (.8 + r() * r() * 1.5), k = R * (.06 + r() * .24) * (1.7 - d / R * .6); q += `<circle cx="${f(x + Math.cos(A) * d)}" cy="${f(y + Math.sin(A) * d)}" r="${f(Math.max(2, k))}"/>`; }
      for(let i = 0; i < 4; i++){ const bx = x - R * .7 + i * R * .45, len = R * (.8 + r() * 1.5), w = R * (.13 + r() * .1); q += `<rect x="${f(bx)}" y="${f(y)}" width="${f(w)}" height="${f(len)}" rx="${f(w / 2)}"/><circle cx="${f(bx + w / 2)}" cy="${f(y + len)}" r="${f(w * .8)}"/>`; } return q + '</g>'; };
    a += blot(1480, 96, 46, light ? K : main) + blot(560, 120, 30, main) + blot(80, 520, 36, light ? main : deep);
    let rec = `<circle cx="318" cy="574" r="204" fill="${K}" opacity="${light ? .25 : .6}"/><circle cx="300" cy="556" r="204" fill="${main}"/><circle cx="300" cy="556" r="192" fill="#0c1116"/>`;
    for(let k = 178; k > 92; k -= 9) rec += `<circle cx="300" cy="556" r="${k}" fill="none" stroke="#ffffff" stroke-width="1" opacity=".13"/>`;
    rec += `<path d="M300 556L190 402A190 190 0 0 1 292 366Z M300 556L410 710A190 190 0 0 1 308 746Z" fill="#ffffff" opacity=".17"/><circle cx="300" cy="556" r="74" fill="${main}"/><circle cx="300" cy="556" r="74" fill="none" stroke="${Wt}" stroke-width="6"/><circle cx="300" cy="556" r="26" fill="${Wt}"/><circle cx="300" cy="556" r="9" fill="#0c1116"/>`;
    a += rec;
    const spk = (x, y) => `<circle cx="${x}" cy="${y}" r="66" fill="${K}"/><circle cx="${x}" cy="${y}" r="54" fill="none" stroke="${main}" stroke-width="9"/><circle cx="${x}" cy="${y}" r="34" fill="${light ? '#232d36' : deep}"/><circle cx="${x}" cy="${y}" r="13" fill="${pale}"/>`;
    let box = `<path d="M70 26V-34Q70 -52 90 -52H326Q346 -52 346 -34V26" fill="none" stroke="${edge}" stroke-width="18"/><rect x="12" y="34" width="420" height="214" rx="24" fill="${K}" opacity="${light ? .25 : .55}"/><rect width="420" height="214" rx="24" fill="${light ? '#ffffff' : css(h, s * .45, .17)}" stroke="${edge}" stroke-width="7"/><rect x="22" y="18" width="376" height="38" rx="9" fill="${main}"/>`;
    for(let i = 0; i < 24; i++) box += `<rect x="${38 + i * 11}" y="${28 + (i % 4 ? 8 : 0)}" width="3" height="${i % 4 ? 10 : 20}" fill="#ffffff"/>`;
    box += `<circle cx="340" cy="37" r="12" fill="${Wt}"/><circle cx="374" cy="37" r="12" fill="${Wt}"/>${spk(94, 136)}${spk(326, 136)}<rect x="170" y="86" width="80" height="62" rx="8" fill="${K}"/><circle cx="192" cy="117" r="12" fill="${pale}"/><circle cx="228" cy="117" r="12" fill="${pale}"/>`;
    for(let i = 0; i < 4; i++) box += `<rect x="${170 + i * 21}" y="166" width="16" height="30" rx="4" fill="${i === 1 ? main : edge}"/>`;
    a += `<g transform="translate(620 600) rotate(-11) scale(.92)">${box}</g>`;
    a += `<g transform="translate(790 318) rotate(12)"><path d="M-118 34A118 118 0 0 1 118 34" fill="none" stroke="${light ? K : pale}" stroke-width="22" stroke-linecap="round"/><rect x="-148" y="14" width="62" height="112" rx="30" fill="${main}" stroke="${light ? K : pale}" stroke-width="7"/><rect x="86" y="14" width="62" height="112" rx="30" fill="${main}" stroke="${light ? K : pale}" stroke-width="7"/><path d="M-117 126Q-110 250 20 226T150 300" fill="none" stroke="${light ? K : pale}" stroke-width="6"/></g>`;
    a += target(1330, 330, 158) + target(1146, 566, 94) + target(1478, 640, 118) + target(1190, 250, 54) + target(1530, 190, 66) + target(1286, 795, 72) + target(520, 830, 48) + target(990, 790, 38);
    const star = (x, y, R, rot, fill, line, w) => { let d = ''; for(let i = 0; i < 10; i++){ const A = rot + i * .62832 - 1.5708, q = i % 2 ? R * .44 : R; d += (i ? 'L' : 'M') + f(x + Math.cos(A) * q) + ' ' + f(y + Math.sin(A) * q); } return `<path d="${d}Z" fill="${fill}" stroke="${line}" stroke-width="${w}" stroke-linejoin="round"/>`; };
    a += star(468, 214, 76, -.25, light ? K : '#000000', Wt, 11) + star(930, 132, 58, .3, main, light ? K : pale, 9) + star(1040, 356, 34, -.4, Wt, light ? K : main, 6) + star(118, 800, 62, .2, light ? '#ffffff' : main, light ? K : pale, 9) + star(1556, 810, 48, -.2, main, Wt, 7) + star(560, 404, 24, .5, light ? K : pale, Wt, 4);
    for(let i = 0; i < 46; i++){ const x = r() * 1600, y = r() * 880, k = 4 + r() * r() * 20; a += `<path d="M${f(x)} ${f(y - k)}Q${f(x)} ${f(y)} ${f(x + k)} ${f(y)}Q${f(x)} ${f(y)} ${f(x)} ${f(y + k)}Q${f(x)} ${f(y)} ${f(x - k)} ${f(y)}Q${f(x)} ${f(y)} ${f(x)} ${f(y - k)}Z" fill="${light ? (i % 3 ? '#ffffff' : main) : (i % 3 ? pale : '#ffffff')}"/>`; }
    for(let i = 0; i < 90; i++) a += `<circle cx="${f(r() * 1600)}" cy="${f(r() * 700)}" r="${f(1.5 + r() * r() * 9)}" fill="${[main, pale, light ? K : main][i % 3]}" opacity="${f(.35 + r() * .6)}"/>`;
    return a;
  }
  /* a ready wallpaper in your color: every blue pixel gets your hue and strength, white and black stay; the black
     look dims it to night, the white look lifts it */
  const walls = {};
  function recolor(file, tint, light, done){
    const key = file + tint + light; if(walls[key]) return walls[key] === 1 ? null : done(walls[key]);
    walls[key] = 1;
    const img = new Image();
    img.onload = () => { const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
      const d = x.getImageData(0, 0, c.width, c.height), p = d.data, t = tint ? toHsl(tint) : null, T = t ? Math.max(.3, Math.min(.66, t[2])) : .5;
      for(let i = 0; i < p.length; i += 4){
        let R = p[i] / 255, G = p[i + 1] / 255, B = p[i + 2] / 255;
        if(t){ const mx = Math.max(R, G, B), mn = Math.min(R, G, B); if(mx - mn > .04){ let L = (mx + mn) / 2; const S = Math.min(1, (mx - mn) / (1 - Math.abs(2 * L - 1) || 1) * Math.min(1.1, t[1] / .85));
          L = L < .5 ? L * T / .5 : T + (L - .5) * (1 - T) / .5;
          const C = (1 - Math.abs(2 * L - 1)) * S, H = t[0] / 60, X = C * (1 - Math.abs(H % 2 - 1)), m = L - C / 2, k = H | 0;
          R = m + (k === 0 || k === 5 ? C : k === 1 || k === 4 ? X : 0); G = m + (k === 1 || k === 2 ? C : k === 0 || k === 3 ? X : 0); B = m + (k === 3 || k === 4 ? C : k === 2 || k === 5 ? X : 0); } }
        if(light){ R = .26 + R * .74; G = .26 + G * .74; B = .26 + B * .74; } else { R *= .56; G *= .56; B *= .58; }
        p[i] = R * 255; p[i + 1] = G * 255; p[i + 2] = B * 255;
      }
      x.putImageData(d, 0, 0); c.toBlob(b => { walls[key] = URL.createObjectURL(b); done(walls[key]); }, 'image/jpeg', .9); };
    img.onerror = () => { delete walls[key]; };
    img.src = '/dlc/styles/' + file;
  }
  const metroBg = () => { let v = ''; try { v = localStorage.getItem('mm_metrobg') || ''; } catch(e){} return v === 'rings' || v === 'boombox' ? v : ''; };

  /* ---- Northern Lights: a polar night over mountains, a black forest and a still lake that mirrors the sky. ---- */
  function aurora(){
    const r = rnd(913);
    let s = `<defs>${grad('sky', [[0, '#030716'], [.45, '#081a38'], [.7, '#0f3350']])}${grad('a1', [[0, '#7a4dff', 0], [.45, '#4de3c0', .55], [.86, '#6dffa8', .9], [1, '#6dffa8', 0]])}${grad('a2', [[0, '#c35cff', 0], [.5, '#6b7dff', .5], [.88, '#3ee8e0', .75], [1, '#3ee8e0', 0]])}${grad('lake', [[0, '#0e3047'], [1, '#02060f']])}${halo('moon', '#dff3ff', .55)}<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="9"/></filter></defs>
      <rect width="1600" height="900" fill="url(#sky)"/>${stars(r, 260, 520, '#e8f6ff')}<circle cx="1270" cy="150" r="130" fill="url(#moon)"/><circle cx="1270" cy="150" r="34" fill="#f2fbff"/>`;
    const ribbon = (y0, amp, h, fill, op, phase) => { let out = `<g filter="url(#soft)" opacity="${op}">`; for(let x = -40; x < 1640; x += 17){ const y = y0 + Math.sin(x / 210 + phase) * amp + Math.sin(x / 71 + phase * 3) * amp * .32, hh = h * (.55 + r() * .75); out += `<rect x="${x}" y="${(y - hh) | 0}" width="${(16 + r() * 12) | 0}" height="${hh | 0}" fill="url(#${fill})" opacity="${(.35 + r() * .65).toFixed(2)}"/>`; } return out + '</g>'; };
    s += ribbon(330, 74, 250, 'a1', .8, .6) + ribbon(250, 56, 190, 'a2', .7, 2.7) + ribbon(420, 38, 130, 'a1', .45, 4.4);
    const range = (base, lo, hi, step, fill, snow) => { const pts = []; for(let x = -40; x <= 1680; x += step) pts.push([x + (r() - .5) * step * .5, base - lo - r() * (hi - lo)]);
      let out = `<path d="M-60 ${base}${pts.map(p => `L${p[0] | 0} ${p[1] | 0}`).join('')}L1700 ${base}Z" fill="${fill}"/>`;
      if(snow) for(const [x, y] of pts) if(base - y > (lo + hi) / 2) out += `<path d="M${x | 0} ${y | 0}L${(x + 30) | 0} ${(y + 34) | 0}L${(x + 12) | 0} ${(y + 28) | 0}L${(x + 2) | 0} ${(y + 46) | 0}L${(x - 12) | 0} ${(y + 26) | 0}L${(x - 28) | 0} ${(y + 32) | 0}Z" fill="#cfe8f5" opacity=".8"/>`;
      return out; };
    s += range(640, 90, 280, 150, '#102a42', true) + range(646, 30, 140, 110, '#071827', false);
    const pine = (x, base, h) => `<path d="M${x} ${base - h}l${h * .13} ${h * .27}h${-h * .06}l${h * .16} ${h * .3}h${-h * .07}l${h * .19} ${h * .43}h${-h * .7}l${h * .19} ${-h * .43}h${-h * .07}l${h * .16} ${-h * .3}h${-h * .06}Z" fill="#030d15"/>`;
    s += '<rect y="640" width="1600" height="260" fill="url(#lake)"/>';
    for(let i = 0; i < 70; i++){ const w = 30 + r() * 190, x = r() * 1600, y = 652 + r() * 230; s += `<rect x="${x | 0}" y="${y | 0}" width="${w | 0}" height="${(1.5 + r() * 2.5).toFixed(1)}" fill="${['#6dffa8', '#3ee8e0', '#6b7dff', '#cfe8f5'][r() * 4 | 0]}" opacity="${(.06 + r() * .26).toFixed(2)}"/>`; }
    for(let x = -20; x < 1620; x += 15 + r() * 20){ const edge = Math.min(1, Math.abs(x - 800) / 700); s += pine(x | 0, 650 + ((r() * 12) | 0), (26 + r() * 46 + edge * edge * 90) | 0); }
    for(const x of [30, 105, 170, 1440, 1515, 1585]) s += pine(x, 905, (230 + r() * 120) | 0);
    return s;
  }
  /* the great stained glass window of Dark Academia: a rose, two pointed lancets with jewelled borders, diamond panes and
     medallions, every pane in its own lead. In its own colors it glows like a church; in your color it is all shades of it. */
  function stainedGlass(light, ink){
    const r = rnd(1313), lead = light ? '#4a2f17' : '#120b06';
    const J = light ? ['#d9788a', '#efb65a', '#7fb89a', '#82a8d6', '#b98ac2', '#f4d37a', '#e29470', '#93c7c4'] : ['#8e2233', '#c07a1e', '#2f6b4a', '#27507e', '#6d3470', '#d9a441', '#a8452a', '#2f7476'];
    const pale = light ? ['#fff4d8', '#f7e6bd', '#efdcb0'] : ['#8a6a3a', '#6f5430', '#a8854a'];
    const pick = a => a[r() * a.length | 0];
    const pane = (d, fill, op) => `<path d="${d}" fill="${fill}" fill-opacity="${op || .93}" stroke="${lead}" stroke-width="2.6" stroke-linejoin="round"/>`;
    const at = (cx, cy, R, a) => `${(cx + Math.cos(a) * R).toFixed(1)} ${(cy + Math.sin(a) * R).toFixed(1)}`;
    const sector = (cx, cy, r0, r1, a0, a1) => `M${at(cx, cy, r0, a0)}L${at(cx, cy, r1, a0)}A${r1} ${r1} 0 0 1 ${at(cx, cy, r1, a1)}L${at(cx, cy, r0, a1)}A${r0} ${r0} 0 0 0 ${at(cx, cy, r0, a0)}Z`;
    const ring = (cx, cy, r0, r1, n, cols, turn) => Array.from({length: n}, (_, i) => pane(sector(cx, cy, r0, r1, i / n * 6.2832 + (turn || 0), (i + 1) / n * 6.2832 + (turn || 0)), cols[i % cols.length])).join('');
    const petals = (cx, cy, r0, r1, n, cols, wide) => Array.from({length: n}, (_, i) => { const a = i / n * 6.2832 - 1.5708, w = wide * 6.2832 / n;
      return pane(`M${at(cx, cy, r0, a)}Q${at(cx, cy, r1 * .86, a - w)} ${at(cx, cy, r1, a)}Q${at(cx, cy, r1 * .86, a + w)} ${at(cx, cy, r0, a)}Z`, cols[i % cols.length]) + `<path d="M${at(cx, cy, r0 + 4, a)}L${at(cx, cy, r1 - 5, a)}" stroke="${lead}" stroke-width="1.6"/>`; }).join('');
    const dot = (x, y, R, c) => `<circle cx="${x}" cy="${y}" r="${R}" fill="${c}" stroke="${lead}" stroke-width="2.4"/>`;
    const foil = (x, y, R, c, n) => Array.from({length: n || 4}, (_, i) => dot(+(x + Math.cos(i / (n || 4) * 6.2832 - 1.5708) * R * .62).toFixed(1), +(y + Math.sin(i / (n || 4) * 6.2832 - 1.5708) * R * .62).toFixed(1), +(R * .52).toFixed(1), c)).join('') + dot(x, y, +(R * .42).toFixed(1), J[5]);
    const arch = 'M590 770V300Q590 90 800 40Q1010 90 1010 300V770Z';
    let s = `<clipPath id="gwin"><path d="${arch}"/></clipPath><path d="${arch}" fill="${lead}"/><g clip-path="url(#gwin)">`;
    // background quarries of the whole window
    for(let row = -1; row < 40; row++) for(let col = 0; col < 16; col++){ const x = 586 + col * 30 + (row % 2 ? 15 : 0), y = 40 + row * 20; s += pane(`M${x} ${y}l15 20l-15 20l-15 -20Z`, pick(pale), .8); }
    // the two lancets
    for(const [x0, x1, side] of [[604, 790, 0], [810, 996, 1]]){
      const m = (x0 + x1) / 2, top = 318, shape = `M${x0} 758V${top + 62}Q${x0} ${top - 8} ${m} ${top - 40}Q${x1} ${top - 8} ${x1} ${top + 62}V758Z`;
      s += `<clipPath id="lan${side}"><path d="${shape}"/></clipPath><g clip-path="url(#lan${side})"><path d="${shape}" fill="${lead}"/>`;
      for(let row = 0; row < 26; row++) for(let col = 0; col < 7; col++){ const x = x0 + col * 31 + (row % 2 ? 15.5 : 0), y = top - 50 + row * 19; const c = (col + row) % 5 === 0 ? pick(J) : (col * 3 + row) % 7 === 0 ? J[5] : pick(pale); s += pane(`M${x} ${y}l15.5 19l-15.5 19l-15.5 -19Z`, c, .9); }
      for(let y = top - 44, i = 0; y < 758; y += 24, i++) for(const x of [x0, x1 - 17]) s += pane(`M${x} ${y}h17v24h-17Z`, J[(i + (x === x0 ? 0 : 3)) % J.length]) + (i % 3 === 1 ? dot(x + 8.5, y + 12, 4.5, J[5]) : '');
      for(let x = x0 + 17, i = 0; x < x1 - 20; x += 25.3, i++) s += pane(`M${x.toFixed(1)} 736h25.3v22h-25.3Z`, J[(i * 3 + 1) % J.length]);
      s += `</g><path d="${shape}" fill="none" stroke="${ink}" stroke-width="7"/>`;
      // upper medallion
      const my = 468;
      s += dot(m, my, 66, J[3]) + ring(m, my, 52, 65, 16, [J[0], J[5]]) + ring(m, my, 36, 52, 8, side ? [J[3], J[7]] : [J[2], J[7]], .39) + dot(m, my, 36, side ? J[3] : J[0]);
      s += side
        ? `<path d="M${m + 8} ${my - 22}A24 24 0 1 0 ${m + 8} ${my + 22}A19 22 0 1 1 ${m + 8} ${my - 22}Z" fill="${J[5]}" stroke="${lead}" stroke-width="2.4"/>` + [[14, -9, 5], [20, 11, 3.5], [3, 3, 2.5]].map(p => `<path d="M${m + p[0]} ${my + p[1] - p[2] * 2}Q${m + p[0]} ${my + p[1]} ${m + p[0] + p[2] * 2} ${my + p[1]}Q${m + p[0]} ${my + p[1]} ${m + p[0]} ${my + p[1] + p[2] * 2}Q${m + p[0]} ${my + p[1]} ${m + p[0] - p[2] * 2} ${my + p[1]}Q${m + p[0]} ${my + p[1]} ${m + p[0]} ${my + p[1] - p[2] * 2}Z" fill="${pale[0]}"/>`).join('')
        : pane(`M${m} ${my - 8}Q${m - 12} ${my - 20} ${m - 28} ${my - 15}V${my + 13}Q${m - 12} ${my + 8} ${m} ${my + 19}Z`, pale[0]) + pane(`M${m} ${my - 8}Q${m + 12} ${my - 20} ${m + 28} ${my - 15}V${my + 13}Q${m + 12} ${my + 8} ${m} ${my + 19}Z`, pale[1]) + [-4, 3].map(k => `<path d="M${m - 23} ${my + k - 3}q10 -3 18 4M${m + 5} ${my + k + 1}q8 -7 18 -4" stroke="${lead}" stroke-width="1.5" fill="none"/>`).join('');
      // lower medallion: a pointed quatrefoil
      const ly = 636;
      s += pane(`M${m} ${ly - 74}Q${m + 26} ${ly - 34} ${m + 62} ${ly}Q${m + 26} ${ly + 34} ${m} ${ly + 74}Q${m - 26} ${ly + 34} ${m - 62} ${ly}Q${m - 26} ${ly - 34} ${m} ${ly - 74}Z`, J[side ? 4 : 6]) + petals(m, ly, 8, 52, 4, [J[side ? 2 : 3], J[side ? 7 : 1]], .62) + petals(m, ly, 6, 30, 8, [J[5], pale[0]], .5) + dot(m, ly, 9, J[0]);
    }
    // the rose window
    const cx = 800, cy = 176;
    s += dot(cx, cy, 120, lead) + ring(cx, cy, 104, 119, 32, [J[3], J[0], J[2], J[5]]) + ring(cx, cy, 66, 104, 12, [J[7], J[4]], -1.3090) + petals(cx, cy, 24, 103, 12, [J[0], J[1], J[3], J[2]], .56);
    for(let i = 0; i < 12; i++){ const a = i / 12 * 6.2832 - 1.309; s += dot(+(cx + Math.cos(a) * 89).toFixed(1), +(cy + Math.sin(a) * 89).toFixed(1), 8, J[5]); }
    s += ring(cx, cy, 24, 40, 16, [pale[0], J[6]]) + petals(cx, cy, 5, 34, 8, [J[5], J[0]], .6) + dot(cx, cy, 9, pale[0]);
    // small foils between the rose and the lancets
    s += foil(662, 262, 25, J[2]) + foil(938, 262, 25, J[4]) + foil(800, 330, 20, J[3], 3) + foil(704, 92, 16, J[0], 3) + foil(896, 92, 16, J[7], 3) + foil(630, 196, 17, J[6]) + foil(970, 196, 17, J[1]);
    s += `</g><g fill="none" stroke="${ink}"><path d="${arch}" stroke-width="13"/><path d="M800 350V770" stroke-width="12"/><circle cx="${cx}" cy="${cy}" r="122" stroke-width="7"/><path d="M590 300Q640 250 678 252M1010 300Q960 250 922 252" stroke-width="5"/></g><path d="${arch}" fill="none" stroke="${lead}" stroke-width="2.5"/>`;
    // the colored light it throws on the floor
    s += [[640, 560, 0], [745, 700, 3], [860, 930, 2], [965, 1075, 5]].map(p => `<path d="M${p[0]} 776L${p[0] + 55} 776L${p[1] + 90} 900L${p[1] - 20} 900Z" fill="${J[p[2]]}" opacity="${light ? .34 : .2}"/>`).join('');
    return '<!--glass-->' + s + '<!--/glass-->';   // (marked: the glass keeps its many colors)
  }
  /* ---- Dark Academia (Aesthetics Wiki): a library at night. A great stained glass window, tall shelves of bound books,
          candles, a star chart and an open book. The white look is the same room by day on parchment. ---- */
  /* ---- Solarpunk (Aesthetics Wiki): a rising sun behind a green city, art nouveau rays and vines, round glass towers
          with gardens on them, turbines and panels. ---- */
  function solar(light){
    const r = rnd(2008), glass = light ? '#f4fff6' : '#bdf5d0', edge = light ? '#2f9e68' : '#8fe8b4';
    const sky = light ? ['#e9f8e4', '#bfe9bd', '#fdf8d8'] : ['#030d09', '#0c2c1f', '#2c6b45'];
    let s = `<defs>${grad('ssky', [[0, sky[0]], [.55, sky[1]], [.8, sky[2]]])}${halo('sglow', light ? '#fff3b0' : '#9df0b4', .85)}</defs><rect width="1600" height="900" fill="url(#ssky)"/>`;
    if(!light) s += stars(r, 130, 420, '#d8ffe6');
    for(let i = 0; i < 36; i += 2){ const a = i / 36 * 6.2832, b = (i + 1) / 36 * 6.2832; s += `<path d="M800 600L${(800 + Math.cos(a) * 1300) | 0} ${(600 + Math.sin(a) * 1300) | 0}L${(800 + Math.cos(b) * 1300) | 0} ${(600 + Math.sin(b) * 1300) | 0}Z" fill="${light ? '#ffffff' : '#7fe0a0'}" opacity="${light ? .34 : .07}"/>`; }
    s += `<circle cx="800" cy="600" r="430" fill="url(#sglow)"/><circle cx="800" cy="600" r="212" fill="${light ? '#fff6bd' : '#a9f2bd'}"/>`;
    for(const [R, w] of [[240, 7], [268, 2.5], [330, 1.5]]) s += `<circle cx="800" cy="600" r="${R}" fill="none" stroke="${edge}" stroke-width="${w}" opacity=".55"/>`;
    const turbine = (x, y, k) => `<g fill="${glass}" opacity=".92"><path d="M${x - 4 * k} ${y + 340 * k}L${x - 1.5 * k} ${y}h${3 * k}L${x + 4 * k} ${y + 340 * k}Z"/>${(LIVE ? [] : [8, 128, 248]).map(a => `<path d="M${x} ${y}q${14 * k} ${-26 * k} ${2 * k} ${-96 * k}q${-14 * k} ${60 * k} ${-2 * k} ${96 * k}Z" transform="rotate(${a} ${x} ${y})"/>`).join('')}<circle cx="${x}" cy="${y}" r="${6 * k}"/></g>`;
    s += turbine(250, 330, 1) + turbine(400, 430, .66) + turbine(1340, 300, 1.1) + turbine(1200, 450, .6);
    const tower = (x, w, h, base) => { const top = base - h; let q = `<path d="M${x} ${base}V${top + w / 2}Q${x} ${top} ${x + w / 2} ${top - 22}Q${x + w} ${top} ${x + w} ${top + w / 2}V${base}Z" fill="${light ? '#e8fbee' : '#1c5a40'}" stroke="${edge}" stroke-width="2.5"/>`;
      for(let y = top + w / 2 + 8; y < base - 16; y += 30){ q += `<path d="M${x} ${y}Q${x + w / 2} ${y + 13} ${x + w} ${y}" fill="none" stroke="${edge}" stroke-width="2" opacity=".8"/>`;
        for(let i = 0; i < 6; i++) if(r() > .45) q += `<circle cx="${(x + r() * w) | 0}" cy="${(y + 5 + r() * 7) | 0}" r="${(4 + r() * 7).toFixed(0)}" fill="${['#3fae6c', '#6fcf7e', '#2c8a58'][r() * 3 | 0]}"/>`;
        if(!light && r() > .4) q += `<rect x="${(x + 8 + r() * (w - 22)) | 0}" y="${(y + 17) | 0}" width="7" height="6" rx="2" fill="#eaffc8"/>`; }
      return q; };
    s += tower(590, 74, 250, 660) + tower(682, 56, 180, 660) + tower(890, 62, 215, 660) + tower(968, 84, 290, 660) + tower(500, 52, 140, 680) + tower(1072, 50, 128, 680);
    const hill = (y, amp, fill, ph) => { let d = `M0 900V${y}`; for(let x = 0; x <= 1600; x += 80) d += `L${x} ${(y + Math.sin(x / 210 + ph) * amp + r() * 9).toFixed(0)}`; return `<path d="${d}L1600 900Z" fill="${fill}"/>`; };
    s += hill(650, 34, light ? '#9bd592' : '#124330', .4) + hill(720, 40, light ? '#6dbd78' : '#0d3425', 2.6);
    for(let k = 0; k < 7; k++){ const x = 600 + k * 62, y = 760 + (k % 2) * 8; s += `<g transform="translate(${x} ${y}) skewX(-18)"><rect width="50" height="32" fill="${light ? '#1f6b52' : '#06251c'}" stroke="${glass}" stroke-width="2"/><path d="M17 0v32M34 0v32M0 16h50" stroke="${glass}" stroke-width="1" opacity=".7"/></g>`; }
    s += hill(815, 24, light ? '#46a263' : '#082418', 4.4);
    const leaf = (x, y, a, k, c) => `<path transform="translate(${x | 0} ${y | 0}) rotate(${a | 0}) scale(${k.toFixed(2)})" d="M0 0Q18 -20 52 0Q18 20 0 0Z" fill="${c}"/>`;
    const vine = P => { let q = `<path d="M${P[0]}C${P[1]} ${P[2]} ${P[3]}" fill="none" stroke="${light ? '#1f7a4c' : '#5fcf8c'}" stroke-width="7" stroke-linecap="round"/>`;
      for(let i = 1; i < 20; i++){ const t = i / 20, a = 1 - t, at = k => a * a * a * P[0][k] + 3 * a * a * t * P[1][k] + 3 * a * t * t * P[2][k] + t * t * t * P[3][k], d = k => 3 * a * a * (P[1][k] - P[0][k]) + 6 * a * t * (P[2][k] - P[1][k]) + 3 * t * t * (P[3][k] - P[2][k]), ang = Math.atan2(d(1), d(0)) * 57.3 + (i % 2 ? 56 : -56);
        q += leaf(at(0), at(1), ang, .6 + r() * .8, ['#2f9e68', '#57bb6c', '#1d7a52', '#86d98a'][r() * 4 | 0]); }
      return q; };
    s += vine([[-20, 80], [170, -30], [330, 220], [520, 20]]) + vine([[1620, 60], [1420, -40], [1300, 230], [1080, 30]]) + vine([[-20, 880], [60, 640], [260, 700], [300, 905]]) + vine([[1620, 880], [1540, 620], [1320, 720], [1290, 905]]);
    return s;
  }
  /* ---- Vaporwave (Aesthetics Wiki): a striped sun going down over a checkered shore, marble columns, palms and mountains of
          wire. Soft pastels by day, deep violet at night. ---- */
  /* a palm: a bent trunk and long drooping leaves */
  function palm(x, y, k, side, light){
    const dark = light ? '#5c3f91' : '#0b0220', top = [x + side * 52 * k, y - 420 * k];
    let q = `<path d="M${x - 13 * k} ${y}Q${x - 6 * k + side * 4} ${y - 240 * k} ${top[0] - 5 * k} ${top[1]}L${top[0] + 6 * k} ${top[1]}Q${x + 14 * k + side * 12} ${y - 230 * k} ${x + 14 * k} ${y}Z" fill="${dark}"/>`;
    for(const [dx, dy, drop] of [[-190, -20, 90], [-145, -105, 20], [-40, -140, -30], [85, -125, 10], [175, -50, 80], [130, 45, 130], [-125, 55, 125]]){
      const ex = top[0] + dx * k, ey = top[1] + (dy + drop * .5) * k, mx = top[0] + dx * .5 * k, my = top[1] + (dy - 45) * k;
      q += `<path d="M${top[0]} ${top[1]}Q${mx} ${my} ${ex} ${ey}Q${mx + 6 * k} ${my + 38 * k} ${top[0]} ${top[1] + 10 * k}Z" fill="${dark}"/>`;
    }
    return q + `<circle cx="${top[0] - 9 * k}" cy="${top[1] + 13 * k}" r="${10 * k}" fill="${dark}"/><circle cx="${top[0] + 12 * k}" cy="${top[1] + 15 * k}" r="${9 * k}" fill="${dark}"/>`;
  }
  /* their moving effects */
  const emberFx = {def: 28, label: 'Embers rising from the forge (a click strikes sparks)', many: 'Embers', max: 90,
    list: [], sparks: [],
    init(){ this.list = []; this.sparks = []; },
    click(x, y){ for(let i = 0; i < 26; i++){ const a = -Math.PI / 2 + (Math.random() - .5) * 2.6, v = 120 + Math.random() * 330; this.sparks.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1}); } this.sparks.push({x, y, vx: 0, vy: 0, a: 1, star: true}); },
    step(g, W, H, c1, c2, n){
      while(this.list.length < n) this.list.push({x: Math.random() * W, y: Math.random() * H, r: .7 + Math.random() * 1.9, p: Math.random() * 7, v: 14 + Math.random() * 42});
      this.list.length = n;
      for(const e of this.list){ e.p += .05; e.y -= e.v * .033; e.x += Math.sin(e.p) * .6; if(e.y < -6){ e.y = H + 6; e.x = Math.random() * W; }
        const a = Math.min(1, e.y / H + .15) * (.55 + .45 * Math.sin(e.p * 3.1)); g.fillStyle = c1; g.globalAlpha = a * .3; g.beginPath(); g.arc(e.x, e.y, e.r * 3.2, 0, 7); g.fill(); g.fillStyle = c2; g.globalAlpha = Math.max(0, a); g.fillRect(e.x - e.r / 2, e.y - e.r, e.r, e.r * 2.2); }
      this.sparks = this.sparks.filter(p => { p.a -= p.star ? .09 : .028; if(p.a <= 0) return false;
        if(p.star){ g.fillStyle = '#fff'; g.globalAlpha = p.a; const L = 70 * p.a; g.beginPath(); g.moveTo(p.x - L, p.y); g.lineTo(p.x, p.y - 3); g.lineTo(p.x + L, p.y); g.lineTo(p.x, p.y + 3); g.fill(); g.beginPath(); g.moveTo(p.x, p.y - L); g.lineTo(p.x + 3, p.y); g.lineTo(p.x, p.y + L); g.lineTo(p.x - 3, p.y); g.fill(); return true; }
        const ox = p.x, oy = p.y; p.vy += 17; p.x += p.vx * .033; p.y += p.vy * .033; g.strokeStyle = p.a > .6 ? c2 : c1; g.globalAlpha = p.a; g.lineWidth = 1.8; g.beginPath(); g.moveTo(ox - p.vx * .016, oy - p.vy * .016); g.lineTo(p.x, p.y); g.stroke(); return true; });
    }};
  const scanFx = {def: 14, label: 'The screen lives: blinking lamps (a click locks a target)', many: 'Lamps', max: 60,
    list: [], marks: [],
    init(){ this.list = []; this.marks = []; },
    click(x, y){ this.marks.push({x, y, a: 1}); },
    step(g, W, H, c1, c2, n){
      while(this.list.length < n) this.list.push({x: Math.round(Math.random() * W / 12) * 12, y: Math.round(Math.random() * H / 12) * 12, t: Math.random() * 6, v: .03 + Math.random() * .12});
      this.list.length = n;
      for(const l of this.list){ l.t += l.v; if(l.t > 6.28){ l.t = 0; l.x = Math.round(Math.random() * W / 12) * 12; l.y = Math.round(Math.random() * H / 12) * 12; } if(Math.sin(l.t) > .2){ g.fillStyle = c2; g.globalAlpha = .75; g.fillRect(l.x, l.y, 5, 5); g.globalAlpha = .18; g.fillRect(l.x - 4, l.y - 4, 13, 13); } }
      this.marks = this.marks.filter(m => { m.a -= .035; if(m.a <= 0) return false; const R = 12 + m.a * 44, k = 10; g.strokeStyle = c2; g.globalAlpha = Math.min(1, m.a * 1.5); g.lineWidth = 2;
        for(const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]){ g.beginPath(); g.moveTo(m.x + sx * R, m.y + sy * (R - k)); g.lineTo(m.x + sx * R, m.y + sy * R); g.lineTo(m.x + sx * (R - k), m.y + sy * R); g.stroke(); }
        g.fillStyle = c1; g.fillRect(m.x - 2, m.y - 2, 4, 4); return true; });
    }};
  const popFx = {def: 12, label: 'Floating rings, dots and stars (a click makes a splash)', many: 'Shapes', max: 70,
    list: [], bits: [],
    init(){ this.list = []; this.bits = []; },
    click(x, y){ for(let i = 0; i < 20; i++){ const a = i / 20 * 6.283 + Math.random() * .25, v = 90 + Math.random() * 240; this.bits.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1, r: 3 + Math.random() * 8, c: i % 3}); } this.bits.push({x, y, ring: true, a: 1}); },
    step(g, W, H, c1, c2, n){
      const wh = document.documentElement.dataset.theme === 'dark' ? '#fff' : c1;
      while(this.list.length < n) this.list.push({x: Math.random() * W, y: Math.random() * H, r: 4 + Math.random() * 11, v: 8 + Math.random() * 24, p: Math.random() * 7, k: Math.random() * 3 | 0});
      this.list.length = n;
      const star = (x, y, k) => { g.beginPath(); g.moveTo(x, y - k); g.quadraticCurveTo(x, y, x + k, y); g.quadraticCurveTo(x, y, x, y + k); g.quadraticCurveTo(x, y, x - k, y); g.quadraticCurveTo(x, y, x, y - k); g.fill(); };
      for(const e of this.list){ e.p += .03; e.y -= e.v * .033; e.x += Math.sin(e.p) * .5; if(e.y < -20){ e.y = H + 20; e.x = Math.random() * W; }
        g.globalAlpha = .5; if(e.k === 0){ g.strokeStyle = wh; g.lineWidth = 2; g.beginPath(); g.arc(e.x, e.y, e.r, 0, 7); g.stroke(); g.beginPath(); g.arc(e.x, e.y, e.r * .45, 0, 7); g.stroke(); }
        else if(e.k === 1){ g.fillStyle = c2; g.beginPath(); g.arc(e.x, e.y, e.r * .5, 0, 7); g.fill(); }
        else { g.fillStyle = wh; g.globalAlpha = .25 + .45 * Math.abs(Math.sin(e.p * 1.7)); star(e.x, e.y, e.r * 1.2); } }
      this.bits = this.bits.filter(b => { b.a -= b.ring ? .05 : .028; if(b.a <= 0) return false; g.globalAlpha = b.a;
        if(b.ring){ g.strokeStyle = wh; g.lineWidth = 7 * b.a; g.beginPath(); g.arc(b.x, b.y, 8 + (1 - b.a) * 80, 0, 7); g.stroke(); return true; }
        b.x += b.vx * .033; b.y += b.vy * .033; b.vy += 9; b.vx *= .94; b.vy *= .94; g.fillStyle = b.c === 0 ? wh : b.c === 1 ? c1 : c2; if(b.c === 2) star(b.x, b.y, b.r * 1.6); else { g.beginPath(); g.arc(b.x, b.y, b.r * b.a, 0, 7); g.fill(); } return true; });
    }};
  const snowFx = {def: 40, label: 'Falling snow and shooting stars (a click throws sparks)', many: 'Snowflakes', max: 120,
    list: [], stars: [], sparks: [],
    init(){ this.list = []; this.stars = []; this.sparks = []; },
    click(x, y){ for(let i = 0; i < 14; i++){ const a = i / 14 * 6.283 + Math.random() * .3, v = 60 + Math.random() * 130; this.sparks.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1, s: i % 2}); } },
    step(g, W, H, c1, c2, n){
      while(this.list.length < n) this.list.push({x: Math.random() * W, y: Math.random() * H, r: .6 + Math.random() * Math.random() * 3, p: Math.random() * 7});
      this.list.length = n;
      g.fillStyle = '#e8f7ff';
      for(const f of this.list){ f.p += .025; f.y += (10 + f.r * 14) * .033; f.x += Math.sin(f.p) * .5 + .12; if(f.y > H + 5){ f.y = -5; f.x = Math.random() * W; } if(f.x > W + 5) f.x = -5; g.globalAlpha = .35 + f.r / 7; g.beginPath(); g.arc(f.x, f.y, f.r, 0, 7); g.fill(); }
      if(this.stars.length < 1 && Math.random() < .006) this.stars.push({x: Math.random() * W * .8, y: Math.random() * H * .3, t: 0});
      this.stars = this.stars.filter(o => { o.t += .033; if(o.t > 1) return false; const x = o.x + o.t * 520, y = o.y + o.t * 210; const gr = g.createLinearGradient(x - 130, y - 52, x, y); gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(1, '#fff'); g.strokeStyle = gr; g.lineWidth = 2; g.globalAlpha = Math.sin(o.t * Math.PI); g.beginPath(); g.moveTo(x - 130, y - 52); g.lineTo(x, y); g.stroke(); return true; });
      this.sparks = this.sparks.filter(p => { p.a -= .035; if(p.a <= 0) return false; p.x += p.vx * .033; p.y += p.vy * .033; p.vy += 4; p.vx *= .95; p.vy *= .95; g.fillStyle = p.s ? c1 : c2; g.globalAlpha = p.a; g.beginPath(); g.arc(p.x, p.y, 1 + p.a * 2.4, 0, 7); g.fill(); return true; });
    }};
  const moteFx = {def: 30, label: 'Candle dust drifting in the air (a click scatters pages)', many: 'Motes', max: 90,
    list: [], bits: [],
    init(){ this.list = []; this.bits = []; },
    click(x, y){ for(let i = 0; i < 12; i++){ const a = -Math.PI / 2 + (Math.random() - .5) * 3, v = 50 + Math.random() * 150; this.bits.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1, s: 4 + Math.random() * 6, t: Math.random() * 6, w: -5 + Math.random() * 10}); } },
    step(g, W, H, c1, c2, n){
      while(this.list.length < n) this.list.push({x: Math.random() * W, y: Math.random() * H, r: .6 + Math.random() * 1.7, p: Math.random() * 7, v: 2 + Math.random() * 9});
      this.list.length = n;
      const day = document.documentElement.dataset.theme !== 'dark';
      for(const e of this.list){ e.p += .018; e.y -= e.v * .033; e.x += Math.sin(e.p) * .35; if(e.y < -5){ e.y = H + 5; e.x = Math.random() * W; }
        const a = Math.max(0, .35 + .35 * Math.sin(e.p * 2.3)); g.fillStyle = day ? c1 : c2; g.globalAlpha = a * .2; g.beginPath(); g.arc(e.x, e.y, e.r * 3.5, 0, 7); g.fill(); g.globalAlpha = a; g.beginPath(); g.arc(e.x, e.y, e.r, 0, 7); g.fill(); }
      this.bits = this.bits.filter(b => { b.a -= .022; if(b.a <= 0) return false; b.vy += 5; b.vx *= .96; b.vy *= .96; b.x += b.vx * .033; b.y += b.vy * .033; b.t += b.w * .033;
        const w = b.s * Math.abs(Math.cos(b.t * 2)) + 1;
        g.save(); g.translate(b.x, b.y); g.rotate(b.t); g.globalAlpha = b.a; g.fillStyle = '#f4e8cc'; g.fillRect(-w / 2, -b.s * .7, w, b.s * 1.4); g.strokeStyle = c1; g.lineWidth = 1; g.strokeRect(-w / 2, -b.s * .7, w, b.s * 1.4); g.restore(); return true; });
    }};
  const leafFx = {def: 14, label: 'Leaves and seeds on the wind (a click blooms)', many: 'Leaves', max: 60,
    list: [], bits: [],
    init(){ this.list = []; this.bits = []; },
    click(x, y){ for(let i = 0; i < 14; i++){ const a = i / 14 * 6.283, v = 80 + Math.random() * 120; this.bits.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1, t: a, s: 5 + Math.random() * 5, c: i % 2}); } },
    step(g, W, H, c1, c2, n){
      const leaf = (x, y, t, s, c) => { g.save(); g.translate(x, y); g.rotate(t); g.fillStyle = c; g.beginPath(); g.moveTo(-s, 0); g.quadraticCurveTo(0, -s * .85, s, 0); g.quadraticCurveTo(0, s * .85, -s, 0); g.fill(); g.restore(); };
      while(this.list.length < n) this.list.push({x: Math.random() * W, y: Math.random() * H, s: 4 + Math.random() * 7, p: Math.random() * 7, v: 12 + Math.random() * 22, seed: Math.random() < .35});
      this.list.length = n;
      for(const e of this.list){ e.p += .027; e.y += (e.seed ? -e.v * .4 : e.v) * .033; e.x += .35 + Math.sin(e.p) * .9; if(e.y > H + 12){ e.y = -12; e.x = Math.random() * W; } if(e.y < -12){ e.y = H + 12; e.x = Math.random() * W; } if(e.x > W + 12) e.x = -12;
        if(e.seed){ g.strokeStyle = c2; g.globalAlpha = .6; g.lineWidth = 1; for(let k = 0; k < 6; k++){ const a = k * 1.047 + e.p * .4; g.beginPath(); g.moveTo(e.x, e.y); g.lineTo(e.x + Math.cos(a) * e.s, e.y + Math.sin(a) * e.s); g.stroke(); } }
        else { g.globalAlpha = .7; leaf(e.x, e.y, Math.sin(e.p * 1.3) * 1.4, e.s, c1); } }
      this.bits = this.bits.filter(b => { b.a -= .028; if(b.a <= 0) return false; b.vx *= .94; b.vy = b.vy * .94 + 2; b.x += b.vx * .033; b.y += b.vy * .033; b.t += .06; g.globalAlpha = b.a; leaf(b.x, b.y, b.t, b.s, b.c ? c1 : c2); return true; });
    }};
  /* the picture of Liquid: deep water with light playing on it */
  function liquid(light){
    const r = rnd(4711), deep = light ? ['#eafaff', '#bfeafc', '#86d2f3'] : ['#0c4a6b', '#062a44', '#020d1a'], shine = light ? '#ffffff' : '#6fe3ff';
    let s = `<defs>${grad('lqsea', [[0, deep[0]], [.5, deep[1]], [1, deep[2]]])}${halo('lqsun', shine, light ? .9 : .45)}</defs><rect width="1600" height="900" fill="url(#lqsea)"/><circle cx="420" cy="-60" r="620" fill="url(#lqsun)"/>`;
    for(let i = 0; i < 26; i++){ const y = 30 + i * 34 + r() * 20; let d = `M-40 ${y.toFixed(0)}`; for(let k = 0; k < 9; k++) d += `q${(50 + r() * 60).toFixed(0)} ${(-34 + r() * 68).toFixed(0)} 200 ${(-8 + r() * 16).toFixed(0)}`;
      s += `<path d="${d}" fill="none" stroke="${shine}" stroke-width="${(1 + r() * 3).toFixed(1)}" opacity="${(.05 + r() * (light ? .45 : .16)).toFixed(2)}"/>`; }
    for(let i = 0; i < 46; i++){ const q = 3 + r() * r() * 30, bx = r() * 1600, by = r() * 900;
      s += `<circle cx="${bx.toFixed(0)}" cy="${by.toFixed(0)}" r="${q.toFixed(1)}" fill="${shine}" opacity=".07"/><circle cx="${bx.toFixed(0)}" cy="${by.toFixed(0)}" r="${q.toFixed(1)}" fill="none" stroke="${shine}" stroke-width="1.5" opacity="${light ? .8 : .4}"/><circle cx="${(bx - q * .35).toFixed(0)}" cy="${(by - q * .35).toFixed(0)}" r="${(q * .2).toFixed(1)}" fill="${shine}" opacity=".85"/>`; }
    return s;
  }
  /* its moving water: round drops, a pool at the bottom and a thin skin of water round every window are one field, so whatever
     touches melts together. The graphics card draws it for every point of the screen (without one, the processor draws it coarser). */
  const liqFine = () => { try { return localStorage.getItem('mm_water') !== 'light'; } catch(e){ return true; } };
  const LIQ_VS = 'attribute vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }';
  const LIQ_FS = `#extension GL_OES_standard_derivatives : enable
  precision highp float;
  uniform vec2 size; uniform float scale, t, level, day, ground, dim; uniform vec3 c1, c2; uniform vec4 B[48]; uniform vec4 W[10]; uniform vec4 G[4]; uniform sampler2D pool, shot; uniform float pic;
  void main(){
    vec2 P = vec2(gl_FragCoord.x, size.y * scale - gl_FragCoord.y) / scale;
    float f = 0.;
    for(int i = 0; i < 48; i++){ vec4 b = B[i]; if(b.z <= 0.) continue; vec2 d = (P - b.xy) / b.zw; float q = 1. - dot(d, d); if(q > 0.) f += q * q; }
    float sy = level + texture2D(pool, vec2(P.x / size.x, .5)).r * 160. - 80.;
    f += clamp((P.y - sy) / 44. + .44, 0., 1.25);
    float wave = sin(P.x * .047 + t * 2.3) * 2.4 + sin(P.y * .058 - t * 1.9) * 2.4 + sin((P.x + P.y) * .021 + t * 1.1) * 2.2;
    for(int i = 0; i < 10; i++){ vec4 w = W[i]; if(w.z <= 0.) continue; vec2 q = abs(P - w.xy) - w.zw + 42.; float d = length(max(q, 0.)) + min(max(q.x, q.y), 0.) - 42. - 2. + wave;
      float k = d > 0. ? 1. - d / 40. : 1. + d / 30.; if(k > 0.) f += .85 * k * k; }   /* the water gathers closely round each panel and shapes it */
    float gx = dFdx(f), gy = -dFdy(f), aa = abs(gx) + abs(gy) + .002, T = .46;
    float a = smoothstep(T - aa, T + aa, f), deep = smoothstep(T + .04, 1.35, f), rim = 1. - smoothstep(T, T + .2, f);
    vec3 n = normalize(vec3(-vec2(gx, gy) * scale * 46. * (1. - deep * .75), 1.));
    vec3 L = normalize(vec3(-.55, -.72, .5));
    float spec = pow(max(dot(n, normalize(L + vec3(0., 0., 1.))), 0.), 42.), diff = max(dot(n, L), 0.), back = max(dot(n, -L), 0.);
    float ca = pow(abs(sin(P.x * .021 + sin(P.y * .027 + t * .8) * 2.4 + t * .5) * sin(P.y * .025 - t * .7 + sin(P.x * .017 + t * .4) * 2.2)), 7.);
    vec3 col = mix(c2, c1, smoothstep(T, T + .5, f));
    col *= 1. - deep * mix(.48, .1, day);
    col += c2 * ca * .22 * deep + c2 * rim * .3 + c2 * back * .35 * (1. - deep);
    col *= .86 + .32 * diff;
    col += vec3(spec) * (1. - deep * .7);
    float al = a * min(1., mix(.78, .66, day) + rim * .16 + spec * .45);
    float halo = smoothstep(.18, T, f) * (1. - a) * .2; col = mix(c2, col, a); al = al + halo;
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; float r = length((P - g.xy) * vec2(1., 1.18));
      float o = exp(-pow((r - g.z) / 2., 2.)) + .4 * exp(-pow((r - g.z * .66) / 1.7, 2.));
      o *= g.w; col = mix(col, mix(c2, vec3(1.), .45), min(1., o)); al = max(al, o * .85); }
    al = min(al, 1.);
    vec4 water = vec4(min(col, 1.) * al, al);
    if(ground > 0.){   // the deep water behind it all: slow swells, a net of light and shafts from above, always on the move
      float sw = sin(P.x * .0042 + t * .33 + sin(P.y * .0057 - t * .21) * 2.) * sin(P.y * .0051 - t * .27 + sin(P.x * .0031 + t * .18) * 2.4);
      float net = pow(1. - min(1., abs(sin(P.x * .0125 + sin(P.y * .0143 + t * .55) * 2.1 + t * .31) + sin(P.y * .0118 - t * .43 + sin(P.x * .0097 - t * .37) * 2.)) * .62), 7.);
      float ray = pow(max(0., sin((P.x + P.y * .55) * .0086 + t * .26) * sin((P.x + P.y * .42) * .0033 - t * .15)), 2.) * (1. - P.y / size.y * .8);
      vec3 bg = mix(mix(c1 * .16, c1 * .52, .5 + .5 * sw), mix(vec3(1.), c1, .16 + .2 * (.5 + .5 * sw)), day);
      bg += c2 * (net * .14 + ray * .26) * (1. - day * .35);
      if(pic > 0.){   // the chosen background picture is what lies under the water: it sways and breathes with it
        vec2 sway = vec2(sin(P.y * .0125 + t * .85) + .6 * sin((P.x + P.y) * .0068 - t * .55) + .35 * sin(P.y * .031 - t * 1.4), cos(P.x * .0094 - t * .68) + .6 * sin((P.x - P.y) * .0081 + t * .47) + .35 * cos(P.x * .027 + t * 1.2)) * 9.;
        for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; vec2 v = P - g.xy; float r = length(v); sway += v / max(r, 1.) * sin((r - g.z) * .14) * exp(-pow((r - g.z) / 26., 2.)) * g.w * 14.; }
        float cover = max(size.x / 1600., size.y / 900.) * (1.07 + .025 * sin(t * .11));
        vec2 at = (P + sway - size * .5 + vec2(sin(t * .071) * 22., cos(t * .057) * 14.)) / (vec2(1600., 900.) * cover) + .5;
        bg = texture2D(shot, clamp(at, 0., 1.)).rgb * (1. + .1 * sw) + c2 * (net * .13 + ray * .2) * (1. - day * .5);
      }
      bg *= 1. - dim * mix(.75, .3, day);
      water += vec4(min(bg, 1.), 1.) * ground * (1. - water.a);
    }
    gl_FragColor = water;
  }`;
  const waterFx = {def: 11, label: 'Water behind the app and round its windows: drops melt into each other, a click splashes', many: 'Drops', max: 24, back: true,
    list: [], drops: [], rings: [], sur: null, vel: null, el: null, gl: null, u: null, no: false, rects: [], tick: 0, W: 0, H: 0, rgb: {},
    init(){ this.list = []; this.drops = []; this.rings = []; this.sur = new Float32Array(72); this.vel = new Float32Array(72); this.tick = 0; },
    poke(x, f){ if(!this.sur || !this.W) return; const i = Math.round(x / this.W * 71); for(let k = -3; k <= 3; k++){ const j = i + k; if(j >= 0 && j < 72) this.vel[j] += f * (1 - Math.abs(k) / 4); } },
    click(x, y){
      for(let i = 0; i < 3; i++){ const a = -Math.PI / 2 + (Math.random() - .5) * 2, v = 90 + Math.random() * 130; this.drops.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: 4 + Math.random() * 6}); }
      if(this.drops.length > 24) this.drops.splice(0, this.drops.length - 24);
      this.rings.push({x, y, t: 0}); if(this.rings.length > 4) this.rings.shift();
      for(const b of this.list){ const dx = b.x - x, dy = b.y - y, d = Math.hypot(dx, dy) || 1; if(d < 160){ const k = (1 - d / 160) * 45; b.vx += dx / d * k; b.vy += dy / d * k; b.w = Math.max(b.w, .25); } }
      this.poke(x, 1 + (this.H ? y / this.H : 0) * 2);
    },
    color(c){ if(!this.rgb[c]){ const k = document.createElement('canvas'); k.width = k.height = 1; const q = k.getContext('2d', {willReadFrequently: true}); q.fillStyle = c; q.fillRect(0, 0, 1, 1); this.rgb[c] = q.getImageData(0, 0, 1, 1).data; } return this.rgb[c]; },
    show(v){ if(this.el) this.el.style.visibility = v ? '' : 'hidden'; },
    gone(){ if(this.el){ const lose = this.gl && this.gl.getExtension('WEBGL_lose_context'); this.el.remove(); this.el = this.gl = this.u = null; if(lose) lose.loseContext(); } },
    start(){
      const el = document.createElement('canvas'); el.id = 'liqGl';
      const gl = el.getContext('webgl', {premultipliedAlpha: true, antialias: false, powerPreference: 'low-power'});
      if(!gl || !gl.getExtension('OES_standard_derivatives')){ this.no = true; return false; }
      const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.warn(gl.getShaderInfoLog(s)); return s; };
      const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, LIQ_VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, LIQ_FS)); gl.linkProgram(prog);
      if(!gl.getProgramParameter(prog, gl.LINK_STATUS)){ this.no = true; return false; }
      gl.useProgram(prog);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const p = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      for(const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      this.u = {}; this.shot = null; this.shotUrl = ''; this.hasShot = false;
      for(const n of ['size', 'scale', 't', 'level', 'day', 'ground', 'dim', 'c1', 'c2', 'B', 'W', 'G', 'shot', 'pic']) this.u[n] = gl.getUniformLocation(prog, n === 'B' || n === 'W' || n === 'G' ? n + '[0]' : n);
      el.addEventListener('webglcontextlost', () => { if(this.el === el){ this.no = true; this.el = this.gl = this.u = null; el.remove(); } });
      this.el = el; this.gl = gl; document.body.appendChild(el); return true;
    },
    picture(){   // the background picture of the style, handed to the graphics card so that it can move it
      const gl = this.gl, root_ = document.documentElement;
      const m = root_.classList.contains('stylebg') ? /url\(\s*["']?(.*?)["']?\s*\)\s*$/s.exec(root_.style.getPropertyValue('--stylebg').trim()) : null, url = m ? m[1].replace(/\\(["'])/g, '$1') : '';
      if(url === this.shotUrl) return; this.shotUrl = url; this.hasShot = false; if(!url) return;
      const img = new Image(); img.onload = () => {
        if(this.gl !== gl || this.shotUrl !== url) return;
        const k = document.createElement('canvas'); k.width = 1600; k.height = 900; k.getContext('2d').drawImage(img, 0, 0, 1600, 900);
        try { gl.activeTexture(gl.TEXTURE1); if(!this.shot) this.shot = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.shot);
          for(const [a, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, a, v);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, k); this.hasShot = true; } catch(e){ console.warn(e.message); }
        gl.activeTexture(gl.TEXTURE0);
      }; img.src = url;
    },
    windows(){   // where the windows of the app are: the water clings to them
      const base = this.el.getBoundingClientRect(); if(!base.width) return;
      const kx = this.W / base.width, ky = this.H / base.height, out = [];
      for(const e of document.querySelectorAll('#setPanel:not([hidden]):not(.pout) .jbox,#jamPanel:not([hidden]):not(.pout) .jbox,#lyWin:not([hidden]),#karPanel:not([hidden]),.side,.queue,.player,.cwin,.wgt')){
        const r = e.getBoundingClientRect(); if(r.width < 40 || r.height < 30) continue;
        out.push([(r.left - base.left + r.width / 2) * kx, (r.top - base.top + r.height / 2) * ky, r.width / 2 * kx, r.height / 2 * ky]);
        if(out.length === 10) break;
      }
      this.rects = out;
    },
    move(W, H, n, T){
      while(this.list.length < n){ const q = 34 + Math.random() * Math.random() * 78; this.list.push({x: Math.random() * W, y: Math.random() * H * .66, vx: -30 + Math.random() * 60, vy: -30 + Math.random() * 60, r: q, p: Math.random() * 7, w: 0}); }
      this.list.length = n;
      const L = this.list;
      for(let i = 0; i < n; i++){ const b = L[i]; b.p += T; b.w *= .96;
        b.vx += Math.cos(b.p * .53 + i) * 11 * T; b.vy += Math.sin(b.p * .71 + i * 2) * 12 * T;
        for(let j = i + 1; j < n; j++){ const o = L[j], dx = o.x - b.x, dy = o.y - b.y, d = Math.hypot(dx, dy) || 1, k = d / (b.r + o.r);
          if(k > .75 && k < 1.55){ const pull = 26 * T / d; b.vx += dx * pull; b.vy += dy * pull; o.vx -= dx * pull; o.vy -= dy * pull; }   // (surface tension: near drops reach for each other)
          else if(k < .45){ const push = 60 * T / d; b.vx -= dx * push; b.vy -= dy * push; o.vx += dx * push; o.vy += dy * push; } }
        const v = Math.hypot(b.vx, b.vy); if(v > 52){ b.vx *= .965; b.vy *= .965; }
        if(b.x < 20) b.vx += 60 * T; if(b.x > W - 20) b.vx -= 60 * T; if(b.y < 20) b.vy += 60 * T; if(b.y > H * .7) b.vy -= 70 * T;
        b.x += b.vx * T; b.y += b.vy * T; }
      const level = H * .72, s = this.sur, u = this.vel;
      if(Math.random() < .09) this.poke(Math.random() * W, -2.2 + Math.random() * 4.4);
      for(let i = 0; i < 72; i++) u[i] = (u[i] + (s[Math.max(0, i - 1)] + s[Math.min(71, i + 1)] - 2 * s[i]) * .24 - s[i] * .014) * .982;
      for(let i = 0; i < 72; i++) s[i] = Math.max(-70, Math.min(70, s[i] + u[i]));
      const surf = x => { const p = x / W * 71, i = Math.min(70, Math.max(0, p | 0)); return level + s[i] + (s[i + 1] - s[i]) * (p - i); };
      this.drops = this.drops.filter(d => { d.vy += 880 * T; d.x += d.vx * T; d.y += d.vy * T; d.r *= .992; if(d.vy > 0 && d.y > surf(d.x)){ this.poke(d.x, d.r * .22); return false; } return d.x > -60 && d.x < W + 60 && d.y < H + 60 && d.r > 3; });
      this.rings = this.rings.filter(o => (o.t += T) < .95);
      const shapes = [];   // x, y and the two half widths of every drop
      for(const b of L){ const j = Math.sin(b.p * (3.1 + b.w * 9)) * (.07 + b.w * .24); shapes.push([b.x, b.y, b.r * (1 + j) * 1.75, b.r * (1 - j) * 1.75]); }
      for(const d of this.drops) shapes.push([d.x, d.y, d.r * 1.75, d.r * (1 + Math.min(.7, Math.abs(d.vy) / 700)) * 1.75]);
      return {shapes, surf, level};
    },
    step(g, W, H, c1, c2, n){
      const T = .033; this.W = W; this.H = H;
      if(!this.sur) this.init();
      const w = this.move(W, H, n, T), day = document.documentElement.dataset.theme !== 'dark', A = this.color(c1), B = this.color(c2);
      if(!this.no && (this.gl || this.start())){
        const gl = this.gl, el = this.el, k = liqFine() ? Math.min(1.5, window.devicePixelRatio || 1) : .6, cw = Math.round(W * k), ch = Math.round(H * k);
        if(el.width !== cw || el.height !== ch){ el.width = cw; el.height = ch; gl.viewport(0, 0, cw, ch); this.tick = 0; }
        const open = document.querySelectorAll('#setPanel:not([hidden]):not(.pout),#jamPanel:not([hidden]):not(.pout)').length;
        if(open !== this.open){ this.open = open; this.tick = 0; }   // (a panel that closes loses its water at once)
        if(this.tick % 10 === 0) this.picture();
        if(this.tick++ % 3 === 0) this.windows();
        const bs = new Float32Array(192), ws = new Float32Array(40), gs = new Float32Array(16), px = new Uint8Array(72 * 4);
        if(part('drops')) w.shapes.slice(0, 48).forEach((s, i) => bs.set(s, i * 4)); if(part('rims')) this.rects.forEach((r, i) => ws.set(r, i * 4));
        if(part('splash')) this.rings.forEach((o, i) => gs.set([o.x, o.y, 8 + o.t * 85, (1 - o.t / .95) * .45], i * 4));
        for(let i = 0; i < 72; i++){ px[i * 4] = Math.max(0, Math.min(255, Math.round((this.sur[i] + 80) / 160 * 255))); px[i * 4 + 3] = 255; }
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 72, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, px);
        const u = this.u;
        gl.uniform2f(u.size, W, H); gl.uniform1f(u.scale, cw / W); gl.uniform1f(u.t, (performance.now() / 1000) % 1000); gl.uniform1f(u.level, part('drops') ? w.level : H * 4); gl.uniform1f(u.day, day ? 1 : 0); gl.uniform1f(u.ground, part('ground') ? (document.documentElement.classList.contains('stylebg') && !this.hasShot ? .45 : 1) : 0); gl.uniform1i(u.shot, 1); gl.uniform1f(u.pic, this.hasShot ? 1 : 0); gl.uniform1f(u.dim, dimNow());
        gl.uniform3f(u.c1, A[0] / 255, A[1] / 255, A[2] / 255); gl.uniform3f(u.c2, B[0] / 255, B[1] / 255, B[2] / 255);
        gl.uniform4fv(u.B, bs); gl.uniform4fv(u.W, ws); gl.uniform4fv(u.G, gs);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        return;
      }
      const S = 3, fw = Math.ceil(W / S), fh = Math.ceil(H / S);   // no graphics card to ask: the processor draws the drops and the pool
      if(!this.off || this.off.width !== fw || this.off.height !== fh){ this.off = document.createElement('canvas'); this.off.width = fw; this.off.height = fh; this.og = this.off.getContext('2d'); this.img = this.og.createImageData(fw, fh); this.f = new Float32Array(fw * fh); }
      const f = this.f; f.fill(0);
      for(const [x, y, rx, ry] of w.shapes){ const Rx = rx / S, Ry = ry / S, cx = x / S, cy = y / S, x0 = Math.max(0, cx - Rx | 0), x1 = Math.min(fw - 1, cx + Rx + 1 | 0), y0 = Math.max(0, cy - Ry | 0), y1 = Math.min(fh - 1, cy + Ry + 1 | 0);
        for(let j = y0; j <= y1; j++){ const dy = (j - cy) / Ry; for(let i = x0; i <= x1; i++){ const dx = (i - cx) / Rx, q = 1 - dx * dx - dy * dy; if(q > 0) f[j * fw + i] += q * q; } } }
      for(let i = 0; i < fw; i++){ const sy = w.surf(i * S); for(let j = Math.max(0, (sy - 22) / S | 0); j < fh; j++) f[j * fw + i] += Math.min(1.25, Math.max(0, (j * S - sy) / 44 + .44)); }
      const px = this.img.data;
      for(let i = 0, k = 0, N = fw * fh; i < N; i++, k += 4){ const v = f[i], inside = Math.min(1, Math.max(0, (v - .4) / .12)), deep = Math.min(1, Math.max(0, (v - .46) / .85)), dark = 1 - deep * (day ? .1 : .45);
        px[k] = (B[0] + (A[0] - B[0]) * deep) * dark; px[k + 1] = (B[1] + (A[1] - B[1]) * deep) * dark; px[k + 2] = (B[2] + (A[2] - B[2]) * deep) * dark; px[k + 3] = inside * (day ? 168 : 190); }
      this.og.putImageData(this.img, 0, 0); g.globalAlpha = 1; g.imageSmoothingEnabled = true; g.drawImage(this.off, 0, 0, fw * S, fh * S);
    }};
  /* ---- Frutiger Metro, alive: a flat vector poster drawn by the graphics card behind the windows. Swooping bands, target
          rings, spinning records, halftone dots, sparkles; everything in shades of one colour, with sticker edges. It moves
          with the beat of the song, the dots swell under the mouse, a click throws rings and stars. ---- */
  const MET_FS = `#extension GL_OES_standard_derivatives : enable
  precision highp float;
  uniform vec2 size; uniform float scale, t, day, beat, dim; uniform vec2 O; uniform vec3 c1, c2; uniform vec2 mouse; uniform vec4 D[22]; uniform vec4 S[28]; uniform vec4 W[10]; uniform vec4 G[4];
  vec4 acc = vec4(0.);
  float px;
  void put(vec3 c, float a){ acc = vec4(c, 1.) * a + acc * (1. - a); }
  float cov(float d){ return clamp(.5 - d / px, 0., 1.); }
  float band(float d, float w){ return cov(abs(d) - w); }
  float star(vec2 q, float s){ q = abs(q) / s; if(q.x > 1.2 || q.y > 1.2) return 9.; return (pow(sqrt(q.x) + sqrt(q.y), 2.) - 1.) * s * .32; }
  void main(){
    vec2 P = vec2(gl_FragCoord.x, size.y * scale - gl_FragCoord.y) / scale;
    px = 1. / scale;
    vec3 black = mix(vec3(0.), vec3(.04, .07, .09), day), white = vec3(1.);
    vec3 deep = c1 * mix(.38, .62, day), pale = mix(c1, white, .55), paper = mix(c1 * .14, white, day), edge = mix(c2, black, day);
    vec2 o = vec2(size.x * .27, size.y * .66);
    vec2 v = P - o; float an = atan(v.y, v.x) + t * .045;
    put(mix(c2, c1, day), smoothstep(.12, .2, sin(an * 18.)) * mix(.07, .12, day) * smoothstep(40., 340., length(v)));
    put(c1, exp(-dot(v, v) / 160000.) * mix(.34 + beat * .2, .3, day));
    vec2 v2 = P - vec2(size.x * .82, size.y * .3);
    put(c1, exp(-dot(v2, v2) / 120000.) * mix(.3 + beat * .18, .26, day));
    /* halftone dots */
    vec2 cell = vec2(15., 14.); float rowi = floor(P.y / cell.y);
    vec2 q = vec2(mod(P.x + mod(rowi, 2.) * 7.5, cell.x) - 7.5, mod(P.y, cell.y) - 7.);
    float f1 = max(0., 1. - length((P - vec2(size.x * .56, -30.)) / vec2(size.x * .3, size.y * .42)));
    float f2 = max(0., 1. - length((P - vec2(size.x * 1.02, size.y * .84)) / vec2(size.x * .34, size.y * .5)));
    float fm = max(0., 1. - length(P - mouse) / 130.);
    float rr = 6.2 * clamp(max(f1, f2) * (1.15 + .35 * sin(P.x * .016 + P.y * .011 - t * 1.6) + beat * .4) + fm * .9, 0., 1.);
    if(rr > .6 && O.y > .5) put(mix(c2, c1, day), cov(length(q) - rr) * mix(.55, .75, day));
    /* a thin pair of ribbons high up */
    for(int i = 0; i < 2; i++){ float k = float(i); if(O.x < .5) continue;
      float y = size.y * (.17 + k * .1) + sin(P.x * .0051 - t * (.5 + k * .17) + k * 2.6) * size.y * (.075 + beat * .02) + sin(P.x * .0127 + t * .33) * 12.;
      float w = (13. - k * 5.) * (.75 + .45 * sin(P.x * .0038 + t * .4 + k)), d = abs(P.y - y) - w;
      put(black, cov(abs(P.y - y - 7.) - w) * mix(.4, .2, day));
      put(k < .5 ? c1 : pale, cov(d) * mix(.72, .88, day));
      put(white, band(P.y - y + w * .45, 1.4) * .85);
      put(edge, band(d, 1.3) * .95); }
    /* targets, ghost rings, records */
    for(int i = 0; i < 22; i++){ vec4 b = D[i]; if(b.z <= 0.) continue;
      vec2 d = P - b.xy; float R = b.z, r = length(d); float kind = floor(b.w), spin = fract(b.w) * 6.2832;
      if(r > R * 1.45 + 14.) continue;
      if(kind < .5){
        put(black, cov(length(d - vec2(R * .09, R * .11)) - R) * mix(.5, .22, day));
        put(edge, cov(r - R)); put(paper, cov(r - R * .92)); put(c1, cov(r - R * .72)); put(paper, cov(r - R * .52)); put(mix(pale, black, day), cov(r - R * .33)); put(mix(black, c1, day), cov(r - R * .17));
        put(white, band(r - R * .83, 1.) * step(.35, sin(atan(d.y, d.x) * 3. - spin * 2.)) * .8);
        put(c2, exp(-pow((r - R - 5.) / 6., 2.)) * (1. - day) * (.3 + beat * .5));
      } else if(kind < 1.5){
        vec3 g = mix(c2, c1, day);
        put(g, band(r - R, R * .07) * .5); put(g, band(r - R * .64, R * .035) * .6); put(g, band(r - R * .34, R * .05) * .5);
        put(white, band(r - R * 1.2, 1.2) * step(0., sin(atan(d.y, d.x) * 14. + spin * 3.)) * .55);
      } else if(kind < 2.5){
        put(black, cov(length(d - vec2(10., 13.)) - R) * mix(.55, .25, day));
        put(c1, cov(r - R)); put(vec3(.047, .067, .086), cov(r - R * .94));
        put(white, step(r, R * .9) * step(R * .42, r) * smoothstep(.55, 1., sin(r * .85)) * .1);
        float w = atan(d.y, d.x) - spin;
        put(white, smoothstep(.9, .99, abs(cos(w))) * step(R * .42, r) * cov(r - R * .9) * .2);
        put(c1, cov(r - R * .36)); put(mix(pale, white, day), band(r - R * .36, 2.6)); put(mix(pale, white, day), cov(r - R * .12)); put(vec3(.047, .067, .086), cov(r - R * .045));
        put(black, band(r - R * .25, R * .035) * step(.2, cos(w * 1.)) );
      } else {
        float a2 = atan(d.y, d.x) + spin;
        put(black, band(length(d - vec2(5., 6.)) - R, R * .16) * mix(.4, .18, day));
        put(mix(pale, c1, step(0., sin(a2 * 6.))), band(r - R, R * .16)); put(edge, band(abs(r - R) - R * .16, 1.3)); put(white, band(r - R * 1.04, .9) * .8);
      } }
    /* the broad bands at the bottom */
    for(int i = 0; i < 3; i++){ float k = float(i); if(O.x < .5) continue;
      float y = size.y * (.705 + k * .095) + sin(P.x * (.0041 + k * .0007) + t * (.34 + k * .13) + k * 2.2) * size.y * (.062 + beat * .022) + sin(P.x * .0109 - t * (.55 - k * .1) + k) * size.y * .014;
      float d = y - P.y;
      put(black, cov(d - 11.) * (1. - cov(d)) * mix(.42, .2, day));
      vec3 col = i == 0 ? mix(c1 * .3, pale, day) : i == 1 ? mix(c1 * .52, c1, day) : mix(c1 * .2, deep, day);
      put(col, cov(d) * mix(.9, .93, day));
      if(i == 2) put(black, cov(d + 16.) * step(mod(P.y - y, 15.), 5.) * mix(.42, .2, day));
      if(i == 1) put(white, cov(d + 26.) * (1. - cov(d + 31.)) * step(0., sin(P.x * .2 - t * 2.)) * .22);
      put(mix(pale, white, day), band(d + 6., 2.6) * .95);
      put(edge, band(d, 1.4));
      put(c2, exp(-pow((d - 4.) / 7., 2.)) * (1. - day) * (.25 + beat * .45)); }
    /* the windows wear a sticker edge that sends echoes out */
    for(int i = 0; i < 10; i++){ vec4 w = W[i]; if(w.z <= 0.) continue; vec2 e = abs(P - w.xy) - w.zw + 16.; float d = length(max(e, 0.)) + min(max(e.x, e.y), 0.) - 16.;
      if(d < -3. || d > 46.) continue;
      put(black, cov(abs(d - 7.) - 3.) * .5);
      put(c1, cov(abs(d - 3.5) - 3.)); put(white, band(d - 2.4, .8) * .85); put(edge, band(d - 7., 1.1));
      float ph = fract(t * .32 + float(i) * .23); put(mix(c2, c1, day), band(d - 8. - ph * 34., 2.4 * (1. - ph) + .4) * (1. - ph) * (.65 + beat * .35)); }
    /* sparkles */
    for(int i = 0; i < 28; i++){ vec4 s = S[i]; if(s.z <= 0. || s.w <= 0.) continue; vec2 d = P - s.xy;
      if(abs(d.x) > s.z * 1.6 || abs(d.y) > s.z * 1.6) continue;
      put(black, cov(star(d - vec2(2.5, 3.5), s.z)) * s.w * .5);
      put(mod(float(i), 3.) < .5 ? c1 : mix(pale, white, .6), cov(star(d, s.z)) * s.w); }
    /* a click */
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; float r = length(P - g.xy);
      put(black, band(r - g.z - 3., 9. * g.w) * g.w * .55); put(c1, band(r - g.z, 7. * g.w) * g.w); put(white, band(r - g.z + 9. * g.w, 2.) * g.w);
      put(pale, band(r - g.z * .6, 3. * g.w) * g.w * step(0., sin(atan(P.y - g.y, P.x - g.x) * 10.))); }
    float far = dim * mix(1., .45, day);
    acc.rgb *= 1. - far * .62;
    acc += vec4(0., 0., 0., far * .62) * (1. - acc.a);
    gl_FragColor = acc;
  }`;
  const metroFx = {def: 11, label: 'A living poster behind the app: bands, rings, records and sparkles that move with the song (a click throws stars)', many: 'Rings and records', max: 18, back: true,
    list: [], stars: [], bits: [], rings: [], el: null, gl: null, u: null, no: false, rects: [], tick: 0, W: 0, H: 0, t: 0, beat: 0, mx: -999, my: -999,
    init(){ this.list = []; this.stars = []; this.bits = []; this.rings = []; this.tick = 0; document.documentElement.classList.add('metrolive'); },
    click(x, y){ this.rings.push({x, y, t: 0}); if(this.rings.length > 4) this.rings.shift();
      for(let i = 0; i < 10; i++){ const a = i / 10 * 6.283 + Math.random() * .4, v = 130 + Math.random() * 260; this.bits.push({x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1, s: 8 + Math.random() * 13}); }
      if(this.bits.length > 20) this.bits.splice(0, this.bits.length - 20);
      for(const b of this.list){ const dx = b.x - x, dy = b.y - y, d = Math.hypot(dx, dy) || 1; if(d < 380){ const k = (1 - d / 380) * 230; b.vx += dx / d * k; b.vy += dy / d * k; b.j = 1; } }
    },
    show(v){ if(this.el) this.el.style.visibility = v ? '' : 'hidden'; },
    gone(){ document.documentElement.classList.remove('metrolive'); if(this.el){ const lose = this.gl && this.gl.getExtension('WEBGL_lose_context'); this.el.remove(); this.el = this.gl = this.u = null; if(lose) lose.loseContext(); } },
    start(){
      const el = document.createElement('canvas'); el.id = 'metroGl';
      const gl = el.getContext('webgl', {premultipliedAlpha: true, antialias: false, powerPreference: 'low-power'});
      if(!gl || !gl.getExtension('OES_standard_derivatives')){ this.no = true; return false; }
      const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.warn(gl.getShaderInfoLog(s)); return s; };
      const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, LIQ_VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, MET_FS)); gl.linkProgram(prog);
      if(!gl.getProgramParameter(prog, gl.LINK_STATUS)){ console.warn(gl.getProgramInfoLog(prog)); this.no = true; return false; }
      gl.useProgram(prog);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const p = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
      this.u = {}; for(const n of ['size', 'scale', 't', 'day', 'beat', 'dim', 'O', 'c1', 'c2', 'mouse', 'D', 'S', 'W', 'G']) this.u[n] = gl.getUniformLocation(prog, 'DSWG'.includes(n) ? n + '[0]' : n);
      el.addEventListener('webglcontextlost', () => { if(this.el === el){ this.no = true; this.el = this.gl = this.u = null; el.remove(); } });
      this.el = el; this.gl = gl; document.body.appendChild(el); return true;
    },
    move(W, H, n, T){
      document.documentElement.classList.add('metrolive');
      const low = (() => { try { const v = typeof freqLevels === 'function' ? freqLevels(12) : null; return v ? (v[0] + v[1] + v[2]) / 300 : 0; } catch(e){ return 0; } })();
      const hit = part('beat') ? low * low * .6 : 0;
      this.beat += (hit - this.beat) * (hit > this.beat ? .3 : .1);
      this.t += T * .55 * (1 + this.beat * .4);
      const KIND = [0, 2, 1, 3, 0, 1, 0, 3, 1, 2, 0, 1, 3, 0, 1, 3, 0, 1];
      while(this.list.length < n){ const i = this.list.length, k = KIND[i % KIND.length], R = k === 2 ? 74 + Math.random() * 60 : k === 1 ? 46 + Math.random() * 80 : k === 3 ? 16 + Math.random() * 24 : 28 + Math.random() * Math.random() * 74;
        this.list.push({x: (((i * .618) % 1) * .9 + .05) * W, y: (((i * .382 + .12) % 1) * .8 + .08) * H, vx: -16 + Math.random() * 32, vy: -14 + Math.random() * 28, R, k, a: Math.random(), j: 0, p: Math.random() * 7}); }
      this.list.length = n;
      for(const b of this.list){ b.p += T; b.j *= .93; b.a = (b.a + T * (b.k === 2 ? .09 + this.beat * .1 : .035)) % 1;
        b.vx += Math.cos(b.p * .4) * 5 * T; b.vy += Math.sin(b.p * .55) * 5 * T;
        if(Math.hypot(b.vx, b.vy) > 22){ b.vx *= .96; b.vy *= .96; }
        if(b.x < 10) b.vx += 40 * T; if(b.x > W - 10) b.vx -= 40 * T; if(b.y < 10) b.vy += 40 * T; if(b.y > H * .86) b.vy -= 40 * T;
        b.x += b.vx * T; b.y += b.vy * T; }
      while(this.stars.length < 12) this.stars.push({x: Math.random() * W, y: Math.random() * H, s: 7 + Math.random() * Math.random() * 19, p: Math.random() * 7, v: .7 + Math.random() * 1.4});
      for(const s of this.stars){ const was = Math.sin(s.p); s.p += T * s.v; s.y -= T * 6; if(was < 0 && Math.sin(s.p) >= 0){ s.x = Math.random() * W; s.y = Math.random() * H; } }
      this.bits = this.bits.filter(b => { b.a -= T * 1.15; b.x += b.vx * T; b.y += b.vy * T; b.vy += 330 * T; b.vx *= .96; return b.a > 0; });
      this.rings = this.rings.filter(o => (o.t += T) < .8);
    },
    windows(){ waterFx.windows.call(this); },
    step(g, W, H, c1, c2, n){
      const T = .033; this.W = W; this.H = H;
      this.move(W, H, n, T);
      if(this.no || !(this.gl || this.start())){ popFx.step(g, W, H, c1, c2, n); return; }
      const gl = this.gl, el = this.el, k = liqFine() ? Math.min(1.5, window.devicePixelRatio || 1) : .66, cw = Math.round(W * k), ch = Math.round(H * k);
      if(el.width !== cw || el.height !== ch){ el.width = cw; el.height = ch; gl.viewport(0, 0, cw, ch); this.tick = 0; }
      const open = document.querySelectorAll('#setPanel:not([hidden]):not(.pout),#jamPanel:not([hidden]):not(.pout)').length;
        if(open !== this.open){ this.open = open; this.tick = 0; }   // (a panel that closes loses its water at once)
        if(this.tick++ % 3 === 0) this.windows();
      const ds = new Float32Array(88), ss = new Float32Array(112), ws = new Float32Array(40), gs = new Float32Array(16);
      if(part('targets')) this.list.forEach((b, i) => ds.set([b.x, b.y, b.R * (1 + this.beat * (b.k === 1 ? .12 : .07) + Math.sin(b.p * 9) * b.j * .08), b.k + b.a * .999], i * 4));
      if(part('stars')) this.stars.forEach((s, i) => { const q = Math.max(0, Math.sin(s.p)); ss.set([s.x, s.y, s.s * (.45 + .55 * q + this.beat * .35), Math.min(1, q * 1.5)], i * 4); });
      if(part('click')) this.bits.slice(0, 10).forEach((b, i) => ss.set([b.x, b.y, b.s * (.4 + b.a * .6), Math.min(1, b.a * 2)], (18 + i) * 4));
      if(part('windows')) this.rects.forEach((r, i) => ws.set(r, i * 4));
      if(part('click')) this.rings.forEach((o, i) => gs.set([o.x, o.y, 16 + o.t * 270, 1 - o.t / .8], i * 4));
      const u = this.u, A = waterFx.color(c1), B = waterFx.color(c2), base = el.getBoundingClientRect();
      gl.uniform2f(u.size, W, H); gl.uniform1f(u.scale, cw / W); gl.uniform1f(u.t, this.t % 4000); gl.uniform1f(u.day, document.documentElement.dataset.theme !== 'dark' ? 1 : 0); gl.uniform1f(u.beat, Math.min(1, this.beat)); gl.uniform1f(u.dim, dimNow()); gl.uniform2f(u.O, part('bands') ? 1 : 0, part('dots') ? 1 : 0);
      gl.uniform3f(u.c1, A[0] / 255, A[1] / 255, A[2] / 255); gl.uniform3f(u.c2, B[0] / 255, B[1] / 255, B[2] / 255);
      gl.uniform2f(u.mouse, base.width ? (this.mx - base.left) * W / base.width : -999, base.height ? (this.my - base.top) * H / base.height : -999);
      gl.uniform4fv(u.D, ds); gl.uniform4fv(u.S, ss); gl.uniform4fv(u.W, ws); gl.uniform4fv(u.G, gs);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }};
  addEventListener('pointermove', e => { metroFx.mx = e.clientX; metroFx.my = e.clientY; }, {passive: true});
  /* ---- heavy mode for more styles: one small engine, a whole moving scene per style, drawn by the graphics card ---- */
  const SC_HEAD = `precision highp float;
  uniform vec2 size; uniform float scale, t, beat, day, dim; uniform vec3 c1, c2; uniform vec2 mouse; uniform vec4 G[4]; uniform vec4 O, O2;
  float h(float n){ return fract(sin(n * 91.17) * 43758.55); }
  vec2 where(){ return vec2(gl_FragCoord.x, size.y * scale - gl_FragCoord.y) / scale; }
  `;
  const CYBER_FS = SC_HEAD + `void main(){   // O: sky, city, grid, rain.  O2: beat, click, scan
    vec2 P = where();
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; float row = floor(P.y / 13.); P.x += (h(row * 3. + floor(t * 20.)) - .5) * 120. * g.w * step(.55, h(row + floor(t * 20.))) * exp(-pow((P.y - g.y) / 100., 2.)); }
    vec3 base = mix(c1 * .06, mix(vec3(1.), c1, .14), day), neon = mix(c2, c1 * .75, day), col = base;
    float hz = size.y * .62;
    if(O.x > .5 && P.y < hz){ float v = P.y / hz; col = mix(base * .7, mix(base, c1, .36), v * v);
      vec2 s = P - vec2(size.x * .5, hz - size.y * .17); float R = size.y * .21 * (1. + beat * .07), d = length(s) - R;
      float cutl = s.y < -R * .15 ? 1. : step(0., sin(s.y * .3 - t * 2.4) + .85 - (s.y / R + .15) * 1.25);
      col = mix(col, mix(mix(c2, vec3(1.), .4), c1, clamp(s.y / R * .6 + .5, 0., 1.)), (1. - smoothstep(-1., 1., d)) * cutl);
      col += neon * exp(-max(d, 0.) / 75.) * (.26 + beat * .35) * (1. - day);
      vec2 cell = floor(P / 27.); float r = h(cell.x * 7.1 + cell.y * 131.7); if(r > .955){ vec2 q = P - (cell + vec2(h(r * 3.), h(r * 7.))) * 27.; col += mix(c2, vec3(1.), .6) * exp(-dot(q, q) / 2.4) * (.55 + .45 * sin(t * 2.3 + r * 90.)) * (1. - day); } }
    if(O.y > .5 && P.y < hz){ for(int L = 0; L < 2; L++){ float fl = float(L), w = 36. + fl * 26., x = P.x + t * (3. + fl * 9.) + fl * 517., id = floor(x / w);
        float hh = size.y * (.05 + h(id + fl * 91.) * (.22 - fl * .08)) * (1. + beat * .55 * h(id * 3.3 + floor(t * 4.))), top = hz - hh;
        if(P.y > top && abs(fract(x / w) - .5) < .46){ col = mix(base * (1.9 - fl * 1.1), mix(vec3(.72), c1, .45) * (1. - fl * .22), day);
          vec2 g = vec2(x / 7., P.y / 9.), wc = floor(g), f = fract(g); float lit = step(.77, h(wc.x * 13.1 + wc.y * 57.3 + floor(t * .45 + h(wc.x) * 7.)));
          col = mix(col, mix(neon, vec3(1.), day), lit * step(.25, f.x) * step(f.x, .75) * step(.28, f.y) * .85); col = mix(col, neon, exp(-(P.y - top) / 2.4) * .85); } } }
    if(P.y >= hz){ float v = (P.y - hz) / (size.y - hz); col = mix(mix(c1 * .13, c1 * .025, v), mix(mix(vec3(1.), c1, .34), mix(vec3(1.), c1, .1), v), day);
      if(O.z > .5){ float z = 1. / (v + .035), gx = (P.x - size.x * .5) * z / 170., gz = z * 1.25 + t * 1.7;
        float lx = 1. - smoothstep(0., z / 170. * 1.7 + .012, abs(fract(gx + .5) - .5)), lz = 1. - smoothstep(0., z * z * 2.2 / (size.y - hz) + .018, abs(fract(gz + .5) - .5));
        float near = exp(-pow((P.x - mouse.x) / 160., 2.) - pow((P.y - mouse.y) / 120., 2.)), ln = max(lx, lz) * smoothstep(0., .13, v);
        col = day > .5 ? mix(col, neon, ln * (.6 + near * .4)) : col + neon * (ln * (.5 + near * 1.2 + beat * .7) + near * .14); }
      col = mix(col, mix(neon, vec3(1.), .25), exp(-v * 34.) * (.8 + beat * .2)); }
    if(O.w > .5){ float id = floor(P.x / 17.), len = 60. + h(id * 5.) * 170., yy = mod(P.y - t * (55. + h(id) * 210.) - h(id * 9.) * 2000., size.y + len + h(id * 2.) * 600.);
      if(yy < len && h(id * 3.7) > .5){ float row = floor(P.y / 15.); vec2 f = vec2(fract(P.x / 17.), fract(P.y / 15.));
        float on = step(.4, h(id * 17. + row * 3. + floor(t * 7. + h(row) * 5.))) * step(.22, f.x) * step(f.x, .78) * step(.14, f.y) * step(f.y, .82) * step(.42, h(floor(f.x * 5.) + floor(f.y * 6.) * 7. + row + id));
        float fade = yy / len; col = mix(col, mix(neon, mix(vec3(1.), c1 * .4, day), pow(fade, 7.)), on * fade * .6); } }
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; vec2 q = abs(P - g.xy); float r = max(q.x, q.y); col = mix(col, mix(neon, vec3(1.), .35), min(1., (exp(-pow((r - g.z) / 2.5, 2.)) + .6 * exp(-pow((r - g.z * .62) / 2., 2.))) * g.w)); }
    if(O2.z > .5){ col *= .91 + .09 * step(.45, fract(P.y / 3.)); col += neon * exp(-pow((P.y - mod(t * 95., size.y + 240.) + 120.) / 34., 2.)) * .1 * (1. - day); }
    gl_FragColor = vec4(min(col, 1.) * (1. - dim * mix(.65, .22, day)), 1.);
  }`;
  /* Frutiger Aero, drawn anew: a deep glossy sky, ribbons of light, a sea that glitters, grass in the wind and soap bubbles.
     The windows are glass made in the shader itself: under them the scene is bent at the rim and drawn soft, so no blur of the page is needed.
     Bubbles and sparks stand in columns, and a point of the screen asks only the columns next to it: 6 questions, not 36. */
  const AERO_FS = SC_HEAD + `uniform vec4 W[7];
  float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); float a = h(i.x + i.y * 57.), b = h(i.x + 1. + i.y * 57.), c = h(i.x + (i.y + 1.) * 57.), d = h(i.x + 1. + (i.y + 1.) * 57.); return mix(mix(a, b, f.x), mix(c, d, f.x), f.y); }
  void main(){   // O: sky (clouds and ribbons), hills (sea and grass), bubbles, rays.  O2: beat, click
    vec2 P0 = where(), P = P0; float glass = 0., rim = 0.;
    for(int i = 0; i < 7; i++){ vec4 w = W[i]; if(w.z <= 0.) continue; vec2 hf = w.zw * .5, q = P0 - w.xy - hf, a = abs(q) - hf + 18.; if(max(a.x, a.y) > 18.) continue; float d = length(max(a, 0.)) + min(max(a.x, a.y), 0.) - 18.;
      if(d < 0.){ glass = 1.; rim = exp(d / 11.); vec2 g = max(a.x, a.y) > 0. ? normalize(max(a, .001)) * sign(q) : (a.x > a.y ? vec2(sign(q.x), 0.) : vec2(0., sign(q.y))); P = P0 - g * rim * rim * 34.; } }
    float fine = glass > .5 ? smoothstep(.03, .5, rim) : 1.; bool soft = fine <= 0.;   // (details fade in towards the rim of the glass)
    vec2 uv = P / size; vec3 white = vec3(1.), lit = mix(mix(c2, c1, .25), mix(c2, white, .55), day), pale = mix(mix(c2, white, .45), mix(c2, white, .9), day);   // (night: the pure colour, no milk in it)
    vec3 top = mix(c1 * .025, mix(c1, c2, .25) * .86, day), low = mix(c1 * .30, mix(white, c2, .22), day), base0 = mix(top, low, smoothstep(0., .72, uv.y)), col = base0;
    vec2 sun = vec2(size.x * .8, size.y * .1), sd = P - sun; float sl = length(sd);
    if(O.w > .5 && !soft){ float an = atan(sd.y, sd.x); col += pale * (pow(.5 + .5 * sin(an * 13. + t * .22), 5.) + .6 * pow(.5 + .5 * sin(an * 23. - t * .31), 8.)) * exp(-sl / (size.x * .4)) * mix(.15, .26, day) * fine; }
    col += pale * (exp(-sl / 60.) * .8 * day + exp(-sl / 300.) * .24) * mix(.45, .9, day) * (1. + beat * .3);
    if(O.x > .5){
      vec2 q = P * vec2(.0038, .008) + vec2(t * .03, 0.); float f = n2(q) * .6 + n2(q * 2.3 + 7.) * mix(.2, .28, fine) + (soft ? .06 : mix(.06, n2(q * 5.1 + 13.) * .12, fine)); col = mix(col, mix(c1 * .35, white, day), smoothstep(.52, .86, f) * (1. - smoothstep(.3, .66, uv.y)) * mix(.3, .8, day));
      for(int i = 0; i < 3; i++){ float k = float(i), x = P.x / size.x, y = size.y * (.30 + k * .10 + .13 * sin(x * (2.2 + k * .7) + t * (.10 + k * .03) + k * 1.9) + .045 * sin(x * 5.3 - t * .17 + k * 4.) - x * .10) - beat * 10. * k, d = P.y - y, w = 26. + 60. * (.5 + .5 * sin(x * 3. + k * 2.1 + t * .13));   // ribbons of light: a sharp upper edge that melts away downwards
        col += lit * (step(0., d) * exp(-d / w) * mix(.20, .30, day) + exp(-abs(d) / mix(7., 1.6, fine)) * mix(.12, .5, fine)) * mix(.75, .5, day) * smoothstep(0., .18, x) * smoothstep(1.06, .7, x); } }
    float sea = size.y * .70;
    if(O.y > .5 && P.y > sea){ float d = (P.y - sea) / (size.y - sea), z = 1. / (d + .06);
      vec3 g = mix(mix(c1 * .42, c1 * .04, d), mix(mix(white, c2, .35), mix(c1, c2, .4), d), day);
      if(!soft){ float w1 = n2(vec2(P.x * .012 * z * .35, z * 2.2 + t * .5)), w2 = n2(vec2(P.x * .03 * z * .35 + 9., z * 4.1 - t * .7)); g += lit * smoothstep(.55, .95, w1 * .6 + w2 * .5) * .34 * (1. - d * .6) * fine; g += fine * pale * pow(w1 * w2, 3.) * exp(-abs(P.x - sun.x) / (90. + d * 420.)) * 3.2; }
      g += pale * exp(-(P.y - sea) / 5.) * .5; col = g;
      for(int L = 0; L < 2; L++){ float k = float(L), wind = sin(t * 1.3 + P.x * .012 + k * 2.) * 4. + sin(t * 2.9 + P.x * .05) * 1.5, y = size.y * (.86 + k * .07) + sin(P.x * (.0034 + k * .0012) + k * 2.7) * size.y * .045;
        if(!soft){ float b = (P.x + wind * clamp((y + 16. - P.y) / 26., 0., 1.)) / (5. + k * 2.), id = floor(b), bl = 1. - abs(fract(b) - .5) * 2.; y -= (9. + h(id + k * 31.) * (17. + k * 9.)) * bl * bl * fine; }   // blades of grass bend with the wind
        if(P.y > y){ float e = clamp((P.y - y) / (size.y * .16), 0., 1.); vec3 gr = mix(mix(c1 * .13, c1 * .015, e), mix(mix(c2, white, .28), c1 * .62, e), day); gr += lit * exp(-(P.y - y) / 4.) * mix(.34, .35, day); gr += white * pow(max(0., sin(P.x * .006 - t * .3 + k * 2.)), 8.) * (1. - e) * .12; col = gr; } } }
    if(O.z > .5){ float cw = max(150., size.x / 11.), c0 = floor(P.x / cw);
      for(int i = -1; i < 2; i++) for(int j = 0; j < 2; j++){ float id = c0 + float(i) + float(j) * 53. + 3., R = 9. + pow(h(id * 1.7), 2.4) * 58., sp = 13. + h(id * 3.1) * 30.;
        vec2 c = vec2((c0 + float(i) + .25 + h(id * 5.3) * .5) * cw + sin(t * (.3 + h(id) * .5) + id) * 24., size.y + 90. - mod(t * sp + h(id * 7.9) * (size.y + 180.), size.y + 180.)); vec2 away = c - mouse; float al = length(away); if(al < 170.) c += away / max(al, 1.) * (170. - al) * .3;
        R *= 1. + beat * .16 + sin(t * 2.2 + id * 3.) * .02; vec2 q = (P - c) / R; float r = length(q); if(r > 1.05) continue; float body = 1. - smoothstep(.965, 1.02, r); vec3 mild = mix(col, lit, body * mix(.55, 1., day) * (.05 + .16 * smoothstep(.6, 1., r))); if(soft){ col = mild; continue; }
        float nz = sqrt(max(0., 1. - r * r)), film = .5 + .5 * sin(nz * 9. + q.y * 5. + t * .7 + id);   // a soap film: its shine follows its thickness
        vec3 sky = mix(low, top, clamp(.5 - q.y * .6, 0., 1.)); col = mix(col, mix(sky, white, .2), body * pow(r, 3.5) * .55); col += lit * body * pow(r, 6.) * (.34 + .5 * film) * .9;
        col += white * body * (exp(-dot(q - vec2(-.4, -.46), q - vec2(-.4, -.46)) * 34.) * 1.1 + exp(-dot(q - vec2(.46, .5), q - vec2(.46, .5)) * 60.) * .55 + smoothstep(.76, .9, r) * smoothstep(.93, .88, r) * smoothstep(.3, .95, -q.y) * .5); col = mix(mild, col, fine); } }
    if(!soft){ float cw = size.x / 9., c0 = floor(P.x / cw); for(int i = -1; i < 2; i++){ float id = c0 + float(i) + 70.; vec2 c = vec2((c0 + float(i) + h(id)) * cw + sin(t * .2 + id) * 20., mod(h(id * 3.) * size.y - t * (3. + h(id * 2.) * 7.), size.y * .85)); float d = length(P - c); col += fine * lit * (1. - smoothstep(2., 9. + h(id * 4.) * 15., d)) * mix(.45, 1., day) * (.10 + .10 * sin(t * 1.4 + id)); } }
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; float r = length(P - g.xy); col = mix(col, white, min(1., (exp(-pow((r - g.z) / 3.5, 2.)) + .55 * exp(-pow((r - g.z * .66) / 2.5, 2.))) * g.w)); }
    if(glass > .5) col = mix(col, mix(lit, white, .3), rim * .16);
    if(O2.w > .5){ float a = clamp(length(col - base0) * 2.4, 0., .92); gl_FragColor = vec4(min(col, 1.) * a, a); return; }
    col += (h(P0.x + P0.y * 917.) - .5) / 200.;   // (no steps in the wide gradients)
    gl_FragColor = vec4(clamp(col, 0., 1.) * (1. - dim * mix(.65, .22, day)), 1.);
  }`;
  const SOL_FS = SC_HEAD + `void main(){   // O: sun, hills, turbines, leaves.  O2: beat, click, panels
    vec2 P = where(), uv = P / size; vec3 white = vec3(1.), hi = mix(c2, white, .62);
    vec3 col = mix(mix(c1 * .04, c1 * .34, uv.y * uv.y), mix(mix(white, c1, .52), mix(white, c2, .1), smoothstep(0., .8, uv.y)), day);
    vec2 sc = vec2(size.x * .72, size.y * .21); vec2 sd = P - sc; float sl = length(sd), R = size.y * .11 * (1. + beat * .1);
    if(day < .5){ vec2 cell = floor(P / 31.); float r = h(cell.x * 7.3 + cell.y * 113.1); if(r > .95 && uv.y < .6){ vec2 q = P - (cell + vec2(h(r * 3.), h(r * 7.))) * 31.; col += hi * exp(-dot(q, q) / 2.2) * (.5 + .5 * sin(t * 1.9 + r * 80.)); } }
    if(O.x > .5){ float an = atan(sd.y, sd.x); col += hi * (pow(.5 + .5 * sin(an * 16. + t * .21), 7.) + .7 * pow(.5 + .5 * sin(an * 9. - t * .13), 12.)) * exp(-max(sl - R, 0.) / (size.x * .24)) * mix(.2, .42, day) * step(R + 9., sl);
      col = mix(col, mix(hi, white, .35), 1. - smoothstep(R - 1.5, R + 1.5, sl));
      for(int i = 1; i < 4; i++){ float k = float(i); float rr = R + k * k * 13. + k * 6. + sin(t * 1.1 - k) * 3.; col = mix(col, hi, exp(-pow((sl - rr) / 1.6, 2.)) * (.7 - k * .17) * (.7 + .3 * step(.4, fract(an * k * 3.2 + t * .09 * k)))); }
      col += hi * exp(-sl / (R * 1.9)) * mix(.36, .5, day) * (1. + beat * .5); }
    if(O.z > .5){ for(int i = 0; i < 5; i++){ float k = float(i); float x = size.x * (.07 + k * .215 + h(k * 3.) * .06), H = size.y * (.17 + h(k * 5.) * .13);
        vec2 hub = vec2(x, size.y * .665 + sin(x * .0031 + 1.) * size.y * .05 - H); vec2 q = P - hub; vec3 ink = mix(mix(c2, white, .45), mix(c1 * .5, white, .35), day);
        if(P.y > hub.y) col = mix(col, ink, (1. - smoothstep(.8, 2.4, abs(q.x) - q.y / H * 2.6)) * .9);
        if(length(q) < H * .62){ float a = t * (.75 + h(k * 9.) * .7) + k * 1.7;
          for(int j = 0; j < 3; j++){ float b = a + float(j) * 2.0944; vec2 d = vec2(cos(b), sin(b)); float al = dot(q, d), pp = dot(q, vec2(-d.y, d.x)), L = H * .56;
            if(al > 0. && al < L){ float w = (1. - al / L) * 6.5 * smoothstep(0., L * .22, al) + 1.2; col = mix(col, ink, (1. - smoothstep(w - 1., w + 1., abs(pp - al * .02))) * .92); } }
          col = mix(col, ink, 1. - smoothstep(3.5, 5.5, length(q))); } } }
    if(O.y > .5){ for(int L = 0; L < 3; L++){ float k = float(L);
        float y = size.y * (.665 + k * .108) + sin(P.x * (.0031 - k * .0005) + 1. + k * 2.4) * size.y * .05 + sin(P.x * .011 + k * 7.) * 6.;
        if(P.y > y){ float d = P.y - y; vec3 g = mix(mix(c1 * (.3 - k * .07), c1 * .05, clamp(d / (size.y * .2), 0., 1.)), mix(mix(c1, white, .46 - k * .17), c1 * (.74 - k * .12), clamp(d / (size.y * .22), 0., 1.)), day);
          float row = fract(d / (15. + k * 8.) + sin(P.x * .006 + k) * .5); g = mix(g, hi, (1. - smoothstep(.03, .12, abs(row - .5))) * .2);
          g += hi * exp(-d / 3.5) * .55;
          if(O2.z > .5 && L == 1){ float px = (P.x + d * .7) / 62., f = fract(px), on = step(.35, h(floor(P.x / 372.) + 4.));
            if(on > .5 && d > 16. && d < 48. && f > .08 && f < .86){ g = mix(c1 * .09, c1 * .32, day); g += hi * (1. - smoothstep(.02, .06, abs(fract(px * 3.) - .5))) * .22 + hi * (1. - smoothstep(.6, 1.6, abs(d - 32.))) * .22;
              g += white * pow(max(0., sin(P.x * .0045 - t * .75 + d * .012)), 26.) * (.55 + beat * .4); } }
          col = g; } } }
    if(O.w > .5){ for(int i = 0; i < 30; i++){ float k = float(i), R2 = 6. + pow(h(k * 1.9), 2.) * 17.;
        vec2 c = vec2(mod(h(k * 5.7) * size.x + t * (16. + R2 * 2.4), size.x + 90.) - 45., mod(h(k * 8.3) * size.y + t * (5. + h(k) * 12.), size.y + 60.) - 30. + sin(t * (.7 + h(k * 2.)) + k) * 34.);
        vec2 away = c - mouse; float al = length(away); if(al < 170.) c += away / max(al, 1.) * (170. - al) * .55;
        vec2 q = P - c; if(abs(q.x) > R2 * 1.4 || abs(q.y) > R2 * 1.4) continue;
        float a = sin(t * (.8 + h(k * 4.)) + k * 3.) * 1.3 + k; q = vec2(cos(a) * q.x + sin(a) * q.y, -sin(a) * q.x + cos(a) * q.y); float u = q.x / R2; if(abs(u) >= 1.) continue;
        float half_ = R2 * .5 * (1. - u * u) * (1. - .18 * u); float body = 1. - smoothstep(half_ - 1., half_ + 1., abs(q.y));
        vec3 leaf = mix(mix(c2 * .8, hi, .5 + .5 * sign(q.y) * .45), mix(c1 * .6, c1, .5 + .5 * sign(q.y) * .5), day);
        col = mix(col, leaf, body * (.55 + R2 / 52.)); col = mix(col, hi, body * (1. - smoothstep(.4, 1.3, abs(q.y))) * .5); } }
    if(day < .5) for(int i = 0; i < 22; i++){ float k = float(i) + 70.; vec2 c = vec2(h(k) * size.x + sin(t * (.2 + h(k * 3.) * .4) + k) * 60., size.y * (.55 + h(k * 2.) * .45) + cos(t * (.3 + h(k * 5.) * .3) + k) * 40.); float d = length(P - c);
      col += hi * exp(-d * d / 14.) * (.5 + .5 * sin(t * 2. + k * 7.)) + hi * exp(-d / 14.) * .12; }
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; vec2 q = P - g.xy; float r = length(q), a = atan(q.y, q.x) + g.z * .006;
      float petal = g.z * (.45 + .55 * abs(cos(a * 3.))); col = mix(col, mix(hi, c1 * .55, day), min(1., (exp(-pow((r - petal) / 2.6, 2.)) + (1. - smoothstep(petal - 2., petal, r)) * .2 + exp(-pow((r - g.z * .2) / 3., 2.))) * g.w)); }
    gl_FragColor = vec4(min(col, 1.) * (1. - dim * mix(.65, .22, day)), 1.);
  }`;
  const DECK_FS = SC_HEAD + `void main(){   // O: reels, meters, scope, lamps.  O2: beat, click, scan
    vec2 P = where(), uv = P / size; vec3 white = vec3(1.), ink = mix(c1 * .13, c1 * .3, day), lit = mix(mix(c2, white, .15), c1 * .72, day);
    vec3 face = mix(c1 * .055 + .018, mix(vec3(.87, .845, .79), c1, .07), day), col = face * (1.06 - .14 * uv.y);
    vec2 pc = mod(P, vec2(330., 215.)); float seam = min(min(pc.x, 330. - pc.x), min(pc.y, 215. - pc.y));
    col = mix(col, mix(c1 * .02, face * .72, day), 1. - smoothstep(.6, 1.8, seam)); col += white * (1. - smoothstep(.4, 1.2, abs(seam - 3.))) * mix(.035, .2, day);
    vec2 sw = min(pc, vec2(330., 215.) - pc) - 14.; float sr = length(sw); col = mix(col, mix(face * 2.4 + .05, face * .66, day), (1. - smoothstep(4., 5.2, sr))); col = mix(col, ink * .5, (1. - smoothstep(.5, 1.4, abs(sw.x - sw.y))) * step(sr, 4.));
    if(O.x > .5){ float run = fract(t * .006);
      float ty = size.y * .45 + size.y * .235; if(P.x > size.x * .3 && P.x < size.x * .7){ col = mix(col, ink * .45, 1. - smoothstep(3., 4.5, abs(P.y - ty))); col += lit * (1. - smoothstep(0., 1.5, abs(P.y - ty))) * step(.5, fract(P.x / 26. - t * 4.)) * .35 * (1. - day); }
      for(int i = 0; i < 2; i++){ float k = float(i); vec2 c = vec2(size.x * (.3 + .4 * k), size.y * .45), q = P - c; float R = min(size.y * .235, size.x * .15), r = length(q); if(r > R * 1.3) continue;
        col *= 1. - .45 * exp(-pow(length(q - vec2(7., 12.)) / (R * 1.05), 8.));
        float full = mix(.93 - run * .4, .53 + run * .4, k);
        if(r < R){ col = mix(c1 * .09, mix(face * .93, c1, .1), day); if(r < R * full) col = mix(c1 * .16, c1 * .34, day) * (.8 + .2 * step(.5, fract(r / 3.2))) + lit * pow(max(0., cos(atan(q.y, q.x) * 2. + .8)), 20.) * .14;
          float a = t * (1.1 + k * .35) * (1. + .2 * run);
          if(r < R * .5){ col = mix(mix(c1 * .45, c2, .22), face * .86, day); for(int j = 0; j < 3; j++){ float b = a + float(j) * 2.0944; float d = length(q - vec2(cos(b), sin(b)) * R * .29); col = mix(col, ink * .35, 1. - smoothstep(R * .12 - 1.2, R * .12 + 1.2, d)); col += lit * exp(-pow((d - R * .13) / 1.4, 2.)) * .5; }
            col = mix(col, ink * .5, 1. - smoothstep(R * .075, R * .09, r)); float tooth = step(.55, fract((atan(q.y, q.x) - a) * .9549)); col += lit * tooth * step(R * .04, r) * step(r, R * .075) * .7; } }
        col = mix(col, lit, exp(-pow((r - R) / 2.2, 2.)) * (.75 + beat * .5)); col += lit * exp(-abs(r - R) / 17.) * (.1 + beat * .3) * (1. - day);
        col = mix(col, lit, exp(-pow((r - R * 1.13) / 1.3, 2.)) * step(.5, fract(atan(q.y, q.x) * 9.55)) * .45); } }
    if(O.y > .5){ for(int i = 0; i < 2; i++){ float k = float(i); vec2 half_ = vec2(size.x * .085, size.y * .08), c = vec2(size.x * (.39 + .22 * k), size.y * .845), q = P - c; if(abs(q.x) > half_.x + 8. || abs(q.y) > half_.y + 8.) continue;
        col = mix(ink * .5, face * .75, day); if(abs(q.x) < half_.x && abs(q.y) < half_.y){ col = mix(mix(c1 * .2, c2 * .42, exp(-length(q / half_) * 1.3)), mix(vec3(.97, .95, .88), c1, .12), day);
          vec2 v = P - (c + vec2(0., half_.y * 1.15)); float r = length(v), a = atan(v.x, -v.y), L = half_.y * 1.75;
          float tick = step(.8, fract(a * 11. + .4)); col = mix(col, a > .45 ? lit * 1.15 : mix(lit, ink, day), tick * step(L * .82, r) * step(r, L * .96) * step(abs(a), .95));
          col = mix(col, lit, exp(-pow((r - L * .8) / 1.1, 2.)) * step(abs(a), .95) * .8);
          float lvl = clamp(.1 + beat * 1.5 + (.07 + beat * .3) * sin(t * (7.3 + k * 2.1)) + .05 * sin(t * 2.2 + k * 4.), 0., 1.), na = -.9 + 1.8 * lvl;
          vec2 nd = vec2(sin(na), -cos(na)); float off = abs(dot(v, vec2(-nd.y, nd.x))); col = mix(col, mix(white, ink * .3, day), (1. - smoothstep(.8, 2.1, off)) * step(0., dot(v, nd)) * step(r, L * .98));
          col = mix(col, ink * .45, 1. - smoothstep(9., 11., r)); col += white * pow(max(0., 1. - abs(q.x / half_.x + q.y / half_.y * .7 + .55) * 3.), 2.) * .09; }
        col += lit * (1. - smoothstep(.8, 2., abs(max(abs(q.x) - half_.x, abs(q.y) - half_.y)))) * .6; } }
    if(O.z > .5){ vec2 c = vec2(size.x * .5, size.y * .105), half_ = vec2(size.x * .3, size.y * .075), q = P - c;
      if(abs(q.x) < half_.x && abs(q.y) < half_.y){ vec3 scr = mix(c1 * .035, c1 * .12 + .02, day), tr = mix(c2, white, .25); vec2 g = abs(fract(q / 34. + .5) - .5) * 34.; scr += tr * (1. - smoothstep(.4, 1.3, min(g.x, g.y))) * .11;
        float env = 1. - pow(abs(q.x) / half_.x, 2.); float wy = (sin(q.x * .041 + t * 7.) * (5. + beat * 46.) + sin(q.x * .013 - t * 3.3) * 9. + sin(q.x * .139 + t * 17.) * beat * 15.) * env;
        float d = abs(q.y - wy); scr += tr * (exp(-d * d / 3.) + exp(-d / 9.) * .35); col = scr; }
      col += lit * (1. - smoothstep(1., 2.4, abs(max(abs(q.x) - half_.x, abs(q.y) - half_.y)))) * .7; }
    if(O.w > .5){ float side = min(P.x, size.x - P.x), X = size.x * .066, dr = P.x < size.x * .5 ? 1. : -1.;   // a tape running down each side over three rollers
      if(side < size.x * .14 && uv.y > .06 && uv.y < .94){ float dx = abs(side - X), tape = 1. - smoothstep(6., 7.5, dx);
        col = mix(col, mix(c1 * .06, face * .62, day), tape * .88); col += lit * step(.5, fract(P.y / 22. - t * 1.6 * dr)) * step(dx, 2.2) * tape * .4 * (1. - day * .4);
        col += lit * (1. - smoothstep(.4, 1.4, abs(dx - 6.6))) * .4 * (1. - day * .45);
        for(int i = 0; i < 3; i++){ vec2 q = vec2(side - X, P.y - size.y * (.2 + .3 * float(i))); float r = length(q);
          if(r < 24.){ col = mix(col, mix(c1 * .1, face * .7, day), 1. - smoothstep(21., 22.5, r)); float a = t * 1.4 * dr + float(i), sp = pow(max(0., cos((atan(q.y, q.x) - a) * 3.)), 14.);
            col = mix(col, lit, sp * step(r, 16.) * step(5., r) * .8); col = mix(col, ink * .5, 1. - smoothstep(3., 4., r)); col = mix(col, lit, exp(-pow((r - 22.) / 1.1, 2.)) * .8); } } } }
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; float r = length(P - g.xy), line = .55 + .45 * step(.5, fract(P.y / 4.)); col = mix(col, mix(lit, white, .2 * (1. - day)), min(1., (exp(-pow((r - g.z) / 4., 2.)) + .6 * exp(-pow((r - g.z * .55) / 3., 2.))) * g.w * line));
      col += lit * exp(-pow((P.y - g.y) / 2.2, 2.)) * g.w * g.w * .5 * (1. - day); }
    if(O2.z > .5){ col *= .92 + .08 * step(.45, fract(P.y / 3.)); col += lit * exp(-pow((P.y - mod(t * 70., size.y + 300.) + 150.) / 46., 2.)) * .07 * (1. - day); col *= 1. - .22 * pow(length(uv - .5) * 1.35, 3.); }
    gl_FragColor = vec4(min(col, 1.) * (1. - dim * mix(.65, .22, day)), 1.);
  }`;
  const SC_N = `float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); float a = h(i.x + i.y * 57.), b = h(i.x + 1. + i.y * 57.), c = h(i.x + (i.y + 1.) * 57.), d = h(i.x + 1. + (i.y + 1.) * 57.); return mix(mix(a, b, f.x), mix(c, d, f.x), f.y); }
  `;
  const AURORA_FS = SC_HEAD + SC_N + `float ridge(float x){ return n2(vec2(x * .0026, 3.)) * .55 + n2(vec2(x * .0071, 9.)) * .3 + n2(vec2(x * .019, 1.)) * .15; }
  vec3 scene(vec2 P){
    vec2 uv = P / size; float hz = size.y * .72; vec3 white = vec3(1.), hi = mix(c2, white, .5);
    vec3 col = mix(mix(c1 * .015 + vec3(0., .004, .012), c1 * .22, pow(clamp(1. - uv.y / .72, 0., 1.), 2.)), mix(mix(white, c2, .22), mix(white, c1, .2), clamp(1. - uv.y / .72, 0., 1.)), day);
    if(O.y > .5 && day < .5 && P.y < hz){ vec2 cell = floor(P / 38.); float r = h(cell.x * 7.7 + cell.y * 93.1); if(r > .9){ vec2 q = P - (cell + vec2(h(r * 3.), h(r * 5.))) * 38.; col += hi * exp(-dot(q, q) / 2.) * (.4 + .6 * sin(t * 1.7 + r * 80.)); } }
    if(O.x > .5){ for(int i = 0; i < 4; i++){ float k = float(i);
        float y = hz * (.36 + k * .07) + sin(P.x * (.0034 + k * .0006) + t * (.16 + k * .05) + k * 2.1) * hz * .075 + sin(P.x * .0091 - t * .29 + k * 4.) * hz * .03 + n2(vec2(P.x * .0042 + k * 5., t * .1)) * hz * .09;
        float u = y - P.y, cur = exp(-max(u, 0.) / (hz * (.2 + .02 * k))) * smoothstep(-5., 7., u) * (1. - smoothstep(hz * .5, hz * .75, u));
        float ray = .5 + .5 * n2(vec2(P.x * .026 + k * 9. + sin(t * .35 + k) * 4., t * .22 + k));
        float f = cur * (.35 + .65 * ray) * (.62 - k * .1) * (1. + beat * .5);
        vec3 ac = mix(c1, c2, clamp(.2 + k * .22 + .2 * sin(t * .18 + k), 0., 1.));
        col = mix(col + ac * f * 1.5 * (1. - day * .75), mix(col, ac * .6, clamp(f * .7, 0., 1.)), day);
        col += white * pow(f, 3.) * .3 * (1. - day * .8); } }
    float mtn = hz - ridge(P.x) * size.y * .2 - size.y * .02;
    if(O.z > .5 && P.y > mtn){ vec3 rock = mix(c1 * .012 + .004, c1 * .09, clamp((P.y - mtn) / (size.y * .15), 0., 1.)); col = mix(rock, mix(white * .55, c1 * .5, .6), day) * (day > .5 ? 1. : 1.) + hi * exp(-(P.y - mtn) / 2.5) * .2 * (1. - day * .5); }
    else if(O.z < .5 && P.y > hz) col *= .4;
    return col;
  }
  void main(){   // O: aurora, stars, mountains, lake.  O2: glints, beat, click
    vec2 P = where(); float hz = size.y * .72; vec3 white = vec3(1.), hi = mix(c2, white, .6), col;
    if(P.y < hz || O.w < .5) col = scene(P);
    else { float dy = P.y - hz; vec2 Q = vec2(P.x + sin(P.y * .12 + t * 1.6) * (1.5 + dy * .05) + sin(P.y * .31 - t * 2.3), hz - dy);
      col = scene(Q) * (.55 - dy / size.y * .3); col = mix(col, mix(c1 * .03, mix(white, c1, .25), day), .3); col += hi * exp(-dy / 3.) * .28 * (1. - day * .5); }
    if(O2.x > .5 && P.y > hz){ vec2 cell = floor(P / 30.); float r = h(cell.x * 5.1 + cell.y * 77.7); if(r > .96){ vec2 q = P - (cell + vec2(h(r * 3.), h(r * 5.))) * 30.; col += hi * exp(-dot(q, q) / 3.) * max(0., sin(t * 2. + r * 90.)) * .9 * (1. - day * .6); } }
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; vec2 q = (P - g.xy) * vec2(1., 2.4); float r = length(q); col = mix(col, mix(hi, white, .3), min(1., (exp(-pow((r - g.z) / 3., 2.)) + .5 * exp(-pow((r - g.z * .62) / 2.5, 2.))) * g.w * .85)); }
    col *= 1. - .22 * pow(length(P / size - .5) * 1.3, 2.4) * (1. - day);
    gl_FragColor = vec4(min(col, 1.) * (1. - dim * mix(.65, .22, day)), 1.);
  }`;
  /* Metalheart as the posters of 2001 had it: poured chrome that grows in blades out of a hot heart, mirrored left and right, thin measuring lines over it */
  const FORGE_FS = SC_HEAD + SC_N + `
  float ht(vec2 p){   // how high the metal stands: ridges that wind round the heart
    p.x = sqrt(p.x * p.x + .004); vec2 q = p + .3 * vec2(sin(p.y * 2.3 + t * .05), cos(p.x * 1.9 - t * .04)); q += .13 * vec2(sin(q.y * 5.1 + 1.), cos(q.x * 4.3 + t * .03));
    float r = length(q), a = atan(q.y, q.x), s = a * 2.5 + log(r + .12) * 2.7, w = abs(sin(s)), v = abs(sin(s * 2. + 1.3 + r * 2.));
    float b = 1. - w; b = b * b * (3. - 2. * b); float f = b * .75 + (1. - v) * (1. - v) * .26; f *= smoothstep(.1, .34, r) * (1. - .45 * smoothstep(.7, 1.7, r)); return f + .5 * exp(-r * r * 26.); }
  vec3 env(vec3 n, vec3 tint){   // what the chrome mirrors: a pale sky, a black horizon, a dark floor with a little of your colour
    float y = n.y * .5 + .5 + n.x * .16; vec3 up = mix(vec3(.30, .33, .38), vec3(.93, .95, .98), smoothstep(.5, .92, y)), lo = mix(vec3(.02), vec3(.36, .39, .44) + tint * .22, smoothstep(.5, .06, y)); vec3 c = mix(lo, up, smoothstep(.42, .58, y)); c += vec3(1.) * exp(-pow((y - .8) / .05, 2.)) * .35; return c; }
  void main(){   // O: sheen, hot seams, sparks, blades.  O2: beat, click
    vec2 P = where(), uv = P / size; float A = size.y; vec2 p = (P - size * vec2(.5, .54)) / A * 1.75; vec3 white = vec3(1.), hi = mix(c2, white, .4);
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; vec2 e = P - g.xy; float r = length(e); p += e / max(r, 1.) * sin((r - g.z) * .06) * exp(-pow((r - g.z) / 46., 2.)) * g.w * .05; }
    float r0 = length(p); vec3 deep = mix(c1 * .05 + vec3(.022, .024, .03), vec3(.70, .73, .78), day), col = deep * (1.15 - .35 * r0 * .5);
    if(O.w > .5){ float e = 3.4 / A * 1.75, h0 = ht(p), hx = ht(p + vec2(e, 0.)), hy = ht(p + vec2(0., e)); vec3 n = normalize(vec3((h0 - hx) / e * .34, (h0 - hy) / e * .34, 1.)); n.y = -n.y;
      vec3 m = env(normalize(vec3(n.xy * 1.35, n.z)), c1); m *= .84 + .16 * n2(vec2(P.x * .012, P.y * .22)); if(O.x > .5){ vec2 l = (P - mouse) / A; m += white * exp(-dot(l, l) * 9.) * max(0., dot(n.xy, -normalize(l + .001))) * .8; float sw = P.x * .8 - P.y * .5 + t * 46.; m *= 1. + .35 * exp(-pow((mod(sw, 1700.) - 850.) / 120., 2.)); }
      float body = smoothstep(.13, .33, h0), fall = mix(.6, 1., smoothstep(1.9, .3, r0)); col *= mix(1., .45, smoothstep(.02, .16, h0) * (1. - body)); col = mix(col, mix(m * fall * .62, mix(m, white, .3) * .95, day), body);
      if(O.y > .5){ float seam = exp(-pow((h0 - .13) / .045, 2.)) * exp(-r0 * 1.5), puls = .75 + .25 * sin(t * .9 - r0 * 5.); col += mix(c1 * 1.25, hi, .25) * seam * puls * (1. + beat * 1.3) * (1. - .45 * day); } }
    if(O.y > .5){ float co = exp(-r0 * r0 * 34.); col = mix(col, mix(c1 * 1.1, hi, co * .7), co * .85); col += c1 * exp(-r0 * 3.1) * (.34 + beat * .3) * (1. - day * .6); }
    { float px = 1.75 / A, ln = 0.; float a = atan(p.y, p.x) / 6.28318, tk = abs(fract(a * 72.) - .5);   // measuring lines, thin and exact
      ln += (1. - smoothstep(px * .6, px * 1.6, abs(r0 - .62))) * step(.18, fract(a * 4. + t * .006)); ln += (1. - smoothstep(px * .6, px * 1.6, abs(r0 - .98))) * step(.55, fract(a * 3. - t * .004)) * .7; ln += step(.62, r0) * step(r0, .645) * smoothstep(.44, .47, tk); col = mix(col, mix(white, vec3(.05), day), ln * .34); }
    if(O.z > .5){ for(int i = 0; i < 22; i++){ float k = float(i), sp = 30. + h(k * 3.) * 80.; vec2 c = vec2(h(k * 5.3) * size.x + sin(t * (.6 + h(k)) + k * 3.) * 22., size.y + 20. - mod(t * sp + h(k * 7.7) * size.y * 1.2, size.y * 1.15)); float d = length(P - c); col += mix(hi, white, .4) * exp(-d * d / 2.6) * clamp(c.y / size.y, 0., 1.) * (1. - day * .5); } }
    for(int i = 0; i < 4; i++){ vec4 g = G[i]; if(g.w <= 0.) continue; float r = length(P - g.xy); col += mix(hi, white, .4) * exp(-pow((r - g.z) / 2.5, 2.)) * .35 * g.w; }
    col *= 1. - .34 * pow(length(uv - .5) * 1.3, 2.5) * (1. - day * .6);
    gl_FragColor = vec4(min(col, 1.) * (1. - dim * mix(.65, .22, day)), 1.);
  }`;
  /* One governor for all the scenes: the screen is asked how fast it really goes, and the scene is drawn as fine as this PC can afford (a slow drift
     looks the same at 0.6 of the size). Nothing touched and nothing playing: every third picture is enough. Covered by something: none at all. */
  const GOV = {k: .8, gap: 16, last: 0, n: 0, good: 0};
  (function beatOf(t){ if(!document.hidden && GOV.last){ const d = t - GOV.last; if(d < 200) GOV.gap += (d - GOV.gap) * .04; } GOV.last = t; setTimeout(() => requestAnimationFrame(beatOf), 24); })(0);
  const govern = () => { GOV.n++; if(GOV.n % 30 === 0){ const late = GOV.gap - 24; if(late > 22){ GOV.k = Math.max(.42, GOV.k * .86); GOV.good = 0; } else if(late < 12 && ++GOV.good > 12){ GOV.k = Math.min(1, GOV.k * 1.08); GOV.good = 0; } }
    if(window.__covered && window.__covered()) return false; return !(window.__atRest && window.__atRest() && GOV.n % 3); };
  window.__heavyGov = {govern, k: () => GOV.k};   // (Workshop Styles have scenes of their own and obey the same governor)
  function sceneFx(id, fs, label, flags, post){
    return {def: 4, max: 24, many: 'Liveliness', label, back: true, post, flare: null, near: 0, rings: [], el: null, gl: null, u: null, no: false, t: 0, beat: 0,
      init(){ this.rings = []; document.documentElement.classList.add('heavylive'); },
      click(x, y){ this.rings.push({x, y, t: 0}); if(this.rings.length > 4) this.rings.shift(); },
      show(v){ if(this.el) this.el.style.visibility = v ? '' : 'hidden'; if(this.flare) this.flare.style.visibility = v ? '' : 'hidden'; },
      gone(){ if(this.flare){ this.flare.remove(); this.flare = null; } if(!this.el) return; document.documentElement.classList.remove('heavylive'); const lose = this.gl && this.gl.getExtension('WEBGL_lose_context'); this.el.remove(); this.el = this.gl = this.u = null; if(lose) lose.loseContext(); },
      start(){
        const el = document.createElement('canvas'); el.id = id; el.className = 'sceneGl';
        const gl = el.getContext('webgl', {antialias: false, powerPreference: 'low-power'}); if(!gl){ this.no = true; return false; }
        const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.warn(gl.getShaderInfoLog(s)); return s; };
        const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, LIQ_VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(prog);
        if(!gl.getProgramParameter(prog, gl.LINK_STATUS)){ console.warn(gl.getProgramInfoLog(prog)); this.no = true; return false; }
        gl.useProgram(prog);
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
        const p = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
        this.u = {}; for(const n of ['size', 'scale', 't', 'beat', 'day', 'dim', 'c1', 'c2', 'mouse', 'G', 'O', 'O2', 'W']) this.u[n] = gl.getUniformLocation(prog, n === 'G' || n === 'W' ? n + '[0]' : n);
        el.addEventListener('webglcontextlost', () => { if(this.el === el){ this.no = true; this.el = this.gl = this.u = null; el.remove(); } });
        this.el = el; this.gl = gl; document.body.appendChild(el); return true;
      },
      glare(W, H){   // sunlight over everything: a bloom and rays round the sun, and ghosts of it that follow the mouse. The sun spreads when the mouse comes near.
        const f0 = this.flare;
        if(!part('glare')){ if(f0) f0.style.display = 'none'; return; }
        let f = f0;
        if(!f){ f = this.flare = document.createElement('div'); f.id = 'sunFlare'; f.innerHTML = '<i class="fbl"></i><i class="fra"></i><i class="fg"></i><i class="fg"></i><i class="fg"></i><i class="fg"></i><i class="fg"></i>'; document.body.appendChild(f); this.fk = ''; }
        f.style.display = '';
        const soft = !!this.post.soft, [sx, sy] = this.post.sun, rgb = waterFx.color(this.post.c2 || '#ffffff');
        const day = root.dataset.theme !== 'dark', mx = isFinite(metroFx.mx) ? metroFx.mx / innerWidth : .5, my = isFinite(metroFx.my) ? metroFx.my / innerHeight : .5;
        this.near += (Math.exp(-Math.hypot((mx - sx) * W, (my - sy) * H) / 420) - this.near) * .07;
        const k = 1 + .8 * this.near + this.beat * .12, els = f.children, put = (e, x, y, tf, op) => { e.style.left = x * 100 + '%'; e.style.top = y * 100 + '%'; e.style.transform = 'translate(-50%,-50%)' + tf; e.style.opacity = op.toFixed(3); };
        const key = rgb[0] + ',' + rgb[1] + ',' + rgb[2] + day + soft; if(this.fk !== key){ this.fk = key; f.style.setProperty('--fr', [0, 1, 2].map(i => Math.round(rgb[i] + (255 - rgb[i]) * (soft ? .12 : .62))).join(',')); }
        put(els[0], sx, sy, ` scale(${(k * (soft ? .5 : 1)).toFixed(3)})`, (day ? .26 : .4) * (soft ? .7 : 1) * (.8 + this.near * .25));
        put(els[1], sx, sy, ` rotate(${(this.t * 3) % 360}deg) scale(${k.toFixed(3)})`, soft ? 0 : day ? .14 : .26);   // (no rays in the evening style)
        const sm = this.sm || (this.sm = [mx, my]); sm[0] += (mx - sm[0]) * .012; sm[1] += (my - sm[1]) * .012;   // the ghosts only drift slowly after the mouse
        const ax = .5 + (sm[0] - .5) * .22, ay = .5 + (sm[1] - .5) * .22;
        [.55, .95, 1.35, 1.8, 2.4].forEach((m, i) => { const g = els[2 + i], s = [9, 15, 6, 22, 12][i]; g.style.width = g.style.height = s + 'vmin'; put(g, sx + (ax - sx) * m, sy + (ay - sy) * m, '', (.08 + .05 * (i % 2)) * (day ? .6 : 1) * (.9 + this.near * .6)); });
      },
      step(g, W, H, c1, c2, n){
        if(this.gl && !govern()) return; const T = window.__atRest && window.__atRest() ? .099 : .033; if(this.no || !(this.gl || this.start())) return;
        document.documentElement.classList.add('heavylive');
        const low = (() => { try { const v = typeof freqLevels === 'function' ? freqLevels(12) : null; return v ? (v[0] + v[1] + v[2]) / 300 : 0; } catch(e){ return 0; } })(), hit = part('beat') ? low * low : 0;
        this.beat += (hit - this.beat) * (hit > this.beat ? .4 : .12);
        this.t += T * (.5 + (n || 4) / 8);
        this.rings = this.rings.filter(o => (o.t += T) < .85);
        const gl = this.gl, el = this.el, k = id === 'forgeGl' ? Math.min(1.25, window.devicePixelRatio || 1) * Math.max(.85, GOV.k) * Math.min(1, Math.sqrt(3.2e6 / (W * H))) : (liqFine() ? Math.min(1.25, window.devicePixelRatio || 1) * GOV.k : .5) * Math.min(1, Math.sqrt(1.9e6 / (W * H))), cw = Math.round(W * k / 8) * 8, ch = Math.round(H * k / 8) * 8;
        if(el.width !== cw || el.height !== ch){ el.width = cw; el.height = ch; gl.viewport(0, 0, cw, ch); }
        const u = this.u, A = waterFx.color(c1), B = waterFx.color(c2), base = el.getBoundingClientRect(), gs = new Float32Array(16);
        if(part('click')) this.rings.forEach((o, i) => gs.set([o.x, o.y, 16 + o.t * 280, 1 - o.t / .85], i * 4));
        gl.uniform2f(u.size, W, H); gl.uniform1f(u.scale, cw / W); gl.uniform1f(u.t, this.t % 4000); gl.uniform1f(u.beat, Math.min(1, this.beat));
        gl.uniform1f(u.day, document.documentElement.dataset.theme !== 'dark' ? 1 : 0); gl.uniform1f(u.dim, dimNow());
        gl.uniform3f(u.c1, A[0] / 255, A[1] / 255, A[2] / 255); gl.uniform3f(u.c2, B[0] / 255, B[1] / 255, B[2] / 255);
        gl.uniform2f(u.mouse, base.width ? (metroFx.mx - base.left) * W / base.width : -999, base.height ? (metroFx.my - base.top) * H / base.height : -999);
        gl.uniform4fv(u.G, gs);
        if(u.W){ if(!this.ws || GOV.n % 12 === 0){ this.ws = new Float32Array(28); let i = 0; document.querySelectorAll('.side,.queue,.player,.cwin,#taskbar,.vizwin,.brandwin').forEach(e => { if(i > 6) return; const r = e.getBoundingClientRect(); if(r.width > 60 && r.height > 24) this.ws.set([(r.left - base.left) * W / base.width, (r.top - base.top) * H / base.height, r.width * W / base.width, r.height * H / base.height], i++ * 4); }); } gl.uniform4fv(u.W, this.ws); }
        const ov = 0;   // (Frutiger Aero has no photo any more: the whole scene is drawn)
          // a background picture: the effects go over it
        root.classList.toggle('aeropic', !!ov);
        const f = i => flags[i] && part(flags[i]) && !(ov && flags[i] === 'hills') ? 1 : 0;
        gl.uniform4f(u.O, f(0), f(1), f(2), f(3)); gl.uniform4f(u.O2, f(4), f(5), f(6), ov);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        if(this.post){ this.post.c2 = c2; this.glare(W, H); }
      }};
  }
  const cyberFx = sceneFx('cyberGl', CYBER_FS, 'A neon city: sun, skyline that dances to the beat, a running grid and data rain', ['sky', 'city', 'grid', 'rain', 'beat', 'click', 'scan']);
  const aeroFx = sceneFx('aeroGl', AERO_FS, 'A glossy sky: ribbons of light, a glittering sea, grass in the wind and soap bubbles that flee the mouse', ['sky', 'hills', 'bubbles', 'rays', 'beat', 'click']);
  aeroFx.overlay = true;
  const solarFx = sceneFx('solarGl', SOL_FS, 'A solar garden: sun, terraced hills, wind turbines and leaves on the wind', ['sun', 'hills', 'turbines', 'leaves', 'beat', 'click', 'panels'], {sun: [.72, .21]});
  const deckFx = sceneFx('deckGl', DECK_FS, 'A living console: tape reels, VU meters, an oscilloscope and tape running down the sides', ['reels', 'meters', 'scope', 'tape', 'beat', 'click', 'scan']);
  const auroraFx = sceneFx('auroraGl', AURORA_FS, 'A polar night: curtains of northern lights over mountains and a still lake', ['aurora', 'stars', 'mountains', 'lake', 'glints', 'beat', 'click']);
  const forgeFx = sceneFx('forgeGl', FORGE_FS, 'Poured chrome blades round a hot heart, with a moving sheen and sparks', ['sheen', 'seams', 'sparks', 'plates', 'beat', 'click']);

  /* which styles have a heavy mode, what it is made of, and what is switched on */
  const HEAVY = {
    liquid: {fx: waterFx, def: true, dim: 4, what: 'moving water behind and round the windows', parts: [['ground', 'Moving deep water in the background'], ['drops', 'Floating drops and the pool'], ['rims', 'Water round the windows'], ['stone', 'Stone in the water: soft rings where you click'], ['hover', 'Small rings under the mouse too', false], ['bend', 'Things bend like water under the mouse'], ['splash', 'Splashes where you click']]},
    metro: {fx: metroFx, def: true, dim: 52, what: 'a living poster behind the windows', parts: [['bands', 'Swooping bands'], ['targets', 'Target rings and records'], ['dots', 'Halftone dots'], ['stars', 'Sparkles'], ['windows', 'Echoes round the windows'], ['beat', 'Move with the beat'], ['click', 'Rings and stars where you click'], ['spring', 'Springy buttons and cards under the mouse', false]]},
    cyber: {fx: cyberFx, def: false, dim: 30, what: 'a neon city behind the windows', parts: [['sky', 'Sun and stars'], ['city', 'Skyline'], ['grid', 'Running grid (lights up under the mouse)'], ['rain', 'Data rain'], ['beat', 'Move with the beat'], ['click', 'Glitch where you click'], ['scan', 'Screen lines']]},
    aero: {fx: aeroFx, def: true, dim: 8, what: 'a glossy living sky behind the windows', parts: [['sky', 'Clouds and ribbons of light'], ['hills', 'Sea and grass'], ['bubbles', 'Soap bubbles that flee the mouse'], ['rays', 'Sun rays'], ['beat', 'Move with the beat'], ['click', 'Rings where you click']]},
    solar: {fx: solarFx, def: false, dim: 10, what: 'a solar garden behind the windows', parts: [['sun', 'Sun, its rays and halo'], ['hills', 'Terraced hills'], ['panels', 'Solar panels that glint'], ['turbines', 'Wind turbines'], ['leaves', 'Leaves on the wind (they flee the mouse)'], ['glare', 'Sunlight over everything: a glow, rays and glints that follow the mouse'], ['beat', 'Move with the beat'], ['click', 'A flower blooms where you click']]},
    deck: {fx: deckFx, def: false, dim: 24, what: 'a living console behind the windows', parts: [['reels', 'Turning tape reels'], ['meters', 'VU meters'], ['scope', 'Oscilloscope'], ['tape', 'Tape running down both sides'], ['beat', 'Move with the beat'], ['click', 'Screen ripple where you click'], ['scan', 'Screen lines']]},
    aurora: {fx: auroraFx, def: false, dim: 6, what: 'northern lights over mountains and a still lake', parts: [['aurora', 'Curtains of northern lights'], ['stars', 'Stars'], ['mountains', 'Mountains'], ['lake', 'Lake that mirrors the sky'], ['glints', 'Glints on the water'], ['beat', 'Move with the beat'], ['click', 'Rings on the lake where you click']]},
    forge: {fx: forgeFx, def: true, dim: 20, what: 'poured chrome round a hot heart behind the windows', parts: [['plates', 'Chrome blades'], ['sheen', 'Moving sheen (and a light under the mouse)'], ['seams', 'Hot heart and seams'], ['sparks', 'Sparks'], ['beat', 'Move with the beat'], ['click', 'A shock wave where you click']]}};
  HEAVY.aeros = HEAVY.aero;
  const HKEY = 'mm_heavy', hkey = k => k === 'aeros' ? 'aero' : k;
  const heavyRead = () => { try { return JSON.parse(localStorage.getItem(HKEY) || '{}') || {}; } catch(e){ return {}; } };
  try { if(!localStorage.getItem('mm_heavy_m2')){ const h = heavyRead(); if(h.aero && h.aero.on === false){ delete h.aero.on; localStorage.setItem(HKEY, JSON.stringify(h)); } localStorage.setItem('mm_heavy_m2', '1'); } } catch(e){}   // Frutiger Aero's living sky is on by default now: an old 'off' is forgotten once
  const heavyOn = (k = root.dataset.style) => { if(!HEAVY[k]) return false; const v = (heavyRead()[hkey(k)] || {}).on; return v === undefined ? HEAVY[k].def : !!v; };
  function part(name){ const k = root.dataset.style, h = HEAVY[k]; if(!h || !heavyOn(k)) return false; const p = h.parts.find(x => x[0] === name), v = ((heavyRead()[hkey(k)] || {}).p || {})[name]; return v === undefined ? !!p && p[2] !== false : !!v; }
  function dimNow(){ const k = root.dataset.style, v = (heavyRead()[hkey(k)] || {}).dim; return (v === undefined ? (HEAVY[k] || {}).dim || 0 : v) / 100; }
  function heavySave(change){ const all = heavyRead(), k = hkey(root.dataset.style); all[k] = {...(all[k] || {}), ...change}; try { localStorage.setItem(HKEY, JSON.stringify(all)); } catch(e){} }

  const ART = {liquid: {draw: liquid, base: 200, fx: ['#0a96d4', '#74e2ff'], panel: ['#041420', '#eefaff'], own: popFx, shade: [.6, .75, .09, .94]},
    solar: {draw: solar, base: 145, fx: ['#2f9e68', '#86e0a4'], panel: ['#07120d', '#fbfdf4'], own: leafFx, shade: [.4, .7, .08, .95]},
    deck: {draw: deck, base: 36, fx: ['#ffa62b', '#ffd58a'], panel: ['#24201a', '#d8cfbb'], own: scanFx, shade: [.22, .4, .12, .8]},
    metro: {own2: true, draw: metro, base: 203, fx: ['#0593f5', '#6fd4ff'], panel: ['#060c12', '#ffffff'], own: popFx, shade: [.55, .8, .08, .97]},
    cyber: {draw: cyber, base: 285, fx: ['#ff2a6d', '#05d9e8'], box: '#0d0221', panel: ['#08051a', '#fbf6fd'], day: true, shade: [.45, .7, .075, .965]},
    forge: {draw: forge, base: 355, fx: ['#c9182c', '#ff8d8d'], panel: ['#1d2025', '#c3c9d1'], own: emberFx, shade: [.46, .75, .12, .76]},
    aurora: {draw: aurora, base: 205, fx: ['#3ee8b0', '#8f7bff'], panel: ['#060e20', '#f2f9fc'], own: snowFx, day: true, shade: [.45, .6, .075, .965]}};

  /* ---- the moving effect: a living circuit board. Faint traces lie over the app, pulses of light run along them,
          the pads they reach flash, and a click sends a burst out from under the mouse. ---- */
  const own = () => heavyOn() ? HEAVY[root.dataset.style].fx : (ART[root.dataset.style] || {}).own;
  const ALLHEAVY = () => [waterFx, metroFx, cyberFx, aeroFx, solarFx, deckFx, auroraFx, forgeFx];
  const fxKey = () => own() ? 'mm_fx_' + root.dataset.style : FXKEY;
  const fxCfg = () => { const c = read(fxKey()), o = own(); return {on: c.on !== false, click: c.click !== false, n: Math.max(2, Math.min(o ? o.max : 40, +c.n || (o ? o.def : 4)))}; };
  let cv = null, g = null, base = null, traces = [], pulses = [], flashes = [], timer = 0, W = 0, H = 0, c1 = '#ff2a6d', c2 = '#05d9e8';
  const covered = () => !!document.querySelector('#setPanel:not([hidden]),#jamPanel:not([hidden])');
  let burst = 0;   // until then a click's effect plays to its end, even if that click opened Settings over it
  const resting = () => document.hidden || ['calm', 'mnone', 'mpause', 'lite', 'splitting', 'mini'].some(x => root.classList.contains(x)) || (performance.now() > burst && covered());
  const DIR = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
  function trace(x, y, d){   // a path with 45 degree turns, like on a board
    const pts = [[x, y]]; let len = 0; const turn = d;
    for(let i = 0, n = 3 + (Math.random() * 4 | 0); i < n; i++){
      d = i % 2 ? (turn + (Math.random() < .5 ? 1 : 7)) % 8 : turn;
      const s = 30 + Math.random() * (i % 2 ? 70 : 190), m = DIR[d][0] && DIR[d][1] ? .707 : 1;
      const nx = x + DIR[d][0] * s * m, ny = y + DIR[d][1] * s * m; len += Math.hypot(nx - x, ny - y); x = nx; y = ny; pts.push([x, y]);
    }
    return {pts, len};
  }
  function at(t, s){ for(let i = 1; i < t.pts.length; i++){ const a = t.pts[i - 1], b = t.pts[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if(s <= l) return [a[0] + (b[0] - a[0]) * s / l, a[1] + (b[1] - a[1]) * s / l]; s -= l; } return t.pts[t.pts.length - 1]; }
  function layout(){
    W = cv.width = innerWidth; H = cv.height = innerHeight; base = document.createElement('canvas'); base.width = W; base.height = H;
    traces = []; pulses = []; flashes = [];
    cv.style.mixBlendMode = root.dataset.theme !== 'dark' ? 'normal' : '';
    if(own()){ own().init(); return; }
    const n = Math.round(6 + W * H / 260000);
    for(let i = 0; i < n; i++){ const side = i % 4; traces.push(trace(side === 0 ? 0 : side === 1 ? W : Math.random() * W, side === 2 ? 0 : side === 3 ? H : Math.random() * H, side === 0 ? 0 : side === 1 ? 4 : side === 2 ? 2 : 6)); }
    const b = base.getContext('2d'); b.strokeStyle = c2; b.fillStyle = c2; b.lineWidth = 1; b.globalAlpha = .07;
    traces.forEach(t => { b.beginPath(); t.pts.forEach((p, i) => i ? b.lineTo(p[0], p[1]) : b.moveTo(p[0], p[1])); b.stroke(); const e = t.pts[t.pts.length - 1]; b.beginPath(); b.arc(e[0], e[1], 3.5, 0, 7); b.stroke(); });
  }
  const send = (t, speed) => pulses.push({t, s: 0, v: speed || 150 + Math.random() * 230, c: Math.random() < .5 ? c1 : c2});
  function step(){
    if(!cv) return;
    const back = own() && own().back;
    if(back ? document.hidden || ['mnone', 'lite', 'mini', 'splitting'].some(n => root.classList.contains(n)) : resting()){ cv.style.visibility = 'hidden'; ALLHEAVY().forEach(o => o.show(false)); return; }
    ALLHEAVY().forEach(o => o.show(true));
    if(back && cv.drawn && cv.style.visibility === '' && ((root.classList.contains('calm') && !root.classList.contains('restfx') && !root.classList.contains('lffx')) || root.classList.contains('mpause'))) return;   // (the water lies still, it does not vanish; rest mode keeps it moving)
    cv.drawn = true;
    cv.style.visibility = '';
    const over = !back && covered();   // (only what the click threw is drawn, above the open window)
    cv.style.zIndex = over ? '99990' : '';
    if(cv.width !== innerWidth || cv.height !== innerHeight) layout();
    if(own()){ g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.clearRect(0, 0, W, H); own().step(g, W, H, c1, c2, over ? 0 : fxCfg().n); return; }
    g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.clearRect(0, 0, W, H); if(!over) g.drawImage(base, 0, 0); g.globalCompositeOperation = 'lighter';
    if(!over && pulses.length < fxCfg().n && Math.random() < .08) send(traces[Math.random() * traces.length | 0]);
    pulses = pulses.filter(p => {
      p.s += p.v * .033; g.strokeStyle = p.c; g.lineCap = 'round';
      for(let k = 0; k < 7; k++){ const a = p.s - k * 13, b = a - 13; if(a < 0 || b > p.t.len) continue;
        const A = at(p.t, Math.min(a, p.t.len)), B = at(p.t, Math.max(0, b)); g.globalAlpha = .75 * (1 - k / 7); g.lineWidth = 2.6 - k * .25; g.beginPath(); g.moveTo(A[0], A[1]); g.lineTo(B[0], B[1]); g.stroke(); }
      if(p.s >= p.t.len && !p.hit){ p.hit = true; const e = p.t.pts[p.t.pts.length - 1]; flashes.push({x: e[0], y: e[1], a: 1, c: p.c}); }
      return p.s < p.t.len + 90;
    });
    flashes = flashes.filter(f => { f.a -= .045; if(f.a <= 0) return false; g.strokeStyle = g.fillStyle = f.c; g.globalAlpha = f.a; g.beginPath(); g.arc(f.x, f.y, 3, 0, 7); g.fill(); g.lineWidth = 1.4; g.beginPath(); g.arc(f.x, f.y, 4 + (1 - f.a) * 22, 0, 7); g.stroke(); return true; });
  }
  addEventListener('pointerdown', e => { if(!cv || resting() || !fxCfg().click) return;   // the spot is read from where the canvas really is on the screen: right with any screen fit
    const r = cv.getBoundingClientRect(); if(!r.width || !r.height) return; burst = performance.now() + 1800; const x = (e.clientX - r.left) * W / r.width, y = (e.clientY - r.top) * H / r.height; flashes.push({x, y, a: 1, c: c1});
    if(own()){ own().click(x, y); return; }
    for(let d = 0; d < 8; d += 4){ const t = trace(x, y, (d + 1) % 8); send(t, 520); } }, {passive: true});
  function fx(on){
    for(const o of ALLHEAVY()) if(!on || own() !== o) o.gone();
    if(!on){ if(cv){ clearInterval(timer); cv.remove(); cv = null; } return; }
    if(!cv){ cv = document.createElement('canvas'); cv.id = 'styleFx'; g = cv.getContext('2d'); document.body.appendChild(cv); timer = setInterval(step, 33); }
    layout();
  }

  let last = '';
  const made = {};
  function paint(){
    const k = root.dataset.style, a = ART[k], c = fxCfg(), tint = chosen(), light = root.dataset.theme !== 'dark', aero = /^aeros?$/.test(k);
    const picture = !!a && read(KEY)[k] === true, effects = heavyOn(k) || (!!a && c.on);
    LIVE = moveOn();
    const key = [k, tint, light, picture, effects, heavyOn(k), LIVE, root.style.getPropertyValue('--cc-face'), metroBg()].join('|'); if(key === last) return; last = key;   // (setting a variable below changes the style attribute again)
    root.classList.toggle('stylebg', picture);
    root.classList.toggle('washed', !!a);   // windows of glass in your color (CSS at the end of pack.css; strength and blur: Settings > Look > Visuals)
    if(a || aero){ const wc = toHsl(tint || (a ? a.fx[0] : '#2f8fe8'));
      root.style.setProperty('--washc', css(wc[0], Math.min(light ? .66 : .8, wc[1]), light ? .83 : .22)); root.style.setProperty('--washd', css(wc[0], Math.min(light ? .6 : .7, wc[1]), light ? .94 : .105)); }
    if(a){
      if(picture && a.own2 && metroBg()){   // one of the two ready wallpapers
        recolor(`metro-${metroBg()}.webp`, tint, light, url => { if(root.dataset.style === k && last === key) root.style.setProperty('--stylebg', `url("${url}")`); });
      }
      else if(picture && a.own2){ const id = k + tint + light + LIVE;   // drawn straight from your color
        root.style.setProperty('--stylebg', made[id] || (made[id] = 'url("data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice">${a.draw(light, tint ? toHsl(tint) : null)}</svg>`) + '")'));
      }
      else if(picture){ const day = a.day && light ? 'day' : false, col = painter(a.base, tint, day), glass = painter(a.base, tint, day, true), id = k + tint + light + LIVE;
        const svg = made[id] || (made[id] = 'url("data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice">${a.draw(light).split(/<!--\/?glass-->/).map((part, i) => part.replace(/#(?:[0-9a-fA-F]{6}|fff)\b/g, i % 2 ? glass : col)).join('')}</svg>`) + '")');
        root.style.setProperty('--stylebg', svg);
      }
      const h = tint ? toHsl(tint)[0] : 0;   // two neon colors that belong together: the chosen one and its neighbour
      const own1 = tint ? toHsl(tint) : null;   // your colour exactly as you picked it (only lifted if it is too dark to be seen)
      c1 = tint ? css(own1[0], own1[1], Math.max(.34, Math.min(.72, own1[2]))) : a.fx[0]; c2 = tint ? css(own1[0], own1[1], Math.max(.6, Math.min(.82, own1[2] + .24))) : a.fx[1];
      const dim = root.style.getPropertyValue('--cc-face').trim();   // the windows take your window colour; without one, a very dark (or pale) shade of your colour
      root.style.setProperty('--st-base', HEX.test(dim) ? dim : tint ? css(h, Math.min((a.shade || [.45])[0], own1[1] * (a.shade ? a.shade[1] : 1)), a.shade ? a.shade[light ? 3 : 2] : .1) : a.panel[light ? 1 : 0]);
      root.style.setProperty('--cy1', c1); root.style.setProperty('--cy2', c2);
      root.style.setProperty('--cy-on', whiteReads(own1 ? [own1[0], own1[1], Math.max(.34, Math.min(.72, own1[2]))] : toHsl(a.fx[0])) ? '#ffffff' : '#0a1118');   // writing on your color stays readable
    }
    else if(k === 'liner' && tint){   // Liner: your colour is its accent; only its lightness moves, as far as it takes to be seen
      const t = toHsl(tint), own = [t[0], t[1], light ? Math.max(.22, Math.min(.42, t[2])) : Math.max(.62, Math.min(.84, t[2]))];
      c1 = css(...own); root.style.setProperty('--cy1', c1); root.style.setProperty('--cy2', c1);
      root.style.setProperty('--cy-on', whiteReads(own) ? '#ffffff' : '#0a1118');
    }
    else ['--cy-on', '--cy1', '--cy2'].forEach(v => root.style.removeProperty(v));   // (a style without a picture of its own has no color of that kind: nothing may stay from the style before)
    if(!a && heavyOn(k)){ const own1 = toHsl(tint || '#2f8fe8'); c1 = css(own1[0], own1[1], Math.max(.34, Math.min(.66, own1[2]))); c2 = css(own1[0], own1[1], Math.max(.62, Math.min(.84, own1[2] + .24))); }
    root.classList.toggle('metrospring', part('spring'));
    fx(effects);
  }
  new MutationObserver(paint).observe(root, {attributes: true, attributeFilter: ['data-style', 'data-theme', 'style']});
  /* ---- moving things in the background: a layer behind all the windows, laid exactly over the drawn picture (1600x900, covering
          the screen the same way). Only CSS moves them (cheap, and Calm mode / pause stop them like everything else). ---- */
  const MOVEKEY = 'mm_bgmove';
  const moveOn = () => { try { return localStorage.getItem(MOVEKEY) !== '0'; } catch(e){ return true; } };
  const it = (x, y, w, h, inner, anim, more) => `<div class="sbi" style="left:${x - w / 2}px;top:${y - h / 2}px;width:${w}px;height:${h}px;${anim ? 'animation:' + anim + ';' : ''}${more || ''}"><svg viewBox="${-w / 2} ${-h / 2} ${w} ${h}" width="${w}" height="${h}">${inner}</svg></div>`;
  const box = (x, y, w, h, style) => `<div class="sbi" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;${style}"></div>`;
  const glow = (x, y, R, c, anim, op) => box(x - R, y - R, R * 2, R * 2, `border-radius:50%;background:radial-gradient(closest-side,${c},transparent);opacity:${op || .7};animation:${anim}`);
  const star4 = (k, c) => `<path d="M0 ${-k}Q0 0 ${k} 0Q0 0 0 ${k}Q0 0 ${-k} 0Q0 0 0 ${-k}Z" fill="${c}"/>`;
  const every = (n, f) => Array.from({length: n}, (_, i) => f(i)).join('');
  const SCENE = {
    solar(light){
      const glass = light ? '#f4fff6' : '#bdf5d0', edge = light ? '#2f9e68' : '#8fe8b4';
      const rotor = (x, y, k, dur) => it(x, y, 220 * k, 220 * k, `<g fill="${glass}">${[0, 120, 240].map(a => `<path d="M0 0q${14 * k} ${-26 * k} ${2 * k} ${-100 * k}q${-14 * k} ${62 * k} ${-2 * k} ${100 * k}Z" transform="rotate(${a})"/>`).join('')}<circle r="${6.5 * k}"/></g>`, `sbSpin ${dur}s linear infinite`);
      const cloud = (y, k, dur, delay, op) => it(0, y, 280 * k, 110 * k, `<g fill="${light ? '#ffffff' : '#9fe8bc'}" opacity="${light ? op : op * .3}" transform="scale(${k})"><ellipse cy="14" rx="130" ry="24"/><circle cx="-46" cy="2" r="34"/><circle cx="12" cy="-10" r="44"/><circle cx="62" cy="6" r="28"/></g>`, `sbAcross ${dur}s linear ${delay}s infinite`);
      return it(800, 600, 640, 640, `<circle r="300" fill="none" stroke="${edge}" stroke-width="3" stroke-dasharray="2 22" stroke-linecap="round" opacity=".8"/>`, 'sbSpin 90s linear infinite')
        + glow(800, 600, 300, light ? '#fff3b0' : '#9df0b4', 'sbPulse 7s ease-in-out infinite', .55)
        + cloud(150, 1, 85, -10, .85) + cloud(300, .7, 120, -70, .7) + cloud(90, .55, 150, -120, .65) + cloud(430, .85, 105, -45, .5)
        + rotor(250, 330, 1, 7) + rotor(400, 430, .66, 5) + rotor(1340, 300, 1.1, 8.5) + rotor(1200, 450, .6, 4.6)
        + every(9, i => it(190 + i * 160, 900, 40, 40, `<path d="M-14 0Q0 -12 14 0Q0 12 -14 0Z" fill="${['#57bb6c', '#86d98a', '#2f9e68'][i % 3]}"/>`, `sbRise ${13 + (i * 7) % 11}s linear ${-i * 2.3}s infinite`));
    },
    cyber(){
      return glow(800, 440, 330, '#ff4fa0', 'sbPulse 6s ease-in-out infinite', .45)
        + box(0, 620, 1600, 280, 'overflow:hidden').replace('></div>', `>${every(8, i => `<div class="sbline" style="animation-delay:${-i * .5}s"></div>`)}</div>`)
        + every(7, i => it(0, 90 + (i * 67) % 330, 190, 8, `<rect x="-90" y="-1.5" width="150" height="3" rx="1.5" fill="url(#t${i})"/><defs><linearGradient id="t${i}"><stop offset="0" stop-color="${i % 2 ? '#05d9e8' : '#ff2a6d'}" stop-opacity="0"/><stop offset="1" stop-color="${i % 2 ? '#05d9e8' : '#ff2a6d'}"/></linearGradient></defs><circle cx="62" r="3.5" fill="#ffffff"/>`, `${i % 3 ? 'sbAcross' : 'sbAcrossBack'} ${7 + (i * 3) % 9}s linear ${-i * 1.9}s infinite`, i % 3 ? '' : ''))
        + every(16, i => it(60 + (i * 197) % 1500, 20 + (i * 83) % 330, 18, 18, star4(8, '#cfefff'), `sbTwinkle ${2.4 + (i % 5) * .7}s ease-in-out ${-i * .6}s infinite`));
    },
    deck(light){
      const ink = light ? '#2b2418' : '#f0e4c8', bg = light ? '#cfc2a4' : '#100e0a';
      const reel = (x, y, R, dur) => it(x, y, R * 1.7, R * 1.7, `<circle r="${R * .8}" fill="#5c3a0c"/>${[.62, .52].map(k => `<circle r="${R * k}" fill="none" stroke="#000" opacity=".22"/>`).join('')}<path d="M${R * .42} 0A${R * .42} ${R * .42} 0 0 1 0 ${R * .42}M${R * .68} 0A${R * .68} ${R * .68} 0 0 0 0 ${-R * .68}" fill="none" stroke="#f0a22c" stroke-width="3" opacity=".7"/><circle r="${R * .36}" fill="${ink}"/><circle r="${R * .13}" fill="${bg}"/>${every(6, k => `<circle cx="${(Math.cos(k * 1.0472) * R * .245).toFixed(1)}" cy="${(Math.sin(k * 1.0472) * R * .245).toFixed(1)}" r="${R * .052}" fill="${bg}"/>`)}`, `sbSpin ${dur}s linear infinite`);
      return reel(1180, 640, 150, 5) + reel(1470, 640, 96, 3.2)
        + every(18, i => box(670 + i * 26, 96, 16, 16, `border-radius:3px;background:#ffcd7a;box-shadow:0 0 18px 5px rgba(255,180,64,.6);animation:sbBlink ${1.3 + (i * 7 % 5) * .55}s steps(1) ${-i * .37}s infinite`));
    },
    forge(light){
      const line = light ? '#20242a' : '#dfe5ee';
      const ticks = every(72, i => { const a = i / 72 * 6.2832, R = i % 6 ? 250 : 272; return `<path d="M${(Math.cos(a) * 240).toFixed(1)} ${(Math.sin(a) * 240).toFixed(1)}L${(Math.cos(a) * R).toFixed(1)} ${(Math.sin(a) * R).toFixed(1)}" stroke="${line}" stroke-width="1.6" opacity=".65"/>`; });
      const glint = (x, y, k, d) => it(x, y, 220 * k, 170 * k, `<g fill="#ffffff" transform="scale(${k})"><path d="M-95 0L0 -2.4L95 0L0 2.4Z M0 -70L2.4 0L0 70L-2.4 0Z"/><circle r="9"/></g>`, `sbGlint ${d}s ease-in-out infinite`);
      return glow(800, 520, 420, '#e0202f', 'sbPulse 5s ease-in-out infinite', .4)
        + it(800, 520, 560, 560, ticks, 'sbSpin 60s linear infinite')
        + it(800, 520, 730, 730, `<circle r="356" fill="none" stroke="${line}" stroke-width="2" stroke-dasharray="90 38 8 38" opacity=".55"/>`, 'sbSpinBack 45s linear infinite')
        + it(800, 520, 1030, 1030, `<circle r="505" fill="none" stroke="#e0202f" stroke-width="3" stroke-dasharray="220 570" opacity=".7"/>`, 'sbSpin 22s linear infinite')
        + glint(430, 300, .8, 4.2) + glint(1255, 596, .6, 5.5) + glint(800, 92, .45, 3.6) + glint(1180, 180, .35, 6.3)
        + every(16, i => it(90 + (i * 223) % 1420, 900, 12, 20, `<ellipse rx="2.6" ry="6" fill="${i % 2 ? '#ff8d8d' : '#e0202f'}"/>`, `sbRise ${8 + (i * 5) % 9}s linear ${-i * 1.3}s infinite`));
    },
    metro(){
      const c = 'var(--cy1,#0593f5)', w = '#ffffff', k = 'var(--cy2,#6fd4ff)';
      const rings = R => `<circle r="${R}" fill="none" style="stroke:${c}" stroke-width="${R * .22}"/><circle r="${R * .62}" fill="none" stroke="${w}" stroke-width="${R * .16}"/><circle r="${R * .3}" style="fill:${c}"/>`;
      const star = R => `<path d="${every(10, i => `${i ? 'L' : 'M'}${(Math.sin(i * .6283) * (i % 2 ? R * .45 : R)).toFixed(1)} ${(-Math.cos(i * .6283) * (i % 2 ? R * .45 : R)).toFixed(1)}`)}Z" fill="${w}" style="stroke:${c}" stroke-width="${R * .14}" stroke-linejoin="round"/>`;
      const record = R => `<circle r="${R}" fill="#0a1118"/>${[.86, .72, .58].map(q => `<circle r="${R * q}" fill="none" stroke="${w}" stroke-opacity=".18"/>`).join('')}<path d="M0 ${-R * .8}A${R * .8} ${R * .8} 0 0 1 ${R * .8} 0" fill="none" stroke="${w}" stroke-opacity=".55" stroke-width="3"/><circle r="${R * .36}" style="fill:${c}"/><rect x="-3" y="${-R * .32}" width="6" height="${R * .18}" fill="${w}"/><circle r="${R * .06}" fill="${w}"/>`;
      return it(1230, 330, 300, 300, record(140), 'sbSpin 6s linear infinite', 'opacity:.85;')
        + it(300, 700, 200, 200, rings(80), 'sbBeat 2s ease-in-out infinite') + it(760, 150, 120, 120, rings(46), 'sbBeat 2s ease-in-out -1s infinite')
        + [[180, 190, 60, 18], [1450, 690, 74, 24], [940, 640, 40, 12], [560, 380, 28, 15], [1080, 130, 34, 20]].map((s, i) => it(s[0], s[1], s[2] * 2.4, s[2] * 2.4, star(s[2]), `${i % 2 ? 'sbSpinBack' : 'sbSpin'} ${s[3]}s linear infinite`)).join('')
        + every(14, i => it(60 + (i * 241) % 1480, 900, 40, 40, i % 2 ? `<circle r="13" fill="none" style="stroke:${k}" stroke-width="5"/>` : `<circle r="8" style="fill:${c}"/>`, `sbRise ${11 + (i * 5) % 10}s linear ${-i * 1.7}s infinite`));
    },
    aurora(){
      const ribbon = (x, y, w, h, c, d, delay) => box(x, y, w, h, `background:linear-gradient(180deg,transparent,${c} 45%,transparent);filter:blur(26px);border-radius:50%;transform-origin:50% 0;mix-blend-mode:screen;animation:sbAurora ${d}s ease-in-out ${delay}s infinite alternate`);
      return ribbon(60, -40, 420, 520, 'var(--cy1,#3ee8b0)', 13, 0) + ribbon(520, -90, 330, 600, 'var(--cy2,#8f7bff)', 17, -6) + ribbon(940, -30, 480, 470, 'var(--cy1,#3ee8b0)', 21, -11) + ribbon(1240, -80, 300, 560, 'var(--cy2,#8f7bff)', 15, -3)
        + every(22, i => it(40 + (i * 179) % 1540, 20 + (i * 71) % 380, 16, 16, star4(7, '#e8f7ff'), `sbTwinkle ${2 + (i % 6) * .8}s ease-in-out ${-i * .5}s infinite`));
    },
    aero(light){
      const ray = (x, w, d, delay) => box(x, -120, w, 1100, `background:linear-gradient(180deg,rgba(255,255,255,${light ? .55 : .22}),transparent 80%);filter:blur(14px);transform-origin:50% 0;animation:sbRay ${d}s ease-in-out ${delay}s infinite alternate`);
      return ray(220, 90, 11, 0) + ray(520, 150, 15, -7) + ray(900, 70, 9, -3) + ray(1210, 130, 18, -12)
        + every(9, i => glow(80 + (i * 187) % 1440, 120 + (i * 131) % 640, 20 + (i * 13) % 34, '#ffffff', `sbBob ${7 + i % 5}s ease-in-out ${-i * 1.1}s infinite`, .5));
    }
  };
  let scene = null, sceneKey = '';
  const fitScene = () => { if(scene) scene.style.setProperty('--sbs', Math.max(scene.clientWidth / 1600, scene.clientHeight / 900)); };
  function backdrop(){
    const k = root.dataset.style, light = root.dataset.theme !== 'dark', tint = chosen();
    const want = !!SCENE[k] && moveOn() && (k === 'aero' ? styleBgOn('aero') : read(KEY)[k] === true);
    const key = want ? [k, light, tint].join('|') : ''; if(key === sceneKey) return; sceneKey = key;
    if(!want){ if(scene){ scene.remove(); scene = null; } return; }
    if(!scene){ scene = document.createElement('div'); scene.id = 'styleBg'; scene.setAttribute('aria-hidden', 'true'); document.body.prepend(scene); }
    let html = SCENE[k](light);
    if(ART[k] && !ART[k].own2) html = html.replace(/#(?:[0-9a-fA-F]{6})\b/g, painter(ART[k].base, tint, false));   // the same pull to your color as the picture
    scene.innerHTML = `<div class="sbart">${html}</div>`;
    fitScene();
  }
  addEventListener('resize', fitScene);
  new MutationObserver(backdrop).observe(root, {attributes: true, attributeFilter: ['data-style', 'data-theme', 'style', 'class']});
  document.addEventListener('change', e => { const t = e.target; if(t.dataset && t.dataset.bgmove !== undefined){ try { localStorage.setItem(MOVEKEY, t.checked ? '1' : '0'); } catch(err){} last = ''; paint(); backdrop(); } if(t.dataset && t.dataset.stylebg !== undefined) setTimeout(backdrop, 50); });
  MM.section('style', () => !SCENE[root.dataset.style] ? '' : `      <label class="jopt"><input type="checkbox" data-bgmove${moveOn() ? ' checked' : ''}> Moving things in the background picture</label>`);

  /* Frutiger Aero has one card: with the box ticked it is the picture, without it the solid color */
  window.styleBgOn = k => { if(k === 'aero'){ const s = root.dataset.style; if(s === 'aero' || s === 'aeros') return s === 'aero'; } return read(KEY)[k] === true; };   // (a background picture is off until you switch it on)
  document.addEventListener('change', e => {
    const t = e.target, d = t.dataset || {};
    if(d.metrobg !== undefined){ try { localStorage.setItem('mm_metrobg', t.value); } catch(e){} paint(); }
    else if(d.stylebg){ const k = d.stylebg; write(KEY, {[k]: t.checked});
      if(k === 'aero' && /^aeros?$/.test(root.dataset.style)){ const s = t.checked ? 'aero' : 'aeros'; applyLook(s); call('/api/settings', {style: s}); }
      last = ''; paint(); if(typeof renderSettings === 'function') renderSettings(); }
    else if(d.sfxon !== undefined){ write(fxKey(), {on: t.checked}); paint(); }
    else if(d.sfxclick !== undefined){ write(fxKey(), {click: t.checked}); }
  });
  document.addEventListener('input', e => { const d = e.target.dataset || {}; if(d.sfxn === undefined) return; const v = $('#sfxV'); if(v) v.textContent = e.target.value; write(fxKey(), {n: +e.target.value}); paint(); });
  MM.section('style', () => { const k = root.dataset.style, h = HEAVY[k]; if(!h) return ''; const on = heavyOn(k);
    return `      <div class="lbl" style="margin-top:12px">Heavy mode</div>
      <label class="jopt"><input type="checkbox" data-heavy${on ? ' checked' : ''}> Heavy mode: ${h.what}</label>
      <p class="hint">Heavy mode moves all the time and is hard work for the computer. On a weak computer or on battery switch parts off, choose the lighter drawing, or leave it off.</p>`
      + (!on ? '' : h.parts.map(([p, n]) => `      <label class="jopt"><input type="checkbox" data-hpart="${p}"${part(p) ? ' checked' : ''}> ${n}</label>`).join('\n')
      + `\n      <div class="vrow"><span>Background darkness</span><input type="range" min="0" max="90" step="2" value="${Math.round(dimNow() * 100)}" data-hdim aria-label="Background darkness"></div>
      <div class="vrow"><span>Sharpness</span><select data-water>${[['', 'Full (sharp)'], ['light', 'Lighter (softer, less work)']].map(([v, n]) => `<option value="${v}"${(liqFine() ? '' : 'light') === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>`
      + (ART[k] ? '' : `\n      <div class="vrow"><span>Liveliness</span><input type="range" min="2" max="24" step="1" value="${fxCfg().n}" data-sfxn><b id="sfxV" style="min-width:48px;text-align:right">${fxCfg().n}</b></div>`)); });
  document.addEventListener('change', e => { const d = e.target.dataset || {}, redo = () => { last = ''; paint(); if(typeof renderSettings === 'function') renderSettings(); };
    if(d.heavy !== undefined){ heavySave({on: e.target.checked}); redo(); }
    else if(d.hpart){ heavySave({p: {...((heavyRead()[hkey(root.dataset.style)] || {}).p || {}), [d.hpart]: e.target.checked}}); redo(); } });
  document.addEventListener('input', e => { if(!e.target.dataset || e.target.dataset.hdim === undefined) return; heavySave({dim: +e.target.value}); });
  MM.section('style', () => !ART[root.dataset.style] ? '' : `      <div class="lbl" style="margin-top:12px">Style effects</div>
      ${heavyOn() ? '' : `<label class="jopt"><input type="checkbox" data-sfxon${fxCfg().on ? ' checked' : ''}> ${own() ? own().label : 'Living circuit: pulses of light over the app (a click sends a burst)'}</label>`}
      <label class="jopt"><input type="checkbox" data-sfxclick${fxCfg().click ? ' checked' : ''}> A click anywhere answers with an effect</label>
      <div class="vrow"><span>${own() ? own().many : 'Pulses'}</span><input type="range" min="2" max="${own() ? own().max : 40}" step="1" value="${fxCfg().n}" data-sfxn><b id="sfxV" style="min-width:48px;text-align:right">${fxCfg().n}</b></div>
${root.dataset.style === 'metro' ? `      <div class="vrow"><span>Wallpaper</span><select data-metrobg>${[['', 'Drawn from your color'], ['boombox', 'Boombox (by NezukoRempaDeviart07)'], ['rings', 'Rings and stars (by selene switchblade)']].map(([v, n]) => `<option value="${v}"${metroBg() === v ? ' selected' : ''}>${n}</option>`).join('')}</select></div>\n` : ''}      <p class="hint">The background picture and the effects take the color you choose in Color Studio.</p>`);
  document.addEventListener('change', e => { if(!e.target.dataset || e.target.dataset.water === undefined) return; try { localStorage.setItem('mm_water', e.target.value); } catch(err){} });
  let had = root.dataset.style;
  new MutationObserver(() => { const k = root.dataset.style; if(k === had) return; had = k; if(!heavyOn(k)) return;
    setTimeout(() => { toast('Heavy mode is on: it is hard work for the computer. Its switches are behind the gear of the style.'); clearTimeout(toastTimer); toastTimer = setTimeout(() => $('#toast').classList.remove('show'), 8000); }, 350); }).observe(root, {attributes: true, attributeFilter: ['data-style']});
  /* ---- Cassette Futurism: when a song starts, a cassette with its name flies in above the player and slides into a slot ---- */
  const CASSK = 'mm_cass', cassOn = () => { try { return localStorage.getItem(CASSK) !== '0'; } catch(e){ return true; } };
  let cassEl = null;
  function cassette(t){
    if(root.dataset.style !== 'deck' || !cassOn() || !t || document.hidden || ['calm', 'mnone', 'mpause', 'lite', 'mini', 'splitting'].some(n => root.classList.contains(n))) return;
    const pl = document.querySelector('.player'); if(!pl || !pl.animate) return;
    const r = pl.getBoundingClientRect(), z = parseFloat(root.style.zoom) || 1; if(r.width < 260) return;
    if(cassEl){ cassEl.remove(); cassEl = null; }
    const w = document.createElement('div'); w.id = 'cassFly'; cassEl = w;
    w.style.cssText = `left:${(r.left + r.width / 2 - 125) / z}px;top:${(r.top + 12) / z - 430}px;width:250px;height:430px`;
    w.innerHTML = `<div class="cas"><div class="cl"><b>${esc(t.title || '')}</b><span>${esc((typeof artistName === 'function' ? artistName(t) : t.channel) || '')}</span></div><div class="cw"><i></i><i></i></div><div class="cb"></div></div><div class="cslot"></div>`;
    document.body.appendChild(w);
    const cas = w.querySelector('.cas'), slot = w.querySelector('.cslot');
    slot.animate([{opacity: 0}, {opacity: 1, offset: .3}, {opacity: 1, offset: .86}, {opacity: .0}], {duration: 2000});
    const a = cas.animate([
      {transform: 'translate(-40px,-330px) rotate(-18deg) scale(1.25)', opacity: 0, offset: 0},
      {transform: 'translate(0,-118px) rotate(3deg) scale(1.04)', opacity: 1, offset: .36, easing: 'cubic-bezier(.2,.9,.3,1)'},
      {transform: 'translate(0,-100px) rotate(-1deg) scale(1)', offset: .52},
      {transform: 'translate(0,-100px) rotate(0)', offset: .6, easing: 'cubic-bezier(.55,0,.75,.55)'},
      {transform: 'translate(0,156px) rotate(0)', opacity: 1, offset: 1}], {duration: 2000});
    a.onfinish = () => { if(cassEl === w){ w.remove(); cassEl = null; } pl.animate([{filter: 'brightness(1.3)'}, {filter: 'none'}], {duration: 500, easing: 'ease-out'}); };
  }
  MM.on('trackstart', cassette);
  MM.section('style', () => root.dataset.style !== 'deck' ? '' : `      <div class="lbl" style="margin-top:12px">Cassette</div>
      <label class="jopt"><input type="checkbox" data-cass${cassOn() ? ' checked' : ''}> A cassette with the song's name flies in above the player and slides into it when a song starts</label>`);
  document.addEventListener('change', e => { if(e.target.dataset && e.target.dataset.cass !== undefined){ try { localStorage.setItem(CASSK, e.target.checked ? '1' : '0'); } catch(err){} } });
  const WET = 'button,.row,.tile,.rcard,.gtile,.rplates>*,.rchips>*,.pv,.dpack,label.jopt,select,input[type=text],input[type=search],.statusbar span,.ticker,.banner95,.player .cover,.dhead';
  addEventListener('pointerdown', e => {   // whatever you touch answers with a ring in the water
    if(root.dataset.style !== 'liquid' || ['nopress', 'calm', 'mnone', 'lite'].some(n => root.classList.contains(n)) || !e.target.closest) return;
    if(part('stone')) stones.drop(e.clientX, e.clientY, Math.min(innerWidth, innerHeight) * .085, .34);
    if(!part('splash')) return;
    const el = e.target.closest(WET); if(!el) return;
    const r = el.getBoundingClientRect(); if(r.width < 8 || r.height < 8) return;
    const z = parseFloat(root.style.zoom) || 1, box = document.createElement('div'); box.className = 'liqRip';
    box.style.cssText = `left:${r.left / z}px;top:${r.top / z}px;width:${r.width / z}px;height:${r.height / z}px`;
    box.style.setProperty('border-radius', getComputedStyle(el).borderRadius, 'important');
    box.innerHTML = '<i></i><i></i>'; box.querySelectorAll('i').forEach(i => { i.style.left = (e.clientX - r.left) / z + 'px'; i.style.top = (e.clientY - r.top) / z + 'px'; i.style.setProperty('--k', Math.max(3, Math.min(6, Math.max(r.width, r.height) / z / 26))); });
    document.body.appendChild(box); setTimeout(() => box.remove(), 900);
  }, {capture: true, passive: true});
  const stones = (() => {
    let cv2 = null, g2 = null, list = [], raf = 0;
    function draw(){
      const now = performance.now(), dpr = Math.min(1.5, window.devicePixelRatio || 1), w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
      if(cv2.width !== w || cv2.height !== h){ cv2.width = w; cv2.height = h; }
      g2.setTransform(1, 0, 0, 1, 0, 0); g2.clearRect(0, 0, w, h); g2.setTransform(dpr, 0, 0, dpr, 0, 0);
      list = list.filter(s => now - s.at < 1900);
      const cr = cv2.getBoundingClientRect(), fx_ = cr.width ? innerWidth / cr.width : 1, fy_ = cr.height ? innerHeight / cr.height : 1;   // (right with any screen fit)
      for(const s of list){ const age = (now - s.at) / 1000, sx = (s.x - cr.left) * fx_, sy = (s.y - cr.top) * fy_, u = Math.max(.35, Math.min(1.4, s.R / 220));
        const ring = (r, dy, wide, color) => { if(r < 1) return; g2.lineWidth = wide; g2.strokeStyle = color; g2.beginPath(); g2.ellipse(sx, sy + dy, r, r * .82, 0, 0, 7); g2.stroke(); };
        for(let k = 0; k < 2; k++){ const q = (age - k * .17) / 1.1; if(q <= 0 || q >= 1) continue;
          const r = s.R * (1 - Math.pow(1 - q, 2.1)), a = Math.pow(1 - q, 1.25) * (1 - k * .22) * s.pow, thick = ((1 - q) * 5 + 1.5) * u;
          ring(r + thick * .7, 3, thick * 1.6, `rgba(0,12,26,${(.17 * a).toFixed(3)})`);   // the soft shadow under the wave
          ring(r + thick * .6, 2.5, thick, `rgba(0,16,32,${(.52 * a).toFixed(3)})`);      // its dark side
          ring(r - thick * .35, -1.2, thick * .72, `rgba(196,240,255,${(.5 * a).toFixed(3)})`);   // the water standing up
          ring(r - thick * .5, -2, 1.4, `rgba(255,255,255,${(.95 * a).toFixed(3)})`); }   // and the light on its crest
        if(age < .3){ const a = (1 - age / .3) * s.pow; g2.fillStyle = `rgba(230,250,255,${(.7 * a).toFixed(3)})`; g2.beginPath(); g2.ellipse(sx, sy, (4 + age * 30) * u, (4 + age * 30) * .8 * u, 0, 0, 7); g2.fill(); } }
      if(list.length) raf = requestAnimationFrame(draw); else { raf = 0; cv2.remove(); cv2 = null; }
    }
    return {drop(x, y, R, pow){
      if(!cv2){ cv2 = document.createElement('canvas'); cv2.id = 'liqStones'; g2 = cv2.getContext('2d'); document.body.appendChild(cv2); }
      list.push({x, y, R, pow, at: performance.now()}); if(list.length > 6) list.shift(); if(!raf) raf = requestAnimationFrame(draw); }};
  })();
  /* under the mouse: in Liquid a thing bends like water (its picture is pushed about by moving noise and settles), in
     Frutiger Metro it springs like a sticker */
  const wet = (() => {
    let turb = null, disp = null, cur = null, amp = 0, goal = 0, raf = 0, keep = null;
    function build(){
      const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.id = 'liqSvg'; s.setAttribute('width', '0'); s.setAttribute('height', '0'); s.style.cssText = 'position:fixed;left:0;top:0;pointer-events:none';
      s.innerHTML = '<filter id="liqWarp" x="-12%" y="-35%" width="124%" height="170%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="0.012 0.04" numOctaves="1" seed="4" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="0" xChannelSelector="R" yChannelSelector="G"/></filter>';
      document.body.appendChild(s); turb = s.querySelector('feTurbulence'); disp = s.querySelector('feDisplacementMap');
    }
    function drop(){ if(cur){ cur.style.removeProperty('filter'); if(keep && keep[0]) cur.style.setProperty('filter', keep[0], keep[1]); } cur = null; cancelAnimationFrame(raf); raf = 0; }
    function tick(){
      if(!cur || !cur.isConnected || root.dataset.style !== 'liquid') return drop();
      amp += (goal - amp) * (goal ? .07 : .13);
      if(!goal && amp < .5) return drop();
      const s = performance.now() / 1000;
      turb.setAttribute('baseFrequency', (.012 + .004 * Math.sin(s * 2.9)).toFixed(4) + ' ' + (.042 + .016 * Math.sin(s * 2.1 + 1)).toFixed(4));
      disp.setAttribute('scale', (amp * (1 + .18 * Math.sin(s * 7))).toFixed(2));
      raf = requestAnimationFrame(tick);
    }
    return {
      on(el, r){ if(el === cur){ goal = Math.max(goal, 5); return; } drop(); if(!turb) build(); cur = el; keep = [el.style.getPropertyValue('filter'), el.style.getPropertyPriority('filter')];
        const small = Math.min(r.width, r.height) < 46; amp = small ? 13 : 22; goal = small ? 3.5 : 6; el.style.setProperty('filter', 'url(#liqWarp)', 'important'); tick(); },
      off(){ goal = 0; },
      now: () => cur
    };
  })();
  let under = null;
  addEventListener('pointerover', e => {
    const k = root.dataset.style; if((k !== 'liquid' && k !== 'metro') || e.pointerType === 'touch' || !e.target.closest) return;
    const el = ['nopress', 'calm', 'mnone', 'mpause', 'lite'].some(n => root.classList.contains(n)) ? null : e.target.closest(WET);
    if(el === under) return; under = el;
    if(!el){ wet.off(); return; }
    if(k === 'liquid' && part('hover')){ const q = el.getBoundingClientRect(); if(q.width >= 10) stones.drop(e.clientX, e.clientY, Math.min(innerWidth, innerHeight) * .07, .32); }
    const r = el.getBoundingClientRect(); if(r.width < 10 || r.height < 10 || r.width * r.height > 230000 || el.matches('input,select')){ wet.off(); return; }
    if(k === 'liquid'){ if(part('bend')) wet.on(el, r); }
    else if(el.animate && part('spring')){ const tilt = r.width > 260 ? .35 : r.width > 110 ? 1.6 : 6, up = r.width > 260 ? .012 : .07, side = Math.random() < .5 ? -1 : 1;
      el.animate([{scale: '1', rotate: '0deg'}, {scale: `${1 + up} ${1 - up * .8}`, rotate: tilt * side + 'deg', offset: .25}, {scale: `${1 - up * .35} ${1 + up}`, rotate: -tilt * .6 * side + 'deg', offset: .5}, {scale: `${1 + up * .3}`, rotate: tilt * .25 * side + 'deg', offset: .75}, {scale: '1', rotate: '0deg'}], {duration: 520, easing: 'ease-out', composite: 'add'}); }
  }, {passive: true});
  document.documentElement.addEventListener('pointerleave', () => { under = null; wet.off(); });
  paint();
  setTimeout(backdrop, 0);
})();

/* Frutiger Aero: living bubbles that rise, sway and wobble over the whole app (Settings > Appearance: on/off and how many) */
(() => {
  const KEY = 'mm_bubbles', root = document.documentElement;
  const cfg = () => { let c = {}; try { c = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch(e){} return {on: c.on !== false, n: Math.max(3, Math.min(60, +c.n || 10))}; };
  const save = c => { try { localStorage.setItem(KEY, JSON.stringify({...cfg(), ...c})); } catch(e){} paint(); };
  let box = null;
  function build(n){
    box.innerHTML = '';
    for(let k = 0; k < n; k++){
      const s = Math.round(16 + Math.pow(Math.random(), 2.2) * 110), dur = (16 + Math.random() * 26 + s / 8).toFixed(1);
      const b = document.createElement('div'); b.className = 'bb';
      b.style.cssText = `width:${s}px;height:${s}px;left:${(Math.random() * 96).toFixed(1)}%;--dx:${Math.round(-90 + Math.random() * 180)}px;opacity:${(0.55 + Math.random() * .4).toFixed(2)};animation:bbRise ${dur}s linear ${(-Math.random() * dur).toFixed(1)}s infinite`;
      const i = document.createElement('i'); i.style.setProperty('--wob', (3 + Math.random() * 5).toFixed(1) + 's'); i.style.animationDelay = (-Math.random() * 5).toFixed(1) + 's';
      b.appendChild(i); box.appendChild(b);
    }
  }
  function paint(){
    const c = cfg(), want = (root.dataset.style === 'aero' || root.dataset.style === 'aeros') && c.on && !root.classList.contains('heavylive');   // (the living sky has bubbles of its own)
    if(!want){ if(box){ box.remove(); box = null; } return; }
    if(!box){ box = document.createElement('div'); box.id = 'aeroBubbles'; document.body.appendChild(box); }
    if(box.childElementCount !== c.n) build(c.n);
  }
  new MutationObserver(paint).observe(root, {attributes: true, attributeFilter: ['data-style', 'class']});
  paint();
  MM.section('style', () => !/^aeros?$/.test(root.dataset.style) ? '' : `      <div class="lbl" style="margin-top:12px">Floating bubbles</div>
      <label class="jopt"><input type="checkbox" data-bbon${cfg().on ? ' checked' : ''}> Floating bubbles over the whole app (Frutiger Aero)</label>
      <div class="vrow"><span>How many</span><input type="range" min="3" max="60" step="1" value="${cfg().n}" data-bbn><b id="bbV" style="min-width:48px;text-align:right">${cfg().n}</b></div>`);
  document.addEventListener('change', e => { if(e.target.hasAttribute && e.target.hasAttribute('data-bbon')) save({on: e.target.checked}); });
  document.addEventListener('input', e => { if(e.target.hasAttribute && e.target.hasAttribute('data-bbn')){ const v = $('#bbV'); if(v) v.textContent = e.target.value; save({n: +e.target.value}); } });
})();

/* Frutiger Aero (solid color): it is recolored with Color Studio (Color mode and the color presets), nothing else.
   The desktop color is the flat background; the title color (or the desktop color) tints all the glass, buttons and the player. */
(() => {
  const root = document.documentElement, HEX = /^#[0-9a-f]{6}$/i;
  const DEF = () => root.dataset.style === 'cyber' ? '#9d2ae8' : '#2f8fe8';
  const hsl = hex => { const r = parseInt(hex.substr(1, 2), 16) / 255, g = parseInt(hex.substr(3, 2), 16) / 255, b = parseInt(hex.substr(5, 2), 16) / 255, mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, l = (mx + mn) / 2;
    let h = 0; if(d){ h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h *= 60; if(h < 0) h += 360; }
    return {h, s: d ? d / (1 - Math.abs(2 * l - 1)) : 0, l}; };
  const cc = k => { const v = (root.style.getPropertyValue('--cc-' + k) || '').trim(); return HEX.test(v) ? v : ''; };
  let last = '';
  const paint = () => {
    const desk = cc('desk'), tint = cc('title') || desk || DEF(), bg = desk || DEF(), key = bg + '|' + tint;
    if(key === last) return; last = key;
    const k = hsl(tint);
    root.style.setProperty('--aeros-bg', bg); root.style.setProperty('--aeros-h', Math.round(k.h)); root.style.setProperty('--aeros-sk', Math.max(0, Math.min(1.35, k.s / 0.78)).toFixed(2));
  };
  paint();
  new MutationObserver(paint).observe(root, {attributes: true, attributeFilter: ['style', 'class', 'data-style']});
  MM.section('style', () => root.dataset.style !== 'aeros' ? '' : `      <div class="lbl" style="margin-top:12px">Frutiger Aero color</div>
      <p class="hint">Recolor this style with Color mode (click any part of the app and color it) or with a color preset. The desktop color becomes the flat background, and the title color tints the glass, the buttons and the player.</p>`);
})();

/* One-click looks: a style, a brightness and a matching set of colors together (Settings > Appearance > Looks). The colors need the Color Studio add-on. */
(() => {
  const PACKS = [
    {n:'Ocean glass', s:'aero', m:'light', h:.58, sat:.75},
    {n:'Night lagoon', s:'aero', m:'dark', h:.5, sat:.65},
    {n:'Mint soda', s:'aeros', m:'light', h:.4, sat:.7},
    {n:'Sunset', s:'aeros', m:'dark', h:.04, sat:.75},
    {n:'Grape', s:'aero', m:'light', h:.76, sat:.65},
    {n:'Neon night', s:'cyber', m:'dark'},
    {n:'Mission console', s:'deck', m:'dark'},
    {n:'Beige lab', s:'deck', m:'light'},
    {n:'Boombox flyer', s:'metro', m:'light'},
    {n:'Rings at night', s:'metro', m:'dark'},
    {n:'Blood chrome', s:'forge', m:'dark'},
    {n:'Cold steel', s:'forge', m:'light'},
    {n:'Polar night', s:'aurora', m:'dark'},
    {n:'Modern at night', s:'liner', m:'dark'},
    {n:'Frosted day', s:'liner', m:'light'},
    {n:'Paper', s:'minimal', m:'light'},
    {n:'Windows 7', s:'win7', m:'light'},
    {n:'Deep water', s:'liquid', m:'dark'},
    {n:'Shallow pool', s:'liquid', m:'light'},
    {n:'Solar morning', s:'solar', m:'light'},
    {n:'Glow garden', s:'solar', m:'dark'}
  ];
  const cols = p => p.h != null && typeof scheme === 'function' ? scheme(p.h, p.sat, p.m === 'dark') : {};
  MM.section('lookpresets', () => {
    return '';   // (owner: the one-click looks are gone; colours come from the colour wheel)
    const list = PACKS.filter(p => STYLES.some(s => s.k === p.s));
    return `      <div class="lbl" style="margin-top:12px">Looks (one click)</div>
      <p class="hint">A style, a brightness and matching colors together. Go back with Restore at the bottom of this page, or with Recent colors.</p>
      <div class="opts">${list.map(p => { const c = cols(p); return `<button class="pill sm" data-lookpack="${PACKS.indexOf(p)}">${c.title ? `<i style="display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px;background:${esc(c.title)};box-shadow:0 0 0 1px rgba(0,0,0,.35)"></i>` : ''}${p.n}</button>`; }).join('')}</div>`;
  });
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-lookpack]'); if(!b) return;
    const p = PACKS[+b.dataset.lookpack]; if(!p) return;
    try { localStorage.removeItem('mm_cc_modes'); } catch(err){}
    applyLook(p.s, p.m); call('/api/settings', {style: p.s, theme: p.m});
    if(typeof applyColors === 'function'){ if(typeof ccWholeSet === 'function') ccWholeSet(false); colors = cols(p); applyColors(); saveColors(); if(typeof renderCcBar === 'function') renderCcBar(); }
    renderSettings(); toast('Look: ' + p.n);
  });
})();

/* Modern, Y2K Chrome and MsCH Signature are gone: whoever had one of them gets a style that is still here */
(() => {
  const root = document.documentElement;
  const move = () => { const s = root.dataset.style || '', to = /^(modern|y2k)$/.test(s) ? 'aero' : s === 'lounge' ? 'forge' : s === 'bite' ? 'aurora' : ''; if(!to) return; applyLook(to); if(typeof newStylesSync === 'function') newStylesSync(); call('/api/settings', {style: to}); };
  new MutationObserver(move).observe(root, {attributes: true, attributeFilter: ['data-style']});
  move();
})();
/* Metalheart: the Bevel & Emboss of every block, with the same knobs as in Photoshop (Settings > Appearance) */
(() => {
  const KEY = 'mm_bevel', root = document.documentElement;
  const DEF = {depth: 7, size: 3, soft: 3, angle: 120, hi: 36, sh: 72, gloss: 12, grain: 30, round: 4, glow: 35};
  const ROWS = [['depth', 'Depth', 0, 22, ' px'], ['size', 'Size', 1, 9, ' px'], ['soft', 'Soften', 0, 14, ' px'], ['angle', 'Light angle', 0, 360, '°'], ['hi', 'Highlight', 0, 100, '%'],
    ['sh', 'Shadow', 0, 100, '%'], ['gloss', 'Gloss', 0, 70, '%'], ['grain', 'Brushed metal', 0, 100, '%'], ['round', 'Corners', 0, 18, ' px'], ['glow', 'Glow of your colour', 0, 100, '%']];
  const SETS = {Menacing: {depth: 12, size: 4, soft: 2, angle: 120, hi: 32, sh: 95, gloss: 7, grain: 60, round: 0, glow: 55}, Chrome: {depth: 8, size: 5, soft: 5, angle: 100, hi: 66, sh: 70, gloss: 40, grain: 18, round: 8, glow: 25},
    Soft: {depth: 6, size: 4, soft: 10, angle: 130, hi: 35, sh: 50, gloss: 14, grain: 8, round: 14, glow: 20}, Flat: {depth: 2, size: 1, soft: 0, angle: 90, hi: 25, sh: 40, gloss: 0, grain: 0, round: 2, glow: 0}};
  const cfg = () => { try { return {...DEF, ...JSON.parse(localStorage.getItem(KEY) || '{}')}; } catch(e){ return {...DEF}; } };
  let grainAt = -1;
  function put(){
    const c = cfg(), a = c.angle * Math.PI / 180, x = -Math.cos(a) * c.size, y = Math.sin(a) * c.size, v = (k, val) => root.style.setProperty(k, val);
    v('--bx', x.toFixed(2) + 'px'); v('--by', y.toFixed(2) + 'px'); v('--bs', c.soft + 'px'); v('--bd', c.depth + 'px'); v('--bhi', (c.hi / 100).toFixed(2)); v('--bsh', (c.sh / 100).toFixed(2));
    v('--bgl', (c.gloss / 100).toFixed(2)); v('--brd', c.round + 'px'); v('--bglow', c.glow + '%'); v('--bang', (450 - c.angle) % 360 + 'deg');
    if(grainAt !== c.grain){ grainAt = c.grain;
      v('--bgrain', `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><filter id='n' x='0' y='0'><feTurbulence type='fractalNoise' baseFrequency='.006 .75' numOctaves='3' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 1.9 0 0 0 -.62'/><feComponentTransfer><feFuncR type='linear' slope='1.5' intercept='-.25'/><feFuncG type='linear' slope='1.5' intercept='-.25'/><feFuncB type='linear' slope='1.5' intercept='-.25'/><feFuncA type='linear' slope='${(c.grain / 250).toFixed(3)}'/></feComponentTransfer></filter><rect width='320' height='320' filter='url(#n)'/></svg>`)}")`); }
  }
  const set = o => { try { localStorage.setItem(KEY, JSON.stringify({...cfg(), ...o})); } catch(e){} put(); };
  put();
  MM.section('style', () => root.dataset.style !== 'forge' ? '' : `      <div class="lbl" style="margin-top:12px">Bevel &amp; Emboss (Metalheart)</div>
      <div class="opts">${Object.keys(SETS).map(n => `<button class="pill sm" data-bevset="${n}">${n}</button>`).join('')}<button class="pill sm" data-bevset="">Default</button></div>
      ${ROWS.map(([k, n, lo, hi, u]) => `<div class="vrow"><span>${n}</span><input type="range" min="${lo}" max="${hi}" value="${cfg()[k]}" data-bev="${k}" data-u="${u}"><b style="min-width:52px;text-align:right">${cfg()[k]}${u}</b></div>`).join('')}
      <p class="hint">Every window, button, list and song is lit from the light angle. The metal takes your window colour and the glow your title colour (Color mode).</p>`);
  document.addEventListener('input', e => { const t = e.target, k = t.dataset && t.dataset.bev; if(!k) return; set({[k]: +t.value}); t.nextElementSibling.textContent = t.value + t.dataset.u; });
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-bevset]'); if(!b) return; set(SETS[b.dataset.bevset] || DEF); if(typeof renderSettings === 'function') renderSettings(); });
})();
