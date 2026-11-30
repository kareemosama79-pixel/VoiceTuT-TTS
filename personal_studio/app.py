"""Local persistent voice-over studio; based on VoiceTut-TTS (Apache-2.0)."""
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path
from uuid import uuid4

import gradio as gr
import numpy as np
import soundfile as sf

ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local" / "share"))) / "KarimVoiceStudio"
ROOT.mkdir(parents=True, exist_ok=True)
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)
LOCK = threading.RLock()
MODEL = None
STYLES = {"default": "صوتي الافتراضي", "ad": "إعلاني", "education": "تعليمي", "documentary": "وثائقي", "calm": "هادئ"}
SAMPLE_TEXT = "أهلاً بيكم، النهارده هنتكلم عن فكرة جديدة. أنا بحب أتعلم وأجرب التكنولوجيا، وأستخدمها في شغلي ومشاريعي. كل يوم فيه فرصة إننا نطور نفسنا ونقدم حاجة أحسن."

def get_model():
    global MODEL
    if MODEL is None:
        import torch
        from voicetut_tts import VoiceTutTTS
        cuda = torch.cuda.is_available()
        MODEL = VoiceTutTTS.from_pretrained("mohammedaly22/VoiceTut-TTS",
                                           device="cuda" if cuda else "cpu",
                                           dtype="float16" if cuda else "float32")
    return MODEL

def profile_path(style):
    if style not in STYLES:
        raise ValueError("Unknown voice profile")
    return ROOT / ("profile.json" if style == "default" else f"profile-{style}.json")

def load_profile(style="default"):
    try:
        p = json.loads(profile_path(style).read_text(encoding="utf-8"))
        name = p["file"]
        if Path(name).name != name or not name.startswith("reference-"):
            return None
        audio = ROOT / name
        if audio.is_file() and p["text"].strip() and p.get("consent") is True:
            return audio, p["text"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None

def profile_status():
    saved = [label for style, label in STYLES.items() if load_profile(style)]
    if not saved:
        return "سجل صوتك مرة واحدة من إعداد الصوت."
    return "الأصوات المحفوظة: " + "، ".join(saved) + " | اختر نمطًا واكتب النص مباشرة."

def save_profile(style, audio, transcript, consent, clean):
    if not consent or not audio or not transcript.strip():
        raise gr.Error("أضف تسجيلك والنص المطابق له وأكد الإذن.")
    try:
        info = sf.info(audio)
        if not 3 <= info.duration <= 60:
            raise gr.Error("مدة العينة 3–60 ثانية؛ يفضل 10–20 ثانية.")
        data, sr = sf.read(audio, dtype="float32", always_2d=True)
        data = np.mean(data, axis=1)
        if not np.isfinite(data).all() or np.max(np.abs(data)) < 0.0001:
            raise gr.Error("التسجيل صامت أو غير صالح.")
        if clean:
            data = data - np.mean(data)
            peak = np.max(np.abs(data))
            if peak > 0:
                data = data * (0.9 / peak)
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error("تعذر قراءة العينة. جرب WAV.") from exc
    with LOCK:
        target = profile_path(style)
        previous = load_profile(style)
        name = "reference-" + uuid4().hex + ".wav"
        path = ROOT / name
        tmp = ROOT / ("profile-" + uuid4().hex + ".tmp")
        try:
            sf.write(path, data, sr, subtype="PCM_16")
            tmp.write_text(json.dumps({"file": name, "text": transcript.strip(), "consent": True}, ensure_ascii=False), encoding="utf-8")
            tmp.replace(target)
        except Exception:
            tmp.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            raise
        if previous and previous[0] != path:
            previous[0].unlink(missing_ok=True)
    return profile_status(), None, "", False

def delete_profile(style):
    with LOCK:
        previous = load_profile(style)
        profile_path(style).unlink(missing_ok=True)
        if previous:
            previous[0].unlink(missing_ok=True)
    return profile_status(), None, "", False

def export_mp3(wav, dest):
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run([ffmpeg, "-nostdin", "-y", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "192k", str(dest)],
                       check=True, capture_output=True, timeout=180)
    else:
        samples, sr = sf.read(wav)
        sf.write(dest, samples, sr, format="MP3")

def history_choices():
    return sorted([p.name for p in OUTPUTS.glob("*.wav")], key=lambda n: (OUTPUTS/n).stat().st_mtime, reverse=True)[:100]

def open_history(name):
    if not name or Path(name).name != name or not name.endswith(".wav"):
        return None
    path = OUTPUTS / name
    return str(path) if path.is_file() else None

def generate(text, style, speed, steps, guidance, mp3, language, progress=gr.Progress()):
    text = text.strip()
    if not 1 <= len(text) <= 20000:
        raise gr.Error("اكتب من 1 إلى 20000 حرف.")
    with LOCK:
        profile = load_profile(style)
        if not profile:
            raise gr.Error("احفظ عينة لهذا النمط مرة واحدة، أو اختر صوتك الافتراضي.")
        audio, transcript = profile
        from datetime import datetime
        dest = OUTPUTS / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8] + ".wav")
        mp3_path = dest.with_suffix(".mp3")
        mp3_file = None
        note = "تم توليد WAV."
        try:
            progress(0, desc="تحميل النموذج وتوليد الصوت")
            model = get_model()
            from voicetut_tts.engine import plan_chunks
            total = max(1, len(plan_chunks(text)))
            with sf.SoundFile(dest, mode="w", samplerate=model.sampling_rate, channels=1, subtype="PCM_16") as out:
                for i, (sr, chunk) in enumerate(model.stream(text, ref_audio=str(audio), ref_text=transcript,
                        speed=float(speed), num_step=int(steps), guidance_scale=float(guidance), language=language)):
                    if sr != model.sampling_rate:
                        raise ValueError("Unexpected sample rate")
                    out.write(np.asarray(chunk).reshape(-1))
                    progress(min(1, (i+1)/total), desc=f"توليد مقطع {i+1} من {total}")
                if out.tell() == 0:
                    raise RuntimeError("No audio generated")
        except Exception as exc:
            dest.unlink(missing_ok=True)
            raise gr.Error(f"تعذر توليد الصوت: {exc}") from exc
        if mp3:
            try:
                export_mp3(dest, mp3_path)
                mp3_file = str(mp3_path)
                note += " تم تصدير MP3."
            except Exception:
                mp3_path.unlink(missing_ok=True)
                note += " تعذر MP3؛ ثبت FFmpeg أو استخدم WAV."
    return str(dest), str(dest), mp3_file, note, gr.update(choices=history_choices())

style_choices = [(label, key) for key, label in STYLES.items()]
with gr.Blocks(title="Karim Voice Studio AI v0.2", css="textarea {direction:rtl;text-align:right;}") as app:
    gr.Markdown("# Karim Voice Studio AI · v0.2\nصوتك محفوظ محليًا — اكتب النص وابدأ.")
    status = gr.Markdown()
    with gr.Tab("توليد فويس أوفر"):
        text = gr.Textbox(label="نص الفويس أوفر", lines=9, max_lines=20)
        with gr.Row():
            style = gr.Dropdown(style_choices, value="default", label="الصوت")
            language = gr.Radio([("مصري / عربي وإنجليزي", "arz"), ("English", "en")], value="arz", label="اللغة")
        with gr.Row():
            speed = gr.Slider(0.8, 1.2, value=1.0, step=0.05, label="السرعة")
            steps = gr.Radio([16, 32, 48], value=32, label="خطوات التوليد")
            guidance = gr.Slider(1.0, 4.0, value=2.0, step=0.1, label="Guidance")
        mp3 = gr.Checkbox(value=True, label="تصدير MP3 أيضًا")
        run = gr.Button("توليد بصوتي", variant="primary")
        note = gr.Markdown()
        result = gr.Audio(label="استمع", type="filepath", interactive=False)
        with gr.Row():
            wav_file = gr.File(label="WAV", interactive=False)
            mp3_file = gr.File(label="MP3", interactive=False)
    with gr.Tab("إعداد أصواتي"):
        gr.Markdown("سجل العينة مرة واحدة لكل نمط تحتاجه. لتغيير أسلوب الإلقاء، سجل العينة بالأسلوب نفسه.")
        gr.Markdown(SAMPLE_TEXT)
        setup_style = gr.Dropdown(style_choices, value="default", label="النمط المراد حفظه")
        audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="سجل مباشرة أو ارفع عينة")
        transcript = gr.Textbox(label="النص المطابق للتسجيل", lines=3)
        fill = gr.Button("استخدم نص المثال إذا قرأته حرفيًا")
        clean = gr.Checkbox(value=True, label="توحيد مستوى الصوت وإزالة انحياز DC (ليس عزل الضوضاء)")
        consent = gr.Checkbox(label="هذا صوتي أو لدي إذن صريح باستخدامه")
        save = gr.Button("حفظ الصوت المختار", variant="primary")
        delete = gr.Button("حذف الصوت المختار")
    with gr.Tab("مكتبة التسجيلات"):
        history = gr.Dropdown(choices=[], label="آخر 100 تسجيل")
        refresh = gr.Button("تحديث القائمة")
        previous_audio = gr.Audio(label="استمع لتسجيل سابق", type="filepath", interactive=False)
    app.load(lambda: (profile_status(), gr.update(choices=history_choices())), outputs=[status, history])
    fill.click(lambda: SAMPLE_TEXT, outputs=transcript, api_name=False)
    save.click(save_profile, [setup_style, audio, transcript, consent, clean], [status, audio, transcript, consent], api_name=False, concurrency_id="studio")
    delete.click(delete_profile, [setup_style], [status, audio, transcript, consent], api_name=False, concurrency_id="studio")
    run.click(generate, [text, style, speed, steps, guidance, mp3, language], [result, wav_file, mp3_file, note, history], api_name=False, concurrency_id="studio")
    refresh.click(lambda: gr.update(choices=history_choices()), outputs=history, api_name=False)
    history.change(open_history, history, previous_audio, api_name=False)

if __name__ == "__main__":
    app.queue(default_concurrency_limit=1).launch(server_name="127.0.0.1", server_port=7861, share=False, inbrowser=True, show_api=False)
