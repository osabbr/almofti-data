import json, re, sys
src, recs = sys.argv[1], sys.argv[2]
t = open(src, encoding='utf-8').read()
t = t.split('#META#Header#End#', 1)[-1]
def norm(x):
    x = re.sub(r'PageV\d+P\d+|\bms\d+\b|</?span[^>]*>', ' ', x)
    x = re.sub(r'(?m)^(?:###\s*[|$]+\s*|#\s|~~)', ' ', x)
    x = re.sub(r'~~', ' ', x)
    return re.sub(r'\s+', '', x)
S = norm(t)
R = [json.loads(l) for l in open(recs, encoding='utf-8')]
bad = []
for r in R:
    for fld in ('question', 'answer'):
        lines = r[fld].split('\n')
        if r['kind'] == 'followup' and fld == 'question': lines = lines[-1:]
        for ln in lines:
            if norm(ln) not in S: bad.append((r['volume'], r['page'], fld, ln[:90])); break
print(recs, 'records', len(R), 'not verbatim', len(bad))
for b in bad[:8]: print('  ', b)
