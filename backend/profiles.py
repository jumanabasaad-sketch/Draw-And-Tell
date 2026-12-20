"""ملفات التواصل: يختارها البالغ ليناسب طريقة تواصل الطفل. ليست تشخيصاً ولا تصنيفاً للطفل.
الملف يغيّر ثلاثة أشياء فقط: عدد مشاهد القصة، وسرعة القراءة، وجملة تسمية الشعور.
القصة تُبنى كاملة وتمرّ بفحص الأمان أولاً، ثم نختار منها مشاهد (لا نضيف محتوى جديداً سوى جملة تسمية الشعور الثابتة)."""

# keep: أرقام المشاهد المختارة من القصة ذات الثمانية مشاهد
# 0 المكان | 1 حال الطفل | 2 انتباه القريب | 3 دعوة للكلام | 4 كلام الطفل | 5 تسمية الشعور | 6 المساعدة | 7 الخاتمة
PROFILES = {
    "standard": {"name": "القياسي", "desc": "القصة كاملة بسرعة قراءة عادية.", "keep": None, "rate": -10},
    "minimal": {"name": "كلام قليل", "desc": "للطفل الذي يتواصل بكلمات قليلة أو بالصور: أربعة مشاهد قصيرة، وقراءة أبطأ.",
                "keep": [0, 4, 5, 7], "rate": -20},
    "simple": {"name": "كلام بسيط", "desc": "للطفل الذي يتكلم بجمل قصيرة: ستة مشاهد، وقراءة أبطأ قليلاً.",
               "keep": [0, 2, 4, 5, 6, 7], "rate": -15},
    "naming": {"name": "تسمية المشاعر", "desc": "للطفل الذي يتكلم جيداً لكن يجد صعوبة في تسمية شعوره: القصة كاملة مع جملة صريحة تسمّي الشعور.",
               "keep": None, "rate": -10, "name_emotion": True},
    "sensory": {"name": "حسّاس للأصوات والمثيرات", "desc": "خمسة مشاهد هادئة، وقراءة أبطأ، وبلا تشغيل تلقائي للصوت.",
                "keep": [0, 1, 4, 5, 7], "rate": -25, "no_autoplay": True},
}
FEELING = {"حزن": "حزن", "سعادة": "سعادة"}


def get(pid):
    return PROFILES.get(pid, PROFILES["standard"])


def apply(scenes, pid="standard", emotion=""):
    """يرجع المشاهد بعد تطبيق الملف."""
    p = get(pid)
    out = list(scenes)
    if p["keep"] is not None:
        n = len(p["keep"])
        if len(scenes) == 8:
            idx = p["keep"]
        else:                                           # قصة بعدد مختلف: نأخذ مشاهد متباعدة بالتساوي، وأولها وآخرها
            idx = sorted({round(i * (len(scenes) - 1) / (n - 1)) for i in range(n)}) if len(scenes) > 1 else [0]
        out = [scenes[i] for i in idx if i < len(scenes)]
    if p.get("name_emotion") and emotion in FEELING:
        word = FEELING[emotion]
        pos = min(len(out), 6)                          # بعد مشهد التسمية الأصلي
        out.insert(pos, f"هذا الشعور اسمه ال{word}. نستطيع أن نقول: «أنا أشعر بال{word}».")
    return out


def rate(pid="standard"):
    return f"{get(pid)['rate']:+d}%"


def catalog():
    """لعرض الخيارات في الواجهة."""
    return [{"id": k, "name": v["name"], "desc": v["desc"], "no_autoplay": bool(v.get("no_autoplay"))}
            for k, v in PROFILES.items()]
