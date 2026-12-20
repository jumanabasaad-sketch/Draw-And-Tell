"""تصدير مجهول للمطورات: فقط للأطفال الذين وافق أولياؤهم موافقة بحث صريحة (خانة اختيارية مغلقة افتراضياً).
يحوي: رمزاً عشوائياً للطفل (يتغيّر في كل تصدير)، فئة عمرية، الجنس، شعور الاقتراح والتأكيد، الحاجة، الشهر.
لا يحوي: الاسم، كلام الطفل، السبب، ملاحظات البالغ، نص القصة، الرسمات، الأصوات.
تعميم صغير: إذا قلّ عدد الأطفال في (فئة عمرية، جنس) عن K نكتبها '—' بدل كشفها.
التشغيل:  python -m training.export_anonymous        الناتج: models/anonymous_export.csv"""
import csv
import hashlib
import secrets
from collections import Counter
from backend import accounts, config

K = 3


def band(age):
    if age is None:
        return "—"
    return "3-5" if age <= 5 else "6-8" if age <= 8 else "9+"


def rows():
    salt = secrets.token_hex(8)
    with accounts.conn() as c:
        kids = c.execute("SELECT ch.id, ch.age, ch.gender FROM children ch JOIN research_consent r ON r.child_id=ch.id "
                         "WHERE r.given=1").fetchall()
        groups = Counter((band(k["age"]), k["gender"]) for k in kids)
        out = []
        for k in kids:
            key = (band(k["age"]), k["gender"])
            ab, g = key if groups[key] >= K else ("—", "—")
            code = "c" + hashlib.sha256(f"{salt}{k['id']}".encode()).hexdigest()[:6]
            for s in c.execute("SELECT created_at, emotion_suggested, emotion_confirmed, need_confirmed FROM sessions "
                               "WHERE child_id=? ORDER BY id", (k["id"],)):
                out.append([code, ab, g, s["emotion_suggested"], s["emotion_confirmed"], s["need_confirmed"], s["created_at"][:7]])
    return out


if __name__ == "__main__":
    r = rows()
    f = config.MODELS / "anonymous_export.csv"
    with open(f, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["child_code", "age_band", "gender", "emotion_suggested", "emotion_confirmed", "need", "month"])
        w.writerows(r)
    print(f"{len(r)} جلسة مجهولة -> {f}")
