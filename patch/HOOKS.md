# Where the patch touches Yogurt

`transcript-lab.patch` is one commit on top of the Yogurt commit in `BASE`. Most of it is new files, which never
conflict. These are the only changes to Yogurt's own files. When an update displaces one, take Yogurt's side of the file
and put the hook back as described here.

| Yogurt file | Hook |
|---|---|
| `app/src/main/index.ts` | `import { hookTranscriptLab } from './lab/ipc'`, plus one call after `const notes = hookNotes({...})` (next to the `setup.onState` that resumes uploads), where `store`, `indexer`, `notes`, `win` and `sendWidgetTranscript` all exist: `hookTranscriptLab({ store, userData: userDataDir(), dirOf: (id) => join(userDataDir(), 'meetings', id), exts: audioExts(process.platform, isFake()), windows: () => [win], transcriptChanged: (id) => { void indexer.changed(id); sendWidgetTranscript('transcript:speakers', id); notes.refresh(id) } })` |
| `app/src/preload/index.ts` | A `lab: { enabled, view, run, stop, use, fix, scores, onChanged }` block after `transcript: {...}`, invoking `lab:*` channels and listening on `lab:changed`. |
| `app/src/shared/types.ts` | `import type { LabScores, LabView } from './lab'`, plus the matching `lab: {...}` block in `YogurtApi` after `transcript: {...}`. |
| `app/src/renderer/src/components/Transcript.tsx` | `import { LabBar, LabCompare, useLab } from './TranscriptLab'`. In `useLines`: a `window.yogurt.lab?.onChanged` listener (optional: Yogurt's own tests mock `window.yogurt` without `lab`) that, when the transcript changed, calls `load(true)` (reads every line again and replaces them: lines can disappear, and the `onSpeakers` merge doesn't handle that), removed on cleanup. In `Transcript`, after all of Yogurt's own hooks (just before `return (`, so Yogurt's tests that mock `useState` in order still line up): `const lab = useLab(id)` and the `comparing` state (reset when `id` changes); `extra={lab.enabled && <LabBar …/>}` on `<TranscriptFind>`; `{comparing && lab.view ? <LabCompare …/> : <div className="transcript-scroll-wrap …">…</div>}` around the list. |
| `app/src/renderer/src/components/TranscriptFind.tsx` | An optional `extra?: ReactNode` prop, rendered as `{extra}` just before the close button (`transcript-actions`). |

## Yogurt code the add-on relies on

A change to any of these needs a look, not just a rebase:

- **`store.ts`:** `db` is public. `segments`, `addSegments`, `deleteSegments` and `createMeeting` keep their signatures.
  The `segments_fts` triggers keep search in step with `UPDATE segments SET text`.
- **`vocab.ts`:** `meetingWords`, `whisperPrompt`, `respell`.
- **`audio.ts`:** `trackFile`, `audioExts`.
- **`meeting.ts`:** `onMeetingStart`, `onMeetingStop`.
- **`capture.ts`:** `recordingFinished`.
- **`asr/index.ts`:** `transcriptFinished`, `transcribing`.
- **`asr/transcribe.ts`:** `wavBytes`.
- **`ipcArgs.ts`:** `isId`.
