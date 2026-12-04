import json, re, glob, collections
def title_of(q):
    q = re.sub(r'\s+', ' ', q).strip()
    return q if len(q) <= 100 else q[:99].rstrip() + '…'
out = {}
# A. Lajna: titles that start with the formal preamble
R = [json.loads(l) for p in sorted(glob.glob('/home/claude/almofti-data/lajna/collection-*/rows-*.jsonl')) for l in open(p, encoding='utf-8')]
how = collections.Counter()
for r in R:
    if not (r['title'].startswith('الحمد لله') or re.match(r'^ف?قد اطلعت اللجنة', r['title'])): continue
    q = re.sub(r'\s+', ' ', r['question_text'])
    rules = [('nassuh', r'نص[^:]{0,25}:\s*'), ('beshaan', r'بشأن\s+'),
             ('mutadamman', r'(?:تضمنت المعاملة السؤال عن|السؤال عن|المتضمنة?\s+(?:أن\s+)?)'),
             ('wabaad', r'وبعد\s*:\s*(?:ف?قد\s+اطلعت\s+اللجنة\s+الدائمة\s+للبحوث\s+العلمية\s+والإفتاء[،,]?\s+على\s+)?ف?'),
             ('start', r'^(?:ف?قد\s+اطلعت\s+اللجنة\s+الدائمة\s+للبحوث\s+العلمية\s+والإفتاء[،,]?\s+على\s+)')]
    t = q; tag = 'none'
    for tag_, rx in rules:
        m = re.search(rx, q)
        if m: t = q[m.end():]; tag = tag_; break
    how[tag] += 1
    t = re.sub(r'^[\s"«(]+', '', t)
    if len(t) >= 15: out[r['url']] = title_of(t)
print('lajna', dict(how), 'new titles', len(out))
# B. Nur followups: title from the follow-up line itself
F = [json.loads(l) for l in open('/home/claude/almofti-data/uthaymeen/nur-ala-al-darb/fatawa-full.jsonl', encoding='utf-8')]
nf = 0
for r in F:
    if r['kind'] != 'followup': continue
    last = r['question'].split('\n')[-1]
    last = re.sub(r'^فضيلة الشيخ\s*:?\s*', '', last).strip()
    if len(last) >= 8: out[r['url']] = title_of(last); nf += 1
print('noor followups', nf)
json.dump(out, open('new_titles.json', 'w', encoding='utf-8'), ensure_ascii=False)
# duplicates check against all titles of the same imports
cur = {}
for p in glob.glob('/home/claude/almofti-data/lajna/collection-*/rows-*.jsonl') + glob.glob('/home/claude/almofti-data/uthaymeen/*/rows-*.jsonl'):
    dom = 'lajna' if '/lajna/' in p else 'uth'
    for l in open(p, encoding='utf-8'):
        r = json.loads(l); cur[r['url']] = (dom, out.get(r['url'], r['title']))
norm = lambda t: re.sub(r'[؟?!.،:]', '', re.sub(r'\s+', ' ', t.strip()))
c = collections.Counter((d, norm(t)) for d, t in cur.values())
print('rows still sharing a title: lajna', sum(v for (d, _), v in c.items() if v > 1 and d == 'lajna'), 'uth', sum(v for (d, _), v in c.items() if v > 1 and d == 'uth'))
import random; random.seed(3)
for u in random.sample(list(out), 6): print(' ', u.split('#')[1], '|', out[u][:90])
