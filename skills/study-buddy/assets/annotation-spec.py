# One unit's annotated slides: copy to kb/annotations/<unit>.py, fill, then `python3 tools/render.py annotate kb/annotations/<unit>.py`.
# Verdict 'v': MEM (ezberle) · KNOW (sadece şunu bil) · SKIM (göz at) · SKIP (atla) · OUT (kapsam dışı). Pages left out of 'pages' count as SKIP.
# 'hl' phrases are copied exactly from kb/text; the number ties a highlight to the note with the same number. Notes may contain <b>, <code>.
SPEC = {
 'source': 'Lecture Notes/Day_3.pdf', 'unit': 'Day 3', 'title': 'Networking Fundamentals',
 'hits': '9 soru (bu dönem Quiz 1: 5, geçen dönem: 4)', 'essence': '<günün tek cümlelik özü>',
 'why': '<neden önemli, neler çıktı>', 'last_page': None,  # kapsam bir sayfada bitiyorsa o sayı; sonrası OUT
 'pages': {
  15: {'v': 'MEM', 'min': 2, 'topic': 'Packets vs flows', 'what': '<slayt ne anlatıyor>',
       'hl': [('Best for: Detailed incident investigation', 1), ('Best for: Continuous threat hunting', 2)],
       'notes': ['<1 numaralı işaretin detaylı açıklaması>', '<2 numaralı>'],
       'memo': '<birebir ezberlenecek satır>',
       'exam': [('PQ1-15', '<neden bu cevap, çeldiriciler neden yanlış>')],  # soru kodu; metin kb/questions.md'den gelir
       'predict': ['<tahmini soru>'], 'trap': '<çeldirici>',
       'dim': [('<atlanacak bölgenin ilk ifadesi>', '<son ifadesi>')], 'diagram': None},  # diagram: mermaid metni
 }}
