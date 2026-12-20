"""قياس «مؤشرات لونية» بسيطة في رسمات KIDO لنعرف أيها يفرّق فعلاً بين السعيدة والحزينة.
المؤشرات: السطوع، التشبّع، نسبة الألوان الدافئة، نسبة المناطق الداكنة.
ثم نبني منها شرحاً نصياً: نذكر فقط المؤشرات التي ثبت فرقها في بيانات التدريب (حجم الأثر |d| ≥ 0.2).
التشغيل (أوقفي الخادم قبلها):   python -m training.cue_stats
النتيجة: models/cue_stats.json  (تُستعمل لاحقاً في شرح الرسمة)"""
import json
import random
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from training.compare_drawing import collect

CUES = ["brightness", "saturation", "warm", "dark"]
AR = {"brightness": "سطوع الرسمة", "saturation": "قوة الألوان", "warm": "نسبة الألوان الدافئة (أحمر/برتقالي/أصفر)",
      "dark": "نسبة المناطق الداكنة"}


def cues(path):
    """يحسب المؤشرات الأربعة لصورة واحدة (0..1)."""
    h, s, v = [np.asarray(c, dtype=np.float32) / 255 for c in Image.open(path).convert("RGB").resize((128, 128)).convert("HSV").split()]
    hue = h * 360
    colored = (s > 0.25) & (v > 0.2)                       # نتجاهل الأبيض والرمادي والأسود عند حساب الدفء
    warm = (((hue < 70) | (hue > 330)) & colored).sum() / max(1, colored.sum())
    return [float(v.mean()), float(s.mean()), float(warm), float((v < 0.35).mean())]


def table(files):
    return np.array([cues(f) for f in files])


def main():
    from backend.config import MODELS
    random.seed(0)
    tr_files, y_tr = collect("train", 600)
    te_files, y_te = collect("test")
    print("نقيس الصور…", flush=True)
    x_tr, x_te = table(tr_files), table(te_files)
    out = {"cues": {}, "labels": ["سعادة", "حزن"]}
    print(f"\n{'المؤشر':<42}{'سعادة':>9}{'حزن':>9}{'|d|':>7}")
    for j, c in enumerate(CUES):
        a, b = x_tr[y_tr == "سعادة", j], x_tr[y_tr == "حزن", j]
        sd = np.sqrt((a.var() + b.var()) / 2) or 1
        d = float((a.mean() - b.mean()) / sd)
        out["cues"][c] = {"سعادة": [float(a.mean()), float(a.std())], "حزن": [float(b.mean()), float(b.std())],
                          "d": d, "use": abs(d) >= 0.2, "name": AR[c]}
        print(f"{AR[c]:<42}{a.mean():>9.3f}{b.mean():>9.3f}{abs(d):>7.2f}" + ("  ← مفيد" if abs(d) >= 0.2 else "  (فرق ضعيف، لن نذكره)"))
    m = LogisticRegression(max_iter=1000).fit(x_tr, y_tr)
    acc = float((m.predict(x_te) == y_te).mean())
    base = float(max((y_te == c).mean() for c in ["سعادة", "حزن"]))
    out["cues_only_test_accuracy"], out["baseline"] = acc, base
    print(f"\nدقة التنبؤ بالمؤشرات الأربعة وحدها على الاختبار: {acc:.3f} (خط الأساس {base:.3f}، وCLIP حقق 0.727)")
    (MODELS / "cue_stats.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("حُفظت النتائج في:", MODELS / "cue_stats.json")


if __name__ == "__main__":
    main()
