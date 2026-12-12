"""اختبار استماع أعمى: ست قراءات لنفس القصة، أسماؤها t1..t6 بترتيب عشوائي.
لا تفتحي key.txt إلا بعد أن تنتهي من تقييم الملفات كلها.
التشغيل:  python -m listen_test      (يحتاج إنترنت لأن الصوت من edge-tts)"""
import asyncio
import random
from backend import orchestrator
from backend.agents import speech, voice
from backend.agents.tashkeel import add_tashkeel

NAME = "سامي"
scenes, problems = orchestrator.make_story(
    {"emotion": "حزن", "cause": "أخي كسر لعبتي", "need": "مساعدة", "elements": ["حديقة"]}, NAME, "m", "الأم", 0)
texts = {
    "بلا تشكيل": scenes,
    "تشكيل داخلي": [add_tashkeel(s, NAME, "inner") for s in scenes],
    "تشكيل كامل": [add_tashkeel(s, NAME, "full") for s in scenes],
}
variants = [(d, with_voice) for d in texts for with_voice in (False, True)]
random.Random(7).shuffle(variants)


async def main():
    key = []
    for i, (d, with_voice) in enumerate(variants, 1):
        if with_voice:
            data = await voice.narrate(texts[d], "m", "حزن")
        else:
            data = await speech.story_to_audio(texts[d], "m")
        with open(f"t{i}.mp3", "wb") as f:
            f.write(data)
        key.append(f"t{i}.mp3 = {d} " + ("+ أنسنة الصوت (نبرة ووقفات)" if with_voice else "(قراءة عادية)"))
        print(f"تم t{i}.mp3")
    with open("key.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(key))
    print("\nانتهى. استمعي إلى t1..t6 وقيّمي كل ملف، ولا تفتحي key.txt الآن.")

asyncio.run(main())
