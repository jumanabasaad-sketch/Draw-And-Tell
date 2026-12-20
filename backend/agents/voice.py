"""أنسنة الصوت: قراءة القصة بأسلوب الحكواتي بدل قراءة رتيبة بسرعة واحدة.

ثلاث وسائل (كلها تعتمد على ما يوفره edge-tts من تحكم بالسرعة والنبرة):
  1) السرد بسرعة ونبرة تناسب مشاعر القصة: الحزن أبطأ وأخفض قليلاً، والسعادة أخف وأعلى قليلاً.
  2) الحوار بين « » بنبرة أعلى قليلاً وأبطأ، فيُسمع كأن الشخصية تتكلم.
  3) وقفات صامتة قصيرة: بين المشاهد (0.7 ث) وقبل الحوار وبعده (0.25 ث).
النص يصل هنا مشكَّلاً من tashkeel.py. هذا نظام قواعد بسيط وليس نموذجاً جديداً؛ نحكم على فائدته بالاستماع."""
import asyncio
import re
import edge_tts

VOICES = {"m": "ar-SA-HamedNeural", "f": "ar-SA-HamedNeural"}
NARRATION = {"حزن": (-18, -2), "سعادة": (-6, 3)}      # (سرعة ٪، نبرة Hz) للسرد
DEFAULT = (-10, 0)
DIALOGUE_SHIFT = (-4, 4)                               # يُضاف إلى إعداد السرد داخل « »
SCENE_PAUSE_MS = 700
QUOTE_PAUSE_MS = 250
MAX_PARALLEL = 4                                       # عدد طلبات الصوت المتزامنة


def split_scene(scene):
    """يقسّم المشهد إلى (نص، هل_هو_حوار). الحوار ما بين « »."""
    parts = []
    for piece in re.split(r"(«[^»]*»)", scene):
        is_quote = piece.startswith("«")
        text = piece.strip("«» \n").lstrip(".،؟! ").strip()
        if text:
            parts.append((text, is_quote))
    return parts


def settings(emotion, is_quote):
    rate, pitch = NARRATION.get(emotion, DEFAULT)
    if is_quote:
        rate, pitch = rate + DIALOGUE_SHIFT[0], pitch + DIALOGUE_SHIFT[1]
    return f"{rate:+d}%", f"{pitch:+d}Hz"


BITRATES = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]     # MPEG-2 طبقة 3 (kbps)


def silence(ms, sample):
    """إطارات mp3 صامتة بصيغة صوت edge نفسها (MPEG-2 طبقة 3، 24kHz، أحادي). إن اختلفت الصيغة لا نضيف وقفة."""
    i = 0
    if sample[:3] == b"ID3":                           # نتخطى وسم ID3 إن وُجد
        i = 10 + ((sample[6] << 21) | (sample[7] << 14) | (sample[8] << 7) | sample[9])
    h = sample[i:i + 4]
    if len(h) < 4 or h[0] != 0xFF or (h[1] & 0xFE) != 0xF2 or ((h[2] >> 2) & 3) != 1 or (h[3] >> 6) != 3:
        return b""
    kbps = BITRATES[h[2] >> 4] if (h[2] >> 4) < len(BITRATES) else 0
    if not kbps:
        return b""
    size = 72 * kbps * 1000 // 24000                   # طول الإطار بالبايت (بلا حشو)
    frame = bytes([h[0], h[1], h[2] & 0xFD, h[3]]) + bytes(size - 4)   # جسم صفري = صمت
    return frame * max(1, round(ms / 24))              # كل إطار = 576 عينة = 24 ملّي ثانية


async def _speak(text, voice, rate, pitch, gate):
    async with gate:
        audio = b""
        async for chunk in edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).stream():
            if chunk["type"] == "audio":
                audio += chunk["data"]
        return audio


async def narrate(scenes, gender="m", emotion=""):
    """يرجع بايتات mp3 للقصة كلها بأسلوب الحكواتي."""
    voice = VOICES.get(gender, VOICES["m"])
    gate = asyncio.Semaphore(MAX_PARALLEL)
    plan = []                                           # لكل مشهد: قائمة (is_quote، مهمة الصوت)
    for scene in scenes:
        plan.append([(q, asyncio.ensure_future(_speak(t, voice, *settings(emotion, q), gate)))
                     for t, q in split_scene(scene)])
    out, sample = b"", b""
    for si, parts in enumerate(plan):
        if si:
            out += silence(SCENE_PAUSE_MS, sample)
        for pi, (is_quote, task) in enumerate(parts):
            audio = await task
            sample = sample or audio
            if pi and (is_quote or parts[pi - 1][0]):
                out += silence(QUOTE_PAUSE_MS, sample)
            elif pi and is_quote is False:
                out += silence(QUOTE_PAUSE_MS, sample)  # بعد الحوار قبل السرد
            out += audio
    return out
