# DexSpeak QA Checklist

Manual testing checklist for DexSpeak releases.

## First-Run Experience

- [ ] App launches without crash
- [ ] Backend service starts automatically
- [ ] Connection indicator shows green when backend is ready
- [ ] Model download prompt appears (if XTTS not present)
- [ ] Model download can be paused/resumed
- [ ] Progress bar updates during download
- [ ] Model files are stored in correct location

## System Voices

- [ ] System voice list populates correctly
- [ ] All major system voices appear (Samantha, Alex, etc.)
- [ ] Preview button plays sample text immediately
- [ ] System voice synthesis completes quickly (<2 seconds)
- [ ] Generated audio sounds correct
- [ ] Can select system voice as default

## Custom Voices (Voice Cloning)

### Recording
- [ ] Microphone permission requested on first use
- [ ] Level meter responds to audio input
- [ ] Recording timer counts correctly
- [ ] Can stop recording at any time
- [ ] Recorded file is saved correctly

### Import
- [ ] Can import WAV files
- [ ] Can import MP3 files
- [ ] Can import M4A files
- [ ] Corrupt files show error message
- [ ] Very short files (<3s) are rejected with message

### Consent
- [ ] Consent checkbox is required before creation
- [ ] Checkbox text clearly explains ownership requirement
- [ ] Cannot bypass consent checkbox
- [ ] Warning about impersonation is visible

### Quality Analysis
- [ ] Quality score appears after upload/record
- [ ] Recommendations appear for poor quality samples
- [ ] Clipping detection works
- [ ] SNR estimate appears
- [ ] Duration is calculated correctly

### Synthesis
- [ ] Voice profile is saved after creation
- [ ] Custom voice appears in voice library
- [ ] XTTS synthesis completes (may take 5-30 seconds)
- [ ] Output audio resembles input voice
- [ ] No distortion or artifacts in output

## TTS Studio

### Text Editor
- [ ] Text entry works with proper formatting
- [ ] Word count updates in real-time
- [ ] Inline tags are recognized: `[pause=500]`
- [ ] Inline tags are recognized: `[rate=1.2]`
- [ ] Inline tags are recognized: `[pitch=+2]`
- [ ] Can insert tags from tag help bar

### Preview
- [ ] Preview button plays first 100 chars
- [ ] Preview uses selected voice
- [ ] Preview is interruptible

### Rendering
- [ ] Render button enqueues job
- [ ] Job appears in queue immediately
- [ ] Progress updates in timeline view
- [ ] Completed audio appears in timeline
- [ ] Can click timeline block to select

## Queue

### Job Management
- [ ] Pending jobs show clock icon
- [ ] Processing jobs show spinner
- [ ] Completed jobs show checkmark
- [ ] Failed jobs show warning icon
- [ ] Progress percentage updates
- [ ] ETA estimate appears

### Actions
- [ ] Cancel button stops pending job
- [ ] Cancel button stops processing job (gracefully)
- [ ] Retry button re-queues failed job
- [ ] Download button saves audio file
- [ ] Clear completed removes finished jobs

### Long Text
- [ ] Text over 1000 characters is chunked
- [ ] Each chunk processes sequentially
- [ ] Final audio is stitched correctly
- [ ] No gaps or overlaps between chunks

## Export

### Formats
- [ ] WAV 16-bit export works
- [ ] WAV 24-bit export works
- [ ] MP3 export works
- [ ] M4A export works
- [ ] Sample rate options work (22050, 24000, 44100, 48000)

### Watermark
- [ ] Watermark toggle appears in export settings
- [ ] Default is ON
- [ ] Disabling shows warning
- [ ] Watermark is embedded but inaudible
- [ ] Metadata includes voice name and date

### Presets
- [ ] Narration preset applies correct settings
- [ ] Terminal Whisper preset applies correct settings
- [ ] Broadcast preset applies correct settings
- [ ] Ritual preset applies correct settings

## Settings

### Privacy
- [ ] Local-only mode toggle works
- [ ] Local-only mode hides cloud options
- [ ] Cloud toggle (when visible) is OFF by default
- [ ] Privacy warning appears when enabling cloud

### Model Management
- [ ] Model status shows correctly
- [ ] Download button appears if model missing
- [ ] Model info sheet shows correct info
- [ ] Storage path is displayed
- [ ] Clear cache button works

### Performance
- [ ] MPS toggle auto-detects GPU availability
- [ ] CPU threads slider adjusts setting
- [ ] Chunk size slider adjusts setting
- [ ] Changes persist after app restart

## Console

- [ ] Console shows backend logs
- [ ] Logs update in real-time
- [ ] Level filter works (Info, Warning, Error)
- [ ] Auto-scroll keeps view at bottom
- [ ] Clear button removes all logs
- [ ] Timestamps are correct

## Error Handling

- [ ] Backend crash shows error overlay
- [ ] Retry button attempts reconnection
- [ ] Network errors show appropriate messages
- [ ] Model not found shows download prompt
- [ ] Corrupt project files handled gracefully
- [ ] Invalid audio files show error message

## Performance (M1 MacBook Air 8GB)

- [ ] App launch time < 5 seconds
- [ ] Backend startup < 10 seconds
- [ ] Memory usage < 4GB during idle
- [ ] Memory usage < 6GB during synthesis
- [ ] XTTS synthesis for 1 sentence < 10 seconds
- [ ] No memory leak after 30 jobs
- [ ] App responsive during synthesis

## Accessibility

- [ ] High contrast toggle works
- [ ] Font scaling applies to all text
- [ ] Keyboard navigation works for all screens
- [ ] VoiceOver announces elements correctly
- [ ] Focus order is logical
- [ ] Color alone doesn't convey information

## Edge Cases

- [ ] Empty text submission is prevented
- [ ] Very long text (10,000+ chars) is handled
- [ ] Unicode and emoji in text work
- [ ] Special characters don't break parsing
- [ ] Multiple rapid preview requests handled
- [ ] Switching voices mid-render handled
- [ ] App close during render saves state
- [ ] App reopen resumes queue
