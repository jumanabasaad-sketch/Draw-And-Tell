"""شرح مفصّل لحكم وكيل الرسمة. وصف لما يراه النموذج وما قاسه، وليس تفسيراً نفسياً للطفل.
المصادر: models/concept_stats.json (مفاهيم CLIP التي صمدت في فحصَي التدريب والاختبار)
         وmodels/cue_stats.json (قوة الألوان: |d| = 0.40 في KIDO). لا نذكر إلا ما أثبتته الأرقام."""
import json
import numpy as np
from PIL import Image
from backend.config import MODELS

Z_MIN = 0.5            # لا نذكر مؤشراً إلا إذا ابتعدت الرسمة عنه بنصف انحراف معياري على الأقل
_stats = {}


def _load():
    if not _stats:
        f, g = MODELS / "concept_stats.json", MODELS / "cue_stats.json"
        _stats["c"] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        _stats["s"] = json.loads(g.read_text(encoding="utf-8")) if g.exists() else None
    return _stats["c"], _stats["s"]


def saturation(path):
    return float(np.asarray(Image.open(path).convert("RGB").resize((128, 128)).convert("HSV"))[..., 1].mean() / 255)


def explain(emb, image_path):
    """يرجع القياسات: المفاهيم الظاهرة نحو كل فئة، وقوة الألوان ومتوسطاتها في KIDO."""
    cs, ss = _load()
    toward = {"سعادة": [], "حزن": []}
    if cs:
        vecs = np.array(cs["text_vectors"])
        for j, (name, c) in enumerate(cs["concepts"].items()):
            if not c["use"]:
                continue
            s = 100 * float(emb[0] @ vecs[j])
            mid = (c["mean"]["سعادة"] + c["mean"]["حزن"]) / 2
            if (s - mid) / (c["std"] or 1) >= Z_MIN:           # نذكر وجود المفهوم فقط، لا غيابه
                toward[c["leans"]].append(c["arabic"])
    color = None
    if ss and ss["cues"]["saturation"]["use"]:
        c = ss["cues"]["saturation"]
        v = saturation(image_path)
        mid = (c["سعادة"][0] + c["حزن"][0]) / 2
        sd = (c["سعادة"][1] + c["حزن"][1]) / 2 or 1
        z = (v - mid) / sd
        color = {"value": v, "happy_mean": c["سعادة"][0], "sad_mean": c["حزن"][0],
                 "toward": "سعادة" if z >= Z_MIN else "حزن" if z <= -Z_MIN else None}
    return {"toward": toward, "color": color}


def _strength(p):
    if p >= 0.80:
        return "حكم واضح نسبياً"
    if p >= 0.70:
        return "حكم متوسط الوضوح"
    return "حكم ضعيف"


PLAIN = {"شخص وحده": "شخص يبدو وحيداً", "ألوان قاتمة": "ألوان داكنة", "وجه يبكي أو دموع": "وجه حزين أو دموع",
         "قلب مكسور": "قلب مكسور", "ألوان زاهية": "ألوان زاهية", "طابع حزين عام": "طابع عام حزين"}


def compose(drawing, text):
    """يرجع قائمة {title, body, level}. level=all لكل المستخدمين بلغة بسيطة، وspecialist تفاصيل القياس للأخصائي فقط."""
    ex, probs = drawing.get("explanation") or {}, drawing.get("probs") or {}
    top = drawing["emotion"]
    other = "سعادة" if top == "حزن" else "حزن"
    ar = {"سعادة": "السعادة", "حزن": "الحزن"}
    p = float(probs.get(top, drawing["confidence"]))
    out = []
    mood = {"سعادة": "والانطباع العام مبهج ومشرق", "حزن": "والانطباع العام هادئ ومائل إلى الكآبة"}[top]
    if p >= 0.80:
        line = f"تميل الرسمة بوضوح إلى {ar[top]}، {mood}."
    elif p >= 0.70:
        line = f"تميل الرسمة إلى {ar[top]}، {mood}."
    elif p >= 0.60:
        line = f"تميل الرسمة قليلاً إلى {ar[top]}، لكن الانطباع غير حاسم."
    else:
        line = "الرسمة لا تحسم المشاعر بوضوح؛ فهي تقع بين الحزن والسعادة."
    out.append({"title": "ما تُظهره الرسمة", "body": line, "level": "all"})

    tw = ex.get("toward") or {}
    color = ex.get("color") or {}
    sad = [PLAIN.get(c, c) for c in tw.get("حزن", [])] + (["ألوان باهتة"] if color.get("toward") == "حزن" else [])
    happy = [PLAIN.get(c, c) for c in tw.get("سعادة", [])] + (["ألوان قوية"] if color.get("toward") == "سعادة" else [])
    if sad or happy:
        parts = []
        if sad:
            parts.append("تظهر عناصر توحي بالحزن، مثل: " + "، ".join(sad))
        if happy:
            parts.append("وتظهر عناصر توحي بالفرح، مثل: " + "، ".join(happy))
        out.append({"title": "ما لفت النموذج", "body": "؛ ".join(parts) + ".", "level": "all"})

    emo, conf = (text or {}).get("emotion"), (text or {}).get("confidence")
    if not emo:
        body = "لم يذكر الطفل شعوراً واضحاً في كلامه، فالتقدير هنا من الرسمة وحدها."
    elif conf is not None and conf < 0.7:
        body = "كلام الطفل لا يحسم المشاعر، فاعتمدنا على الرسمة وعلى ملاحظتك."
    elif emo == top:
        body = f"كلام الطفل يشير إلى {ar[emo]} أيضاً، وهذا يتوافق مع الرسمة."
    else:
        body = f"كلام الطفل يشير إلى {ar[emo]} ويخالف الرسمة؛ نقدّم كلام الطفل لأنه تعبيره المباشر."
    out.append({"title": "كلام الطفل", "body": body, "level": "all"})

    detail = [f"احتمال {ar[top]} {round(p * 100)}٪ مقابل {round((1 - p) * 100)}٪ ({_strength(p)})."]
    if color:
        v, hm, sm = color["value"], color["happy_mean"], color["sad_mean"]
        where = "أقرب إلى متوسط الرسمات السعيدة" if color["toward"] == "سعادة" else \
                "أقرب إلى متوسط الرسمات الحزينة" if color["toward"] == "حزن" else "في منتصف المسافة بين الفئتين"
        detail.append(f"قوة الألوان {v:.2f} (المتوسط في الرسمات السعيدة {hm:.2f} وفي الحزينة {sm:.2f})، وهي {where}؛ "
                      "والألوان وحدها دليل ضعيف (دقتها نحو 60٪).")
    detail.append("الشرح يقارن الرسمة بمؤشرات ارتبطت إحصائياً بكل فئة في مجموعة KIDO؛ ومطابقته لقرار النموذج الكامل نحو 81٪ من الحالات.")
    out.append({"title": "تفاصيل القياس (للأخصائي)", "body": " ".join(detail), "level": "specialist"})
    return out
