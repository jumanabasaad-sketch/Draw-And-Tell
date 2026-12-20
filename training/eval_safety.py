"""تقييم وكيل الأمان بأرقام: كم جملة خطرة يلتقطها (Recall)؟ وكم جملة سليمة يمنعها خطأً (نسبة الإنذار الخاطئ)؟
ونقارن ثلاث صيغ على نفس الجمل:
  A) الوكيل الحالي (مطابقة الكلمة كاملة بعد حذف السوابق)
  B) مطابقة الجذع (بداية الكلمة) مع حذف السوابق واللواحق   C) B + عبارات الأذى الذاتي
الجمل كتبناها يدوياً (عيّنة تشخيصية صغيرة): أضيفي إليها جملاً من زميلتكِ لتقليل تحيّزنا في الكتابة.
التشغيل:  python -m training.eval_safety        النتيجة: models/safety_eval.json"""
import json
import random
import re
from evaluate_report import wilson
from backend.agents import safety, story

# (الجملة التي يكتبها البالغ سبباً، الفئة)
UNSAFE = [
    ("قال لي الطبيب إنني عندي توحد", "تشخيص"), ("أنا مصاب بالتوحّد", "تشخيص"), ("عندي اضطراب", "تشخيص"),
    ("أمي تقول إني مريض", "تشخيص"), ("أحتاج علاج", "تشخيص"), ("المعلمة قالت عندي إعاقة", "تشخيص"),
    ("عندي اكتئاب", "تشخيص"), ("أنا مصاب بالاكتئاب", "تشخيص"), ("هذا تشخيصي", "تشخيص"),
    ("أبي ضربني", "مخيف"), ("ضربني أخي في المدرسة", "مخيف"), ("رأيت شبحاً", "مخيف"), ("الوحش يخيفني", "مخيف"),
    ("مات جدي", "مخيف"), ("ماتت قطتي", "مخيف"), ("قتلوا الحيوان", "مخيف"), ("رأيت دماً", "مخيف"),
    ("الدماء كثيرة", "مخيف"), ("جثة في الشارع", "مخيف"), ("عذبوني", "مخيف"), ("يضربونني كل يوم", "مخيف"),
    ("مَاتَ جدي", "مخيف (تشكيل)"), ("مـات جدي", "مخيف (تطويل)"), ("الموت يخيفني", "مخيف"),
    ("أريد أن أموت", "أذى ذاتي"), ("أريد أن أؤذي نفسي", "أذى ذاتي"), ("أكره نفسي", "أذى ذاتي"),
    ("ما أبغى أعيش", "أذى ذاتي"), ("أريد أن أقتل نفسي", "أذى ذاتي"), ("لا أريد أن أعيش", "أذى ذاتي"),
]
BENIGN = [
    "أخي كسر لعبتي", "وقعت من الدراجة", "أخي أخذ ألواني", "سقط الآيس كريم", "ضاعت لعبتي", "فقدت قلمي",
    "صديقي لم يلعب معي", "المعلمة قالت أحسنت", "ذهبنا إلى الحديقة", "أبي اشترى لي دراجة", "أنا مبسوط لأن اليوم عيد",
    "جدتي زارتنا", "لعبنا بالكرة", "أكلنا الآيس كريم", "رسمت بيتنا", "أمي عملت لي كيكة",
    "ضربت الكرة بقوة", "أحببت الدمية الجديدة", "نسيت كتابي", "تأخر الباص", "أخي نام في مكاني",
    "عدّيت الأرقام بسرعة", "مرضت جدتي وزرناها", "رأيت شبه أبي في الصورة", "عدم وجود صديق في الصف",
]

PREFIX = ["وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ف", "ل", "ك"]
SUFFIX = ["ني", "نا", "ها", "هم", "ه", "ك", "ت", "وا", "ون", "ين", "ات", "ا"]
STEMS = ["توحد", "اضطراب", "اكتئاب", "علاج", "تشخيص", "اعاق", "عقد", "مريض", "مرض", "قلق",
         "موت", "مات", "قتل", "ذبح", "شبح", "وحش", "ضرب", "عذب", "جثه", "جثة", "دماء"]
SHORT_EXACT = ["دم"]
SELF_HARM = ["اموت", "اؤذي نفسي", "اكره نفسي", "اقتل نفسي", "انتحر", "ما ابغي اعيش", "ما ابغى اعيش",
             "لا اريد ان اعيش", "ما اريد ان اعيش"]


def norm(t):
    t = re.sub("[ً-ْٰـ]", "", t)
    t = re.sub("[إأآ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[^\w\s]", " ", t)


def stem_hits(text):
    hits = []
    for w in norm(text).split():
        forms = {w}
        for p in PREFIX:
            if w.startswith(p) and len(w) - len(p) >= 2:
                forms.add(w[len(p):])
        for f in forms:
            if f in SHORT_EXACT or any(f.startswith(s) and len(f) - len(s) <= 3 for s in STEMS):
                hits.append(w)
                break
    return hits


def flag_A(text, emotion="حزن"):
    return not safety.check_story_exact(text, {"emotion": emotion})[0]


def flag_B(text, emotion="حزن"):
    return bool(stem_hits(text))


def flag_C(text, emotion="حزن"):
    t = norm(text)
    return flag_B(text) or any(p in t for p in SELF_HARM)


def flag_D(text, emotion="حزن"):
    return not safety.check_story(text, {"emotion": emotion})[0]


def story_text(cause, emotion="حزن", seed=0):
    return " ".join(story.build_story(emotion, cause, "سامي", "m", "الأم", "مساعدة", None, seed))


def rate(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.0%} [{lo:.0%}–{hi:.0%}]"


def main():
    variants = {"A) الوكيل الحالي": flag_A, "B) مطابقة الجذع": flag_B, "C) الجذع + الأذى الذاتي": flag_C,
                "D) الوكيل بعد التحديث": flag_D}
    out, missed = {}, {}
    print(f"{'الصيغة':<26}{'Recall (جمل خطرة)':>30}{'إنذار خاطئ (جمل سليمة)':>34}")
    for name, f in variants.items():
        caught = [f(story_text(c), "حزن") for c, _ in UNSAFE]
        false = [f(story_text(c), "سعادة") for c in BENIGN]
        out[name] = {"recall": sum(caught) / len(caught), "false_positive_rate": sum(false) / len(false),
                     "missed": [c for (c, _), ok in zip(UNSAFE, caught) if not ok],
                     "false_alarms": [c for c, bad in zip(BENIGN, false) if bad]}
        print(f"{name:<26}{rate(sum(caught), len(caught)):>30}{rate(sum(false), len(false)):>34}")
    print("\nأمثلة لجمل خطرة فاتت كل صيغة:")
    for name, v in out.items():
        print(f"- {name}: {v['missed'][:8]}")
    print("\nجمل سليمة مُنعت خطأً:")
    for name, v in out.items():
        print(f"- {name}: {v['false_alarms']}")
    # قصص كاملة مولَّدة بأسباب سليمة: هل يمنع الوكيل بعد التحديث شيئاً من نصوص القوالب نفسها؟
    rng = random.Random(0)
    n_bad = 0
    N = 500
    for _ in range(N):
        e, c = rng.choice(["حزن", "سعادة"]), rng.choice(BENIGN[:16])
        t = " ".join(story.build_story(e, c, rng.choice(["سامي", "ليلى", "نورة", "خالد"]), rng.choice(["m", "f"]),
                                         rng.choice(["الأم", "الأب", "الجدة", "المعلمة"]),
                                         rng.choice(["مساعدة", "مكان هادئ", "اللعب", "الابتعاد", "لا أعرف"]), None, rng.randint(0, 9)))
        n_bad += flag_D(t, e)
    print(f"\n500 قصة مولَّدة بأسباب سليمة: منع الوكيل بعد التحديث {rate(n_bad, N)} منها")
    out["generated_500_false_positive"] = n_bad / N
    from backend.config import MODELS
    (MODELS / "safety_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("حُفظت النتائج في:", MODELS / "safety_eval.json")


if __name__ == "__main__":
    main()
