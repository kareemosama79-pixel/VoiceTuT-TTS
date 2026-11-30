# Karim Voice Studio AI — v0.2

Local personal Egyptian-Arabic and English voice-over studio built on VoiceTut-TTS.
Record your default voice once and reuse it after restarting. Optional ad, education, documentary and calm styles each use their own persistent reference recording; they are not synthetic emotion presets.

## Windows
1. Install Python 3.10, Git and matching NVIDIA drivers.
2. Run install-windows.bat. Select CUDA build appropriate for your GPU. CPU may be slow or unsupported by some backbone versions.
3. Run start-windows.bat. Open http://127.0.0.1:7861 on your computer.
4. In the voice setup tab, record a clean 10–20 second sample, enter the exact spoken words, confirm consent and save as the default profile.
5. In the generation tab, choose your default profile and enter a script. No need to record again.
6. Optional: save separate samples for other speaking styles. Choose those styles only after saving their references.

## v0.2
- Default profile remains compatible with v0.1.
- Five persistent local voice profiles, microphone or audio upload.
- Up to 20,000 characters per request, chunked with upstream streaming and real pauses.
- Speed, generation steps, guidance and Egyptian/English language choice.
- WAV and optional MP3. Install FFmpeg and add it to PATH for reliable MP3 export; otherwise uses libsndfile if MP3 encoding is supported.
- Local audio history, basic peak normalization and DC-offset removal (not noise isolation).
- CUDA float16 or CPU float32.

Voice data and outputs are stored outside this public repository in %LOCALAPPDATA%/KarimVoiceStudio (Windows) or ~/.local/share/KarimVoiceStudio. Deleting a profile removes its stored reference and metadata, not generated recordings or Gradio temporary copies. Never commit personal audio. Localhost only; do not expose publicly. First generation downloads model weights. No model training is performed. This feature uses zero-shot cloning; quality and style similarity depend on the reference and checkpoint. Full GPU inference, MP3 encoding and browser microphone behavior require real-device verification.

## Testing
After installing web dependencies, run from repository root:
```
python -m unittest discover -s personal_studio/tests -v
```
The tests use synthetic tones, local temporary storage and a mocked model; they do not download weights or demonstrate voice similarity.

Upstream: https://github.com/MohammedAly22/VoiceTuT-TTS (Apache-2.0). Use only your own voice or voices for which you have explicit permission.
