# Karim Voice Studio AI

إضافة محلية خاصة لنسخة VoiceTut-TTS، مع ملف صوت افتراضي دائم. لا يلزم إعادة التسجيل أو إدخال النص المرجعي أو تأكيد الإذن عند كل توليد.

## Windows

1. Install Python 3.10, Git and compatible NVIDIA drivers.
2. Run install-windows.bat in this folder. Choose the PyTorch build matching your GPU; CPU is offered but may be slow or unsupported by the backbone.
3. Run start-windows.bat. The local UI opens at http://127.0.0.1:7861.
4. Open the voice setup accordion, record 10–20 seconds via the microphone or upload a clean sample, enter its exact transcript and confirm consent. Click save.
5. Enter a new script and generate. The stored reference is reused on every subsequent session; no repeated recording.
6. To replace or delete the default voice, use the setup accordion.

The first generation downloads model weights from Hugging Face. Subsequent use can reuse cached weights. This is zero-shot cloning, not model fine-tuning. Quality depends on the recording and model. WAV files are saved under the local app data folder, outside the repository: %LOCALAPPDATA%/KarimVoiceStudio on Windows. On other platforms the default is ~/.local/share/KarimVoiceStudio. Do not upload personal reference audio to this public fork. Deleting the profile removes its stored reference, not generated files or Gradio temporary copies. The interface is local only; do not expose it to the internet without authentication and access controls.

Upstream: https://github.com/MohammedAly22/VoiceTuT-TTS (Apache-2.0). The original license and upstream code remain intact. Use only your own voice or voices for which you have explicit permission. This add-on is not yet tested against the downloaded model and actual GPU.
