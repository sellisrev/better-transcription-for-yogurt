"""A stand-in for what Yogurt knows before a meeting (attendees, companies, the person's jargon list): per meeting, the
words of its reference that are no everyday word (not in Yogurt's word list) and are said at least twice, up to 20.
English only: the word list is English, so in French every word would look unusual.
Out: windows/vocab.json {meeting: [terms]}
"""
import collections, json, os, re

ROOT = os.environ.get('EVAL_DATA') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICT = os.path.join(os.environ['YOGURT_DIR'], 'app', 'resources', 'dict', 'words')

SLANG = {'okay', 'wanna', 'gonna', 'kinda', 'hmm', 'gotta', 'yeah', 'yep', 'nope', 'dunno', 'sorta', 'alright', 'mhm', 'uhhuh'}
words = {w.strip().lower() for w in open(DICT, encoding='utf-8', errors='ignore')}
by = collections.defaultdict(collections.Counter)
for l in open(os.path.join(ROOT, 'windows', 'en.jsonl'), encoding='utf-8'):
    w = json.loads(l)
    for tok in re.findall(r"[A-Za-z][A-Za-z'.]+", w['ref']):
        t = tok.strip(".'").lower()
        stems = {t, t[:-1], t[:-2], t[:-3], t[:-3] + 'e', t[:-2] + 'e', t[:-1] + 'e', t[:-3] + 'y'}  # plural, -ed, -ing, -ies
        if len(t) >= 4 and "'" not in t and not (stems & words) and t not in SLANG: by[w['meeting']][t] += 1
vocab = {m: [t for t, n in c.most_common(20) if n >= 2] for m, c in by.items()}
json.dump(vocab, open(os.path.join(ROOT, 'windows', 'vocab.json'), 'w'), indent=1)
for m, v in vocab.items(): print(m, v)
