"""Private local voice profile and voice-over studio for VoiceTut-TTS."""
import json
import os
import threading
from pathlib import Path
from uuid import uuid4

import gradio as gr
import soundfile as sf

ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local" / "share"))) / "KarimVoiceStudio"
ROOT.mkdir(parents=True, exist_ok=True)
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)
PROFILE = ROOT / "profile.json"
LOCK = threading.RLock()
MODEL = None
SAMPLE_TEXT = "أهلاً بيكم، النهارده هنتكلم عن فكرة جديدة. أنا بحب أتعلم وأجرب التكنولوجيا، وأستخدمها في شغلي ومشاريعي. كل يوم فيه فرصة إننا نطور نفسنا ونقدم حاجة أحسن."

def get_model():
    global MODEL
    if MODEL is None:
        from voicetut_tts import VoiceTutTTS
        MODEL = VoiceTutTTS.from_pretrained("mohammedaly22/VoiceTut-TTS")
    return MODEL

def load_profile():
    try:
        p = json.loads(PROFILE.read_text(encoding="utf-8"))
        filename = p["file"]
        if Path(filename).name != filename or not filename.startswith("reference-"):
            return None
        audio = ROOT / filename
        if audio.is_file() and p["text"].strip() and p.get("consent") is True:
            return audio, p["text"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None

def profile_status():
    return ("✅ صوتك محفوظ وجاهز. اكتب النص واضغط توليد." if load_profile()
            else "لم تحفظ صوتك بعد. سجل أو ارفع عينة مرة واحدة من قسم إعداد الصوت.")

def save_profile(audio, transcript, consent):
    if not consent:
        raise gr.Error("أكد أن التسجيل بصوتك أو لديك إذن صريح.")
    if not audio or not transcript.strip():
        raise gr.Error("سجل صوتك واكتب النص الذي نطقته بالحرف.")
    try:
        info = sf.info(audio)
        if not 3 <= info.duration <= 60:
            raise gr.Error("مدة العينة من 3 إلى 60 ثانية؛ يفضل 10–20 ثانية.")
        data, sr = sf.read(audio, dtype="float32")
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error("تعذر قراءة التسجيل. جرب WAV أو الميكروفون.") from exc
    with LOCK:
        name = "reference-" + uuid4().hex + ".wav"
        path = ROOT / name
        tmp = ROOT / ("profile-" + uuid4().hex + ".tmp")
        try:
            sf.write(path, data, sr, subtype="PCM_16")
            tmp.write_text(json.dumps({"file": name, "text": transcript.strip(), "consent": True}, ensure_ascii=False), encoding="utf-8")
            tmp.replace(PROFILE)
        except Exception:
            tmp.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            raise
        for old in ROOT.glob("reference-*.wav"):
            if old != path:
                old.unlink(missing_ok=True)
    return profile_status(), None, "", False

def delete_profile():
    with LOCK:
        PROFILE.unlink(missing_ok=True)
        for old in ROOT.glob("reference-*.wav"):
            old.unlink(missing_ok=True)
    return profile_status(), None, "", False

def generate(text, speed, steps):
    if not text.strip() or len(text) > 1200:
        raise gr.Error("اكتب نصًا من 1 إلى 1200 حرف. قسم النصوص الطويلة إلى فقرات.")
    with LOCK:
        profile = load_profile()
        if not profile:
            raise gr.Error("احفظ عينة صوتك مرة واحدة أولًا.")
        audio, transcript = profile
        dest = OUTPUTS / (uuid4().hex + ".wav")
        try:
            get_model().synthesize(text.strip(), ref_audio=str(audio), ref_text=transcript,
                                   speed=float(speed), num_step=int(steps), output=str(dest))
            if not dest.is_file():
                raise RuntimeError("No output file generated")
        except Exception as exc:
            dest.unlink(missing_ok=True)
            raise gr.Error(f"تعذر توليد الصوت: {exc}") from exc
    return str(dest), str(dest)

with gr.Blocks(title="Karim Voice Studio AI", css="textarea {direction:rtl;text-align:right;}") as app:
    gr.Markdown("# Karim Voice Studio AI\nصوتك الشخصي محفوظ محليًا. اكتب أي نص وحوله إلى فويس أوفر.")
    status = gr.Markdown()
    text = gr.Textbox(label="نص الفويس أوفر", lines=7)
    with gr.Row():
        speed = gr.Slider(0.8, 1.2, value=1.0, step=0.05, label="السرعة")
        steps = gr.Radio([16, 32, 48], value=32, label="خطوات التوليد")
    run = gr.Button("توليد بصوتي", variant="primary")
    result = gr.Audio(label="استمع للفويس أوفر", type="filepath", interactive=False)
    file = gr.File(label="تحميل WAV", interactive=False)
    with gr.Accordion("إعداد صوتك — مرة واحدة فقط / تغيير العينة", open=False):
        gr.Markdown("سجل في مكان هادئ. اقرأ النص التالي أو نصًا من اختيارك، واكتب ما نطقته بالضبط.")
        gr.Markdown(SAMPLE_TEXT)
        audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="سجل مباشرة أو ارفع عينة")
        transcript = gr.Textbox(label="النص المطابق للتسجيل", lines=3)
        consent = gr.Checkbox(label="هذا صوتي أو لدي إذن صريح باستخدامه")
        with gr.Row():
            save = gr.Button("حفظ صوتي كصوت افتراضي", variant="primary")
            delete = gr.Button("حذف الصوت المحفوظ")
    app.load(profile_status, outputs=status)
    save.click(save_profile, [audio, transcript, consent], [status, audio, transcript, consent], api_name=False, concurrency_id="studio")
    delete.click(delete_profile, outputs=[status, audio, transcript, consent], api_name=False, concurrency_id="studio")
    run.click(generate, [text, speed, steps], [result, file], api_name=False, concurrency_id="studio")

if __name__ == "__main__":
    app.queue(default_concurrency_limit=1).launch(server_name="127.0.0.1", server_port=7861, share=False, inbrowser=True, show_api=False)
