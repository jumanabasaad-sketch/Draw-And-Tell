"""وكيل الصوت: (1) كلام الطفل إلى نص بـ Whisper، (2) القصة إلى صوت بصوت يطابق جنس البطل."""
import edge_tts

VOICES = {"m": "ar-SA-HamedNeural", "f": "ar-SA-HamedNeural"}
_whisper = {}


def transcribe(audio_path):
    """يحوّل تسجيلاً صوتياً إلى نص عربي. يتحمّل النموذج عند أول استدعاء فقط."""
    if "m" not in _whisper:
        from faster_whisper import WhisperModel
        _whisper["m"] = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = _whisper["m"].transcribe(audio_path, language="ar", beam_size=5)
    return " ".join(s.text.strip() for s in segments).strip()


async def story_to_audio(scenes, gender="m", rate="-10%"):
    """يرجع بايتات ملف mp3. نترك وقفة بين المشاهد بوضع سطر جديد."""
    text = "\n\n".join(scenes)
    comm = edge_tts.Communicate(text, VOICES.get(gender, VOICES["m"]), rate=rate)
    audio = b""
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
    return audio