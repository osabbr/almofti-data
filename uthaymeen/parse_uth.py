"""Parse OpenITI cleaned mARkdown of Ibn Uthaymeen fatwa books (Majmu 12293, Nur ala al-Darb 2300) into Q/A records."""
import re, sys, json, collections

SRC, OUT, BOOK = sys.argv[1], sys.argv[2], sys.argv[3]   # BOOK in {majmu, noor}
raw = open(SRC, encoding='utf-8').read()
body = raw.split('#META#Header#End#', 1)[1]
PAGE_RE = re.compile(r'PageV(\d+)P(\d+)')
MS_RE = re.compile(r'\s*\bms\d{4,}\b\s*')

# ---- tokens -> paragraphs with start/end page ordinals (content before marker belongs to that page)
toks, ordinal = [], 0
for line in body.split('\n'):
    line = MS_RE.sub(' ', line).rstrip()
    if not line.strip(): continue
    if line.startswith('###'):
        toks.append(('start', 'toc')); rest = re.sub(r'^###\s*[|$]+\s*', '', line)
    elif line.startswith('~~'):
        rest = line[2:]
    elif line.startswith('#'):
        rest = line.lstrip('#')
        if PAGE_RE.fullmatch(rest.strip()):
            m = PAGE_RE.fullmatch(rest.strip()); ordinal += 1
            toks.append(('page', (int(m.group(1)), int(m.group(2)), ordinal))); continue
        toks.append(('start', 'para'))
    else:
        rest = line
    pos = 0
    for m in PAGE_RE.finditer(rest):
        seg = rest[pos:m.start()]
        if seg.strip(): toks.append(('text', seg.strip()))
        ordinal += 1; toks.append(('page', (int(m.group(1)), int(m.group(2)), ordinal))); pos = m.end()
    if rest[pos:].strip(): toks.append(('text', rest[pos:].strip()))

nxt, carry = [None] * len(toks), None
for i in range(len(toks) - 1, -1, -1):
    if toks[i][0] == 'page': carry = toks[i][1]
    nxt[i] = carry
paras, cur = [], None
for i, (k, v) in enumerate(toks):
    if k == 'start':
        cur = {'kind': v, 'parts': [], 'start': None, 'end': None}; paras.append(cur)
    elif k == 'text':
        if cur is None: cur = {'kind': 'para', 'parts': [], 'start': None, 'end': None}; paras.append(cur)
        cur['parts'].append(v)
        if cur['start'] is None: cur['start'] = nxt[i]
        cur['end'] = nxt[i]
paras = [p for p in paras if p['parts']]
for p in paras: p['text'] = re.sub(r'\s+', ' ', ' '.join(p['parts'])).strip()

ANS_RE = re.compile(r'^فأجاب(?!ه|\s*(?:البدعي|رب\s|النبي|الرسول|رسول))[^:]{0,70}?:\s*')
Q_START_MAJMU = re.compile(r'^(?:س\s*\d*\s*:\s*)?(?:\d+\s+)*(?:\(?\s*\d+\s*\)?\s*[-.]?\s*)?و?سئل(?!\s*(?:الإمام|الامام|أعرابي|اعرابي|النبي|رسول|ابن\s|أبو\s|أبا\s|أحمد|مالك|الشافعي|علي\s|عمر\s|بعض|عن\s+النبي|عن\s+رسول|شيخ\s+الإسلام))')
LIST_HEAD = re.compile(r'^(?:\(?\d+\)?\s*[-.)]|[أ-ي]\s*[-)]|(?:أولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|تاسعا|عاشرا)\s*[:\-]?)')
TERMINAL = re.compile(r'[.؟?!:»)\]}]\s*$')
ans_idx = [i for i, p in enumerate(paras) if p['kind'] == 'para' and ANS_RE.match(p['text'])]

NUM_HEAD = re.compile(r'^\d+\s*-?\s*$')
FOLLOWUP = re.compile(r'^فضيلة الشيخ\s*:')
def find_qstart(i, lo):
    """index where the question of the answer at paras[i] starts (lo = first index after previous answer start)"""
    if BOOK == 'majmu':
        for j in range(i - 1, lo - 1, -1):
            if Q_START_MAJMU.match(paras[j]['text']): return j, 'sual'
    for j in range(i - 1, lo - 1, -1):
        if BOOK == 'noor' and paras[j]['kind'] == 'toc' and NUM_HEAD.match(paras[j]['text']) and j + 1 < i: return j + 1, 'after_number_heading'
        if paras[j]['kind'] == 'toc' and not LIST_HEAD.match(paras[j]['text']): return j, 'heading'
    if BOOK == 'noor' and i - 1 >= lo:
        p = paras[i - 1]
        if p['kind'] == 'para' and FOLLOWUP.match(p['text']): return i - 1, 'followup'
        if p['kind'] == 'para' and p['text'].rstrip().endswith(('؟', '?')): return i - 1, 'question_paragraph'
    return None, None

units, stats = [], collections.Counter()
qstarts = []
prev = 0
for k, i in enumerate(ans_idx):
    lo = ans_idx[k - 1] + 1 if k > 0 else 0
    qs, how = find_qstart(i, lo)
    qstarts.append((qs, how))

def strip_q(t):
    t = re.sub(r'^[سص]\s*\d*\s*(?:\(\*\))?\s*:?\s*(?=و?سئل|و?سأل)', '', t)
    t = re.sub(r'^س\s*\d*\s*:\s*', '', t)
    t = re.sub(r'^[سص]?\s*\d+\s*:\s*', '', t)
    t = re.sub(r'^\$?\s*(?:\d+\s*[/)]?\s+)*\(?\s*\d+\s*\)?\s*[-./]?\s*(?=و?سئل|و?سأل)', '', t)
    return t

SPAN = re.compile(r'</?span[^>]*>')
def tidy(lines):
    lines = [SPAN.sub('', x).strip() for x in lines]
    lines = [x for x in lines if x]
    while lines and re.match(r'^(?:رسالة|\.{2,}|-)\s*$', lines[0]): lines.pop(0)
    return '\n'.join(lines).strip()

records = []
SEQ = collections.Counter()
for k, i in enumerate(ans_idx):
    qs, how = qstarts[k]
    if qs is None: stats['no_question_found'] += 1; continue
    # answer runs until next unit's question start (or next answer if that has no question)
    if k + 1 < len(ans_idx):
        nqs, _ = qstarts[k + 1]
        end = nqs if nqs is not None else ans_idx[k + 1]
    else:
        end = len(paras)
    seg = paras[i:end]
    # trim trailing section headings / short title lines that belong to the next section
    trailing = []
    while len(seg) > 1 and (seg[-1]['kind'] == 'toc' and not LIST_HEAD.match(seg[-1]['text']) or (len(seg[-1]['text']) < 60 and not TERMINAL.search(seg[-1]['text']) and not LIST_HEAD.match(seg[-1]['text']))):
        trailing.append(seg.pop())
    # cut at a section boundary: a non-list heading that follows a complete sentence (essays / new chapters are not Q/A)
    for n in range(1, len(seg)):
        p, prevp = seg[n], seg[n - 1]
        if p['kind'] == 'toc' and not LIST_HEAD.match(p['text']) and TERMINAL.search(prevp['text']):
            stats['cut_at_section'] += 1; seg = seg[:n]; break
        if re.match(r'^(?:بسم الله الرحمن الرحيم\s*$|\*\s*\*\s*\*|رسالة\s*$|-\s*$)', p['text']):
            stats['cut_at_essay'] += 1; seg = seg[:n]; break
    # build answer with inline list headings
    a_lines, merge_next = [], False
    for p in seg:
        t = p['text']
        if p is seg[0]: t = ANS_RE.sub('', t)
        if p['kind'] == 'toc':
            if a_lines: a_lines[-1] += ' ' + t
            else: a_lines.append(t)
            merge_next = True; continue
        if merge_next and a_lines: a_lines[-1] += ' ' + t
        else: a_lines.append(t)
        merge_next = False
    q_paras = paras[qs:i]
    q_lines = [strip_q(p['text']) if n == 0 else p['text'] for n, p in enumerate(q_paras)]
    if how == 'followup' and records:
        q_lines = [records[-1]['question']] + q_lines
    m = re.match(r'^(?:س\s*(\d+)\s*:|\(?\s*(\d+)\s*\)?\s*[-.]?\s*(?=و?سئل))', paras[qs]['text'])
    fno = int(m.group(1) or m.group(2)) if m else None
    sv, sp, so = q_paras[0]['start']; ev, ep, _ = seg[-1]['end']
    # section: nearest non-list heading before the question start that is not itself the question
    sec = None
    for j in range(qs - 1, max(qs - 40, -1), -1):
        if paras[j]['kind'] == 'toc' and not LIST_HEAD.match(paras[j]['text']) and not Q_START_MAJMU.match(paras[j]['text']):
            if j < (ans_idx[k - 1] if k > 0 else 0): break
            sec = paras[j]['text']; break
    key = (sv, sp); SEQ[key] += 1
    stats[how] += 1
    qtxt, atxt = tidy(q_lines), tidy(a_lines)
    if len(atxt) < 3 or len(qtxt) < 8: stats['dropped_empty'] += 1; SEQ[key] -= 1; continue
    records.append({'book': BOOK, 'unit_no': fno, 'volume': int(sv), 'page': int(sp), 'end_volume': int(ev), 'end_page': int(ep),
                    'ordinal': so, 'seq_on_page': SEQ[key], 'question': qtxt, 'answer': atxt,
                    'section': sec, 'kind': how})
with open(OUT, 'w', encoding='utf-8') as f:
    for r in records: f.write(json.dumps(r, ensure_ascii=False) + '\n')
print(BOOK, 'answers', len(ans_idx), 'records', len(records), dict(stats), 'page markers', ordinal)

if len(sys.argv) > 4:
    import random; random.seed(2)
    miss = [k for k in range(len(ans_idx)) if qstarts[k][0] is None]
    for k in random.sample(miss, min(6, len(miss))):
        i = ans_idx[k]; lo = ans_idx[k-1] if k > 0 else 0
        print('--- miss; paras between prev answer and this answer:', i - lo - 1)
        for p in paras[max(lo, i-3):i+1]: print('   ', p['kind'], '|', p['text'][:140])
    vals = collections.Counter(r['page'] for r in records); print('page value spread', len(vals), vals.most_common(5))
