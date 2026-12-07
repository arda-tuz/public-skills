// What the page draws for the viewer. Events sent by a driver do not move the pointer of a display, so the
// page draws one where the mouse events land. The same file is loaded into the running application and into
// the slide stage.
//
// guided style: an enlarged arrow on a soft disc, a ring where a button goes down, and the marks.
// plain style:  the pointer of an ordinary desktop and nothing else: an arrow, a hand over what can be
//               clicked, a text bar in a field. No disc, no ring, no marks.
(() => {
  if (window.__videoOverlay) return;
  const PLAIN = window.__videoStyle === 'plain';
  const SIZE = window.__videoPointer || 1;     // plain style: 1 is the pointer of a desktop at the size of the video
  const PID = 'video-pointer', MID = 'video-marks';
  const MARK = '#E95710';
  const NS = 'http://www.w3.org/2000/svg';
  const ARROW = 'M2 2 L2 23.5 L7.4 18.6 L11 27 L14.4 25.5 L10.9 17.3 L18.2 17.3 Z';

  const place = (x, y) => {
    const el = document.getElementById(PID);
    if (el) el.style.transform = `translate(${x}px, ${y}px)`;
    try { sessionStorage.setItem(PID, JSON.stringify([x, y])); } catch { /* not needed */ }
  };
  // The three shapes of the plain pointer, each with its hot spot on the place of the mouse.
  const shapes = () => {
    const k = SIZE;
    const shadow = 'filter:drop-shadow(0 1px 1.2px rgba(0,0,0,.38))';
    return (
      `<svg data-kind="arrow" width="${22 * k}" height="${30 * k}" viewBox="0 0 22 30" style="position:absolute;left:${-2 * k}px;top:${-2 * k}px;${shadow}">` +
      `<path d="${ARROW}" fill="#0b0b0b" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>` +
      `<svg data-kind="hand" width="${24 * k}" height="${24 * k}" viewBox="0 0 24 24" style="position:absolute;left:${-8 * k}px;top:${-2.4 * k}px;display:none;${shadow}">` +
      '<path d="M6 14V4a2 2 0 0 1 4 0v5a2 2 0 0 1 4 0v1a2 2 0 0 1 4 0v1a2 2 0 0 1 4 0v3a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82Z" fill="#fff" stroke="#0b0b0b" stroke-width="1.25" stroke-linejoin="round"/>' +
      '<path d="M10 9v4.2M14 10v3.2M18 11v2.2" fill="none" stroke="#0b0b0b" stroke-width="1.1" stroke-linecap="round"/></svg>' +
      `<svg data-kind="ibeam" width="${12 * k}" height="${24 * k}" viewBox="0 0 12 24" style="position:absolute;left:${-6 * k}px;top:${-12 * k}px;display:none">` +
      '<path d="M2.5 2.5Q6 2.5 6 5.5V18.5Q6 21.5 2.5 21.5M9.5 2.5Q6 2.5 6 5.5M6 18.5Q6 21.5 9.5 21.5" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>' +
      '<path d="M2.5 2.5Q6 2.5 6 5.5V18.5Q6 21.5 2.5 21.5M9.5 2.5Q6 2.5 6 5.5M6 18.5Q6 21.5 9.5 21.5" fill="none" stroke="#0b0b0b" stroke-width="1.4" stroke-linecap="round"/></svg>');
  };
  const pointer = () => {
    if (document.getElementById(PID) || !document.documentElement) return;
    const el = document.createElement('div');
    el.id = PID;
    el.setAttribute('aria-hidden', 'true');
    el.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;z-index:2147483647;pointer-events:none;transform:translate(-300px,-300px)';
    el.innerHTML = PLAIN ? shapes() :
      '<i style="position:absolute;left:-25px;top:-25px;width:50px;height:50px;border-radius:50%;background:rgba(255,190,25,.36);box-shadow:0 0 0 1.5px rgba(214,140,0,.28)"></i>' +
      '<b style="position:absolute;left:-27px;top:-27px;width:54px;height:54px;border-radius:50%;box-sizing:border-box;border:3px solid ' + MARK + ';opacity:0"></b>' +
      '<svg width="33" height="45" viewBox="0 0 22 30" style="position:absolute;left:-3px;top:-3px;filter:drop-shadow(0 1.5px 2px rgba(0,0,0,.4))">' +
      '<path d="' + ARROW + '" fill="#14142b" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(el);
    try { const p = JSON.parse(sessionStorage.getItem(PID) || 'null'); if (p) { place(p[0], p[1]); at = p; } } catch { /* first page */ }
  };

  // Which shape a desktop would show here: the page says it with its `cursor` style.
  let at = null;
  const FIELD = 'input:not([type=button]):not([type=submit]):not([type=reset]):not([type=checkbox]):not([type=radio]):not([type=file]):not([type=range]):not([type=color]),textarea,[contenteditable=""],[contenteditable="true"]';
  const shape = () => {
    const el = document.getElementById(PID);
    if (!PLAIN || !el || !at) return;
    const under = document.elementFromPoint(at[0], at[1]);
    const style = under ? getComputedStyle(under).cursor : 'auto';
    const kind = style === 'pointer' ? 'hand' : style === 'text' || (style === 'auto' && under && under.closest(FIELD)) ? 'ibeam' : 'arrow';
    for (const s of el.children) s.style.display = s.dataset.kind === kind ? '' : 'none';
  };
  window.addEventListener('mousemove', (e) => { pointer(); place(e.clientX, e.clientY); at = [e.clientX, e.clientY]; shape(); }, true);
  // The page can change under a pointer that lies still.
  if (PLAIN) setInterval(shape, 150);
  if (!PLAIN) window.addEventListener('mousedown', () => {
    const ring = document.querySelector(`#${PID} b`);
    if (ring) ring.animate([{ opacity: 0.95, transform: 'scale(.35)' }, { opacity: 0, transform: 'scale(1.3)' }], { duration: 460, easing: 'ease-out' });
  }, true);

  // The marks: a frame drawn around what is being talked about. Positions are document coordinates, so a mark
  // moves with the page when it is scrolled.
  const layer = () => {
    let el = document.getElementById(MID);
    if (!el) {
      el = document.createElement('div');
      el.id = MID;
      el.setAttribute('aria-hidden', 'true');
      el.style.cssText = 'position:absolute;left:0;top:0;width:0;height:0;z-index:2147483646;pointer-events:none';
      document.documentElement.appendChild(el);
    }
    return el;
  };
  const fade = (el) => {
    if (el.dataset.gone) return;
    el.dataset.gone = '1';
    el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 380, easing: 'ease-in', fill: 'forwards' }).onfinish = () => el.remove();
  };
  const mark = ({ x, y, w, h, hold = 3200 }) => {
    if (PLAIN) return null;
    const box = document.createElement('div');
    box.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px`;
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('width', w); svg.setAttribute('height', h);
    svg.style.cssText = 'position:absolute;left:0;top:0;overflow:visible';
    const r = Math.min(10, h / 2 - 1.5, w / 2 - 1.5);
    const frame = document.createElementNS(NS, 'rect');
    for (const [k, v] of Object.entries({ x: 1.5, y: 1.5, width: w - 3, height: h - 3, rx: r, ry: r, fill: MARK, 'fill-opacity': 0.075, stroke: MARK, 'stroke-width': 3, 'stroke-linecap': 'round', pathLength: 1, 'stroke-dasharray': 1 })) frame.setAttribute(k, v);
    svg.appendChild(frame); box.appendChild(svg); layer().appendChild(box);
    frame.animate([{ strokeDashoffset: 1, fillOpacity: 0 }, { strokeDashoffset: 0, fillOpacity: 0.075 }], { duration: 340, easing: 'cubic-bezier(.3,.1,.2,1)', fill: 'both' });
    setTimeout(() => fade(box), hold);
    return box;
  };
  const clear = () => { const el = document.getElementById(MID); if (el) [...el.children].forEach(fade); };
  // A page of the application that changes its address shows something else: marks of the old view go.
  for (const k of ['pushState', 'replaceState']) { const f = history[k]; history[k] = function (...a) { clear(); return f.apply(this, a); }; }
  window.addEventListener('popstate', clear);

  window.__videoOverlay = { mark, clear, place };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', pointer); else pointer();
})();
