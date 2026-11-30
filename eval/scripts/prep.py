"""Builds the eval windows: 16 kHz mono wavs of 15-30 s of one speaker, with the reference text.

AMI (English, CC BY 4.0): headset utterances of one speaker, consecutive ones joined with 0.3 s of silence.
SUMM-RE (French, CC BY-SA 4.0): one speaker's track, consecutive segments cut out as one stretch.
Out: windows/<lang>/<id>.wav and windows/<lang>.jsonl ({id, wav, ref, meeting, speaker, dur}).
"""
import io, json, os, sys, zlib
import numpy as np, pyarrow.parquet as pq, soundfile as sf

ROOT = os.environ.get('EVAL_DATA') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, OUT = os.path.join(ROOT, 'raw'), os.path.join(ROOT, 'windows')
MIN_S, MAX_S, PER_LANG_S = 15.0, 30.0, 20 * 60


def to16k(a, sr):
    if a.ndim > 1: a = a.mean(axis=1)
    if sr == 16000: return a.astype(np.float32)
    n = int(round(len(a) * 16000 / sr))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)


def write(lang, items):
    os.makedirs(os.path.join(OUT, lang), exist_ok=True)
    total = 0
    with open(os.path.join(OUT, f'{lang}.jsonl'), 'w', encoding='utf-8') as f:
        for it in items:
            if total >= PER_LANG_S: break
            wav = os.path.join(OUT, lang, it['id'] + '.wav')
            sf.write(wav, it.pop('audio'), 16000, subtype='PCM_16')
            it['wav'] = wav
            total += it['dur']
            f.write(json.dumps(it, ensure_ascii=False) + '\n')
    print(lang, f'{total / 60:.1f} min')


def ami():
    rows = pq.read_table(os.path.join(RAW, 'ami-test-0.parquet')).to_pylist()
    by = {}
    for r in rows: by.setdefault((r['meeting_id'], r['speaker_id']), []).append(r)
    items = []
    for (m, spk), us in sorted(by.items()):
        us.sort(key=lambda r: r['begin_time'])
        cur, texts, dur = [], [], 0.0
        for u in us:
            a, sr = sf.read(io.BytesIO(u['audio']['bytes']))
            a = to16k(a, sr)
            if cur and dur + len(a) / 16000 > MAX_S:
                if dur >= MIN_S: items.append((m, spk, cur, texts, dur))
                cur, texts, dur = [], [], 0.0
            cur += [a, np.zeros(4800, np.float32)]; texts.append(u['text']); dur += len(a) / 16000 + 0.3
        if dur >= MIN_S: items.append((m, spk, cur, texts, dur))
    # spread over meetings and speakers rather than one long talker
    items.sort(key=lambda x: (zlib.crc32(f"{x[0]}{x[1]}{len(x[3])}".encode()) % 997))
    return [{'id': f'{m}_{spk}_{i:03d}', 'meeting': m, 'speaker': spk, 'ref': ' '.join(t), 'dur': round(d, 2), 'audio': np.concatenate(c)}
            for i, (m, spk, c, t, d) in enumerate(items) if len(' '.join(t).split()) >= 20]


def summre():
    items = []
    for r in pq.read_table(os.path.join(RAW, 'summre-dev-0.parquet')).to_pylist():
        a, sr = sf.read(io.BytesIO(r['audio']['bytes']))
        a = to16k(a, sr)
        segs = sorted(r['segments'], key=lambda s: s['start'])
        group = []
        def flush():
            if not group: return
            s, e = group[0]['start'] - 0.2, group[-1]['end'] + 0.2
            if e - s >= MIN_S:
                ref = ' '.join(g['transcript'] for g in group)
                items.append({'id': f"{r['audio_id']}_{len(items):03d}", 'meeting': r['meeting_id'], 'speaker': r['speaker_id'], 'ref': ref,
                              'dur': round(e - s, 2), 'audio': a[int(max(0, s) * 16000):int(e * 16000)]})
        for sg in segs:
            if group and (sg['end'] - group[0]['start'] > MAX_S or sg['start'] - group[-1]['end'] > 2.0):
                flush(); group = []
            group.append(sg)
        flush()
    items.sort(key=lambda x: zlib.crc32(x["id"].encode()) % 997)
    return [x for x in items if len(x['ref'].split()) >= 20]


if __name__ == '__main__':
    write('en', ami())
    write('fr', summre())
