import asyncio
from backend.agents.speech import story_to_audio

scenes = ["في مساءٍ هادئ، جلست لينا قرب النافذة.", "ابتسمت لينا ابتسامة صغيرة."]
for gender in ["f", "m"]:
    data = asyncio.run(story_to_audio(scenes, gender))
    with open(f"story_{gender}.mp3", "wb") as f:
        f.write(data)
    print(gender, "حجم الملف:", len(data))