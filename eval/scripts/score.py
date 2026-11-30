"""Word error rate of each model's results, and of combinations of them.

python -I score.py [--combine m1,m2,m3 ...] [--detail model]
Text is normalised the same way on both sides: lower case, no punctuation, hyphens and _ as spaces, fillers out,
numbers as words, the SUMM-RE annotation marks (+ @ * and cut-off words ending in -) out.
"""
import json, os, re, sys, unicodedata
from itertools import combinations
from num2words import num2words

ROOT = os.environ.get('EVAL_DATA') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILLERS = {'euh', 'heu', 'hum', 'mh', 'mhm', 'mm', 'mmm', 'hmm', 'hm', 'uh', 'um', 'umm', 'uhm', 'erm', 'er', 'ah', 'oh', 'ehm', 'eh', 'bah', 'ben', 'hein'}


def norm(text, lang):
    t = unicodedata.normalize('NFKC', text).lower().replace('’', "'")
    t = re.sub(r'<[^>]*>|\[[^\]]*\]|\([^)]*\)', ' ', t)
    t = re.sub(r'\b\w+-(?=\s|$)', ' ', t)          # cut-off words: "interv-"
    t = re.sub(r'[+@*#]', ' ', t)
    t = t.replace('_', ' ').replace('-', ' ')
    t = re.sub(r"'", "' ", t)                          # d'avoir -> d' avoir, both sides
    t = re.sub(r'(\d),(\d{3})', r'\1\2', t)
    t = re.sub(r'\d+(?:[.,]\d+)?', lambda m: ' ' + num2words(float(m.group().replace(',', '.')) if re.search('[.,]', m.group()) else int(m.group()), lang=lang) + ' ', t)
    t = t.replace('-', ' ')
    t = re.sub(r"[^\w' ]+", ' ', t)
    return [w for w in t.split() if w not in FILLERS and w != "'"]


def align(a, b):
    """Levenshtein alignment: list of (x, y), None where a word is missing on one side"""
    n, m = len(a), len(b)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1): d[i][0] = i
    for j in range(m + 1): d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    out, i, j = [], n, m
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (a[i - 1] != b[j - 1]): out.append((a[i - 1], b[j - 1])); i -= 1; j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1: out.append((a[i - 1], None)); i -= 1
        else: out.append((None, b[j - 1])); j -= 1
    return out[::-1]


def errors(ref, hyp):
    return sum(1 for x, y in align(ref, hyp) if x != y)


def rover(hyps, weights=None):
    """Pivot ROVER: every hypothesis aligned to the one closest to all others, then a weighted vote per slot.
    Slot k is the pivot's word k; an insertion slot sits before each pivot word and after the last."""
    hyps = [h for h in hyps]
    weights = weights or [1.0] * len(hyps)
    k = min(range(len(hyps)), key=lambda i: sum(errors(hyps[i], h) for h in hyps))
    piv = hyps[k]
    words = [dict() for _ in piv]                        # slot -> {word or None: weight}
    ins = [dict() for _ in range(len(piv) + 1)]          # gap -> {tuple of inserted words: weight}
    for h, w in zip(hyps, weights):
        pos, pending = 0, []
        for x, y in align(piv, h):
            if x is None: pending.append(y); continue
            key = tuple(pending)
            ins[pos][key] = ins[pos].get(key, 0) + w
            pending = []
            words[pos][y] = words[pos].get(y, 0) + w
            pos += 1
        ins[pos][tuple(pending)] = ins[pos].get(tuple(pending), 0) + w
    # ties go to the pivot's own reading (it is in every count), then to the first model listed
    out = []
    for pos in range(len(piv) + 1):
        best = max(ins[pos].items(), key=lambda kv: kv[1])[0]
        out += list(best)
        if pos < len(piv):
            win = max(words[pos].items(), key=lambda kv: (kv[1], kv[0] == piv[pos]))[0]
            if win is not None: out.append(win)
    return out


TSX = os.path.join(os.environ.get('YOGURT_DIR', ''), 'node_modules', '.bin', 'tsx.cmd' if os.name == 'nt' else 'tsx')
CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'combine_cli.ts')


def yogurt_combine(raw, ids, models, weights=None, lang='en', llm=None):
    """Yogurt's combine.ts on the raw texts of each window: {id: combined text}; llm: base url, contested places to Gemma"""
    import subprocess
    items = [{'id': i, 'language': lang, 'readings': [{'model': m, 'text': raw[m].get(i, ''), **({'weight': weights[m]} if weights else {})} for m in models]} for i in ids]
    p = subprocess.run([TSX, CLI] + (['--llm', llm, '--model', 'fast'] if llm else []), input=json.dumps(items), capture_output=True, text=True, encoding='utf-8', shell=False)
    if p.returncode: raise SystemExit(p.stderr[-2000:])
    return {o['id']: o['text'] for o in json.loads(p.stdout)}


def load(model, lang):
    p = os.path.join(ROOT, 'results', f'{model}.{lang}.jsonl')
    if not os.path.exists(p): return None
    return {j['id']: j['hyp'] for j in map(json.loads, open(p, encoding='utf-8'))}


def main():
    args = sys.argv[1:]
    for lang in ('en', 'fr'):
        ws = [json.loads(l) for l in open(os.path.join(ROOT, 'windows', f'{lang}.jsonl'), encoding='utf-8')]
        refs = {w['id']: norm(w['ref'], lang) for w in ws}
        nref = sum(len(r) for r in refs.values())
        models = sorted({f.rsplit('.', 2)[0] for f in os.listdir(os.path.join(ROOT, 'results')) if f.endswith(f'.{lang}.jsonl')})
        raw = {m: load(m, lang) for m in models}
        hyps = {m: {i: norm(t, lang) for i, t in raw[m].items()} for m in models}
        meta = {m: json.load(open(os.path.join(ROOT, 'results', f'{m}.{lang}.meta.json'))) for m in models}
        print(f'\n== {lang}: {len(ws)} windows, {nref} reference words')
        rows = []
        for m in models:
            e = sum(errors(refs[i], hyps[m].get(i, [])) for i in refs)
            rows.append((e / nref, m, meta[m]['rtf']))
        for wer, m, rtf in sorted(rows): print(f'  {wer * 100:6.2f}%  {m:28s} rtf {rtf:.3f}')
        best = {m: w for w, m, _ in rows}
        combos = [c.split(',') for c in args if ',' in c] or [list(c) for n in (3, 5) for c in combinations(sorted(best, key=best.get)[:6], n)]
        res = []
        for c in combos:
            if not all(m in hyps for m in c): continue
            c = sorted(c, key=best.get)
            e = sum(errors(refs[i], rover([hyps[m].get(i, []) for m in c])) for i in refs)
            res.append((e / nref, '+'.join(c)))
        for wer, c in sorted(res)[:8]: print(f'  {wer * 100:6.2f}%  ROVER {c}')
        # the app's own combine, on raw texts, for the best few sets: equal votes, and votes weighted by accuracy
        for wer, c in sorted(res)[:3]:
            ms = c.split('+')
            for label, wts in (('equal', None), ('weighted', {m: round(1 - best[m], 3) for m in ms})):
                comb = yogurt_combine(raw, list(refs), ms, wts)
                e = sum(errors(refs[i], norm(comb[i], lang)) for i in refs)
                print(f'  {e / nref * 100:6.2f}%  yogurt combine ({label}) {c}')
        if '--llm' in args:
            for wer, c in sorted(res)[:1]:
                ms = c.split('+')
                comb = yogurt_combine(raw, list(refs), ms, {m: round(1 - best[m], 3) for m in ms}, lang, args[args.index('--llm') + 1])
                e = sum(errors(refs[i], norm(comb[i], lang)) for i in refs)
                print(f'  {e / nref * 100:6.2f}%  yogurt combine + Gemma arbitration {c}')
        # MBR: per window, the whole reading closest to the others (weighted), no stitching
        for wer, c in sorted(res)[:3]:
            ms = c.split('+')
            e = 0
            for i in refs:
                hs = [hyps[m].get(i, []) for m in ms]
                pick = min(range(len(ms)), key=lambda a: sum((1 - best[ms[b]]) * errors(hs[a], hs[b]) / max(1, len(hs[b])) for b in range(len(ms)) if b != a))
                e += errors(refs[i], hs[pick])
            print(f'  {e / nref * 100:6.2f}%  MBR pick {c}')
        if models:
            oracle = sum(min(errors(refs[i], hyps[m].get(i, [])) for m in models) for i in refs)
            print(f'  {oracle / nref * 100:6.2f}%  (oracle: best model per window)')


if __name__ == '__main__':
    main()
