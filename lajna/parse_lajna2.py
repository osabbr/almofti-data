"""Parse OpenITI RAWrabica Sham30K0021772 (Shamela 21772, Permanent Committee fatwas, collection 2)."""
import re, sys, json, collections

SRC, OUT = sys.argv[1], sys.argv[2]
raw = open(SRC, encoding='utf-8').read()
body = raw.split('#####ARABICA#SUBJECT#', 2)[2]

PAGE_RE = re.compile(r'PageV(\d+)P(\d+)')
HEAD_RE = re.compile(r'^###\s*(\|+)\s*(?:AUT\s+)?(.*?)\s*(NOTMATCH)?\s*$')
FN_SEP = '¬__________'

# ---------- 1. walk lines -> flat string S with side tables
S = []            # list of text pieces
pos = 0
pages = []        # (pos_start_of_page_content, vol, page, ordinal)  page content BEFORE marker belongs to that page
page_breaks = []  # (pos, vol, page, ordinal) position where marker occurred
headings = []     # (pos, level, title, anchored)
footnotes = {}    # ordinal -> raw footnote text
ordinal = 0
cur_fn = None     # collecting footnote text for current page

def add(t):
    global pos
    if not t: return
    if S and not S[-1].endswith(' ') and not t.startswith(' '):
        S.append(' '); pos += 1
    S.append(t); pos += len(t)

def feed(text):
    """feed text that may contain page markers and footnote separators"""
    global cur_fn, ordinal
    i = 0
    for m in PAGE_RE.finditer(text):
        seg = text[i:m.start()]
        handle_seg(seg)
        ordinal += 1
        if cur_fn is not None:
            footnotes[ordinal] = cur_fn.strip()
            cur_fn = None
        page_breaks.append((pos, int(m.group(1)), int(m.group(2)), ordinal))
        i = m.end()
    handle_seg(text[i:])

def handle_seg(seg):
    global cur_fn
    if cur_fn is not None:
        cur_fn += ' ' + seg; return
    k = seg.find(FN_SEP)
    if k >= 0:
        add(seg[:k].strip())
        cur_fn = seg[k + len(FN_SEP):]
    else:
        add(seg.strip())

for line in body.split('\n'):
    line = line.rstrip()
    if not line.strip() or line.startswith('#NewRec#') or line.startswith('######'):
        continue
    if line.startswith('###'):
        m = HEAD_RE.match(line)
        if m:
            level, title, nm = len(m.group(1)), m.group(2).strip(), bool(m.group(3))
            if title:
                if nm:
                    headings.append((pos, level, title, False))
                else:
                    headings.append((pos, level, title, True))
                    add(title)
        continue
    if line.startswith('~~'):
        feed(line[2:])
    elif line.startswith('#'):
        t = line.lstrip('#').strip()
        if t == 'NOTMATCH': continue
        feed(t)
    else:
        feed(line)

S = ''.join(S)
S = S.replace('صفحة فارغة', ' ' * len('صفحة فارغة'))
print('stream chars', len(S), 'page markers', ordinal, 'headings', len(headings), 'footnote pages', len(footnotes))

import bisect
pb_pos = [p for p, *_ in page_breaks]
def page_at(p):
    """page that contains stream position p = first marker at or after p"""
    k = bisect.bisect_left(pb_pos, p + 1)
    if k >= len(page_breaks): k = len(page_breaks) - 1
    _, v, pg, o = page_breaks[k]
    return v, pg, o

# ---------- 2. signatures and member names
SIG_RE = re.compile(r'اللجنة الدائمة للبحوث العلمية والإفتاء\s+((?:(?:عضو|نائب\s+الرئيس|نائب\s+رئيس\s+اللجنة|الرئيس|رئيس\s+اللجنة)\s*(?:\.\.\.|…)?\s*)+)')
ROLE_TOK = re.compile(r'عضو|نائب\s+الرئيس|نائب\s+رئيس\s+اللجنة|رئيس\s+اللجنة|الرئيس')
name_counts = collections.Counter()
sigs = []
for m in SIG_RE.finditer(S):
    n_roles = len(ROLE_TOK.findall(m.group(1)))
    rest = S[m.end():m.end() + 400]
    parts = re.split(r'\s*(?:\.\.\.|…)\s*', rest)
    for nm in parts[:max(n_roles - 1, 0)]:
        nm = nm.strip()
        if 3 <= len(nm) <= 45: name_counts[nm] += 1
    sigs.append((m.start(), m.end(), n_roles))
KNOWN = sorted(set([n for n, c in name_counts.items() if c >= 3] + ['عبد العزيز بن عبد الله بن باز', 'إبراهيم بن محمد آل الشيخ']), key=len, reverse=True)
print('signatures', len(sigs), 'known names', len(KNOWN), KNOWN[:12])

def parse_names(end, n_roles):
    """returns (names, end_pos) after the roles"""
    names = []; p = end
    for i in range(n_roles):
        seg = S[p:p + 120]
        seg_l = seg.lstrip(); p += len(seg) - len(seg_l)
        hit = next((k for k in KNOWN if seg_l.startswith(k)), None)
        if hit is None:
            # unknown name: take up to the next separator
            mm = re.match(r'([^.…]{2,45}?)\s*(?:\.\.\.|…)', seg_l)
            if mm and i < n_roles - 1:
                hit = mm.group(1).strip()
            else:
                break
        names.append(hit); p += len(hit)
        mm = re.match(r'\s*(?:\.\.\.|…)\s*', S[p:p + 10])
        if mm and i < n_roles - 1: p += mm.end()
    return names, p

sig_spans = []   # (sig_start, names_end, names, roles_text)
for st, en, nr in sigs:
    names, ne = parse_names(en, nr)
    sig_spans.append((st, ne, names, S[st:en]))

# ---------- 3. fatwa headers (accepted only at unit boundaries)
HDR_RE = re.compile(r'(?:(?:السؤال|السؤالان|الأسئلة|الأسئله)[^()]{0,120}?\s*)?(?:من\s+)?(?:ال)?فتو[ىي][:،,]?\s*(?:[ور]قم\s*)?\(\s*(\d+)\s*\)(?:\s*وتاريخ\s*[\d/ ]+(?:هـ)?)?\s*[:.]?')
boundary_ends = sorted([ne for _, ne, _, _ in sig_spans] + [p + (len(t) if a else 0) for p, _, t, a in headings])
def accepted(m):
    i = m.start()
    k = bisect.bisect_right(boundary_ends, i) - 1
    prev_b = boundary_ends[k] if k >= 0 else 0
    gap = S[prev_b:i]
    if len(gap.strip()) == 0: return True
    if len(gap.strip()) <= 150 and not re.search(r'(?:^|\s)[سج]\s*\d*\s*:', gap) and 'اللجنة الدائمة' not in gap:
        return True
    return False

hdrs = [m for m in HDR_RE.finditer(S) if accepted(m)]
print('header matches accepted', len(hdrs), 'of', sum(1 for _ in HDR_RE.finditer(S)))
json.dump({'S_len': len(S)}, open('/dev/null', 'w'))
import pickle
pickle.dump({'S': S, 'page_breaks': page_breaks, 'headings': headings, 'footnotes': footnotes, 'sig_spans': sig_spans,
             'hdrs': [(m.start(), m.end(), int(m.group(1)), m.group(0)) for m in hdrs]}, open(OUT, 'wb'))

# ---------- 4. units -> records
sig_starts = [st for st, _, _, _ in sig_spans]
sig_by_start = {st: (st, ne, names, roles) for st, ne, names, roles in sig_spans}
hdr_list = [(m.start(), m.end(), int(m.group(1)), m.group(0).strip()) for m in hdrs]
head_pos = [p for p, *_ in headings]

MARK_RE = re.compile(r'(?:(?<=\s)|^)(?:\d+\s*)?([سج])\s*(\d+(?:\s*[،,و\-]\s*\d+)*)?\s*:\s*')
ANS_SPLIT_RE = re.compile(r'(?:و?أجابت\s+(?:اللجنة\s+)?(?:بما\s+يلي|بأنه|بأن)|وبعد\s+دراسة\s+اللجنة[^.:]{0,80}?(?:أجابت|ظهر)[^:]{0,40}:)')
CLOSING_TAIL = re.compile(r'\s*وبالله\s+التوفيق[،,.]?\s*(?:وصلى\s+الله\s+(?:وسلم\s+)?على\s+نبينا\s+محمد[^.]{0,40}?وسلم\s*\.?)?\s*$')
FN_ANCHOR = re.compile(r'\s*\(¬(\d+)\)')

def section_at(p):
    k = bisect.bisect_right(head_pos, p) - 1
    path = {}
    for j in range(0, k + 1):
        _, lvl, title, _ = headings[j]
        path[lvl] = title
        for deeper in [l for l in path if l > lvl]: del path[deeper]
    return [path[l] for l in sorted(path)]

# precompute section path incrementally (O(n))
sec_at_heading = []
path = {}
for _, lvl, title, _ in headings:
    path[lvl] = title
    for deeper in [l for l in list(path) if l > lvl]: del path[deeper]
    sec_at_heading.append([path[l] for l in sorted(path)])
def section_fast(p):
    k = bisect.bisect_right(head_pos, p) - 1
    return sec_at_heading[k] if k >= 0 else []

def footnotes_for(text_with_anchors, start_pos):
    out = []
    for m in FN_ANCHOR.finditer(text_with_anchors):
        _, _, o = page_at(start_pos + m.start())
        fn = footnotes.get(o, '')
        parts = re.split(r'\(¬(\d+)\)', fn)
        notes = {int(parts[i]): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
        n = int(m.group(1))
        if n in notes: out.append(notes[n])
    return out

def clean(t):
    t = FN_ANCHOR.sub('', t)
    t = re.sub(r'\s+([،,.؛:؟»)])', r'\1', t)
    t = re.sub(r'([«(])\s+', r'\1', t)
    t = re.sub(r'[ \t\r\f\v]+', ' ', t)
    return '\n'.join(l.strip() for l in t.split('\n') if l.strip())

records, stats = [], collections.Counter()
SEQ = collections.Counter()
WORDS = [('الحادي عشر',11),('الثاني عشر',12),('الثالث عشر',13),('الرابع عشر',14),('الخامس عشر',15),('السادس عشر',16),('السابع عشر',17),('الثامن عشر',18),('التاسع عشر',19),('العشرون',20),
         ('الأول',1),('الثاني',2),('الثالث',3),('الرابع',4),('الخامس',5),('السادس',6),('السابع',7),('الثامن',8),('التاسع',9),('العاشر',10)]
def header_numbers(h):
    if not re.match(r'^(?:السؤال|السؤالان|الأسئلة|الأسئله)', h): return None  # whole-fatwa header
    found = []; hh = h
    for w, n in WORDS:
        if w in hh: found.append(n); hh = hh.replace(w, ' ')
    return set(found)

# starts: accepted headers and signature ends
starts = [(hs, 'hdr', (he, no, htxt)) for hs, he, no, htxt in hdr_list] + [(ne, 'sig', None) for _, ne, _, _ in sig_spans]
starts.sort(key=lambda x: x[0])
ctx = None   # current fatwa context: dict(no, htxt, nums, whole, last_q)
skipped_gaps = collections.Counter()
for si, (sp, kind0, info) in enumerate(starts):
    nxt = starts[si + 1][0] if si + 1 < len(starts) else len(S)
    if kind0 == 'hdr':
        he, no, htxt = info
        body_start = he
        nums = header_numbers(htxt.strip())
        ctx = {'no': no, 'htxt': htxt, 'nums': nums, 'whole': nums is None, 'last_q': 0}
        inherited = False
    else:
        body_start = sp
        inherited = True
    k = bisect.bisect_left(sig_starts, body_start)
    sig = sig_by_start[sig_starts[k]] if k < len(sig_starts) and sig_starts[k] < nxt else None
    end = sig[0] if sig else nxt
    unit_raw = CLOSING_TAIL.sub('', S[body_start:end])
    marks = list(MARK_RE.finditer(unit_raw))
    if inherited:
        if not sig:
            # gap between a signature and the next header: section titles only
            if len(unit_raw.strip()) > 200 or marks: skipped_gaps['nonempty_gap_without_signature'] += 1
            continue
        first_q = None
        if marks and marks[0].group(1) == 'س':
            nn = re.findall(r'\d+', marks[0].group(2) or '')
            first_q = int(nn[0]) if nn else None
        if ctx and first_q and ((ctx['nums'] and first_q in ctx['nums']) or (ctx['whole'] and first_q > ctx['last_q'])):
            no, htxt = ctx['no'], ctx['htxt']; stats['continuation_of_header'] += 1
        else:
            no, htxt = None, ''; stats['unit_without_fatwa_number'] += 1
    pre = unit_raw[:marks[0].start()].strip() if marks else unit_raw.strip()
    out = []
    if not marks:
        mm = ANS_SPLIT_RE.search(unit_raw)
        if mm and mm.start() > 40:
            out.append((unit_raw[:mm.start()], unit_raw[mm.start():], 'narrative_split'))
        else:
            out.append(('', unit_raw, 'narrative_whole'))
    elif len(FN_ANCHOR.sub('', pre)) > 60:
        out.append(('', unit_raw, 'narrative_with_quoted_qa'))
    else:
        groups, g = [], None
        for i, m in enumerate(marks):
            seg = unit_raw[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(unit_raw)]
            kind = 'q' if m.group(1) == 'س' else 'a'
            nums = tuple(int(x) for x in re.findall(r'\d+', m.group(2) or ''))
            if kind == 'q':
                if ctx is not None and nums: ctx['last_q'] = max(ctx['last_q'], max(nums))
                if g is None or g['as']: g = {'qs': [], 'as': []}; groups.append(g)
                g['qs'].append([nums, seg])
            else:
                if g is None: g = {'qs': [], 'as': []}; groups.append(g)
                g['as'].append([nums, seg])
        for g in groups:
            qs, as_ = g['qs'], g['as']
            if not as_:
                out.append(('', ' '.join(q[1] for q in qs), 'unsplit_no_answer_marker')); continue
            qn = [n for q in qs for n in q[0]]; an = [n for a in as_ for n in a[0]]
            if len(qs) > 1 and len(as_) == len(qs) and all(len(q[0]) == 1 for q in qs) and all(len(a[0]) == 1 for a in as_) and sorted(qn) == sorted(an):
                amap = {a[0][0]: a[1] for a in as_}
                for q in qs: out.append((q[1], amap[q[0][0]], 'qa'))
            elif len(qs) <= 1 and len(as_) == 1:
                out.append((qs[0][1] if qs else '', as_[0][1], 'qa' if qs else 'answer_only'))
            else:
                out.append(('\n'.join(q[1] for q in qs), '\n'.join(a[1] for a in as_), 'qa_grouped'))
        if pre and out:
            q0, a0, k0 = out[0]; out[0] = ((pre + '\n' + q0).strip(), a0, k0); stats['short_preamble'] += 1
    v, pg, o = page_at(body_start)
    ev, epg, _ = page_at(max(body_start, end - 1))
    sec = section_fast(body_start)
    names = sig[2] if sig else []
    roles = sig[3].replace('اللجنة الدائمة للبحوث العلمية والإفتاء', '').strip() if sig else None
    if not sig: stats['no_signature'] += 1
    key = (no, v, pg)
    for q, a, kind in out:
        SEQ[key] += 1
        stats[kind] += 1
        fns = footnotes_for(q + ' ' + a, body_start) if '(¬' in (q + a) else []
        rid = f"lajna2-{no if no else 'x'}-v{v:02d}p{pg:03d}-{SEQ[key]}"
        records.append({
            'id': rid, 'collection': 'المجموعة الثانية', 'fatwa_no': no, 'header': clean(htxt),
            'part_index': SEQ[key], 'question': clean(q), 'answer': CLOSING_TAIL.sub('', clean(a)).strip(),
            'volume': v, 'page': pg, 'end_volume': ev, 'end_page': epg,
            'shamela_page_id': o, 'shamela_url': f"https://shamela.ws/book/21772/{o}",
            'section': sec, 'signatories': names, 'signatory_roles': roles,
            'footnotes': fns or None, 'kind': kind,
            'fatwa_no_source': None if no is None else ('header' if not inherited else 'header_of_same_fatwa'),
        })
print('gaps', dict(skipped_gaps))
with open(OUT.replace('.pkl', '.jsonl'), 'w', encoding='utf-8') as f:
    for r in records: f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('records', len(records), dict(stats))
print('distinct fatwa_no', len({r['fatwa_no'] for r in records}), 'with footnotes', sum(1 for r in records if r['footnotes']))
print('unique ids', len({r['id'] for r in records}) == len(records))
