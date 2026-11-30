"""Which models are worth their compute: every set of candidate models (Qwen3-ASR always in: it tells the language),
combined by Yogurt's own vote, scored for word errors and charged its compute (sum of the models' measured real-time
factors on this computer, model loading included). Prints the sets on the cost/benefit frontier per language, and
for the cheaper ones whether they are worse than the most accurate set beyond noise (paired bootstrap over windows).

python -I subsets.py   -> also writes results/subsets.json
"""
import json, os, random, subprocess, sys
from itertools import combinations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score as S

ROOT = S.ROOT
CANDIDATES = ['nemotron-3.5', 'cohere-transcribe', 'parakeet-v3', 'granite-4.1-2b', 'canary-1b-v2', 'whisper-large-v3', 'whisper-turbo', 'voxtral-small-24b']
ANCHOR = 'qwen3-asr-1.7b'
CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'subsets_cli.ts')


def main():
    random.seed(7)
    report = {}
    for lang in ('en', 'fr'):
        ws = [json.loads(l) for l in open(os.path.join(ROOT, 'windows', f'{lang}.jsonl'), encoding='utf-8')]
        ids = [w['id'] for w in ws]
        refs = {w['id']: S.norm(w['ref'], lang) for w in ws}
        nref = sum(map(len, refs.values()))
        models = [ANCHOR] + [m for m in CANDIDATES if S.load(m, lang)]
        raw = {m: S.load(m, lang) for m in models}
        rtf = {m: json.load(open(os.path.join(ROOT, 'results', f'{m}.{lang}.meta.json')))['rtf'] for m in models}
        others = models[1:]
        sets = [[ANCHOR] + list(c) for n in range(0, len(others) + 1) for c in combinations(others, n)]
        p = subprocess.run([S.TSX, CLI], input=json.dumps({'windows': ids, 'readings': raw, 'sets': sets}), capture_output=True, text=True, encoding='utf-8')
        if p.returncode: raise SystemExit(p.stderr[-2000:])
        texts = json.loads(p.stdout)
        rows = []
        for set_, out in zip(sets, texts):
            per = [S.errors(refs[i], S.norm(t, lang)) for i, t in zip(ids, out)]
            rows.append({'set': set_, 'wer': sum(per) / nref, 'cost': round(sum(rtf[m] for m in set_), 3), 'per': per})
        rows.sort(key=lambda r: (r['cost'], r['wer']))
        frontier, best_wer = [], 1.0
        for r in rows:
            if r['wer'] < best_wer - 1e-9: frontier.append(r); best_wer = r['wer']
        top = min(rows, key=lambda r: r['wer'])
        lens = [len(refs[i]) for i in ids]

        def worse_than_top(r, n=2000):
            """share of bootstrap resamples (windows drawn with replacement) where this set has more errors than the top"""
            k = len(ids); worse = 0
            for _ in range(n):
                pick = [random.randrange(k) for _ in range(k)]
                if sum(r['per'][j] for j in pick) > sum(top['per'][j] for j in pick): worse += 1
            return worse / n

        print(f'\n== {lang}: {len(sets)} sets of {len(models)} models, {nref} reference words. Live Yogurt: '
              f'{sum(S.errors(refs[i], S.norm(S.load("yogurt-turbo-q5", lang).get(i, ""), lang)) for i in ids) / nref * 100:.2f}% at rtf {json.load(open(os.path.join(ROOT, "results", f"yogurt-turbo-q5.{lang}.meta.json")))["rtf"]}')
        print('  cost/benefit frontier (cheapest set for each step down in errors):')
        for r in frontier:
            pw = worse_than_top(r)
            print(f'    {r["wer"] * 100:6.2f}%  rtf {r["cost"]:5.3f}  P(worse than best set) {pw:4.2f}  {" + ".join(r["set"])}')
        report[lang] = {'frontier': [{k: v for k, v in r.items() if k != 'per'} for r in frontier], 'rtf': rtf,
                        'top': {k: v for k, v in top.items() if k != 'per'}}
    json.dump(report, open(os.path.join(ROOT, 'results', 'subsets.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
