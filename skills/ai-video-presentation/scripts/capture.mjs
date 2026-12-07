// Timed capture of a picture of the video: the running application or a slide of the deck, driven at the
// times of a cue file. Every painted frame is kept with its time, so the picture can be laid under the
// recorded voices.
//
//   node capture.mjs <cues.json> <out-dir> [--dry] [--only=scene,scene]
//
// A cue file (written by scenes.py) holds scenes. A scene has `pre` (steps done before the clock starts, not
// recorded), `cues` (steps with `t`, the second of the scene at which the step must land) and `end` (its
// length in seconds). The file also says how the page is shown: `style` (guided: pointer on a disc and marks;
// plain: an ordinary pointer and nothing else), `viewport` and `scale` (frames are viewport x scale pixels).
// What the application needs to be signed in comes from the environment, named in `storage`; its value is
// never written anywhere.
// With --dry a step marked `"live": true` only moves the pointer and a gate does not wait: nothing is started
// that costs money or cannot be repeated.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TOOLS = process.env.VIDEO_TOOLS || path.join(os.homedir(), '.local', 'share', 'ai-video-presentation');
let chromium;
try { ({ chromium } = await import(pathToFileURL(path.join(TOOLS, 'node_modules', 'playwright-core', 'index.mjs')).href)); } catch {
  try { ({ chromium } = await import('playwright-core')); } catch { throw new Error(`the browser driver is not installed: run setup.sh (looked in ${TOOLS}/node_modules)`); }
}
// The browser: the one named in VIDEO_CHROME, else a Chrome or Chromium of this computer.
const chrome = () => {
  if (process.env.VIDEO_CHROME) return process.env.VIDEO_CHROME;
  for (const dir of (process.env.PATH || '').split(path.delimiter)) {
    for (const name of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']) if (dir && fs.existsSync(path.join(dir, name))) return path.join(dir, name);
  }
  for (const file of ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium']) if (fs.existsSync(file)) return file;
  throw new Error('no Chrome or Chromium was found; name its program in VIDEO_CHROME');
};

const args = process.argv.slice(2);
const DRY = args.includes('--dry');
const ONLY = (args.find((a) => a.startsWith('--only=')) || '').slice(7).split(',').filter(Boolean);
const [cueFile, OUT] = args.filter((a) => !a.startsWith('--'));
if (!cueFile || !OUT) throw new Error('usage: node capture.mjs <cues.json> <out-dir> [--dry] [--only=scene,scene]');
const plan = JSON.parse(fs.readFileSync(cueFile, 'utf8'));
const scenes = plan.scenes.filter((s) => !ONLY.length || ONLY.includes(s.name));
const usesApp = scenes.some((s) => [...(s.pre || []), ...s.cues].some((c) => c.do === 'goto' && !c.url.startsWith('file:')));
const PLAIN = plan.style === 'plain';
const BASE = plan.base || '';
const [W, H] = plan.viewport || [1600, 900];
const SCALE = plan.scale || 1;
const stored = (usesApp ? plan.storage || [] : []).map((s) => {
  if (!process.env[s.env]) throw new Error(`${s.env} is not set: the application reads ${s.key} from it`);
  return { where: s.where === 'local' ? 'localStorage' : 'sessionStorage', key: s.key, value: process.env[s.env] };
});
const sleep = (ms) => new Promise((r) => setTimeout(r, Math.max(0, ms)));
// The small differences of a hand (where exactly it clicks, how long it rests before): the same in every run.
let seed = 1;
const chance = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

// A page shown larger than its own pixels (plain style: a 1600 wide page in a 1920 wide frame) needs a window
// that really has that many pixels: the frames the browser sends are those of its window, and a scale that is
// only emulated would come back at the size of the page. The scale is taken a hair under its value, because
// the browser rounds the window up and 1600 x 1.2 would become 1921 pixels.
const DENSITY = SCALE === 1 ? 1 : Math.round((SCALE - 1e-7) * 1e7) / 1e7;
const browser = await chromium.launch({ executablePath: chrome(), args: ['--no-sandbox', '--force-color-profile=srgb', '--allow-file-access-from-files',
  ...(SCALE === 1 ? [] : [`--force-device-scale-factor=${DENSITY}`])] });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: DENSITY });
const page = await ctx.newPage();
if (stored.length) await page.addInitScript((items) => { if (location.protocol.startsWith('http')) for (const s of items) window[s.where].setItem(s.key, s.value); }, stored);
// The plain pointer is a little larger than a desktop draws it, so that it is seen in a video; 21 pixels is
// the height of an ordinary arrow on a screen of the size of the frame.
await page.addInitScript(({ style, size }) => { window.__videoStyle = style; window.__videoPointer = size; }, { style: PLAIN ? 'plain' : 'guided', size: (plan.pointer || 1.6) * 21 / 25 / SCALE });
await page.addInitScript({ path: path.join(HERE, 'overlay.js') });

// Frames: the browser sends one each time the page is painted. The newest is always kept, so that a
// scene which starts on a still page has a first frame.
const cdp = await ctx.newCDPSession(page);
let newest = null;
let scene = null;
const keep = (buf, tMs) => {
  const n = scene.frames.length + 1;
  const file = `f-${String(n).padStart(6, '0')}.png`;
  scene.writes.push(fs.promises.writeFile(path.join(scene.dir, file), buf));
  scene.frames.push({ file, t: Math.round(tMs) / 1000 });
};
cdp.on('Page.screencastFrame', (f) => {
  cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  const buf = Buffer.from(f.data, 'base64');
  const at = Date.now();
  newest = buf;
  if (scene && scene.recording) keep(buf, at - scene.zero);
});
await cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1 });

let mouse = { x: W * 0.62, y: H * 0.55 };
const moveTo = async (x, y, ms) => {
  const from = { ...mouse };
  const start = Date.now();
  // A slight arc reads as a hand; a straight line reads as a machine.
  const bend = Math.min(46, Math.hypot(x - from.x, y - from.y) * 0.09) * (x >= from.x ? 1 : -1);
  // The position follows the clock, not a step count, so a slow frame cannot make the move end late.
  for (;;) {
    const k = Math.min(1, (Date.now() - start) / ms);
    // The speed of a reaching hand: it rises quickly and takes longer to settle on the target.
    const u = Math.pow(k, 0.78);
    const e = u * u * u * (10 - 15 * u + 6 * u * u);
    const arc = Math.sin(Math.PI * Math.min(1, e)) * bend;
    await page.mouse.move(from.x + (x - from.x) * e, from.y + (y - from.y) * e - arc);
    if (k >= 1) break;
    await sleep(9);
  }
  mouse = { x, y };
};
const find = (c) => {
  let loc;
  if (c.css) loc = page.locator(c.css, c.hasText ? { hasText: c.hasText } : undefined);
  else if (c.role) loc = page.getByRole(c.role, { name: c.name instanceof Object ? new RegExp(c.name.re) : c.name, exact: !(c.name instanceof Object) });
  else if (c.textRe) loc = page.getByText(new RegExp(c.textRe));
  else if (c.text) loc = page.getByText(c.text, { exact: true });
  else throw new Error('a step needs css, role, text, textRe, rect or xy: ' + JSON.stringify(c));
  if (!c.all) loc = c.nth == null ? loc.first() : loc.nth(c.nth);
  return c.ancestor ? loc.locator(`xpath=ancestor::${c.ancestor}[1]`) : loc;
};
const named = (c) => Boolean(c.css || c.role || c.text || c.textRe);
// The target of a step in window coordinates: a place given in the cue (slides) or an element of the page.
const boxOf = async (c, timeout = 8000) => {
  if (c.rect) return { x: c.rect[0], y: c.rect[1], width: c.rect[2], height: c.rect[3] };
  if (c.xy) return { x: c.xy[0], y: c.xy[1], width: 0, height: 0 };
  const loc = find(c);
  await loc.first().waitFor({ state: 'visible', timeout });
  // `tight` takes the box of the words instead of the box of their element, which often spans the page;
  // `all` joins the boxes of every match.
  const tight = c.tight ?? Boolean(c.text || c.textRe);
  const rects = await loc.evaluateAll((els, tight) => els.map((el) => {
    let b = el.getBoundingClientRect();
    if (tight) { const r = document.createRange(); r.selectNodeContents(el); const t = r.getBoundingClientRect(); if (t.width && t.height) b = t; }
    return [b.x, b.y, b.right, b.bottom];
  }).filter((b) => b[2] > b[0] && b[3] > b[1]), tight && !clickable(c));
  if (!rects.length) throw new Error('not on the page: ' + JSON.stringify(c));
  const x = Math.min(...rects.map((r) => r[0])), y = Math.min(...rects.map((r) => r[1]));
  const box = { x, y, width: Math.max(...rects.map((r) => r[2])) - x, height: Math.max(...rects.map((r) => r[3])) - y };
  if (box.y < 0 || box.y + box.height > H) throw new Error('outside the window: ' + JSON.stringify(c) + ' at y ' + Math.round(box.y));
  return box;
};
const clickable = (c) => c.do === 'click' || c.do === 'choose' || c.do === 'type';
// An element that is still sliding into place (a page that fades in, a card that opens) is not yet where it
// will be. It is measured again until two looks agree; the time for that comes out of the pointer's travel,
// never out of the moment it lands.
const same = (a, b) => ['x', 'y', 'width', 'height'].every((k) => Math.abs(a[k] - b[k]) < 0.6);
const settledBox = async (c, timeout, at) => {
  if (c.rect || c.xy) return boxOf(c);
  const until = Math.min(Date.now() + timeout + 1200, at ? at - 230 : Infinity);
  let box = null;
  for (;;) {
    let next = null;
    try { next = await boxOf(c, box ? 300 : timeout); } catch (e) {
      // Past the edge of the window for a moment is part of sliding in; anything else is a target that is not there.
      if (!box && !(String(e.message).startsWith('outside the window') && Date.now() < until)) throw e;
    }
    if (next && box && same(next, box)) return next;
    if (next) box = next;
    if (Date.now() >= until) { if (box) return box; throw new Error('never came to rest: ' + JSON.stringify(c)); }
    await sleep(80);
  }
};
const centre = (b) => ({ x: b.x + b.width / 2, y: b.y + b.height / 2 });
// Where a hand presses a button: near its middle, never exactly on it.
const pressAt = (b) => {
  const p = centre(b);
  if (!PLAIN) return p;
  return { x: p.x + (chance() - 0.5) * Math.min(18, b.width * 0.3), y: p.y + (chance() - 0.5) * Math.min(7, b.height * 0.3) };
};
// Where the tip of the pointer rests when it shows a box: beside it, not on the words.
const tipAt = (b, tip) => {
  if (tip === 'c') return centre(b);
  if (tip === 'r') return { x: b.x + b.width + 5, y: b.y + b.height * 0.55 };
  if (tip === 'br') return { x: b.x + b.width - Math.min(26, b.width * 0.2), y: b.y + b.height + 2 };
  if (tip === 't') return { x: b.x + Math.min(26, b.width * 0.2), y: b.y + 6 };
  return { x: b.x + Math.min(26, b.width * 0.2), y: b.y + b.height + 2 };   // 'bl'
};
// A move takes as long as its distance asks for, less when the next word is close.
const travel = (p, at) => {
  const want = Math.min(980, Math.max(430, Math.hypot(p.x - mouse.x, p.y - mouse.y) * 0.95));
  return Math.round(at ? Math.max(200, Math.min(want, at - Date.now() - 20)) : want);
};
const press = async () => { await page.mouse.down(); await sleep(PLAIN ? 60 + chance() * 50 : 70); await page.mouse.up(); };
const glide = async (top, ms) => page.evaluate(({ top, ms }) => new Promise((done) => {
  const y0 = window.scrollY, t0 = performance.now();
  const max = document.documentElement.scrollHeight - window.innerHeight;
  const y1 = Math.max(0, Math.min(max, top));
  const step = (now) => {
    const k = Math.min(1, (now - t0) / ms);
    const e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
    window.scrollTo({ top: y0 + (y1 - y0) * e, behavior: 'instant' });
    if (k < 1) requestAnimationFrame(step); else done();
  };
  requestAnimationFrame(step);
}), { top, ms });

// What the page shows, read four times a second: the moments the picture has to meet the voice. The project
// names them in `watch` (name: pattern); `progress` is a pattern whose changing text is written down as it changes.
const SIGNS = Object.entries(plan.watch || {}).map(([name, re]) => [name, new RegExp(re)]);
const PROGRESS = plan.progress ? new RegExp(plan.progress) : null;
const watch = async (log, clock) => {
  let last = '';
  while (!log.stop) {
    try {
      const text = await page.evaluate(() => document.body ? document.body.innerText : '');
      for (const [name, re] of SIGNS) if (!(name in log.seen) && re.test(text)) log.seen[name] = clock();
      const now = PROGRESS ? (text.match(PROGRESS) || [''])[0] : '';
      if (now && now !== last) { last = now; log.progress.push({ t: clock(), text: now }); }
    } catch { /* the page is between two documents */ }
    await sleep(250);
  }
};

// One step. `at` is the wall-clock time at which it must land, or null for "as soon as possible".
// A target is looked up only just before the pointer leaves for it: earlier, the page may still be the one before.
const LEAD = 1150;
const run = async (c, at, landed) => {
  // `rest` is the time the pointer lies on the target before the step itself happens at `at`.
  const reach = async (p, rest = 0) => {
    const there = at ? at - rest : null;
    const ms = travel(p, there);
    if (there) await sleep(there - ms - Date.now());
    await moveTo(p.x, p.y, ms);
    if (at) await sleep(at - Date.now());
    landed(p);
  };
  // A hand is on the button a moment before it presses.
  const rest = () => (PLAIN && at ? 90 + chance() * 110 : 0);
  // A target is measured when the page lies still: during a scroll its place is not yet where it will be.
  const still = async () => {
    const t0 = Date.now();
    for (let last = null, since = t0; Date.now() - t0 < 1800;) {
      const y = await page.evaluate(() => window.scrollY).catch(() => null);
      if (y !== last) { last = y; since = Date.now(); } else if (Date.now() - since >= 110) return;
      await sleep(30);
    }
  };
  const early = async () => { if (at) await sleep(at - LEAD - Date.now()); if (usesApp) await still(); };
  if (c.do === 'goto') {
    const file = c.url.startsWith('file:');
    await page.goto(file ? c.url : BASE + c.url, { waitUntil: file ? 'load' : 'networkidle' });
    await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((i) => i.decode().catch(() => {}))]));
    return;
  }
  if (c.do === 'place') { await page.mouse.move(c.xy[0], c.xy[1]); mouse = { x: c.xy[0], y: c.xy[1] }; return; }
  if (c.do === 'click') {
    await early();
    await reach(pressAt(await settledBox(c, 8000, at)), rest());
    if (c.live && DRY) return 'dry: pointer only';
    await press(); return;
  }
  if (c.do === 'choose') {
    await early();
    await reach(pressAt(await settledBox(c, 8000, at)), rest());
    const chooser = page.waitForEvent('filechooser', { timeout: 8000 });
    await press(); await (await chooser).setFiles(c.file); return;
  }
  if (c.do === 'type') {
    // The pointer goes to the field and clicks into it; then the text is typed key by key, as fast as a
    // person types. The text is `value`, or the content of the environment variable named in `env`.
    const text = c.env ? process.env[c.env] : c.value;
    if (text == null) throw new Error('a type step needs `value`, or `env` naming a variable that is set: ' + JSON.stringify({ ...c, value: undefined }));
    if (named(c)) { await early(); await reach(pressAt(await settledBox(c, 8000, at)), rest()); await press(); } else { if (at) await sleep(at - Date.now()); landed(); }
    if (c.clear) { await page.keyboard.press('ControlOrMeta+A'); await page.keyboard.press('Delete'); }
    if (at) { await sleep(180); for (const ch of text) { await page.keyboard.type(ch); await sleep(48 + chance() * 80); } } else await page.keyboard.type(text);
    if (c.enter) { if (at) await sleep(220); await page.keyboard.press('Enter'); }
    return;
  }
  if (c.do === 'point' || c.do === 'mark') {
    // A mark that cannot be placed is left out; it must not stop a run.
    await early();
    let box;
    try { box = await settledBox(c, 1500, at); } catch (e) { if (at) await sleep(at - Date.now()); return 'missed: ' + String(e.message).split('\n')[0]; }
    const pad = c.pad ?? (c.do === 'mark' ? 8 : 0);
    const m = { x: box.x - pad, y: box.y - pad, width: box.width + 2 * pad, height: box.height + 2 * pad };
    if (c.still) { if (at) await sleep(at - Date.now()); landed(); } else await reach(tipAt(m, c.tip || (c.do === 'point' && !c.rect ? 'c' : 'bl')));
    if (c.do === 'mark') await page.evaluate(({ m, hold }) => window.__videoOverlay.mark({ x: m.x + window.scrollX, y: m.y + window.scrollY, w: m.width, h: m.height, hold }), { m, hold: (c.hold ?? 3.2) * 1000 });
    // Where the frame was drawn in the window, for the check of the finished video.
    return c.do === 'mark' ? { box: [m.x, m.y, m.width, m.height].map((v) => Math.round(v)) } : undefined;
  }
  if (c.do === 'clear') { if (at) await sleep(at - Date.now()); await page.evaluate(() => window.__videoOverlay.clear()); return; }
  if (c.do === 'scroll') {
    if (at) await sleep(at - Date.now());
    landed();
    let top;
    if (c.heading) {
      // The heading may belong to a page that is only just being drawn.
      await page.waitForFunction((re) => [...document.querySelectorAll('h1, h2, h3, h4')].some((e) => new RegExp(re).test(e.textContent)), c.heading, { timeout: 5000 });
      top = await page.evaluate(({ re, above }) => {
        const h = [...document.querySelectorAll('h1, h2, h3, h4')].find((e) => new RegExp(re).test(e.textContent));
        return h.getBoundingClientRect().top + window.scrollY - above;
      }, { re: c.heading, above: c.above ?? 120 });
    } else if (c.by != null) top = (await page.evaluate(() => window.scrollY)) + c.by;
    else if (c.to != null) top = c.to;
    else {
      const loc = find(c);
      await loc.first().waitFor({ state: 'attached', timeout: 5000 });
      top = await loc.first().evaluate((el, above) => el.getBoundingClientRect().top + window.scrollY - above, c.above ?? 120);
    }
    await glide(top, c.ms || 900); return;
  }
  if (c.do === 'key') { if (at) await sleep(at - Date.now()); landed(); await page.keyboard.press(c.key); return; }
  if (c.do === 'back') { if (at) await sleep(at - Date.now()); landed(); await page.goBack(); return; }
  if (c.do === 'waitText') {
    if (c.live && DRY) return 'dry: not waited for';
    await page.getByText(new RegExp(c.re)).first().waitFor({ timeout: (c.timeout || 120) * 1000 }); return;
  }
  if (c.do === 'gate') {
    // The voice that follows speaks about a result. The picture waits here until the page shows it; the time
    // waited past the cue is the delay by which everything after it moves.
    if (at) await sleep(at - Date.now());
    if (DRY) return 'dry: not waited for';
    for (const target of c.until) await find(target).first().waitFor({ state: 'visible', timeout: (c.timeout || 150) * 1000 });
    const late = (Date.now() - at) / 1000;
    // A page that was just returned to needs a moment to draw; that is not a wait for the result.
    return { delay: late > (c.grace ?? 0.8) ? Math.ceil((late + (c.settle ?? 0.7)) * 30) / 30 : 0 };
  }
  if (c.do === 'pause') { await sleep((c.s || 1) * 1000); return; }
  throw new Error('unknown step ' + c.do);
};

// Width and height of a frame as the browser sent it.
const sizeOf = (png) => [png.readUInt32BE(16), png.readUInt32BE(20)];

fs.mkdirSync(OUT, { recursive: true });
for (const sc of scenes) {
  const dir = path.join(OUT, sc.name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  seed = [...sc.name].reduce((h, ch) => (Math.imul(h, 31) + ch.charCodeAt(0)) | 0, 7);
  const log = { name: sc.name, style: PLAIN ? 'plain' : 'guided', startedUtc: new Date().toISOString(), dry: DRY, pre: [], cues: [], seen: {}, progress: [], shift: 0, stop: false };
  const t0 = Date.now();
  for (const c of sc.pre || []) { const note = await run(c, null, () => {}); log.pre.push({ do: c.do, tookS: (Date.now() - t0) / 1000, ...(typeof note === 'string' ? { note } : {}) }); }
  await sleep(700);
  scene = { dir, frames: [], writes: [], zero: Date.now(), recording: true };
  if (newest) keep(newest, 0);
  const clock = () => Math.round(Date.now() - scene.zero) / 1000;
  const watching = usesApp ? watch(log, clock) : null;
  for (const c of sc.cues) {
    let hit = null, where = null;
    const due = c.t + log.shift;
    const note = await run(c, scene.zero + due * 1000, (p) => { hit = clock(); if (p) where = [Math.round(p.x), Math.round(p.y)]; });
    if (hit === null) hit = clock();
    if (note && note.delay !== undefined) { log.gate = { t: c.t, delay: note.delay }; log.shift += note.delay; }
    // A pointer that comes to rest under the webcam is not seen in the video.
    const hidden = where && c.cam && where[0] >= c.cam[0] - 7 && where[0] <= c.cam[0] + c.cam[2] + 7 && where[1] >= c.cam[1] - 7 && where[1] <= c.cam[1] + c.cam[3] + 7;
    log.cues.push({ t: c.t, due: Math.round(due * 1000) / 1000, landed: hit, late: Math.round((hit - due) * 1000) / 1000, do: c.do,
      what: c.say || c.name || c.hasText || c.textRe || c.heading || c.key || '', ...(where ? { xy: where } : {}), ...(hidden ? { under: true } : {}),
      ...(typeof note === 'string' ? { note } : {}), ...(note && note.box ? { box: note.box } : {}) });
  }
  const end = sc.end + log.shift;
  await sleep(scene.zero + end * 1000 - Date.now());
  scene.recording = false;
  log.stop = true;
  if (watching) await watching;
  await Promise.all(scene.writes);
  log.frames = scene.frames.length;
  log.end = end;
  log.pointer = [Math.round(mouse.x), Math.round(mouse.y)];
  log.viewport = [W, H];
  log.size = sizeOf(fs.readFileSync(path.join(dir, scene.frames[0].file)));
  delete log.stop;
  fs.writeFileSync(path.join(dir, 'frames.json'), JSON.stringify({ end, size: log.size, frames: scene.frames }));
  fs.writeFileSync(path.join(dir, 'log.json'), JSON.stringify(log, null, 1));
  const missed = log.cues.filter((c) => c.note && c.note.startsWith('missed'));
  console.log(sc.name, 'frames', log.frames, `of ${log.size[0]} x ${log.size[1]},`, 'largest step error', Math.max(0, ...log.cues.filter((c) => c.do !== 'gate').map((c) => Math.abs(c.late))), 's',
    usesApp ? 'seen ' + JSON.stringify(log.seen) + ' shift ' + log.shift : '', missed.length ? 'MISSED ' + missed.map((c) => c.what).join(' | ') : '',
    log.cues.some((c) => c.under) ? 'UNDER THE WEBCAM ' + log.cues.filter((c) => c.under).map((c) => c.what).join(' | ') : '');
}
await cdp.send('Page.stopScreencast').catch(() => {});
await browser.close();
