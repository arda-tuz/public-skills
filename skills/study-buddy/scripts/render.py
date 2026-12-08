#!/usr/bin/env python3
"""study-buddy PDF outputs. Course root = parent of this tools/ folder.
  python3 tools/render.py annotate SPEC.py [...] | all   annotated slides + A4 reading guide per unit (kb/annotations/*.py)
  python3 tools/render.py coverage                       every question in kb/questions.md placed in a spec and visible in the PDFs?
  python3 tools/render.py merge "<Course> Guide.pdf"     all guides -> one compressed PDF with bookmarks
  python3 tools/render.py exam kb/mock/<name>.md         practice exam PDF + separate answer-key PDF (multiple choice, or
                                                         open-ended with answers that are plain text)
Specs name question codes only; the text comes from kb/questions.md. "WARN s.N: not found" = a highlight phrase is not
on that page: copy it exactly from kb/text, avoiding characters the text layer garbles.
Needs PyMuPDF >= 1.25 (its default fonts cover Turkish and symbols). Mermaid diagrams need `mmdc` (optional).
"""
import sys, os, re, glob, shutil, importlib.util, subprocess, tempfile, html as H
import pymupdf as fitz

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buddy import ROOT, CFG, rel, parse_blocks, load_questions, letter_of, md_inline

if tuple(int(x) for x in fitz.VersionBind.split('.')[:2]) < (1, 25):
    sys.exit(f'PyMuPDF {fitz.VersionBind} is too old: its font subsetting drops letters such as ş, ğ, İ. Run: pip install -U pymupdf')

# Per course in kb/buddy.json: {"out": {"annotated": "...", "guide": "...", "exam": "..."}, "lang": "en"}; record the folders in kb/index.md
OUT_ANN, OUT_GUIDE, OUT_EXAM = (CFG.get('out', {}).get(k, d) for k, d in
                                (('annotated', 'Annotated Notes'), ('guide', 'Study Guide'), ('exam', 'Practice Exams')))
LANG = CFG.get('lang', 'tr')  # panel/key language: 'tr' or 'en' (a spec can set 'lang')
T = {
 'tr': dict(what='Bu slayt ne anlatıyor:', marked='İŞARETLİ YERLER: NE DEMEK, NEDEN ÖNEMLİ', notes='NOTLAR', memo='BİREBİR EZBERLE',
            exam='SINAVDA BÖYLE SORULDU', predict='BÖYLE SORULABİLİR (TAHMİN)', trap='TUZAK (ÇELDİRİCİ)', correct='Doğru cevap',
            official='Cevap anahtarındaki açıklama', derived='Açıklama (cevap anahtarı yok, kaynaktan çıkarıldı)', note='Açıklama',
            notext='(soru metni yok, sadece cevap var)', nextp='Devamı bir sonraki sayfada →', cont=' (devam)', done='[ ] bitti',
            mins='dk', page='Sayfa', verdict='Karar', time='Süre', topic='Konu', check='Bitti', oneline='Tek cümlede:',
            total='Toplam ~{m} dk · Çıkmış soru: {h}', howto='NASIL OKUNUR', skipped='Atla.', dim='atla', guide='rehber',
            howto_text='Slaytta <b>çerçeve + numara</b> = notlardaki aynı numaralı madde. Gölgeli kısım = atla.',
            outside='Bu sınavın kapsamı dışında; notları annotated slaytlarda sonraki sınav için duruyor.',
            key='Cevap Anahtarı', keyline='Cevap anahtarı', letters='Şık dağılımı', unit='Ünite', count='Soru', where='Kaynak',
            mirrors='Neden bu soru', howkey='Önce sadece üstteki satırla kendini puanla, sonra yanlışlarının açıklamasını oku.'),
 'en': dict(what='What this slide is about:', marked='MARKED ITEMS: WHAT THEY MEAN, WHY THEY MATTER', notes='NOTES', memo='MEMORIZE VERBATIM',
            exam='HOW IT WAS ASKED', predict='HOW IT MAY BE ASKED (PREDICTION)', trap='TRAP (DISTRACTOR)', correct='Correct answer',
            official='Answer key explanation', derived='Explanation (no answer key; derived from the source)', note='Note',
            notext='(no question text, answer only)', nextp='Continued on the next page →', cont=' (cont.)', done='[ ] done',
            mins='min', page='Page', verdict='Verdict', time='Time', topic='Topic', check='Done', oneline='In one sentence:',
            total='Total ~{m} min · Past questions: {h}', howto='HOW TO READ', skipped='Skip.', dim='skip', guide='guide',
            howto_text='On the slide, <b>box + number</b> = the note with the same number. Shaded area = skip.',
            outside="Outside this exam's scope; its notes stay in the annotated slides for the next exam.",
            key='Answer Key', keyline='Answer key', letters='Letter distribution', unit='Unit', count='Questions', where='Source',
            mirrors='Why this question', howkey='Score yourself with the line above first, then read the explanations of your mistakes.'),
}
VERDICT = {  # code: (tr label, en label, color, tr meaning, en meaning)
 'MEM': ('EZBERLE', 'MEMORIZE', (0.79, 0.16, 0.16), 'İşaretli her şeyi birebir bil.', 'Know every marked item exactly.'),
 'KNOW': ('SADECE ŞUNU BİL', 'KNOW THIS', (0.85, 0.42, 0.0), 'Sadece işaretli satırları bil; gerisini okuyup geç.', 'Know the marked lines; read the rest once.'),
 'SKIM': ('GÖZ AT', 'SKIM', (0.11, 0.42, 0.75), 'Hızlıca oku, ezberleme; doğrudan çıkma ihtimali düşük.', 'Read quickly; unlikely to be asked directly.'),
 'SKIP': ('ATLA', 'SKIP', (0.45, 0.47, 0.5), 'Sınavlık içerik yok.', 'Nothing exam-relevant.'),
 'OUT': ('KAPSAM DIŞI', 'OUT OF SCOPE', (0.42, 0.33, 0.6), 'Bu sınavda yok; notlar sonraki sınav için duruyor.', 'Not in this exam; notes kept for the next one.'),
}
ALIAS = {'EZ': 'MEM', 'BIL': 'KNOW', 'GOZ': 'SKIM', 'ATLA': 'SKIP', 'DISI': 'OUT'}  # older Turkish codes
PANEL_BG, YEL, CIRC = (0.965, 0.957, 0.93), (1, 0.83, 0.23), '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮'
CSS = """*{font-family:sans-serif;font-size:10.6px;line-height:1.36;color:#1b1f24} p{margin:0 0 5px 0}
.what{background-color:#e6eef3;padding:0 4px} .n{font-weight:bold;color:#9a6a00} .h{font-weight:bold;font-size:9.6px;color:#4a5562;margin:8px 0 3px 0}
.memo{background-color:#fbe9e7;padding:0 4px} .q{background-color:#eef5ee;padding:0 4px;margin-bottom:6px} .qs{font-weight:bold}
.opt{margin:0 0 1px 10px} .ok{font-weight:bold;color:#1f6b2e} .why{color:#24414e} .tr{color:#a61e1e}
code,pre{font-family:monospace;font-size:9.6px} pre{background-color:#e9e5da;padding:0 3px;margin:2px 0 4px 0}
td{font-size:10px;padding:2px 6px;border-bottom:1px solid #d9d3c4} .th{font-weight:bold;background-color:#e4dfd2;padding:0 6px}"""
EXAM_CSS = """*{font-family:sans-serif;font-size:10.5px;line-height:1.38;color:#15191e} p{margin:0 0 3px 0}
.hdr{border:1px solid #333;padding:6px;margin-bottom:8px} .sec{font-weight:bold;font-size:11.5px;margin:12px 0 5px 0;border-bottom:1px solid #888}
.opt{margin:0 0 1px 14px} .q{margin-bottom:9px} code,pre{font-family:monospace;font-size:9.4px}
pre{background-color:#eeeeee;padding:0 3px;margin:2px 0 3px 14px} .ex{color:#23404c} .src{color:#666;font-size:9.5px}
td{font-size:10px;padding:2px 6px;border-bottom:1px solid #ccc}"""
QB, WARN, ARCH = {}, [], [None]


def hexc(c):
    return '#%02x%02x%02x' % tuple(int(x * 255) for x in c)


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


FOOT_FONT = fitz.Font('helv')


def foot(page, x, y, text):
    """Footer through a TextWriter: insert_text is Latin-1 only and turns ı, ş, ğ into dots."""
    tw = fitz.TextWriter(page.rect, color=(0.45, 0.45, 0.45))
    tw.append((x, y), text, font=FOOT_FONT, fontsize=8)
    page.wrap_contents()  # a Story leaves its own transformation behind
    tw.write_text(page)


def render_pdf(html, dst, footer, css, archive=None, margins=(46, 42, 46, 46)):
    """Flowing HTML -> A4 pages with footers. Every <img> must sit inside a <p>: MuPDF Story can drop the text after a bare <img>
    that moves to a new page. Give no vertical padding to a block with a background colour (a table row included): Story redraws
    that padding as a stray bar on every later page. A block whose id starts with 'keep' (a section heading) never ends a page:
    when nothing follows it there, the layout is redone with that block starting the next page (Story ignores
    page-break-after/-inside: avoid, but honours page-break-before)."""
    mb, tmp, moved = fitz.paper_rect('a4'), dst + '.part', set()
    where = mb + (margins[0], margins[1], -margins[2], -margins[3])
    while True:
        story = fitz.Story(html, user_css=css + ''.join(f'#{i}{{page-break-before:always}}' for i in moved), archive=archive)
        w, more, k, heads = fitz.DocumentWriter(tmp), 1, 0, []
        while more:
            dev = w.begin_page(mb)
            more, _ = story.place(where)
            story.element_positions(lambda e: heads.append((k, e.id, e.rect[3])) if (e.id or '').startswith('keep') and e.open_close & 2 else None)
            story.draw(dev)
            w.end_page()
            k += 1
        w.close()
        d = fitz.open(tmp)
        lone = {i for k, i, y in heads if i not in moved and not any(b[1] >= y - 0.5 for b in d[k].get_text('blocks'))}
        if not lone:
            break
        d.close()
        moved |= lone
    for k, p in enumerate(d):
        foot(p, margins[0], mb.height - 24, f'{footer} - {k + 1}/{d.page_count}')
    d.subset_fonts()
    d.save(dst, garbage=4, deflate=True)
    d.close()
    os.remove(tmp)
    print('written:', rel(dst))


def blocks_pdf(blocks, dst, footer, css, margins=(46, 42, 46, 46)):
    """HTML blocks -> A4 pages with footers. A block (a question, an explanation) is never split across pages; one taller
    than a page is scaled down to fit."""
    mb = fitz.paper_rect('a4')
    w, room = mb.width - margins[0] - margins[2], mb.height - margins[1] - margins[3]
    d, page, y = fitz.open(), None, 0
    for html in blocks:
        spare = fitz.open().new_page(width=w + 10, height=3000).insert_htmlbox(fitz.Rect(0, 0, w, 2900), html, css=css, scale_low=1)[0]
        bh = 2900 - spare + 2
        if page is None or (y + bh > room and y > 0):
            page, y = d.new_page(width=mb.width, height=mb.height), 0
        page.insert_htmlbox(fitz.Rect(margins[0], margins[1] + y, margins[0] + w, margins[1] + min(y + bh, room)), html, css=css, scale_low=0)
        y += bh + 5
    for k, p in enumerate(d):
        foot(p, margins[0], mb.height - 24, f'{footer} - {k + 1}/{d.page_count}')
    d.subset_fonts()
    d.save(dst, garbage=4, deflate=True)
    print('written:', rel(dst))


def parts_html(parts):
    return ''.join(f'<p>{md_inline(t)}</p>' if k == 'p' else f'<pre>{H.escape(t) or " "}</pre>' for k, t in parts)


# ---------------- practice exam ----------------
def exam(path, lang=LANG):
    t = T[lang]
    title, pm, qs = parse_blocks(path)
    name = os.path.splitext(os.path.basename(path))[0]
    title, footer, out = title or name, pm.get('footer', title or name), os.path.join(ROOT, pm.get('out', OUT_EXAM))
    os.makedirs(out, exist_ok=True)
    h = f"<div class='hdr'><p style='font-size:15px;font-weight:bold'>{md_inline(title)}</p>"
    h += ''.join(f'<p>{md_inline(pm[k])}</p>' for k in ('course', 'info') if pm.get(k))
    h += f"<p>{md_inline(pm.get('name-line', 'Name: ______________________   Student ID: ______________   Start: ____   End: ____'))}</p>"
    mc = any(b['opts'] for b in qs)  # an open-ended exam has no answer sheet and no letter key
    # the answer sheet sits in the header box: at the end it can land alone on an otherwise empty page
    rows = ''.join('<tr>' + ''.join(f"<td style='padding:2px 1px;border-bottom:none'>{r * 10 + c + 1} ___</td>" for c in range(10) if r * 10 + c < len(qs)) + '</tr>' for r in range((len(qs) + 9) // 10))
    h += (f"<p style='margin-top:5px'><b>{md_inline(pm.get('sheet', 'Answer sheet'))}</b></p><table style='width:100%;border-collapse:collapse'>{rows}</table>" if mc else '') + '</div>'
    qb, cur = [h], None
    for i, b in enumerate(qs, 1):
        sec = ''
        if b['meta'].get('section') and b['meta']['section'] != cur:
            cur = b['meta']['section']
            sec = f"<p class='sec'>{md_inline(cur)}</p>"  # in the block of its first question, so a heading is never stranded at a page bottom
        no = f'**{i}.**' + (f" ({b['meta']['points']})" if b['meta'].get('points') else '')
        first = [('p', f'{no} ' + b['parts'][0][1])] + b['parts'][1:] if b['parts'] and b['parts'][0][0] == 'p' else [('p', no)] + b['parts']
        qb.append(f"{sec}<div class='q'>{parts_html(first)}" + ''.join(f"<p class='opt'>{k}) {md_inline(v)}</p>" for k, v in b['opts']) + '</div>')
    blocks_pdf(qb, os.path.join(out, f'{name}.pdf'), footer, EXAM_CSS)
    letters = [letter_of(b['meta'].get('answer')) or '-' for b in qs]
    line = ' '.join(f'{i}{a}' + (' ·' if i % 5 == 0 and i < len(qs) else '') for i, a in enumerate(letters, 1))
    dist, cnt = {}, {}
    for b, a in zip(qs, letters):
        dist[b['meta'].get('section', '-')] = dist.get(b['meta'].get('section', '-'), 0) + 1
        cnt[a] = cnt.get(a, 0) + 1
    kb = [f"<p style='font-size:15px;font-weight:bold'>{md_inline(title)} - {t['key']}</p>"
          + (f"<p><b>{t['keyline']}:</b> <code>{line}</code></p><p>{t['howkey']}</p><p><b>{t['letters']}:</b> "
             + ', '.join(f'{x}: {cnt[x]}' for x in sorted(cnt)) + '</p>' if mc else '') +
          f"<table style='width:100%;border-collapse:collapse;margin:6px 0'><tr style='background-color:#e6e6e6'><td><b>{t['unit']}</b></td><td><b>{t['count']}</b></td></tr>"
          + ''.join(f'<tr><td>{md_inline(u)}</td><td>{c}</td></tr>' for u, c in dist.items()) + '</table>']
    for i, (b, a) in enumerate(zip(qs, letters), 1):
        m = b['meta']
        kb.append(f"<div class='q'><p><b>{i}.{f' {a})' if a != '-' else ''}</b> {md_inline(dict(b['opts']).get(a, m.get('answer', '')))}</p>"
                  + (f"<p class='ex'>{md_inline(m['why'])}</p>" if m.get('why') else '')
                  + f"<p class='src'>{t['where']}: {md_inline(m.get('where', '-'))}" + (f" · {t['mirrors']}: {md_inline(m['mirrors'])}" if m.get('mirrors') else '') + '</p></div>')
    blocks_pdf(kb, os.path.join(out, f"{name} - {t['key']}.pdf"), f"{footer} - {t['key']}", EXAM_CSS)
    print('key:', ''.join(letters), '| letters:', dict(sorted(cnt.items())) if mc else 'open-ended, no letter key')


# ---------------- annotated slides + guide ----------------
def lab(v, lang):
    e = VERDICT[v]
    return (e[0], e[3]) if lang == 'tr' else (e[1], e[4])


def spec_paths(args):
    if args in ([], ['all']):
        return sorted(glob.glob(os.path.join(ROOT, 'kb', 'annotations', '*.py')), key=natural)
    return [os.path.abspath(a) for a in args]


def load_spec(path):
    s = importlib.util.spec_from_file_location('spec', path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    spec = m.SPEC
    spec.setdefault('lang', LANG)
    spec.setdefault('unit', os.path.splitext(os.path.basename(path))[0])
    last = spec.get('last_page', spec.get('midterm_last_page'))  # pages after it: out of this exam's scope
    for n, ps in list(spec['pages'].items()):
        ps['v'] = ALIAS.get(ps.get('v', 'SKIP'), ps.get('v', 'SKIP'))
        ps.setdefault('min', 0)
        ps.setdefault('topic', '-')
        if last and n > last and ps['v'] != 'SKIP':
            spec['pages'][n] = dict(ps, v='OUT', min=0)
    return spec


def slug(unit):
    return re.sub(r'[^\w.-]+', '_', unit).strip('_')


def exam_html(code, note, t):
    q = QB.get(code)
    if not q:
        WARN.append(f'question {code} is not in kb/questions.md')
        return f"<div class='q'><p class='qs'>[{code}]</p><p class='why'>{note}</p></div>"
    m = q['meta']
    ans, letter = m.get('answer', ''), letter_of(m.get('answer'))
    body = parts_html(q['parts']) or "<p class='why'>" + t['notext'] + '</p>'
    out = f"<div class='q'><p class='qs'>[{code}] {md_inline(m.get('exam', ''))}</p>{body}"
    out += ''.join(f"<p class='opt{' ok' if k == letter else ''}'>{k}) {md_inline(v)}{'  ✔' if k == letter else ''}</p>" for k, v in q['opts'])
    out += f"<p class='ok'>{t['correct']}: {md_inline(ans)}</p>" if ans else ''
    out += f"<p class='why'>{t['official'] if m.get('key', 'official') == 'official' else t['derived']}: {md_inline(m['why'])}</p>" if m.get('why') else ''
    return out + (f"<p class='why'><b>{t['note']}:</b> {note}</p>" if note else '') + '</div>'


def blocks(ps, t, diagram=None):
    b = [f"<p class='what'><b>{t['what']}</b> {ps['what']}</p>"] if ps.get('what') else []
    if ps.get('notes'):
        b.append(f"<p class='h'>{t['marked'] if ps.get('hl') else t['notes']}</p>")
        b += [f"<p><span class='n'>{CIRC[i] if ps.get('hl') else '•'}</span> {n}</p>" for i, n in enumerate(ps['notes'])]
    b += [diagram] if diagram else []
    b += [f"<p class='h'>{t['memo']}</p><p class='memo'>{ps['memo']}</p>"] if ps.get('memo') else []
    b += [(f"<p class='h'>{t['exam']}</p>" if k == 0 else '') + exam_html(c, n, t) for k, (c, n) in enumerate(ps.get('exam', []))]
    b += [(f"<p class='h'>{t['predict']}</p>" if k == 0 else '') + f"<div class='q'><p class='why'>{x}</p></div>" for k, x in enumerate(ps.get('predict', []))]
    return b + ([f"<p class='h'>{t['trap']}</p><p class='tr'>{ps['trap']}</p>"] if ps.get('trap') else [])


def fits(w, h, html):
    p = fitz.open().new_page(width=w + 20, height=h + 20)
    return p.insert_htmlbox(fitz.Rect(0, 0, w, h), html, css=CSS, archive=ARCH[0], scale_low=1)[0] >= 0


def pack(bl, w, h):
    taken = []
    for i, x in enumerate(bl):
        if not fits(w, h, ''.join(taken + [x])):
            return (taken, bl[i:]) if taken else ([x], bl[i + 1:])
        taken.append(x)
    return taken, []


def mermaid(src, tmp, name, width):
    if not shutil.which('mmdc'):
        WARN.append(f'{name}: mmdc not installed, diagram skipped')
        return None
    mmd, png, cfg = (os.path.join(tmp, name + x) for x in ('.mmd', '.png', '.json'))
    open(mmd, 'w', encoding='utf-8').write(src)
    open(cfg, 'w').write('{"themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px"}}')
    r = subprocess.run(['mmdc', '-i', mmd, '-o', png, '-b', 'white', '-t', 'neutral', '-w', '900', '-s', '2', '-c', cfg], capture_output=True)
    if r.returncode:
        WARN.append(f'{name}: mermaid failed: {r.stderr.decode()[:200]}')
        return None
    return f"<p style='margin:0'><img src='{os.path.basename(png)}' style='width:{width}'/></p>"


def find(page, phrase, pno):
    hits, words = page.search_for(phrase), phrase.split()
    if words:  # search_for ignores case: keep hits whose first or last word matches exactly
        hits = [r for r in hits if any(w in page.get_textbox(r + (-1, -1, 1, 1)) for w in (words[0], words[-1]))]
    if not hits:
        WARN.append(f's.{pno}: not found -> {phrase!r}')
    return hits


def draw_marks(page, w, h, ps, pno, t):
    pix = page.get_pixmap(clip=fitz.Rect(0, 0, w, h), dpi=12)
    light = sum(sum(pix.samples[i:i + 3]) / 3 for i in range(0, len(pix.samples), pix.n)) / (pix.width * pix.height) > 140
    mark, num_col = ((0.88, 0.33, 0.0), (1, 1, 1)) if light else (YEL, (0.1, 0.1, 0.1))
    shade, op = ((1, 1, 1), 0.72) if light else ((0, 0, 0), 0.62)
    for a, b in ps.get('dim', []):
        ra, rb = find(page, a, pno), find(page, b, pno)
        if ra and rb:
            r = fitz.Rect(ra[0]) | rb[-1]
            for blk in page.get_text('blocks'):
                if fitz.Rect(blk[:4]).intersects(r) and fitz.Rect(blk[:4]).width < w * 0.6:
                    r |= fitz.Rect(blk[:4])
            r = fitz.Rect(r.x0 - 8, r.y0 - 6, r.x1 + 8, r.y1 + 6)
            page.draw_rect(r, color=None, fill=shade, fill_opacity=op)
            page.insert_text((r.x1 - 30, r.y0 + 11), t['dim'], fontsize=9, color=(0.55, 0.55, 0.55))
    seen = set()
    for phrase, num in ps.get('hl', []):
        for q in find(page, phrase, pno):
            r = fitz.Rect(q.x0 - 2.5, q.y0 - 1.5, q.x1 + 2.5, q.y1 + 1.5)
            page.draw_rect(r, color=mark, width=1.3, radius=0.15)
            if num not in seen:
                seen.add(num)
                cx = r.x0 - 8 if r.x0 > 14 else r.x0 + 6
                page.draw_circle((cx, r.y0 + 1), 6.8, color=None, fill=mark)
                page.insert_text((cx - (2.6 if num < 10 else 5), r.y0 + 4.1), str(num), fontsize=8.6, fontname='hebo', color=num_col)
    if ps['v'] in ('SKIP', 'OUT') and ps.get('dimall', True):
        page.draw_rect(fitz.Rect(0, 0, w, h), color=None, fill=shade, fill_opacity=0.55)


def named(ps):
    return f" · {H.escape(ps['topic'])}" if ps['topic'] not in ('', '-') else ''


def header(page, x0, y, spec, pno, ps, cont=False):
    t, (label, _) = T[spec['lang']], lab(ps['v'], spec['lang'])
    tw = fitz.get_text_length(label.translate(str.maketrans('ŞİÖÜÇĞ', 'SIOUCG')), 'hebo', 10.5) + 16
    tag = fitz.Rect(x0, y, x0 + tw, y + 18)
    page.draw_rect(tag, color=None, fill=VERDICT[ps['v']][2], radius=0.18)
    page.insert_htmlbox(tag + (0, 3, 0, 0), f"<p style='text-align:center;color:#fff;font-weight:bold;font-size:10.5px'>{label}</p>", css=CSS)
    page.insert_htmlbox(fitz.Rect(x0 + tw + 10, y + 3, x0 + 700, y + 20), f"<p style='color:#5b6470;font-size:10.5px'>~{ps['min']:g} {t['mins']} · "
                        f"{H.escape(spec['unit'])} s.{pno}{t['cont'] if cont else ''}{named(ps)} · {t['done']}</p>", css=CSS)


def plan_rows(spec):
    t = T[spec['lang']]
    rows = ''.join(f"<tr><td>s.{n}</td><td style='color:{hexc(VERDICT[p['v']][2])};font-weight:bold'>{lab(p['v'], spec['lang'])[0]}</td>"
                   f"<td>{p['min']:g} {t['mins']}</td><td>{H.escape(p['topic'])}</td><td>[  ]</td></tr>" for n, p in sorted(spec['pages'].items()))
    return (f"<table style='width:100%;border-collapse:collapse'><tr>{''.join(f"<td class='th'>{h}</td>" for h in (t['page'], t['verdict'], t['time'], t['topic'], t['check']))}</tr>{rows}</table>")


def intro_html(spec):
    t, total = T[spec['lang']], sum(p['min'] for p in spec['pages'].values())
    leg = ''.join(f"<p><b style='color:{hexc(v[2])}'>{lab(k, spec['lang'])[0]}</b>: {lab(k, spec['lang'])[1]}</p>" for k, v in VERDICT.items())
    return (f"<p style='font-size:19px;font-weight:bold'>{H.escape(spec['unit'])} · {H.escape(spec.get('title', ''))}</p>"
            + (f"<p class='what'><b>{t['oneline']}</b> {spec['essence']}</p>" if spec.get('essence') else '') + (f"<p>{spec['why']}</p>" if spec.get('why') else '')
            + f"<p style='color:#4a5562'>{t['total'].format(m=f'{total:g}', h=spec.get('hits', '-'))}</p><p class='h'>{t['howto']}</p><p>{t['howto_text']}</p>{leg}")


def annotated(spec, src, tmp):
    t, out, index = T[spec['lang']], fitz.open(), {}
    w0, h0 = src[0].rect.width, src[0].rect.height
    pw = round(max(380, min(520, 0.52 * w0)))
    cover = out.new_page(width=w0 + pw, height=h0)
    cover.draw_rect(cover.rect, color=None, fill=PANEL_BG)
    cover.insert_htmlbox(fitz.Rect(30, 24, (w0 + pw) * 0.45, h0 - 14), intro_html(spec), css=CSS, scale_low=0)
    cover.insert_htmlbox(fitz.Rect((w0 + pw) * 0.47, 24, w0 + pw - 30, h0 - 14), plan_rows(spec), css=CSS, scale_low=0)
    WARN.extend(f'spec page {n} > {src.page_count} pages in the source' for n in spec['pages'] if n > src.page_count)
    for i in range(src.page_count):
        pno, (w, h) = i + 1, (src[i].rect.width, src[i].rect.height)
        ps = spec['pages'].get(pno, {'v': 'SKIP', 'min': 0, 'topic': '-'})
        pg = out.new_page(width=w + pw, height=h)
        index[pno] = pg.number
        pg.show_pdf_page(fitz.Rect(0, 0, w, h), src, i)
        draw_marks(pg, w, h, ps, pno, t)
        pg.draw_rect(fitz.Rect(w, 0, w + pw, h), color=None, fill=PANEL_BG)
        header(pg, w + 14, 12, spec, pno, ps)
        img = mermaid(ps['diagram'], tmp, f'a{pno}', '100%') if ps.get('diagram') else None
        taken, rest = pack(blocks(ps, t, img), pw - 28, h - 50)
        if rest:
            taken.append(f"<p style='color:#a61e1e;font-weight:bold'>{t['nextp']}</p>")
        pg.insert_htmlbox(fitz.Rect(w + 14, 40, w + pw - 14, h - 8), ''.join(taken), css=CSS, archive=ARCH[0], scale_low=0)
        while rest:  # overflow: extra two-column page right after the slide
            cp = out.new_page(width=w + pw, height=h)
            cp.draw_rect(cp.rect, color=None, fill=PANEL_BG)
            header(cp, 24, 14, spec, pno, ps, cont=True)
            colw = (w + pw - 72) / 2
            for c in range(2):
                if rest:
                    taken, rest = pack(rest, colw, h - 56)
                    cp.insert_htmlbox(fitz.Rect(24 + c * (colw + 24), 44, 24 + c * (colw + 24) + colw, h - 10), ''.join(taken), css=CSS, archive=ARCH[0], scale_low=0)
    os.makedirs(os.path.join(ROOT, OUT_ANN), exist_ok=True)
    dst = os.path.join(ROOT, OUT_ANN, f"{slug(spec['unit'])}_annotated.pdf")
    out.subset_fonts()
    out.save(dst, garbage=4, deflate=True, deflate_fonts=True, use_objstms=1)
    print('written:', rel(dst))
    return out, index


def guide(spec, ann, index, src, tmp):
    t, body = T[spec['lang']], intro_html(spec) + plan_rows(spec)
    for i in range(src.page_count):
        pno = i + 1
        ps = spec['pages'].get(pno, {'v': 'SKIP', 'min': 0, 'topic': '-'})
        body += (f"<p id='keep{pno}' style='font-size:13.5px;font-weight:bold;margin-top:16px;border-bottom:1px solid #888'>s.{pno}{named(ps)} · "
                 f"<span style='color:{hexc(VERDICT[ps['v']][2])}'>{lab(ps['v'], spec['lang'])[0]}</span> · ~{ps['min']:g} {t['mins']}</p>")
        if ps['v'] in ('SKIP', 'OUT'):
            body += f"<p style='color:#666'>{(' '.join(ps.get('notes', [])) or t['skipped']) if ps['v'] == 'SKIP' else t['outside']}</p>"
            continue
        ann[index[pno]].get_pixmap(clip=fitz.Rect(0, 0, src[i].rect.width, src[i].rect.height), dpi=110).save(os.path.join(tmp, f'g{pno}.png'))
        body += f"<p style='margin:0'><img src='g{pno}.png' style='width:100%'/></p>"
        body += ''.join(blocks(ps, t, mermaid(ps['diagram'], tmp, f'g{pno}d', '75%') if ps.get('diagram') else None))
    os.makedirs(os.path.join(ROOT, OUT_GUIDE), exist_ok=True)
    render_pdf(body, os.path.join(ROOT, OUT_GUIDE, f"{slug(spec['unit'])}_{t['guide']}.pdf"), f"{spec['unit']} {t['guide']}",
               CSS + '*{font-size:10.8px}', archive=ARCH[0], margins=(42, 40, 42, 46))


def build(path):
    spec = load_spec(path)
    src = fitz.open(os.path.join(ROOT, spec['source']))
    with tempfile.TemporaryDirectory() as tmp:
        ARCH[0] = fitz.Archive(tmp)
        ann, index = annotated(spec, src, tmp)
        guide(spec, ann, index, src, tmp)


def coverage():
    placed, in_scope = {}, set()
    for p in spec_paths(['all']):
        spec = load_spec(p)
        for n, ps in spec['pages'].items():
            for code, _ in ps.get('exam', []):
                placed.setdefault(code, []).append(f"{spec['unit']} s.{n}")
                in_scope |= {code} if ps['v'] != 'OUT' else set()
    waived = {c for c, q in QB.items() if q['meta'].get('place', '').startswith('none')}
    print(f'{len(QB)} questions in kb/questions.md · placed: {len(set(QB) & set(placed))} · waived (place: none): {len(waived)}')
    print('NOT PLACED:', ', '.join(sorted(set(QB) - set(placed) - waived, key=natural)) or '-')
    print('UNKNOWN CODES in specs:', ', '.join(sorted(set(placed) - set(QB), key=natural)) or '-')
    for folder, need in ((OUT_ANN, set(placed)), (OUT_GUIDE, in_scope)):
        text = ''
        for f in glob.glob(os.path.join(ROOT, folder, '*.pdf')):
            with fitz.open(f) as d:
                text += ' '.join(pg.get_text() for pg in d)
        text = re.sub(r'\s+', ' ', text)
        print(f'NOT VISIBLE in {folder}/:', ', '.join(sorted((c for c in need if f'[{c}]' not in text), key=natural)) or '-')


def merge(name):
    out, toc = fitz.open(), []
    for p in spec_paths(['all']):
        spec = load_spec(p)
        f = os.path.join(ROOT, OUT_GUIDE, f"{slug(spec['unit'])}_{T[spec['lang']]['guide']}.pdf")
        if os.path.exists(f) and os.path.basename(f) != name:
            toc.append([1, f"{spec['unit']} · {spec.get('title', '')}", out.page_count + 1])
            with fitz.open(f) as d:
                out.insert_pdf(d)
    out.set_toc(toc)
    try:
        out.rewrite_images(quality=78, lossy=True, lossless=True)
    except Exception as e:  # older PyMuPDF
        WARN.append(f'image compression skipped: {e}')
    out.subset_fonts()
    out.save(os.path.join(ROOT, OUT_GUIDE, name), garbage=4, deflate=True, deflate_fonts=True, use_objstms=1)
    print('written:', rel(os.path.join(ROOT, OUT_GUIDE, name)), f'({out.page_count} pages)')


if __name__ == '__main__':
    a = sys.argv[1:] or ['-h']
    QB.update(load_questions())
    if a[0] == 'annotate':
        for p in spec_paths(a[1:]):
            build(p)
    elif a[0] == 'coverage':
        coverage()
    elif a[0] == 'merge':
        merge(a[1] if len(a) > 1 else 'Guide.pdf')
    elif a[0] == 'exam' and len(a) > 1:
        exam(a[1])
    else:
        print(__doc__)
    for w in dict.fromkeys(WARN):
        print('  WARN', w)
