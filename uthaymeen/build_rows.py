import json, re, hashlib, os, collections
W = '/home/claude/work/uth'; OUT = '/home/claude/almofti-data/uthaymeen'
BOOKS = {
  'majmu': dict(shamela=12293, slug='majmu-fatawa', name='مجموع فتاوى ورسائل ابن عثيمين',
                src='OpenITI 1425AH @ 6d71d2af1be5a49f1db3b52cdda15ea11da569de, file 1421MuhammadCuthaymin.MajmucFatawa.Shamela0012293-ara1 (Shamela 12293)'),
  'noor':  dict(shamela=2300, slug='nur-ala-al-darb', name='فتاوى نور على الدرب لابن عثيمين',
                src='OpenITI 1425AH @ 6d71d2af1be5a49f1db3b52cdda15ea11da569de, file 1421MuhammadCuthaymin.FatawaNurCalaDarb.Shamela0002300-ara1 (Shamela 2300, auto-numbered pages)'),
}
def norm(x): return re.sub(r'[\W_]+', '', x)
NAME = r'(?:(?:فضيلة|فضيلته|فضلية|قضيلة|ضيلة|فضلته|فضلة|فصيلة|سماحة)\s*)?(?:الشيخ\s*)?(?:محمد\s+بن\s+صالح\s+العثيمين\s*)?'
DUA = r'(?:رحمه|حفظه|رعاه|جزاه|وفقه)\s+الله(?:\s+تعالى)?\s*'
def hon(close): return NAME + r'(?:[-–_]\s*[^-–_:؟?\n]{2,60}?\s*[-–_]' + ('' if close else '?') + r'\s*|' + DUA + r')?(?:أيضا\s*)?'
P1 = re.compile(r'^و?سئل\s*' + hon(False) + r':\s*-?\s*')
P2 = re.compile(r'^و?سئل\s*' + hon(True) + r'(?=(?:عن|عما|عمن|عم|هل|ما|كيف|إذا|من|متى|أين|لماذا|أيهما)\b)')
def strip_prefix(q):
    q2 = P1.sub('', q, count=1)
    if q2 == q: q2 = P2.sub('', q, count=1)
    if q2 == q:
        m = re.match(r'^(و?سئل[^:\n]{0,70}):\s*-?\s*', q)
        if m and re.search(r'الله|فضيل|الشيخ', m.group(1)) and not re.search(r'(?:^|\s)(?:هل|ما|عن|حكم|عما|عمن)\s|[؟?]', m.group(1)): q2 = q[m.end():]
    return q2 if len(q2) >= 8 else q
def title_of(q):
    q = re.sub(r'\s+', ' ', q).strip()
    return q if len(q) <= 100 else q[:99].rstrip() + '…'
seen = {}; report = {}
for b, meta in BOOKS.items():
    R = [json.loads(l) for l in open(f'{W}/{b}.jsonl', encoding='utf-8')]
    full, rows = [], []; dup_in, dup_x = 0, 0
    for r in R:
        key = norm(r['question'])[:300] + '|' + norm(r['answer'])
        if key in seen:
            if seen[key] == b: dup_in += 1
            else: dup_x += 1
            continue
        seen[key] = b
        pid = r['ordinal'] - 1
        if b == 'majmu':
            frag = f"uth-majmu-v{r['volume']:02d}p{r['page']:03d}-{r['seq_on_page']}"
            pg = f"{r['volume']}/{r['page']}" + (f"-{r['end_page']}" if r['end_volume'] == r['volume'] and r['end_page'] != r['page'] else (f" - {r['end_volume']}/{r['end_page']}" if r['end_volume'] != r['volume'] else ''))
            ref = f"{meta['name']} ({pg})"
        else:
            frag = f"uth-noor-{r['ordinal']}-{r['seq_on_page']}"
            ref = meta['name']
        url = f"https://shamela.ws/book/{meta['shamela']}/{pid}#{frag}"
        rec = dict(r, shamela_page_id=pid, url=url); rec.pop('book', None)
        full.append(rec)
        qt = strip_prefix(r['question'])
        rows.append(dict(url=url, title=title_of(qt), question_text=qt, answer_text=r['answer'], attributed_reference=ref))
    assert len({x['url'] for x in rows}) == len(rows)
    d = f"{OUT}/{meta['slug']}"; os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(f'{d}/{f}')
    with open(f'{d}/fatawa-full.jsonl', 'w', encoding='utf-8') as f:
        for x in full: f.write(json.dumps(x, ensure_ascii=False) + '\n')
    parts, cur, size = [], [], 0
    for x in rows:
        s = json.dumps(x, ensure_ascii=False) + '\n'
        if size + len(s.encode()) > 7_000_000 and cur: parts.append(cur); cur, size = [], 0
        cur.append(s); size += len(s.encode())
    parts.append(cur)
    for k, p in enumerate(parts, 1): open(f'{d}/rows-{k:02d}.jsonl', 'w', encoding='utf-8').write(''.join(p))
    hs = sorted(hashlib.md5('\x1f'.join([x['url'], x['title'], x['question_text'], x['answer_text'], x['attributed_reference']]).encode()).hexdigest() for x in rows)
    man = dict(rows=len(rows), parts=[len(p) for p in parts], checksum_md5=hashlib.md5(''.join(hs).encode()).hexdigest(), source=meta['src'],
               dropped_duplicates_within_book=dup_in, dropped_duplicates_of_other_book=dup_x)
    json.dump(man, open(f'{d}/manifest.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    report[b] = man
print(json.dumps(report, ensure_ascii=False, indent=1))
