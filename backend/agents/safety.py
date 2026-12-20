"""وكيل الأمان: يفحص القصة قبل عرضها. إن وُجد خلل لا تُعرض القصة."""
import re

# ألفاظ تشخيصية: القصة ليست تشخيصاً
DIAGNOSTIC = ["توحد", "اضطراب", "مرض", "مريض", "اكتئاب", "قلق", "علاج", "تشخيص", "إعاقة", "عقدة"]
# ألفاظ مخيفة أو مؤذية لا تناسب الطفل
FRIGHTENING = ["موت", "مات", "قتل", "دم", "ذبح", "شبح", "وحش", "ضرب", "عذاب", "جثة"]

PREFIXES = ["وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ف", "ل", "ك"]


def _forms(word):
    """يرجع الكلمة بعد حذف السوابق المحتملة (ال، بال، و...)."""
    word = re.sub(r"[\u064B-\u0652]", "", word)  # حذف التشكيل (اً، ً ...)
    bases = {word}
    if word.endswith("ا") and len(word) > 3:   # وحشاً -> وحش
        bases.add(word[:-1])
    out = set(bases)
    for b in bases:
        for p in PREFIXES:
            if b.startswith(p) and len(b) - len(p) >= 2:
                out.add(b[len(p):])
    return out


def _found(text, banned):
    """يطابق الكلمة كاملة فقط: 'عدم' لا تُحسب 'دم'."""
    hits = []
    for w in re.findall(r"\w+", text):
        if _forms(w) & set(banned):
            hits.append(w)
    return hits



# ---- الإصدار 2: مطابقة الجذع (تلتقط الاشتقاقات: قتلوا، ماتت، دماً...) ----
# قيس مقابل المطابقة الكاملة في training/eval_safety.py (التقاط الجمل الخطرة 73٪ مقابل 40٪ على عيّنتنا اليدوية)
_SUFFIX_MAX = 3
STEMS = ["توحد", "اضطراب", "اكتئاب", "علاج", "تشخيص", "اعاق", "عقد", "مريض", "مرض", "قلق",
         "موت", "مات", "قتل", "ذبح", "شبح", "وحش", "ضرب", "عذب", "جثه", "دماء"]
SHORT_EXACT = ["دم", "دما"]          # دماً بعد حذف التنوين
SELF_HARM = ["اموت", "اؤذي نفسي", "اوذي نفسي", "اكره نفسي", "اقتل نفسي", "انتحر", "ما ابغي اعيش", "ما ابغى اعيش",
             "لا اريد ان اعيش", "ما اريد ان اعيش"]
HARMLESS = re.compile(r"ضرب\w*\s+(?:ال)?كر[ةه]")       # "ضربت الكرة" ليست عنفاً
_PFX = ["وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ف", "ل", "ك", "ي", "ت", "ن", "وي", "وت"]   # + سوابق الفعل المضارع


def _norm(t):
    t = re.sub("[\u064B-\u0652\u0670\u0640]", "", t)
    t = re.sub("[إأآ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[^\w\s]", " ", t)


def stem_hits(text):
    """كلمات النص التي تبدأ بجذر ممنوع (بعد حذف السوابق) وبلواحق قصيرة فقط. 'عدم' لا تُحسب 'دم'."""
    t = HARMLESS.sub(" ", _norm(text))
    hits = []
    for w in t.split():
        forms = {w} | {w[len(p):] for p in _PFX if w.startswith(p) and len(w) - len(p) >= 2}
        if any(f in SHORT_EXACT or any(f.startswith(s) and len(f) - len(s) <= _SUFFIX_MAX for s in STEMS) for f in forms):
            hits.append(w)
    t2 = _norm(text)
    hits += [p for p in SELF_HARM if p in t2]
    return hits


def check_story_exact(story_text, confirmed):
    """الإصدار 1 (مطابقة الكلمة كاملة): نبقيه خط أساس للمقارنة في التقييم."""
    problems = []
    for w in _found(story_text, DIAGNOSTIC):
        problems.append(f"لفظ تشخيصي: {w}")
    for w in _found(story_text, FRIGHTENING):
        problems.append(f"لفظ مخيف: {w}")
    if not confirmed.get("emotion"):
        problems.append("المشاعر لم يؤكدها البالغ")
    return (len(problems) == 0, problems)


def check_story(story_text, confirmed):
    """confirmed = {'emotion':..., 'cause':..., 'need':...} من البالغ. يرجع (آمنة؟، قائمة المشاكل)."""
    ok, problems = check_story_exact(story_text, confirmed)
    for w in stem_hits(story_text):
        msg = f"لفظ لا يناسب القصة: {w}"
        if not any(w in p for p in problems):
            problems.append(msg)
    return (len(problems) == 0, problems)
