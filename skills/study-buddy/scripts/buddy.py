#!/usr/bin/env python3
"""study-buddy helper. Course root = parent of this tools/ folder; run from anywhere.
  scan [--update]       files NEW / CHANGED / REMOVED since kb/.snapshot.tsv (--update saves the current state)
  extract FILE...       page-tagged text of pdf/pptx/docx -> kb/text/<name>.md (grep + locations)
  text PDF              print a PDF's text page by page (to read an output as its reader does, without the sources)
  questions             check kb/questions.md: count (and points) per exam, missing fields, duplicate codes
  verify                run every tools/**/verify*.py (numbers recomputed from raw data); fails if one of them fails.
                        Such a script uses `from buddy import Check` (see the class); a helper module it imports must
                        not be named verify*.py, or it is run as a check itself
  pages PDF OUT [--dpi N] [--sheet CxR] [--first A] [--last B] [--width PX]
                        page images to look at (--sheet 4x3: contact sheets, each page under its number)
  pdfcheck PDF [--bottom PT] [--ban REGEX]
                        text past the page edge, into the footer or below the text area (--bottom: the layout's bottom
                        margin in pt; descenders may hang 4 pt into it), dead links, "??", em dash, banned words,
                        invisible text, fonts not embedded, blank pages; exit 1 if anything is found. Nearly empty pages
                        are listed as a note and do not fail
  numdiff OLD NEW [--all]
                        numbers that vanished or appeared between two versions (text files, or folders of them): decimals
                        and integers of 3+ digits by default, with --all every number and how often it occurs. Always
                        exits 0: the list is there to be explained line by line, it is not a verdict
  init [FOLDER]         run from the skill's scripts/ folder: create the system files and tools a course folder lacks
                        (never overwrites; a tool that differs from the skill's copy is reported)
pages, text, pdfcheck and numdiff take plain paths, so they also run straight from the skill's folder.
Course quirks go in kb/buddy.json, not in the tools, so the tools stay replaceable:
  {"skip_dirs": ["folder name"], "no_extract": ["any part of a file's path"], "char_fix": {"›": "ı"},
   "out": {"annotated": "folder", "guide": "folder", "exam": "folder"}, "lang": "tr"}
Needs: pymupdf (pdf), python-pptx (pptx), python-docx (docx).
"""
import os, re, sys, time, json, html as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB = os.path.join(ROOT, 'kb')
SNAP, TEXT, QFILE = os.path.join(KB, '.snapshot.tsv'), os.path.join(KB, 'text'), os.path.join(KB, 'questions.md')
PAGE = 's.'  # page tag used in kb/text and in locations (s. = sayfa)
CFG = json.load(open(os.path.join(KB, 'buddy.json'), encoding='utf-8')) if os.path.exists(os.path.join(KB, 'buddy.json')) else {}
SKIP = {'__pycache__', 'node_modules', 'venv', 'build'} | set(CFG.get('skip_dirs', []))
FIX = str.maketrans({'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬀ': 'ff', 'ﬃ': 'ffi', 'ﬄ': 'ffl', **CFG.get('char_fix', {})})  # ligatures break grep; char_fix: legacy font encodings


def rel(p):
    return os.path.relpath(p, ROOT)


def walk():
    for d, dirs, fs in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if not (x.startswith(('.', 'build-')) or x in SKIP or (x == 'pages' and d == KB)))
        for f in sorted(fs):
            if not (f.startswith('.') or f.startswith('~$') or f.endswith('.pyc')):
                st = os.stat(os.path.join(d, f))
                yield rel(os.path.join(d, f)), st.st_size, int(st.st_mtime)


def scan(update):
    now = {p: (s, m) for p, s, m in walk()}
    old = {}
    if os.path.exists(SNAP):
        for line in open(SNAP, encoding='utf-8'):
            p, s, m = line.rstrip('\n').split('\t')
            old[p] = (int(s), int(m))
    if not old:
        print('\n'.join(f'NEW\t{p}' for p in sorted(now)))
        print(f'No snapshot yet ({len(now)} files).' + ('' if update else ' Once kb/index.md covers them, run: scan --update'))
    else:
        rows = [('NEW', p) for p in sorted(set(now) - set(old))]
        rows += [('CHANGED', p) for p in sorted(set(now) & set(old)) if now[p] != old[p]]
        rows += [('REMOVED', p) for p in sorted(set(old) - set(now))]
        print('\n'.join(f'{t}\t{p}' for t, p in rows) or 'No changes since the last snapshot.')
    if update:
        os.makedirs(KB, exist_ok=True)
        with open(SNAP, 'w', encoding='utf-8') as o:
            o.writelines(f'{p}\t{s}\t{m}\n' for p, (s, m) in sorted(now.items()))
        print(f'Snapshot saved ({len(now)} files).')


def pages_of(path):
    ext = path.lower().rsplit('.', 1)[-1]
    if ext == 'pdf':
        import pymupdf
        with pymupdf.open(path) as d:
            return [(f'{PAGE}{i + 1}', p.get_text('text', sort=True)) for i, p in enumerate(d)]
    if ext == 'pptx':
        from pptx import Presentation
        out = []
        for i, s in enumerate(Presentation(path).slides, 1):
            t = []
            for sh in s.shapes:
                if sh.has_text_frame:
                    t.append(sh.text_frame.text)
                if getattr(sh, 'has_table', False) and sh.has_table:
                    t += [' | '.join(c.text for c in r.cells) for r in sh.table.rows]
            if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip():
                t.append('[speaker notes] ' + s.notes_slide.notes_text_frame.text)
            out.append((f'{PAGE}{i}', '\n'.join(t)))
        return out
    if ext == 'docx':  # no pages in docx: split at headings (and every 40 paragraphs)
        import docx
        out, buf, title = [], [], 'start'
        for para in docx.Document(path).paragraphs:
            head = para.style.name.lower().startswith('heading')
            if (head and buf) or len(buf) >= 40:
                out.append((f'§{len(out) + 1} {title}', '\n'.join(buf)))
                buf = []
            if head:
                title = para.text.strip()
            if para.text.strip():
                buf.append(para.text)
        if buf:
            out.append((f'§{len(out) + 1} {title}', '\n'.join(buf)))
        return out
    return None


def extract(paths):
    os.makedirs(TEXT, exist_ok=True)
    for f in map(os.path.abspath, paths):
        if not os.path.isfile(f):
            print(f'{f}: not found')
            continue
        junk = next((s for s in CFG.get('no_extract', []) if s in rel(f)), None)
        if junk:
            print(f'{rel(f)}: no_extract "{junk}" in kb/buddy.json: its kb/text file is written or corrected by hand and was '
                  'left as it is; check it against the page images (`pages`)')
            continue
        try:
            pages = pages_of(f)
        except ImportError as e:
            print(f'{rel(f)}: missing library {e.name}; install it (pip install pymupdf / python-pptx / python-docx)')
            continue
        if pages is None:
            print(f'{rel(f)}: not pdf/pptx/docx; read it directly')
            continue
        name = os.path.splitext(os.path.basename(f))[0]
        out = os.path.join(TEXT, name + '.md')
        n = f'{len(pages)} part' + 's' * (len(pages) != 1)
        with open(out, 'w', encoding='utf-8') as o:
            o.write(f'# {name}\nSource: {rel(f)} · extracted {time.strftime("%Y-%m-%d")} · {n}\n\n')
            o.writelines(f'## {name} · {tag}\n{t.strip().translate(FIX)}\n\n' for tag, t in pages)
        empty = [tag for tag, t in pages if len(t.strip()) < 15]
        m = maths(f) if f.lower().endswith('.pdf') else []
        print(f'{rel(f)} -> {rel(out)} ({n})'
              + (f'; little or no text on {", ".join(empty)}: scanned/image pages, look at them' if empty else '')
              + (f'; formulas on {", ".join(m) if len(m) <= 12 else f"{len(m)} of the {len(pages)} pages"}: indices and symbols '
                 'are flattened in the text, take them from the page images' if m else ''))


def maths(pdf):
    """Pages with a superscript or a maths font: their formulas do not survive text extraction. (Small text and symbol
    fonts are not a sign of maths: slide footers and bullets have them.)"""
    import pymupdf
    with pymupdf.open(pdf) as d:
        return [f'{PAGE}{i}' for i, pg in enumerate(d, 1)
                if any(s['flags'] & 1 or re.search(r'(?i)math|cmmi|cmsy|cmex|msbm', s['font'])
                       for b in pg.get_text('dict')['blocks'] for l in b.get('lines', []) for s in l['spans'] if s['text'].strip())]


def text(pdf):
    for tag, t in pages_of(pdf):
        print(f'## {tag}\n{t.strip().translate(FIX)}\n')


# ---- question blocks: kb/questions.md and practice exams share this format ----
META, OPT = re.compile(r'^- ([a-z][a-z-]*):\s*(.*)$'), re.compile(r'^([A-H])\)\s+(.*)$')


def parse_blocks(path):
    """-> (title, preamble_meta, blocks); block = {code, meta, parts: [('p'|'pre', text)], opts: [(letter, text)]}"""
    title, pre_meta, blocks, cur, fence, in_meta = '', {}, [], None, False, False
    for line in (l.rstrip() for l in open(path, encoding='utf-8').read().splitlines()):
        if not fence and line.startswith('### '):
            cur, in_meta = {'code': line[4:].split()[0], 'meta': {}, 'parts': [], 'opts': []}, True
            blocks.append(cur)
        elif not fence and re.match(r'^#{1,2} ', line):
            title = title or (line[2:].strip() if line.startswith('# ') else '')
            cur, in_meta = None, False
        elif cur is None:
            m = META.match(line)
            if m and not blocks:
                pre_meta[m.group(1)] = m.group(2).strip()
        elif line.strip().startswith('```'):
            fence = not fence
        elif fence or line.startswith(('    ', '\t')):
            cur['parts'].append(('pre', line[4:] if line.startswith('    ') else line.lstrip('\t')))
        elif in_meta and META.match(line):
            m = META.match(line)
            cur['meta'][m.group(1)] = m.group(2).strip()
        elif not line.strip():
            in_meta = False
            cur['parts'].append(('p', ''))
        else:
            in_meta = False
            m = OPT.match(line)
            if m:
                cur['opts'].append((m.group(1), m.group(2)))
            elif cur['parts'] and cur['parts'][-1][0] == 'p' and cur['parts'][-1][1]:
                cur['parts'][-1] = ('p', cur['parts'][-1][1] + ' ' + line.strip())
            else:
                cur['parts'].append(('p', line.strip()))
    for b in blocks:  # drop paragraph breaks; merge consecutive preformatted lines
        merged = []
        for k, t in b['parts']:
            if k == 'pre' and merged and merged[-1][0] == 'pre':
                merged[-1] = ('pre', merged[-1][1] + '\n' + t)
            elif t or k == 'pre':
                merged.append((k, t))
        b['parts'] = merged
    return title, pre_meta, blocks


def load_questions(path=QFILE):
    return {b['code']: b for b in parse_blocks(path)[2]} if os.path.exists(path) else {}


def letter_of(answer):
    m = re.match(r'^([A-H])(?=\)|$)', (answer or '').strip())  # a bare option letter; "G = 1,078" is not one
    return m.group(1) if m else None


def md_inline(t):
    t = H.escape(t, quote=False)
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    return re.sub(r'`(.+?)`', r'<code>\1</code>', t).replace('—', '-')


def check_questions():
    if not os.path.exists(QFILE):
        return print('kb/questions.md not found')
    blocks, seen, groups, points, problems = parse_blocks(QFILE)[2], set(), {}, {}, []
    for b in blocks:
        m, c = b['meta'], b['code']
        if c in seen:
            problems.append(f'{c}: duplicate code')
        seen.add(c)
        # "2025 Vize · Soru 3b (25 puan)" belongs to the exam "2025 Vize"
        g = re.sub(r'\s*[·,]\s*(Soru|Q|Question|Problem)\.?\s*\d+\w*\s*(\(.*\))?\s*$', '', m.get('exam', '?'))
        groups[g] = groups.get(g, 0) + 1
        pt = re.match(r'\d+(?:[.,]\d+)?', m.get('points', ''))
        points[g] = points.get(g, 0) + (float(pt.group(0).replace(',', '.')) if pt else 0)
        problems += [f"{c}: no '{k}'" for k in ('exam', 'where', 'answer') if not m.get(k)]
        if not b['parts']:
            problems.append(f'{c}: no question text (fine if only the answer key exists)')
        a = letter_of(m.get('answer'))
        if b['opts'] and a and a not in dict(b['opts']):
            problems.append(f'{c}: answer {a} is not among the options')
    print(f'{len(blocks)} questions\n' + '\n'.join(f'  {v:3d}  {k}' + (f'  ({points[k]:g} points)' if points[k] else '') for k, v in groups.items()))
    print('\n'.join(problems) or 'No problems found.')


# ---- outputs: verify numbers, look at pages, check a PDF, compare two versions ----
TEXTS = ('.tex', '.md', '.html', '.htm', '.txt', '.typ', '.rst')


def as_printed(path):
    """A text file with numbers the way the page shows them: TeX `1{,}96` and `34\\,429` become 1,96 and 34429, comments go."""
    lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
    if not path.endswith('.tex'):
        return lines
    return ['' if l.lstrip().startswith('%') else l.replace('{,}', ',').replace('\\,', '') for l in lines]


class Check:
    """For a tools/verify_<topic>.py: every number the document prints is recomputed from the raw data and compared
    with the text as printed, so the script and the page cannot drift apart.
        from buddy import Check
        c = Check('study-pdf/03-*.tex')             # the files that print the values: paths or globs from the course
                                                    # root (a folder = every text file in it, a rules file included)
        c.eq('b1', sxy / sxx, '1,55')               # recomputed value, the number as printed: its decimals and its
                                                    # decimal mark come from the string, rounding is half up; a
                                                    # thousands gap is left out ('34429,6' for 34 429,6)
        c.eq('toplam', sum(yol), '240', near='Toplam')  # ... and printed on a line that also holds this text: without
                                                    # `near`, eq proves that the value is printed somewhere, not where
        c.eq('t', b1 / se, '4.20', printed=False)   # printed=False: the string need not occur in the files
        c.has('Toplam & 240 & 5')                   # this text is in the files (spaces ignored): a table row, a sentence
        c.ok('H0 reddedilir', t > t_crit)           # a fact that is not a number
        c.done()                                    # one summary line; exit 1 if anything failed
    """

    def __init__(self, *sources):
        import glob
        self.n, self.bad, files = 0, [], []
        for s in sources:
            p = s if os.path.isabs(s) else os.path.join(ROOT, s)
            files += ([os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs if f.endswith(TEXTS)] if os.path.isdir(p)
                      else sorted(glob.glob(p, recursive=True)) or [p])
        self.lines = [l for f in files for l in as_printed(f)]

    def has(self, text, name=None):
        squeeze = lambda t: re.sub(r'\s+', '', t)
        self.ok(name or text, squeeze(text) in squeeze('\n'.join(self.lines)), 'this text is not in the checked files')

    def ok(self, name, cond, detail=''):
        self.n += 1
        if not cond:
            self.bad.append(f'{name}: {detail or "does not hold"}')

    def eq(self, name, value, shown, printed=True, near=None):
        from decimal import Decimal, ROUND_HALF_UP
        m = re.search(r'[.,](\d+)$', shown)
        got = str(Decimal(repr(round(float(value), 10))).quantize(Decimal(1).scaleb(-len(m.group(1)) if m else 0), ROUND_HALF_UP))
        got = ('0' + got[2:] if got.startswith('-0') and not got.strip('-0.') else got).replace('.', shown[m.start()] if m else '.')
        if got != shown:
            self.ok(name, False, f'recomputed {got} (from {value!r}), the document prints {shown}')
        else:
            rx = re.compile(r'(?<![\d.,])' + re.escape(shown) + r'(?!\d|[.,]\d)')
            self.ok(name, not printed or any(rx.search(l) for l in self.lines if near is None or near in l),
                    f'{shown} is not in the checked files' + (f' on a line with "{near}"' if near else '')
                    + ': a stale check, or the page prints another value')

    def done(self):
        print('\n'.join(self.bad + [f'{os.path.basename(sys.argv[0])}: {self.n} checks, {len(self.bad)} failed']))
        sys.exit(1 if self.bad else 0)


def verify():
    import glob, subprocess
    scripts = sorted(glob.glob(os.path.join(ROOT, 'tools', '**', 'verify*.py'), recursive=True))
    bad, env = [], {**os.environ, 'PYTHONPATH': os.pathsep.join(filter(None, [os.path.join(ROOT, 'tools'), os.environ.get('PYTHONPATH')]))}
    for s in scripts:
        r = subprocess.run([sys.executable, s], capture_output=True, text=True, cwd=ROOT, env=env)
        print('OK  ' if r.returncode == 0 else 'FAIL', rel(s) + ':', (r.stdout.strip().splitlines() or ['(no output)'])[-1])
        if r.returncode:
            bad.append(s)
            print(r.stdout[-1500:], r.stderr[-800:])
    print(f'{len(scripts)} verify scripts, {len(bad)} failed.' if scripts else 'No tools/**/verify*.py yet.')
    sys.exit(1 if bad else 0)


def pages(pdf, out, dpi=110, sheet=None, first=1, last=None, width=2000):
    import pymupdf
    os.makedirs(out, exist_ok=True)
    src = pymupdf.open(pdf)
    nums = list(range(max(first, 1) - 1, min(last or len(src), len(src))))
    if not sheet:
        for i in nums:
            src[i].get_pixmap(dpi=dpi).save(os.path.join(out, f'p{i + 1:03d}.png'))
        return print(f'{len(nums)} page images -> {out}')
    cols, rows = (int(x) for x in sheet.lower().split('x'))
    pw, ph, gap = src[nums[0]].rect.width, src[nums[0]].rect.height, 8
    fs = pw / 26  # the page number sits in a strip above its page and stays readable when the sheet is scaled down
    for k in range(0, len(nums), cols * rows):
        chunk = nums[k:k + cols * rows]
        doc = pymupdf.open()
        pg = doc.new_page(width=cols * (pw + gap) + gap, height=-(-len(chunk) // cols) * (ph + fs * 1.3 + gap) + gap)
        pg.draw_rect(pg.rect, color=None, fill=(0.3, 0.3, 0.3))
        for j, i in enumerate(chunk):
            x, y = gap + (j % cols) * (pw + gap), gap + (j // cols) * (ph + fs * 1.3 + gap) + fs * 1.3
            pg.insert_text((x, y - fs * 0.3), str(i + 1), fontsize=fs, color=(1, 1, 1))
            pg.draw_rect(pymupdf.Rect(x, y, x + pw, y + ph), color=None, fill=(1, 1, 1))
            pg.show_pdf_page(pymupdf.Rect(x, y, x + pw, y + ph), src, i)
        z = width / pg.rect.width
        name = os.path.join(out, f'sheet_{chunk[0] + 1:03d}-{chunk[-1] + 1:03d}.png')
        pg.get_pixmap(matrix=pymupdf.Matrix(z, z)).save(name)
        print(name)


BASE14 = re.compile(r'(Helvetica|Times|Courier|Symbol|ZapfDingbats)')


def pdfcheck(pdf, bottom=None, ban=None):
    """Layout and integrity problems that a clean build log does not show. Running headers and footers are found by
    themselves: a row near the top or bottom edge is one when its position, font and size recur on at least half of the
    pages, or when its text too (digits aside) recurs on three pages, which catches the footers of a merged document."""
    import pymupdf
    from collections import Counter
    doc = pymupdf.open(pdf)
    n, rows = len(doc), []
    for pg in doc:  # rows[i] = [(x0, y0, x1, y1, text, key)], key = (distance from the bottom, font, size)
        h = pg.rect.height
        rows.append([(*l['bbox'], t, (round(h - l['bbox'][1]), l['spans'][0]['font'], round(l['spans'][0]['size'])))
                     for b in pg.get_text('dict')['blocks'] for l in b.get('lines', [])
                     for t in [''.join(s['text'] for s in l['spans']).strip()] if t])

    def same_text(r):
        return (*r[5], re.sub(r'\d+', '', r[4]))

    edge = [[r for r in R if r[1] > pg.rect.height * 0.86 or r[3] < pg.rect.height * 0.1] for pg, R in zip(doc, rows)]
    seen, seen_text = Counter(k for E in edge for k in {r[5] for r in E}), Counter(k for E in edge for k in {same_text(r) for r in E})
    running = {k for k, v in seen.items() if v >= max(3, n / 2)}
    running_text = {k for k, v in seen_text.items() if v >= 3}

    def is_running(r):
        return same_text(r) in running_text or any(abs(r[5][0] - k[0]) <= 1.5 and r[5][1:] == k[1:] for k in running)

    names = doc.resolve_names() if hasattr(doc, 'resolve_names') else None
    found, links, lowest, sparse = Counter(), 0, (1e9, 0), []
    banned = re.compile(ban) if ban else None

    def report(kind, pno, msg):
        found[kind] += 1
        if found[kind] <= 12:
            print(f'{kind:10s} p.{pno}: {msg}')

    for i, (pg, R) in enumerate(zip(doc, rows), 1):
        w, h = pg.rect.width, pg.rect.height
        body = [r for r in R if not is_running(r)]
        foot = [r for r in R if is_running(r) and r[1] > h * 0.86]
        lowest = min(lowest, (h - max((r[3] for r in body), default=0), i))
        for x0, y0, x1, y1, t, _ in body:
            if x0 < -1 or y0 < -1 or x1 > w + 1 or y1 > h + 1:
                report('off-page', i, f'"{t[:50]}" leaves the page')
            elif bottom is not None and y1 > h - bottom + 4:  # a descender or a formula's depth may hang into the margin
                report('overflow', i, f'"{t[:50]}" ends {h - y1:.1f} pt above the page bottom, the margin is {bottom:g}')
            elif bottom is None and any(x0 < f[2] and f[0] < x1 and y1 > f[1] + 1 and f[3] > y0 + 1 for f in foot):
                report('overflow', i, f'"{t[:50]}" runs into the footer')
        for l in pg.get_links():
            links += 1
            if l['kind'] == pymupdf.LINK_GOTO and not 0 <= l.get('page', -1) < n:
                report('dead-link', i, f'target page {l.get("page")}')
            elif l['kind'] == pymupdf.LINK_NAMED and names is not None:
                d = l.get('nameddest') or l.get('name')
                if d not in names or names[d].get('page', -1) < 0:
                    report('dead-link', i, f'named destination "{d}"')
        text = pg.get_text()
        if re.search(r'(?<!\?)\?\?(?!\?)', text):
            report('unresolved', i, '"??" (a reference that did not resolve)')
        if '—' in text:
            report('em-dash', i, text[max(0, text.index('—') - 25):text.index('—') + 25].replace('\n', ' '))
        m = banned.search(text) if banned else None
        if m:
            report('banned', i, f'"{m.group(0)}" in: {text[max(0, m.start() - 30):m.end() + 30]!r}')
        pix = pg.get_pixmap(dpi=72, colorspace=pymupdf.csGRAY)  # invisible = no contrast where the text should be
        for x0, y0, x1, y1, t, _ in R:
            if sum(c.isalnum() for c in t) < 4:
                continue
            a, b, c, d = max(int(x0), 0), max(int(y0), 0), min(int(x1) + 1, pix.width), min(int(y1) + 1, pix.height)
            px = [pix.samples[r * pix.stride + a:r * pix.stride + c] for r in range(b, d)]
            if c > a and d > b and max(map(max, px)) - min(map(min, px)) < 16:
                report('invisible', i, f'"{t[:50]}" has the colour of its background')
        for f in doc.get_page_fonts(i - 1):
            if f[1] == 'n/a' and f[2] != 'Type3' and not BASE14.match(f[3]):  # Type3 lives in the file, the 14 standard fonts need none
                report('font', i, f'{f[3]} is not embedded')
        if not body and not pg.get_images() and len(pg.get_drawings()) < 5:
            report('blank', i, 'nothing on the page except running header or footer')
        elif body:  # how far down the content reaches: body text, plus pictures and boxes outside the header and footer bands
            art = [b for _, b in pg.get_bboxlog() if b[3] > h * 0.1 and b[1] < h * 0.86 and (b[2] - b[0] < w * 0.98 or b[3] - b[1] < h * 0.9)]
            if max([r[3] for r in body] + [b[3] for b in art]) < h * 0.3:
                sparse.append(i)
    kinds = ('overflow', 'off-page', 'dead-link', 'unresolved', 'em-dash', 'banned', 'invisible', 'font', 'blank')
    print(f'{n} pages, {links} links, {len(running) + len({k[:3] for k in running_text} - running)} running header/footer rows · ' + ' · '.join(f'{k} {found[k]}' for k in kinds))
    if sparse:
        print(f'Note, not counted: content ends in the top third of p. {", ".join(map(str, sparse))}. Fine at the end of a chapter and on a task page '
              'whose solution starts overleaf; elsewhere pull the content together.')
    if bottom is None:
        print(f'Lowest body text ends {lowest[0]:.1f} pt above the page bottom (p.{lowest[1]}). Without --bottom only text that runs into a '
              'running footer or leaves the page counts; pass the bottom margin of the layout in pt to catch every overrun.')
    sys.exit(1 if found else 0)


NUM = re.compile(r'(?<![\w,.])\d+(?:[.,]\d+)*(?!\w)')


def numbers(path, every):
    """{number as on the page: [first line, how often]}. Decimals and integers of 3+ digits; with `every`, each number."""
    out = {}
    for ln, line in enumerate(as_printed(path), 1):
        for m in NUM.finditer(line):
            if every or len(m.group(0)) >= 3:
                out.setdefault(m.group(0), [ln, 0])[1] += 1
    return out


def numdiff(old, new, every=False):
    def files(p):
        if os.path.isfile(p):
            return {os.path.basename(p): p}
        return {os.path.relpath(os.path.join(d, f), p): os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs if f.endswith(TEXTS)}
    for p in (old, new):
        if not os.path.exists(p):
            sys.exit(f'{p}: not found')
    A, B = files(old), files(new)
    if os.path.isfile(old) and os.path.isfile(new):
        B = {os.path.basename(old): new}
    na, nb = {k: numbers(v, every) for k, v in A.items()}, {k: numbers(v, every) for k, v in B.items()}
    alla, allb = set().union(*na.values()) if na else set(), set().union(*nb.values()) if nb else set()

    def show(label, nums, where, a, b, elsewhere):  # with --all a number also counts when it occurs less (or more) often
        if nums:
            print(f'  {label} ({len(nums)}): ' + '  '.join(
                f'{v} [l.{where[v][0]}{"*" if v in elsewhere else ""}{f", {a[v][1]}x -> {b[v][1]}x" if v in a and v in b else ""}]'
                for v in sorted(nums)))
    for k in sorted(set(A) | set(B)):
        a, b = na.get(k, {}), nb.get(k, {})
        gone = {v for v in a if v not in b or (every and a[v][1] > b[v][1])}
        came = {v for v in b if v not in a or (every and b[v][1] > a[v][1])}
        if gone or came or k not in A or k not in B:
            print(f'== {k}' + ('' if k in A and k in B else f' (only in the {"old" if k in A else "new"} version)'))
            show('vanished or fewer' if every else 'vanished', gone, a, a, b, allb)
            show('new or more' if every else 'new', came, b, a, b, alla)
    print(f'{len(A)} old / {len(B)} new files · gone from every file: {len(alla - allb)} · new to every file: {len(allb - alla)}'
          '  (* = the number still exists in another file of that version; explain each remaining one)')


def init(target):
    import shutil
    skill = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tpl = os.path.join(skill, 'assets', 'course')
    if not os.path.isdir(tpl):
        sys.exit('init runs from the skill: python3 <skill folder>/scripts/buddy.py init <course folder>')
    target = os.path.abspath(target)
    todo = [(os.path.join(d, f), os.path.relpath(os.path.join(d, f), tpl)) for d, _, fs in os.walk(tpl) for f in sorted(fs)]
    todo = sorted(todo, key=lambda x: x[1]) + [(os.path.join(skill, 'scripts', f), os.path.join('tools', f)) for f in ('buddy.py', 'render.py')]
    old = os.path.exists(os.path.join(target, 'AGENTS.md'))
    for src, name in todo:
        dst = os.path.join(target, name)
        if os.path.exists(dst):
            same = open(src, 'rb').read() == open(dst, 'rb').read()
            print(f'kept     {name}' + ('' if same or not name.startswith('tools') else
                                        "  (differs from the skill's copy: replace it once its course quirks are in kb/buddy.json, unless the course rewrote it on purpose)"))
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if name.endswith('.md'):
            with open(dst, 'w', encoding='utf-8') as o:
                o.write(open(src, encoding='utf-8').read().replace('{DATE}', time.strftime('%Y-%m-%d')))
        else:
            shutil.copyfile(src, dst)
        print(f'created  {name}')
    print("Next: this folder already has a system. Follow 'Upgrade and migration' in the skill's references/setup.md; AGENTS.md is brought up to "
          "assets/course/AGENTS.md by hand, keeping the course's own sections." if old else
          "Next: fill every <...> placeholder (grep -n '<[^>]*>' AGENTS.md kb/*.md), map the files in kb/index.md, then `scan --update`.")


def opts(args, npos, **defaults):
    """['a', '--dpi', '90', 'b'] -> (['a', 'b'], {'dpi': 90}). A value takes the type of its default (None = text); a
    default of False is a switch without a value. An unknown option, a bad value or a wrong number of paths ends with
    the usage, so `pages x.pdf --help` never becomes a folder called --help."""
    pos, i = [], 0
    try:
        while i < len(args):
            k = args[i][2:].replace('-', '_')
            if not args[i].startswith('-'):
                pos.append(args[i])
            elif k in defaults and defaults[k] is False:
                defaults[k] = True
            else:
                defaults[k] = type(defaults[k])(args[i + 1]) if defaults[k] is not None else args[i + 1]
                i += 1
            i += 1
    except (KeyError, IndexError, ValueError):
        sys.exit(f'{args[i]}: unknown option or bad value\n{__doc__}')
    if len(pos) != npos:
        sys.exit(__doc__)
    return pos, defaults


if __name__ == '__main__':
    a = sys.argv[1:]
    cmd, rest = (a[0], a[1:]) if a and not {'-h', '--help'} & set(a) else ('', [])
    if cmd == 'scan':
        scan(opts(rest, 0, update=False)[1]['update'])
    elif cmd == 'extract' and rest:
        extract(opts(rest, len([x for x in rest if not x.startswith('-')]))[0])
    elif cmd == 'text':
        text(opts(rest, 1)[0][0])
    elif cmd == 'questions':
        check_questions()
    elif cmd == 'verify':
        verify()
    elif cmd == 'pages':
        pos, o = opts(rest, 2, dpi=110, sheet=None, first=1, last=0, width=2000)
        pages(pos[0], pos[1], o['dpi'], o['sheet'], o['first'], o['last'] or None, o['width'])
    elif cmd == 'pdfcheck':
        pos, o = opts(rest, 1, bottom=None, ban=None)
        pdfcheck(pos[0], float(o['bottom']) if o['bottom'] else None, o['ban'])
    elif cmd == 'numdiff':
        pos, o = opts(rest, 2, all=False)
        numdiff(pos[0], pos[1], o['all'])
    elif cmd == 'init':
        init(opts(rest, min(len(rest), 1))[0][0] if rest else os.getcwd())
    else:
        print(__doc__)
