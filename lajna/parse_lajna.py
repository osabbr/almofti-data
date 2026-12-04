import re, sys, json, collections

SRC, OUT = sys.argv[1], sys.argv[2]
raw = open(SRC, encoding='utf-8').read()
body = raw.split('#META#Header#End#', 1)[1]

PAGE_RE = re.compile(r'PageV(\d+)P(\d+)')
MS_RE = re.compile(r'\s*\bms\d{4,}\b\s*')

# ---------- pass 1: token stream
toks = []   # ('start', kind) | ('text', s) | ('page', (v,p,ord))
ordinal = 0
after_page = False
for line in body.split('\n'):
    line = MS_RE.sub(' ', line).rstrip()
    if not line.strip():
        continue
    if line.startswith('### |'):
        toks.append(('start', 'toc')); rest = line[5:]
    elif line.startswith('~~'):
        rest = line[2:]
    elif line.startswith('#'):
        rest = line.lstrip('#')
        if PAGE_RE.fullmatch(rest.strip()):
            after_page = True
            m = PAGE_RE.fullmatch(rest.strip()); ordinal += 1
            toks.append(('page', (int(m.group(1)), int(m.group(2)), ordinal)))
            continue
        else:
            toks.append(('start', 'para_after_page' if after_page else 'para'))
            after_page = False
    else:
        rest = line
    pos = 0
    for m in PAGE_RE.finditer(rest):
        seg = rest[pos:m.start()]
        if seg.strip(): toks.append(('text', seg.strip()))
        ordinal += 1
        toks.append(('page', (int(m.group(1)), int(m.group(2)), ordinal)))
        pos = m.end()
    seg = rest[pos:]
    if seg.strip(): toks.append(('text', seg.strip()))

# ---------- pass 2: next page marker for every token (end-of-page convention)
nxt = [None] * len(toks)
carry = None
for i in range(len(toks) - 1, -1, -1):
    if toks[i][0] == 'page':
        carry = toks[i][1]
    nxt[i] = carry

# ---------- pass 3: paragraphs with start/end page
paras = []
cur = None
for i, (k, v) in enumerate(toks):
    if k == 'start':
        cur = {'kind': v, 'parts': [], 'start': None, 'end': None}
        paras.append(cur)
    elif k == 'text':
        if cur is None:
            cur = {'kind': 'para', 'parts': [], 'start': None, 'end': None}
            paras.append(cur)
        cur['parts'].append(v)
        if cur['start'] is None: cur['start'] = nxt[i]
        cur['end'] = nxt[i]
paras = [p for p in paras if p['parts']]
for p in paras:
    p['text'] = re.sub(r'\s+', ' ', ' '.join(p['parts'])).strip()
    del p['parts']

# ---------- classification helpers
HEADER_RE = re.compile(
    r'^(?:(?:السؤال|السؤالان|الأسئلة|الأسئله)[^()]{0,120}?\s*)?(?:من\s+)?(?:ال)?فتوى\s+رقم\s*\(?\s*(\d+)\s*\)?\s*(?:وتاريخ[^.:]{0,40})?\s*[:.]?\s*$')
Q_RE = re.compile(r'^(?:\d+\s*)?س(?=[\s\d:/\-]|$)|^السؤال\s*:')
A_RE = re.compile(r'^(?:\d+\s*)?ج(?=[\s\d:/\-]|$)|^الجواب\s*:')
CLOSING_RE = re.compile(r'^وبالله\s+التوفيق')
SIG_RE = re.compile(r'^اللجنة\s+الدائمة\s+للبحوث\s+العلمية\s+والإفتاء\s*$')
ROLE_RE = re.compile(r'(عضو|الرئيس|نائب\s+رئيس)')

def strip_fn_refs(t):
    # footnote anchors whose bodies are absent: after Quran braces / before hadith close
    t = re.sub(r'(\})\s*\(\d+\)', r'\1', t)
    t = re.sub(r'\s*\(\d+\)\s*(?=»)', ' ', t)
    t = re.sub(r'\s+([،,.؛:؟»])', r'\1', t)
    t = re.sub(r'«\s+', '«', t)
    return re.sub(r'[ \t]+', ' ', t).strip()

# ---------- pass 4: blocks
blocks = []
headings = []        # current heading stack (recent, outside blocks)
state = 'out'        # out | in | sig
blk = None
pending_heads = []
merge_next = False
for p in paras:
    t = p['text']
    hm = HEADER_RE.match(t) if p['kind'] in ('para', 'para_after_page') else None
    if hm:
        if pending_heads:
            headings = pending_heads[-3:]
            pending_heads = []
        blk = {'fatwa_no': int(hm.group(1)), 'header': t, 'vol': p['start'][0], 'page': p['start'][1],
               'ord': p['start'][2], 'end_vol': p['end'][0], 'end_page': p['end'][1],
               'paras': [], 'closing': None, 'sig_roles': None, 'sig_names': [], 'section': list(headings)}
        blocks.append(blk); state = 'in'; merge_next = False
        continue
    if state == 'in':
        if p['kind'] == 'toc':
            # Shamela TOC anchor inside running text: keep the words inline
            if blk['paras']:
                blk['paras'][-1] = blk['paras'][-1] + ' ' + t
            else:
                blk['paras'].append(t)
            merge_next = True
            continue
        if SIG_RE.match(t):
            state = 'sig'; continue
        if CLOSING_RE.match(t):
            blk['closing'] = t; continue
        cont = (p['kind'] == 'para_after_page' and blk['paras'] and not re.search(r'[.؟?!:»)\]]\s*$', blk['paras'][-1])
                and not Q_RE.match(t) and not A_RE.match(t))
        if (merge_next or cont) and blk['paras'] and not Q_RE.match(t) and not A_RE.match(t):
            blk['paras'][-1] = blk['paras'][-1] + ' ' + t
        else:
            blk['paras'].append(t)
        blk['end_vol'], blk['end_page'] = p['end'][0], p['end'][1]
        merge_next = False
        continue
    if state == 'sig':
        if blk['sig_roles'] is None and ROLE_RE.search(t) and len(t) < 120:
            blk['sig_roles'] = t; continue
        if blk['sig_roles'] is not None and not blk['sig_names'] and '...' in t or (blk['sig_roles'] is not None and not blk['sig_names'] and len(t) < 90):
            blk['sig_names'] = [x.strip() for x in t.split('...') if x.strip()]
            state = 'out'; continue
        state = 'out'
    # out of block: candidate heading
    if p['kind'] == 'toc' or (len(t) <= 90 and not t.startswith('صفحة فارغة')):
        pending_heads.append(t)
    else:
        pending_heads = []


# ---------- pass 4b: repair blocks whose "اللجنة الدائمة" signature line is missing
KNOWN = collections.Counter(n for b in blocks for n in b['sig_names'])
KNOWN = {n for n, c in KNOWN.items() if c >= 5}
ROLE_ONLY_RE = re.compile(r'^(?:\s*(?:عضو|الرئيس|نائب\s+رئيس\s+اللجنة|نائب\s+الرئيس|رئيس\s+اللجنة)\s*(?:\.\.\.)?\s*)+$')
def split_names(t):
    segs = [s.strip() for s in t.split('...') if s.strip()]
    if len(segs) < 2: return None
    names, tail = [], ''
    for i, s in enumerate(segs):
        hit = next((n for n in sorted(KNOWN, key=len, reverse=True) if s.startswith(n)), None)
        if not hit: return None
        names.append(hit)
        if i == len(segs) - 1 and len(s) > len(hit): tail = s[len(hit):].strip()
    return names, tail
repaired = 0
for b in blocks:
    if b['sig_names']: continue
    for j in range(len(b['paras']) - 1, -1, -1):
        sn = split_names(b['paras'][j])
        if sn:
            names, tail = sn
            roles = None
            k = j
            if j > 0 and ROLE_ONLY_RE.match(b['paras'][j-1]): roles = b['paras'][j-1]; k = j - 1
            if k > 0 and SIG_RE.match(b['paras'][k-1]): k -= 1
            b['sig_names'], b['sig_roles'] = names, roles
            if tail:
                bi = blocks.index(b)
                if bi + 1 < len(blocks): blocks[bi + 1]['section'] = [tail]
            b['paras'] = b['paras'][:k]
            # closing formula may sit just before
            if b['paras'] and CLOSING_RE.match(b['paras'][-1]): b['closing'] = b['paras'].pop()
            repaired += 1
            break
print('repaired signatures', repaired)

# ---------- pass 5: Q/A records (group consecutive questions with their answer(s))
MARK_RE = re.compile(r'^(?:\d+\s*(?=[سج]\s*:))?(?:([سج])(?=[\s\d:\-]|$)\s*(\d+(?:\s*[،,و\-]\s*\d+)*)?\s*[:\-]?\s*|(السؤال|الجواب)\s*:\s*)')
def mark(t):
    m = MARK_RE.match(t)
    if not m: return None
    letter = m.group(1) or ('س' if m.group(3) == 'السؤال' else 'ج')
    nums = tuple(int(x) for x in re.findall(r'\d+', m.group(2) or ''))
    return ('q' if letter == 'س' else 'a', nums, t[m.end():].strip())

ANS_SPLIT_RE = re.compile(r'(?:و?أجابت\s+(?:اللجنة\s+)?(?:بما\s+يلي|بأنه|بأن)|وبعد\s+دراسة\s+اللجنة[^.:]{0,80}?(?:أجابت|ظهر)[^:]{0,40}:)')
records = []
SEQ = collections.Counter()
NOANS = []
stats = collections.Counter()
for b in blocks:
    ps = b['paras']
    pre, groups = [], []
    g = None
    for t in ps:
        mk = mark(t)
        if mk:
            kind, nums, rest = mk
            if kind == 'q':
                if g is None or g['as']:
                    g = {'qs': [], 'as': []}; groups.append(g)
                g['qs'].append([nums, rest])
            else:
                if g is None:
                    g = {'qs': [], 'as': []}; groups.append(g)
                g['as'].append([nums, rest])
        else:
            if g is None: pre.append(t)
            elif g['as']: g['as'][-1][1] += '\n' + t
            else: g['qs'][-1][1] += '\n' + t
    preamble = '\n'.join(pre).strip()
    out = []  # (question, answer, kind)
    if not groups:
        m = ANS_SPLIT_RE.search(preamble)
        if m and m.start() > 40:
            out.append((preamble[:m.start()].strip(), preamble[m.start():].strip(), 'narrative_split'))
        else:
            out.append(('', preamble, 'narrative_whole'))
    elif len(preamble) > 60:
        # letter-style fatwa that quotes Q/A material inside it: never split
        full = '\n'.join(ps)
        out.append(('', full, 'narrative_with_quoted_qa'))
    else:
        for g in groups:
            qs, as_ = g['qs'], g['as']
            if not as_:
                stats['group_without_answer'] += 1
                NOANS.append((b['fatwa_no'], b['vol'], b['page'], [q[1][:90] for q in qs]))
                # answer has no ج marker: keep the whole text unsplit rather than guess
                out.append(('', '\n'.join(q[1] for q in qs), 'unsplit_no_answer_marker'))
                continue
            qn = [n for q in qs for n in q[0]]; an = [n for a in as_ for n in a[0]]
            if len(qs) > 1 and len(as_) == len(qs) and all(len(q[0]) == 1 for q in qs) and all(len(a[0]) == 1 for a in as_) and sorted(qn) == sorted(an):
                amap = {a[0][0]: a[1] for a in as_}
                for q in qs:
                    out.append((q[1], amap[q[0][0]], 'qa'))
            elif len(qs) <= 1 and len(as_) == 1:
                out.append(((qs[0][1] if qs else ''), as_[0][1], 'qa' if qs else 'answer_only'))
            else:
                qtxt = '\n'.join(q[1] for q in qs)
                atxt = '\n'.join(a[1] for a in as_)
                out.append((qtxt, atxt, 'qa_grouped'))
        if preamble:
            stats['short_preamble_kept_as_q_prefix'] += 1
            if out:
                q0, a0, k0 = out[0]
                out[0] = ((preamble + '\n' + q0).strip(), a0, k0)
    for _q, _a, _k in out:
        key = (b['fatwa_no'], b['vol'], b['page'])
        SEQ[key] += 1
    base = SEQ[(b['fatwa_no'], b['vol'], b['page'])] - len(out)
    for i, (q, a, kind) in enumerate(out, 1):
        i = base + i
        stats[kind] += 1
        records.append({
            'id': f"lajna1-{b['fatwa_no']}-v{b['vol']:02d}p{b['page']:03d}-{i}",
            'collection': 'المجموعة الأولى',
            'fatwa_no': b['fatwa_no'],
            'header': b['header'],
            'part_index': i,
            'question': strip_fn_refs(q or ''),
            'answer': strip_fn_refs(a or ''),
            'volume': b['vol'], 'page': b['page'],
            'end_volume': b['end_vol'], 'end_page': b['end_page'],
            'shamela_page_id': b['ord'] - 1,
            'shamela_url': f"https://shamela.ws/book/8381/{b['ord'] - 1}",
            'section': b['section'],
            'signatories': b['sig_names'],
            'signatory_roles': b['sig_roles'],
            'footnotes': None,
            'kind': kind,
        })

with open(OUT, 'w', encoding='utf-8') as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('paras', len(paras), 'blocks', len(blocks), 'records', len(records))
print(dict(stats))
print('distinct fatwa_no', len({r['fatwa_no'] for r in records}))
print('no signature', sum(1 for b in blocks if not b['sig_names']))

if len(sys.argv) > 3:
    dbg = collections.defaultdict(list)
    for b in blocks:
        if not b['sig_names']: dbg['nosig'].append(b)
    for b in dbg['nosig'][:10]:
        print('NOSIG', b['fatwa_no'], b['vol'], b['page'], '| last para:', (b['paras'][-1] if b['paras'] else '')[:160].replace('\n',' / '))

    for x in NOANS: print('NOANS', x)
