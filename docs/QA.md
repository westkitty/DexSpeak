# DexSpeak Manual QA Checklist

## First Launch
- Launch `DexSpeak.app` and confirm the backend starts automatically.
- Confirm the backend health indicator shows `Online`.
- Verify logs folder opens from the backend error overlay (if shown).

## Model Setup
- Open Settings > Voice Cloning Model.
- If XTTS is not downloaded, trigger download and confirm status changes to downloaded.
- If Sopro model is missing, note the warning and download via the app.

## Voice Library
- Create a new custom voice using a short, non-human reference clip.
- Confirm consent gating is required and enforced.
- Verify the new voice appears in the Voice Library list.

## Preview vs Final Render
- In Studio, select a system voice and run Preview; confirm audio plays.
- Select a custom voice and run Preview; confirm audio plays.
- Run Final Render and confirm the job appears in the Queue.

## Long Text Chunking
- Paste a long paragraph (> 400 characters) and run Final Render.
- Confirm the render completes without errors and output audio is continuous.

## Queue Behavior
- Enqueue multiple renders and confirm queue updates.
- Cancel a queued job and verify it reports cancelled.
- Retry a failed job (if available).

## Export
- Export audio to WAV and confirm file is written.
- Export to MP3 and M4A (requires ffmpeg).
- Confirm watermark toggle affects exported output.

## Backend Resilience
- Quit the app and relaunch; confirm backend restarts cleanly.
- If backend fails, verify the error overlay shows and Retry works.

## Logs & Storage
- Confirm logs exist under `~/Library/Application Support/DexSpeak/Logs`.
- Confirm models under `~/Library/Application Support/DexSpeak/Models`.
- Confirm cache under `~/Library/Application Support/DexSpeak/Cache`.
