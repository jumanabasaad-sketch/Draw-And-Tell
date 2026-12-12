"""يقارن أربع قراءات: بدون تشكيل، وتشكيل داخلي، وتشكيل كامل، وتشكيل داخلي مع أنسنة الصوت. يكتب أربعة ملفات صوتية.
التشغيل:  python -m test_tashkeel   (يحتاج إنترنت لأن الصوت من edge-tts)"""
import asyncio
from backend import orchestrator
from backend.agents import speech, voice
from backend.agents.tashkeel import add_tashkeel

NAME = "سامي"
scenes, problems = orchestrator.make_story(
    {"emotion": "حزن", "cause": "أخي كسر لعبتي", "need": "مساعدة", "elements": ["حديقة"]}, NAME, "m", "الأم", 0)
inner = [add_tashkeel(s, NAME, "inner") for s in scenes]
full = [add_tashkeel(s, NAME, "full") for s in scenes]

print("النص المشكَّل (راجعي الكلمات الخاطئة):\n")
for a, b, c in zip(scenes, inner, full):
    print("الأصل        :", a)
    print("داخلي (inner):", b)
    print("كامل (full)  :", c, "\n")


async def main():
    for name, texts in (("plain", scenes), ("inner", inner), ("full", full)):
        with open(f"ab_{name}.mp3", "wb") as f:
            f.write(await speech.story_to_audio(texts, "m"))
    with open("ab_voice.mp3", "wb") as f:
        f.write(await voice.narrate(inner, "m", "حزن"))
    print("تم إنشاء: ab_plain.mp3 (بدون تشكيل) و ab_inner.mp3 (داخلي) و ab_full.mp3 (كامل) و ab_voice.mp3 (داخلي + أنسنة الصوت)")

asyncio.run(main())
