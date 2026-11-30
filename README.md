# Better transcription for Yogurt

[Yogurt](https://github.com/FrigadeHQ/yogurt) writes meeting notes on your own computer. Its live transcript comes from
one fast speech model. That keeps Yogurt simple, but the transcript gets about one word in five wrong in English
meetings.

This add-on fixes that after the meeting ends. Several stronger open speech models listen to the recording again and
vote word by word, and the result replaces the live transcript. On the meetings it was measured on, word errors went
from 21% to 12% in English and from 15% to 7% in French. Everything stays on your computer.

The cost is setup and computer time: you install two speech engines and about 30 GB of models yourself. After each
meeting, the re-read takes about a fifth of the meeting's length on a recent laptop with a strong integrated GPU.
Yogurt's team decided this setup doesn't belong in Yogurt itself
([discussion](https://github.com/FrigadeHQ/yogurt/pull/51)), so it lives here, as a patch on top of Yogurt.

## What you get

- **After every meeting**, the better transcript replaces the live one. Speakers and timings stay.
- **A version picker** in the transcript panel: the live transcript, the combined one, or any single model's reading.
- **Compare**: each stretch of the meeting with the words the models disagreed on, every model's reading, and Fix.
- **Fix**: type the right text for a stretch. It's shown in every version, and it scores each model on your own
  meetings, so the picker can show which version gets your meetings most right.
- **Names and jargon**: the meeting's attendees, their companies and Yogurt's jargon list go to the models that can use
  them, and count as an extra vote.
- **English and French in one meeting**: the language is worked out stretch by stretch.
- **Off by default**: no config file means no change to Yogurt.

## Measured

Word error rate on meeting recordings: AMI headset recordings in English (20 minutes) and SUMM-RE in French (12 minutes
from a single meeting, so the French figures are only a guide). Compute is seconds of work per second of audio on a
Ryzen AI Max+ 395 (Radeon 8060S, Vulkan), model loading included.

| | English | Compute | French | Compute |
|---|---|---|---|---|
| Yogurt's live transcript (whisper large-v3-turbo q5) | 21.3% | 0.11 | 14.8% | 0.12 |
| Qwen3-ASR 1.7B alone | 14.3% | 0.14 | 7.7% | 0.16 |
| **Qwen3-ASR + Cohere Transcribe + Parakeet v3** (default) | **12.0%** | **0.19** | | |
| Qwen3-ASR + Parakeet v3 + Granite Speech 4.1 | 11.3% | 0.35 | | |
| **Qwen3-ASR + Nemotron 3.5 Transcribe + Canary 1B v2** (default) | | | **7.0%** | **0.30** |

These sets were picked by scoring every combination of nine models for errors against compute. Two findings:

- **One strong model gets most of the gain.** Three models from different families get a little more.
- **More models aren't better.** Weak voters outvote a strong one: five models in French gave 12.8%.

A language model settling the disputed words (Gemma 4 26B) didn't lower errors, so it isn't part of the add-on.
`eval/` has the scripts to repeat the measurements.

## Install (Windows)

You need a Yogurt checkout you build yourself (see Yogurt's README), Git, ffmpeg, and for the engines CMake, Ninja, the
Vulkan SDK and Visual Studio 2022 with C++.

1. **Patch Yogurt.** `powershell -ExecutionPolicy Bypass -File tools\apply.ps1 -Yogurt C:\path\to\yogurt`, then build
   and run Yogurt as usual. The patch is made for the Yogurt version in `patch/BASE_VERSION`.
2. **Build the engines.** `engines\build-windows.cmd C:\AI\engines` builds
   [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp) (MIT) and
   [NeMo-Speech.cpp](https://github.com/NVIDIA/NeMo-Speech.cpp) (Apache-2.0) at the commits that were measured.
3. **Download the models.** `bash models/get-models.sh C:/AI/models/audio` fetches the five models and checks each
   file's SHA-256 against Hugging Face.
4. **Turn it on.** `powershell -ExecutionPolicy Bypass -File tools\write-config.ps1 -Models C:\AI\models\audio -Engines C:\AI\engines`
   writes `%APPDATA%\Yogurt\transcript-lab.json`. Restart Yogurt. Delete that file to turn the add-on off.

Mac and Linux: the code works there (the config file goes in Yogurt's profile folder), but the scripts here are for
Windows only so far.

## Settings (`transcript-lab.json`)

`config/transcript-lab.example.json` is the default set. For each model:

- **`takes`**: what the model gets besides the audio: `language`, `vocabulary`, `context`.
- **`languages`**: the stretches it reads.
- **`detects: true`**: the model that reports the language it heard; it goes first.
- **`combine: false`**: run it to compare only, outside the vote.

And for the whole file:

- **`mode`**: `vote`, `pick` (the one reading closest to the others) or `best` (the highest `weight`), for all
  languages or per language: `{"en": "vote", "fr": "best"}`.
- **`auto: false`**: re-read meetings only when you press Run models.
- **A broken file** turns the add-on off, and Yogurt's log says why.

## How it fits into Yogurt

The add-on's code lives in its own files (`app/src/main/lab/`, `app/src/shared/lab*.ts`,
`app/src/renderer/src/components/TranscriptLab.*`, tests `app/test/lab*.test.ts`). It touches five of Yogurt's files
with small hooks, listed in `patch/HOOKS.md`. When Yogurt changes, `tools/refresh-patch.ps1` moves the patch onto the
new version and runs the add-on's tests there. HOOKS.md says how to put a hook back if a change in Yogurt displaces it.

## Limits

- Measured on two public test sets and one computer. Your meetings, microphones and hardware will differ: use Fix on a
  few stretches to see the error rates on your own meetings.
- The French figures come from 12 minutes of a single meeting.
- It needs memory and a GPU to spare: Nemotron 3.5 alone is about 20 GB.
- Nothing changes during the call: the better transcript comes after the meeting.

## License

MIT, like Yogurt. See `LICENSE`.
