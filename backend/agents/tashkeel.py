"""التشكيل: يضيف الحركات للنص العربي قبل قراءته صوتياً ليُنطق صحيحاً.
للصوت فقط: النص المعروض في الشاشة لا يتغير ولا يدخل في فحص الأمان.

الطبقات (من الأقوى للأضعف):
  1) نموذج تشكيل جاهز (text2tashkeel، يعمل بلا إنترنت)
  2) تصحيحات يدوية لكلمات يخطئ فيها النموذج (CORRECTIONS) يراجعها ناطقون بالعربية
  3) اسم الطفل يبقى بلا تشكيل، فالنموذج يشكّل الأسماء بشكل غير ثابت
  4) وضع "inner" (الافتراضي): نحذف حركة آخر حرف في كل كلمة (علامات الإعراب)؛ فهي أكثر ما يخطئ فيه
     النموذج، والقراءة المعتادة للأطفال تقف عليها بالسكون. أما الحركات الداخلية فتبقى لأنها تحدد النطق.
     وضع "full" يُبقي كل شيء. اختيار الوضع يتم بتجربة استماع (test_tashkeel.py).
إن تعطّل التشكيل لأي سبب نقرأ النص كما هو (القصة لا تتوقف)."""
import os
import re

ENABLED = os.environ.get("TASHKEEL", "1") != "0"      # TASHKEEL=0 لإيقافه
MODEL = "rawi-ensemble"
MODE = os.environ.get("TASHKEEL_MODE", "inner")     # inner أو full

_MARKS = "ً-ْٰ"                         # الحركات: فتحة ضمة كسرة سكون شدة تنوين…
_STRIP = re.compile(f"[{_MARKS}]")
_WORD = re.compile(f"[ء-ي{_MARKS}]+")
_state = {}

# كلمات اختبرناها وأخطأ فيها النموذج. المفتاح: الكلمة بلا تشكيل، والقيمة: نطقها الصحيح في قصصنا.
# أضيفي هنا أي كلمة تسمعينها خطأً (بعد مراجعة ناطقة بالعربية).
CORRECTIONS = {
    # ضمائر وأدوات
    "أنا": "أَنَا", "أحبك": "أُحِبُّكَ", "كأن": "كَأَنَّ", "تحت": "تَحْتَ", "قريبين": "قَرِيبِينَ",
    # أفعال ماضية (الغائب أو الغائبة)
    "نظر": "نَظَرَ", "ابتسم": "ابْتَسَمَ", "ابتسمت": "ابْتَسَمَتْ", "فهم": "فَهِمَ", "فهمت": "فَهِمَتْ",
    "كسر": "كَسَرَ", "جلسا": "جَلَسَا", "رفع": "رَفَعَ", "رفعت": "رَفَعَتْ", "ركض": "رَكَضَ", "ركضت": "رَكَضَتْ",
    "ضحك": "ضَحِكَ", "ضحكت": "ضَحِكَتْ", "ضمت": "ضَمَّتْ", "عرف": "عَرَفَ", "عرفت": "عَرَفَتْ",
    "شعر": "شَعَرَ", "شعرت": "شَعَرَتْ", "ترك": "تَرَكَ", "تركت": "تَرَكَتْ", "وقف": "وَقَفَ", "وقفت": "وَقَفَتْ",
    "لاحظ": "لَاحَظَ", "لاحظت": "لَاحَظَتْ", "بدأ": "بَدَأَ", "بدأت": "بَدَأَتْ", "حل": "حَلَّ",
    # أفعال مضارعة
    "يطمئن": "يَطْمَئِنُّ", "تشعر": "تَشْعُرُ", "تسمع": "تَسْمَعُ", "يسمع": "يَسْمَعُ", "يكبر": "يَكْبُرُ",
    "تلوح": "تُلَوِّحُ", "يلونان": "يُلَوِّنَانِ", "ترد": "تَرُدَّ", "يرد": "يَرُدَّ", "نرسم": "نَرْسُمُ",
    "تحرك": "تُحَرِّكُ", "نحب": "نُحِبُّ",
    # أسماء وصفات
    "خافت": "خَافِتٍ", "أخف": "أَخَفَّ", "جدته": "جَدَّتُهُ", "جدتها": "جَدَّتُهَا", "معلمته": "مُعَلِّمَتُهُ",
    "معلمتها": "مُعَلِّمَتُهَا", "مشمس": "مُشْمِسٍ", "بحنان": "بِحَنَانٍ",
}


def _diacritizer():
    if "d" not in _state:
        from text2tashkeel import Diacritizer
        _state["d"] = Diacritizer(MODEL)
    return _state["d"]


def _restore_hamza(src, out):
    """النموذج يبدّل أحياناً شكل الهمزة (أن ← إن) أو يحذفها (هادئ ← هادي). نعيد حرف المصدر."""
    letters = [i for i, c in enumerate(out) if not _STRIP.match(c)]
    base = _STRIP.sub("", src)
    if len(letters) != len(base):
        return out
    chars = list(out)
    for i, c in zip(letters, base):
        if c in "أإآا" and chars[i] in "أإآا":
            chars[i] = c
        elif c in "ئؤ" and chars[i] in "يىو":              # الهمزة على نبرة أو واو
            chars[i] = c
    return "".join(chars).replace("أ\u0650", "أ\u064E")    # الهمزة فوق الألف لا تأخذ كسرة


_FIRST_PERSON = re.compile("(?<![وي])\u0652ت[\u064E\u064F\u0650]?$")   # شَعَرْتُ / جَلَسْتَ (مخاطَب أو متكلم)
_DOUBLE_SUKUN = re.compile("(?<![وي])\u0652ت\u0652$")                    # جَلَسْتْ (خطأ: سكونان)
NOUNS_T = {"بنت", "أخت", "بيت", "صوت", "وقت", "موت", "زيت", "حوت"}        # أسماء تنتهي بـ ت ولا تُصحَّح


def _lookup(bare):
    """القاموس، مع بادئة الواو أو الفاء (وفهم، فجلس…)."""
    if bare in CORRECTIONS:
        return CORRECTIONS[bare]
    if len(bare) > 2 and bare[0] in "وف" and bare[1:] in CORRECTIONS:
        return ("وَ" if bare[0] == "و" else "فَ") + CORRECTIONS[bare[1:]]
    return None


def _fix_word(src_tok, out_tok, inside_quote):
    m = _WORD.search(src_tok)
    o = _WORD.search(out_tok)
    if not m or not o:
        return out_tok
    bare = _STRIP.sub("", m.group())
    core = _restore_hamza(m.group(), o.group())
    good = _lookup(bare)
    if good and inside_quote and bare.endswith("ت"):       # داخل الاقتباس قد يكون متكلماً: نترك النموذج
        good = None
    if good:
        core = good
    elif bare.endswith("ت") and bare not in NOUNS_T and not bare.startswith("ال"):
        core = _DOUBLE_SUKUN.sub("\u064Eت\u0652", core)
        if not inside_quote:                              # السرد بصيغة الغائب، فلا متكلم ولا مخاطَب خارج «»
            core = _FIRST_PERSON.sub("\u064Eت\u0652", core)
    return out_tok[:o.start()] + core + out_tok[o.end():]


def _sentence(s):
    out = _diacritizer().diacritize(s)
    src, dst = s.split(), out.split()
    if len(src) == len(dst):                           # التصحيح الكلمي يلزمه تطابق عدد الكلمات
        fixed, inside = [], False
        for a, b in zip(src, dst):
            if "«" in a:
                inside = True
            fixed.append(_fix_word(a, b, inside))
            if "»" in a:
                inside = False
        dst = fixed
    return " ".join(dst)


_END_VOWELS = re.compile("[\u064B-\u0650\u0652]+$")   # آخر الكلمة: تنوين وفتحة وضمة وكسرة وسكون (الشدة تبقى)


def _drop_endings(text):
    def cut(m):
        w = m.group()
        bare = _STRIP.sub("", w)
        if len(bare) <= 3 and bare[-1] in "وي":         # هو، فهو، هي: نُبقي حركتها كي لا تُنطق ممدودة
            return w
        return _END_VOWELS.sub("", w)
    return _WORD.sub(cut, text)


def _name_pattern(name):
    alef = "[أإآا]"
    letters = [alef if c in "أإآا" else re.escape(c) for c in name]
    return re.compile(f"[{_MARKS}]*".join(letters) + f"[{_MARKS}]*")


def add_tashkeel(text, name="", mode=None):
    """يرجع النص مشكَّلاً (أو كما هو إن كان التشكيل معطّلاً أو فشل). mode: inner أو full."""
    if not ENABLED or not text.strip():
        return text
    try:
        parts = re.split(r"(?<=[.!؟?])\s+", text.strip())
        out = " ".join(_sentence(p) for p in parts)
        if (mode or MODE) == "inner":
            out = _drop_endings(out)
        if name.strip():
            out = _name_pattern(name.strip()).sub(name.strip(), out)
        return out
    except Exception as e:                             # لا نوقف القصة بسبب التشكيل
        if not _state.get("warned"):
            print("تنبيه: تعذّر التشكيل، سنقرأ النص كما هو:", e)
            _state["warned"] = True
        return text
