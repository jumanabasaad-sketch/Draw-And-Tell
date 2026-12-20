"""المنسّق: يربط الوكلاء. الاقتراحات أولاً، والقصة بعد تأكيد البالغ فقط."""
from backend.agents import understanding, story, safety, care


def suggest(child_text, image_path=None):
    """المرحلة 1: اقتراحات فقط. لا شيء هنا نهائي."""
    emotion, conf = understanding.suggest_emotion(child_text)
    result = {
        "from_text": {"emotion": emotion, "confidence": conf,
                      "cause": understanding.extract_cause(child_text)},
        "from_drawing": None,
    }
    result["care"] = care.detect(child_text)      # إفصاح محتمل عن أذى: ينبَّه البالغ بهدوء
    if image_path:
        from backend.agents import drawing        # نستورده عند الحاجة لأنه ثقيل
        result["from_drawing"] = drawing.analyze(image_path)
    return result


def _make_story_base(confirmed, name, gender="m", close="الأم", variant=0):
    """المرحلة 2: confirmed = {'emotion','cause','need'} أكّدها البالغ. يرجع (مشاهد، مشاكل)."""
    if not confirmed.get("emotion") or not confirmed.get("cause"):
        return None, ["لم يؤكد البالغ المشاعر أو السبب"]
    alert = care.detect(confirmed["cause"])
    cause = care.neutral_cause(confirmed["cause"], alert["level"])   # لا تُكرَّر عبارة الأذى أمام الطفل
    scenes = story.build_story(confirmed["emotion"], cause, name, gender, close,
                              confirmed.get("need", ""), confirmed.get("elements"), variant)
    ok, problems = safety.check_story(" ".join(scenes), confirmed)
    if not ok and not safety.check_story(cause, confirmed)[0]:
        # المشكلة في عبارة السبب نفسها (مثل "مات جدي"): نستبدلها بعبارة عامة بدل أن نفشل أمام البالغ، ونخبره
        scenes2 = story.build_story(confirmed["emotion"], care.NEUTRAL_CAUSE, name, gender, close,
                                    confirmed.get("need", ""), confirmed.get("elements"), variant)
        ok2, _ = safety.check_story(" ".join(scenes2), confirmed)
        if ok2:
            return scenes2, ["استُبدلت عبارة السبب بعبارة عامة لأنها تحتوي لفظاً لا يناسب القصة (" + "، ".join(problems) + ")"]
    return (scenes if ok else None), problems


def make_story(confirmed, name, gender="m", close="الأم", variant=0):
    """يجرّب القصة؛ إن فشل الفحص بسبب عبارة السبب نفسها (مثل "مات جدي") نستبدلها بعبارة عامة ونخبر البالغ."""
    scenes, problems = _make_story_base(confirmed, name, gender, close, variant)
    if scenes is not None or not confirmed.get("cause"):
        return scenes, problems
    cause_ok = safety.check_story(confirmed["cause"], confirmed)[0]
    if cause_ok:
        return scenes, problems
    c2 = dict(confirmed); c2["cause"] = care.NEUTRAL_CAUSE
    scenes2, p2 = _make_story_base(c2, name, gender, close, variant)
    if scenes2 is not None:
        return scenes2, ["استُبدلت عبارة السبب بعبارة عامة لأنها تحتوي لفظاً لا يناسب القصة (" + "، ".join(problems) + ")"]
    return scenes, problems
