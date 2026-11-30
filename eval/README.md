# Measuring

These scripts produced the numbers in the main README. They score the add-on's own vote (`labCombine.ts` from a Yogurt
checkout with the patch applied), so the measurement covers the code Yogurt runs.

## Settings

| Variable | What |
|---|---|
| `YOGURT_DIR` | the patched Yogurt checkout, with its packages installed |
| `TRANSCRIBE_CLI` | `transcribe-cli.exe` from `engines/build-windows.cmd` |
| `NEMO_CLI` | `nemo-speech.exe` (only for `nemotron-3.5`) |
| `MODELS_DIR` | the folder `models/get-models.sh` filled (use `--all` to measure every model) |
| `YOGURT_ASR_MODEL` | Yogurt's own live model, for the baseline (default: the one in `%APPDATA%\Yogurt\models\asr`) |
| `EVAL_DATA` | where `raw/`, `windows/` and `results/` go (default: this folder) |

The baseline also uses Yogurt's built `whisper-server.exe` (`app/native/.whisper-build`, made by Yogurt's build).

## Steps

Python 3.12 with `numpy pyarrow soundfile num2words`.

1. **Test recordings** into `raw/`:
   - `ami-test-0.parquet`: https://huggingface.co/datasets/edinburghcstr/ami/resolve/main/ihm/test-00000-of-00004.parquet (CC BY 4.0)
   - `summre-dev-0.parquet`: https://huggingface.co/datasets/linagora/SUMM-RE/resolve/main/data/dev/dev-00000-of-00029.parquet (CC BY-SA 4.0)
2. `python -I scripts/prep.py`: cuts 15–30 s stretches of one speaker, with the reference text.
3. `python -I scripts/vocab.py`: a stand-in for the names and jargon Yogurt knows before a meeting.
4. `python -I scripts/run_eval.py yogurt-turbo-q5 qwen3-asr-1.7b cohere-transcribe parakeet-v3 --lang en` (and the
   French set with `--lang fr`): each model's reading of every stretch, with its compute time.
5. `python -I scripts/score.py`: word errors per model and per set. `python -I scripts/subsets.py`: every set of models,
   errors against compute.

`scripts/e2e_lab.ts` runs the whole add-on on one real meeting in a copy of Yogurt's database:
`npx tsx scripts/e2e_lab.ts <copy of yogurt.db> <meeting id> <transcript-lab.json>`.
