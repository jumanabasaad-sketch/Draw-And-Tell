"""تقرير تقييم بأرقام لوكيلي الفهم والرسم: الدقة، precision/recall/F1، مصفوفة الالتباس، فاصل الثقة 95٪.

التشغيل (أوقفي الخادم قبلها لتوفير الذاكرة):   python -m evaluate_report
هذا قياس نهائي على test؛ لا نعدّل النموذج بناءً عليه."""
import json
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support

LABELS = ["سعادة", "حزن"]


def wilson(k, n, z=1.96):
    """فاصل ثقة 95٪ لنسبة (الدقة). يصلح للعينات الصغيرة أفضل من القانون العادي."""
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return float(centre - half), float(centre + half)


def bootstrap_f1(y, p, n_boot=2000, seed=0):
    """فاصل ثقة لـ macro-F1: نعيد سحب العينة عشوائياً 2000 مرة ونرى مدى تغيّر النتيجة."""
    rng = np.random.RandomState(seed)
    y, p = np.array(y), np.array(p)
    vals = []
    for _ in range(n_boot):
        i = rng.randint(0, len(y), len(y))
        vals.append(f1_score(y[i], p[i], average="macro", labels=LABELS, zero_division=0))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(lo), float(hi)


def report(name, y, pred, conf=None):
    y, pred = np.array(y), np.array(pred)
    n = len(y)
    correct = int((y == pred).sum())
    acc = accuracy_score(y, pred)
    lo, hi = wilson(correct, n)
    mf1 = f1_score(y, pred, average="macro", labels=LABELS, zero_division=0)
    flo, fhi = bootstrap_f1(y, pred)
    base = max((y == c).mean() for c in LABELS)          # خط الأساس: التنبؤ دائماً بالفئة الأكثر
    p, r, f, s = precision_recall_fscore_support(y, pred, labels=LABELS, zero_division=0)
    cm = confusion_matrix(y, pred, labels=LABELS)

    print(f"\n=== {name} — عدد عينات الاختبار n={n} ===")
    print(f"الدقة (accuracy): {acc:.3f}  ({correct}/{n})   فاصل ثقة 95٪: [{lo:.3f} – {hi:.3f}]")
    print(f"macro-F1: {mf1:.3f}   فاصل ثقة 95٪: [{flo:.3f} – {fhi:.3f}]")
    print(f"خط الأساس (التنبؤ بالفئة الأكثر دائماً): {base:.3f}")
    print(f"{'الفئة':<8}{'precision':>10}{'recall':>9}{'F1':>7}{'العدد':>7}")
    for i, c in enumerate(LABELS):
        print(f"{c:<8}{p[i]:>10.3f}{r[i]:>9.3f}{f[i]:>7.3f}{int(s[i]):>7}")
    print("مصفوفة الالتباس (الصفوف = الحقيقة، الأعمدة = توقّع النموذج):")
    print(f"{'':<10}" + "".join(f"{'توقّع ' + c:>12}" for c in LABELS))
    for i, c in enumerate(LABELS):
        print(f"{'حقيقة ' + c:<10}" + "".join(f"{int(v):>12}" for v in cm[i]))

    out = {"n": n, "accuracy": acc, "accuracy_ci95": [lo, hi], "macro_f1": mf1, "macro_f1_ci95": [flo, fhi],
           "baseline": float(base), "per_class": {c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]),
                                                       "support": int(s[i])} for i, c in enumerate(LABELS)},
           "confusion_matrix": cm.tolist()}
    if conf is not None:                                   # هل الثقة المعروضة للبالغ تعني شيئاً؟
        conf = np.array(conf)
        for name_, mask in (("ثقة ≥ 0.70", conf >= 0.7), ("ثقة < 0.70", conf < 0.7)):
            k = int(mask.sum())
            if k:
                a = float((y[mask] == pred[mask]).mean())
                print(f"{name_}: {k} عينة، الدقة {a:.3f}")
                out[name_] = {"n": k, "accuracy": a}
    print(f"\nجملة للتقرير: حقّق النموذج دقة {acc * 100:.1f}٪ (فاصل ثقة 95٪: {lo * 100:.0f}–{hi * 100:.0f}٪) "
          f"على {n} عينة اختبار، مقابل {base * 100:.0f}٪ لخط الأساس، وmacro-F1 = {mf1:.3f}.")
    return out


def understanding():
    from backend.agents import understanding as u
    u.train(("train", "val"))                              # النموذج النهائي: تدريب + تحقق
    df = u._load_data(["test"])
    res = [u.suggest_emotion(t) for t in df["child_text"]]
    pred, conf = [r[0] for r in res], [r[1] for r in res]
    out = report("وكيل الفهم (كلام الطفل ← مشاعر)", df["emotion"], pred, conf)
    print("\nالأخطاء:")
    for t, y, p, c in zip(df["child_text"], df["emotion"], pred, conf):
        if y != p:
            print(f"- «{t}» | الصحيح: {y} | المتوقع: {p} (ثقة {c:.2f})")
    return out


def drawing():
    import joblib
    from backend.config import KIDO_DIR, KIDO_LABELS, MODELS
    head_file, cache = MODELS / "drawing_head.joblib", MODELS / "emb_test.npz"
    if not (head_file.exists() and cache.exists()):
        print("\n(وكيل الرسمة: لم أجد drawing_head.joblib أو emb_test.npz، شغّلي training.train_drawing أولاً)")
        return None
    x = np.load(cache)["x"]
    y = []
    for cls, ar in KIDO_LABELS.items():                    # نفس ترتيب train_drawing.collect("test")
        folder = next(p for p in (KIDO_DIR / "test").iterdir() if p.name.lower() == cls)
        y += [ar] * sum(1 for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    assert len(y) == len(x), f"عدد الصور {len(y)} لا يطابق المحفوظ {len(x)}"
    head = joblib.load(head_file)
    pred = head.predict(x)
    conf = head.predict_proba(x).max(axis=1)
    return report("وكيل الرسمة (صورة ← مشاعر)", y, pred, conf)


if __name__ == "__main__":
    from backend.config import MODELS
    results = {"understanding": understanding(), "drawing": drawing()}
    path = MODELS / "evaluation_report.json"
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nحُفظ التقرير في:", path)
