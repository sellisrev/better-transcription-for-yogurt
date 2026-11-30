"""Transcribes the eval windows with each candidate model and saves what it heard.

python -I run_eval.py <model> [<model> ...] [--lang en|fr] [--prompt]
Out: results/<model>[+p].<lang>.jsonl ({id, hyp, secs}) and results/<model>[+p].<lang>.meta.json (load, total, rtf).
--prompt gives each window the meeting's vocabulary (vocab.json), for models that take one.
"""
import json, os, subprocess, sys, time, urllib.request, uuid

def env(k):
    v = os.environ.get(k)
    if not v: sys.exit(f'set {k} (see eval/README.md)')
    return v


ROOT = os.environ.get('EVAL_DATA') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TCPP = env('TRANSCRIBE_CLI')
A = env('MODELS_DIR')
Y = env('YOGURT_DIR')
YOG = os.path.join(Y, 'app', 'native', '.whisper-build', 'build', 'bin', 'Release', 'whisper-server.exe')
YOG_MODEL = os.environ.get('YOGURT_ASR_MODEL') or os.path.join(os.environ.get('APPDATA', ''), 'Yogurt', 'models', 'asr', 'ggml-large-v3-turbo-q5_0.bin')

# lang: passes -l; vocab: --vocabulary; ctx: --prompt (context text)
MODELS = {
    'yogurt-turbo-q5': {'engine': 'whisper-server', 'model': YOG_MODEL,
                        'vad': os.path.join(Y, 'app', 'resources', 'vad', 'ggml-silero-v6.2.0.bin')},
    'whisper-turbo': {'engine': 'tcpp', 'model': rf'{A}\whisper-large-v3-turbo-gguf\whisper-large-v3-turbo-F16.gguf', 'lang': True, 'vocab': True, 'ctx': True},
    'whisper-large-v3': {'engine': 'tcpp', 'model': rf'{A}\whisper-large-v3-gguf\whisper-large-v3-F16.gguf', 'lang': True, 'vocab': True, 'ctx': True},
    'qwen3-asr-1.7b': {'engine': 'tcpp', 'model': rf'{A}\Qwen3-ASR-1.7B-gguf\Qwen3-ASR-1.7B-F16.gguf', 'lang': True, 'vocab': True, 'ctx': True},
    'qwen3-asr-auto': {'engine': 'tcpp', 'model': rf'{A}\Qwen3-ASR-1.7B-gguf\Qwen3-ASR-1.7B-F16.gguf', 'vocab': True, 'ctx': True},
    'cohere-transcribe':{'engine': 'tcpp', 'model': rf'{A}\cohere-transcribe-03-2026-gguf\cohere-transcribe-03-2026-F16.gguf', 'lang': True},
    'parakeet-v3': {'engine': 'tcpp', 'model': rf'{A}\parakeet-tdt-0.6b-v3-gguf\parakeet-tdt-0.6b-v3-F16.gguf'},
    'canary-1b-v2': {'engine': 'tcpp', 'model': rf'{A}\canary-1b-v2-gguf\canary-1b-v2-F16.gguf', 'lang': True},
    'granite-4.1-2b': {'engine': 'tcpp', 'model': rf'{A}\granite-speech-4.1-2b-gguf\granite-speech-4.1-2b-F16.gguf', 'lang': True, 'vocab': True},
    'nemotron-3.5': {'engine': 'nemo', 'model': rf'{A}\NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-GGUF\NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-AD-IQ4_NL.gguf'},
    'voxtral-small-24b':{'engine': 'tcpp', 'model': rf'{A}\Voxtral-Small-24B-2507-gguf\Voxtral-Small-24B-2507-Q8_0.gguf', 'lang': True},
}


def windows(lang):
    with open(os.path.join(ROOT, 'windows', f'{lang}.jsonl'), encoding='utf-8') as f:
        return [json.loads(l) for l in f]


def vocab_for(w):
    try:
        with open(os.path.join(ROOT, 'windows', 'vocab.json'), encoding='utf-8') as f:
            return json.load(f).get(w['meeting'], [])
    except FileNotFoundError:
        return []


def run_tcpp(cfg, ws, lang, prompt):
    out = []
    t0 = time.time()
    # one process per distinct vocabulary (one per meeting with --prompt, else one for all): the model loads once per batch
    groups = {}
    for w in ws: groups.setdefault(tuple(vocab_for(w)) if prompt else (), []).append(w)
    for voc, group in groups.items():
        lst = os.path.join(ROOT, 'results', f'list-{uuid.uuid4().hex[:8]}.txt')
        with open(lst, 'w', encoding='utf-8') as f: f.write('\n'.join(w['wav'] for w in group) + '\n')
        args = [TCPP, '-q', '-m', cfg['model'], '--backend', 'vulkan', '--batch', lst, '--batch-jsonl']
        if cfg.get('lang'): args += ['-l', lang]
        if prompt and voc and cfg.get('vocab'): args += ['--vocabulary', ','.join(voc)]
        p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8')
        os.remove(lst)
        if p.returncode != 0: raise SystemExit(f'transcribe-cli failed ({p.returncode}): {p.stderr[-2000:]}')
        by = {}
        for line in p.stdout.splitlines():
            if not line.startswith('{'): continue
            j = json.loads(line)
            if 'file' in j: by[os.path.normcase(j['file'])] = j
        for w in group:
            j = by.get(os.path.normcase(w['wav']), {})
            heard = j.get('raw_text', '').split('<asr_text>')[0].replace('language', '').strip() if '<asr_text>' in j.get('raw_text', '') else None
            out.append({'id': w['id'], 'hyp': j.get('text', ''), **({'heard': heard} if heard else {}), 'secs': round((j.get('encode_ms', 0) + j.get('decode_ms', 0) + j.get('mel_ms', 0)) / 1000, 3),
                        **({'error': j['error']} if 'error' in j else {})})
    return out, time.time() - t0


def run_whisper_server(cfg, ws, lang, prompt):
    port = 18731
    p = subprocess.Popen([YOG, '-m', cfg['model'], '--host', '127.0.0.1', '--port', str(port), '-t', '4', '-bs', '5', '--vad', '-vm', cfg['vad']],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    try:
        for _ in range(120):
            try: urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=1); break
            except Exception: time.sleep(0.5)
        out = []
        for w in ws:
            fields = {'response_format': 'json', 'language': lang, 'temperature': '0.0'}
            if prompt and vocab_for(w): fields['prompt'] = 'We talk about ' + ', '.join(vocab_for(w)) + '.'
            b = uuid.uuid4().hex
            body = b''.join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
            body += f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="w.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
            body += open(w['wav'], 'rb').read() + f'\r\n--{b}--\r\n'.encode()
            s = time.time()
            r = urllib.request.Request(f'http://127.0.0.1:{port}/inference', data=body, headers={'Content-Type': f'multipart/form-data; boundary={b}'})
            j = json.loads(urllib.request.urlopen(r, timeout=600).read())
            out.append({'id': w['id'], 'hyp': j.get('text', '').strip(), 'secs': round(time.time() - s, 3)})
        return out, time.time() - t0
    finally:
        p.kill()


NEMO = os.environ.get('NEMO_CLI', '')


def run_nemo(cfg, ws, lang, prompt):
    """nemo-speech over a directory of the windows (one recognizer, batched); json per file in an output directory"""
    import shutil, tempfile
    tmp = tempfile.mkdtemp(prefix='nemo-')
    src, dst = os.path.join(tmp, 'in'), os.path.join(tmp, 'out')
    os.makedirs(src)
    for w in ws: shutil.copy(w['wav'], os.path.join(src, w['id'] + '.wav'))
    t0 = time.time()
    args = [NEMO, 'transcribe', src, '-m', cfg['model'], '--backend', 'vulkan', '-l', lang, '-f', 'json', '--output-dir', dst, '-c', '4', '--force']
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace')
    wall = time.time() - t0
    if p.returncode != 0: raise SystemExit(f'nemo-speech failed ({p.returncode}): {p.stderr[-2000:]}')
    out = []
    for w in ws:
        f = os.path.join(dst, w['id'] + '.json')
        j = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
        out.append({'id': w['id'], 'hyp': (j.get('text') or j.get('transcript') or '').strip(), 'secs': 0})
    shutil.rmtree(tmp, ignore_errors=True)
    return out, wall


def main():
    args = sys.argv[1:]
    prompt = '--prompt' in args
    langs = [args[args.index('--lang') + 1]] if '--lang' in args else ['en', 'fr']
    names = [a for a in args if a in MODELS]
    os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
    for name in names:
        cfg = MODELS[name]
        for lang in langs:
            ws = windows(lang)
            out, wall = {'tcpp': run_tcpp, 'whisper-server': run_whisper_server, 'nemo': run_nemo}[cfg['engine']](cfg, ws, lang, prompt)
            tag = name + ('+p' if prompt else '')
            with open(os.path.join(ROOT, 'results', f'{tag}.{lang}.jsonl'), 'w', encoding='utf-8') as f:
                for o in out: f.write(json.dumps(o, ensure_ascii=False) + '\n')
            audio = sum(w['dur'] for w in ws)
            meta = {'wall_s': round(wall, 1), 'audio_s': round(audio, 1), 'rtf': round(wall / audio, 4), 'errors': sum(1 for o in out if 'error' in o or not o['hyp'])}
            json.dump(meta, open(os.path.join(ROOT, 'results', f'{tag}.{lang}.meta.json'), 'w'))
            print(tag, lang, meta, flush=True)


if __name__ == '__main__':
    main()
