# DexSpeak Troubleshooting Guide

## Backend Issues

### Backend won't start

**Symptoms:**
- "Starting backend service..." message stays indefinitely
- Red indicator in sidebar
- Error in console about connection refused

**Solutions:**

1. **Check if port is in use:**
   ```bash
   lsof -i :8765
   ```
   If another process is using the port, terminate it or change DexSpeak's port in settings.

2. **Run backend manually for debugging:**
   ```bash
   cd ~/Desktop/Anti_grav/DexSpeak/backend-python
   source venv/bin/activate
   python main.py --log-level debug
   ```

3. **Check Python dependencies:**
   ```bash
   cd ~/Desktop/Anti_grav/DexSpeak/backend-python
   source venv/bin/activate
   pip install -r requirements.txt
   ```

4. **Verify Python version (3.11+ required):**
   ```bash
   python3 --version
   ```

### Backend crashes during synthesis

**Symptoms:**
- Jobs fail with "Backend disconnected"
- Memory pressure warnings

**Solutions:**

1. **Reduce chunk size** in Settings → Performance
2. **Disable MPS** if using Metal (Settings → Performance → Use MPS off)
3. **Close other memory-intensive apps**
4. Monitor memory with Activity Monitor

---

## Model Issues

### Model download fails

**Symptoms:**
- Progress bar stops
- "Download failed" error

**Solutions:**

1. **Check internet connection**

2. **Check available disk space** (~2GB required):
   ```bash
   df -h ~/Library/Application\ Support
   ```

3. **Manual download:**
   ```bash
   cd ~/Library/Application\ Support/DexSpeak/Models
   git lfs install
   git clone https://huggingface.co/coqui/XTTS-v2
   ```

4. **Use a Hugging Face token** if rate limited:
   - Create account at huggingface.co
   - Generate token in Settings → Access Tokens
   - Set environment variable:
     ```bash
     export HUGGINGFACE_TOKEN=your_token_here
     ```

### Model won't load

**Symptoms:**
- "Model not loaded" in Settings
- XTTS synthesis fails immediately

**Solutions:**

1. **Verify model files exist:**
   ```bash
   ls ~/Library/Application\ Support/DexSpeak/Models/XTTS-v2/
   ```
   Should contain: `model.pth`, `config.json`, `vocab.json`, etc.

2. **Re-download model** (delete existing files first):
   ```bash
   rm -rf ~/Library/Application\ Support/DexSpeak/Models/XTTS-v2
   ```
   Then download again from Settings.

---

## Audio Issues

### Audio clipping or distortion

**Symptoms:**
- Harsh sounds in output
- Crackling or popping

**Solutions:**

1. **Reduce input sample volume** when recording
2. **Enable auto-clean** in voice settings
3. **Check source audio for clipping** (quality score will indicate this)
4. **Lower output loudness target** in export settings

### Voice sounds robotic

**Symptoms:**
- Unnatural pauses
- Mechanical intonation

**Solutions:**

1. **Use a longer reference sample** (15-30 seconds minimum)
2. **Improve sample quality:**
   - Record in quiet environment
   - Maintain consistent microphone distance
   - Speak naturally with varied intonation
3. **Check sample quality score** and follow recommendations

### No audio output

**Symptoms:**
- Preview plays but no sound
- Job completes but file is silent

**Solutions:**

1. **Check system audio output** in System Settings
2. **Verify audio file is not corrupted:**
   ```bash
   afplay ~/Library/Application\ Support/DexSpeak/Cache/jobs/{job-id}/output.wav
   ```
3. **Check console for synthesis errors**

---

## Queue Issues

### Jobs stuck in "Processing"

**Symptoms:**
- Job doesn't complete
- Progress stuck at same percentage

**Solutions:**

1. **Cancel and retry** the job
2. **Check console** for error messages
3. **Restart the backend:**
   - Quit DexSpeak
   - Kill any remaining Python processes:
     ```bash
     pkill -f dexspeak-backend
     ```
   - Restart DexSpeak

### Jobs immediately fail

**Symptoms:**
- Job goes to "Failed" within seconds
- Error message appears

**Solutions:**

1. **Check error message** - it usually indicates the cause
2. **Verify voice profile exists** for the selected voice
3. **Check text is not empty or only whitespace**
4. **For XTTS: ensure model is loaded**

---

## Performance Issues

### Slow synthesis

**Symptoms:**
- XTTS takes more than 30 seconds per sentence

**Solutions:**

1. **Enable MPS** in Settings → Performance (if disabled)
2. **Close other apps** to free memory
3. **Reduce sample rate** in export settings
4. **Use smaller text chunks** (Settings → Performance)

### High memory usage

**Symptoms:**
- Mac becomes slow during synthesis
- Memory pressure warnings

**Solutions:**

1. **Unload model when not in use:**
   - Go to Settings → Model → Unload
2. **Reduce concurrent jobs** (default is 1 for 8GB RAM)
3. **Use smaller chunk sizes**
4. **Restart DexSpeak** to clear cached embeddings

---

## File Issues

### Can't import audio file

**Symptoms:**
- "Unsupported format" error
- File doesn't appear after import

**Solutions:**

1. **Check file format** - supported: WAV, MP3, M4A, FLAC, OGG
2. **Convert to WAV:**
   ```bash
   ffmpeg -i input.xyz output.wav
   ```
3. **Check file isn't corrupted:**
   ```bash
   afplay your_file.wav
   ```

### Project won't open

**Symptoms:**
- Error when opening project
- Project appears corrupted

**Solutions:**

1. **Check project file exists:**
   ```bash
   ls ~/Library/Application\ Support/DexSpeak/Projects/
   ```
2. **Validate JSON:**
   ```bash
   python3 -m json.tool < project.json
   ```
3. **Restore from backup** (if available)

---

## Getting Help

### Collect Debug Information

When reporting issues, include:

1. **System info:**
   ```bash
   system_profiler SPHardwareDataType | head -20
   sw_vers
   ```

2. **DexSpeak logs:**
   ```bash
   cat ~/Library/Application\ Support/DexSpeak/Logs/backend.log | tail -100
   ```

3. **Console output** (from in-app console)

4. **Steps to reproduce** the issue

### Log Locations

- Backend logs: `~/Library/Application Support/DexSpeak/Logs/backend.log`
- Job-specific logs: `~/Library/Application Support/DexSpeak/Logs/jobs/`
- Voice profiles: `~/Library/Application Support/DexSpeak/Voices/`
- Projects: `~/Library/Application Support/DexSpeak/Projects/`

### Reset to Defaults

If all else fails:

```bash
# WARNING: This deletes all DexSpeak data including voice profiles
rm -rf ~/Library/Application\ Support/DexSpeak

# Keep models but reset everything else
rm -rf ~/Library/Application\ Support/DexSpeak/Voices
rm -rf ~/Library/Application\ Support/DexSpeak/Projects
rm -rf ~/Library/Application\ Support/DexSpeak/Cache
rm ~/Library/Application\ Support/DexSpeak/queue.db
```
