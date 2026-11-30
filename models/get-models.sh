#!/bin/bash
# Downloads the lab's models into <folder>/<repo-name>/ and checks each file's SHA-256 against the one Hugging Face lists.
#   bash models/get-models.sh <folder> [--all]
# Default: the five models in config/transcript-lab.example.json. --all adds the others that were measured.
# Sizes: about 31 GB by default (Nemotron 3.5 is most of it), about 65 GB with --all.
set -u
dir_root=${1:?usage: get-models.sh <folder> [--all]}
mkdir -p "$dir_root" && cd "$dir_root" || exit 1
list() {
  cat <<LIST
handy-computer/Qwen3-ASR-1.7B-gguf Qwen3-ASR-1.7B-F16.gguf
handy-computer/cohere-transcribe-03-2026-gguf cohere-transcribe-03-2026-F16.gguf
handy-computer/parakeet-tdt-0.6b-v3-gguf parakeet-tdt-0.6b-v3-F16.gguf
handy-computer/canary-1b-v2-gguf canary-1b-v2-F16.gguf
AtomicChat/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-GGUF NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-Encoder-F16.gguf
AtomicChat/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-GGUF NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-AD-IQ4_NL.gguf
LIST
  [ "${2:-}" = "--all" ] && cat <<LIST
handy-computer/granite-speech-4.1-2b-gguf granite-speech-4.1-2b-F16.gguf
handy-computer/whisper-large-v3-turbo-gguf whisper-large-v3-turbo-F16.gguf
handy-computer/whisper-large-v3-gguf whisper-large-v3-F16.gguf
handy-computer/Voxtral-Small-24B-2507-gguf Voxtral-Small-24B-2507-Q8_0.gguf
LIST
}
bad=0
while read -r repo file; do
  dir=$(basename "$repo"); mkdir -p "$dir"
  want=$(curl -s "https://huggingface.co/api/models/$repo/tree/main" | python -c "import sys,json;print([f['lfs']['oid'] for f in json.load(sys.stdin) if f['path']=='$file'][0])")
  if [ ! -f "$dir/$file" ]; then curl -sL --retry 5 -C - -o "$dir/$file.part" "https://huggingface.co/$repo/resolve/main/$file" && mv "$dir/$file.part" "$dir/$file"; fi
  got=$(sha256sum "$dir/$file" | cut -d' ' -f1)
  if [ "$got" = "$want" ]; then echo "OK  $dir/$file"; else echo "BAD $dir/$file got $got want $want"; bad=1; fi
done < <(list "$@")
exit $bad
