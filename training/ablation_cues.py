"""هل تُحسّن المؤشرات (الألوان + المفاهيم) دقة التصنيف إذا أُضيفت إلى بصمة CLIP؟  تجربة حذف/إضافة (ablation).
نقارن ست صيغ على نفس صور التدريب (1200) ونفس صور الاختبار (1632) ونفس المقاييس، ونختبر الفرق بـ McNemar.
  A) CLIP وحده   B) CLIP + مؤشرات الألوان   C) CLIP + درجات المفاهيم   D) CLIP + الاثنان   E) المؤشرات وحدها
التشغيل (أوقفي الخادم): python -m training.ablation_cues     (يحتاج concept_stats.json من training.concept_stats)
النتيجة: models/ablation_cues.json"""
import json
import random
import numpy as np
from sklearn.metrics import f1_score
from sklearn.preprocessing import StandardScaler
from evaluate_report import wilson, LABELS
from training.compare_drawing import collect, fit_head, mcnemar
from training.cue_stats import cues


def color_feats(files, cache):
    if cache.exists():
        return np.load(cache)["x"]
    x = np.array([cues(f) for f in files])
    np.savez(cache, x=x)
    return x


def main():
    from backend.config import MODELS
    random.seed(0)
    tr_files, y_tr = collect("train", 600)
    te_files, y_te = collect("test")
    e_tr, e_te = np.load(MODELS / "emb_train.npz")["x"], np.load(MODELS / "emb_test.npz")["x"]
    assert len(e_tr) == len(y_tr) and len(e_te) == len(y_te), "عدد الصور لا يطابق البصمات المحفوظة"
    cs = json.loads((MODELS / "concept_stats.json").read_text(encoding="utf-8"))
    tv = np.array(cs["text_vectors"])
    k_tr, k_te = 100 * e_tr @ tv.T, 100 * e_te @ tv.T                      # درجات المفاهيم الستة عشر
    print("نقيس ألوان الصور (مرة واحدة ثم تُحفظ)…", flush=True)
    c_tr = color_feats(tr_files, MODELS / "ablate_color_train.npz")
    c_te = color_feats(te_files, MODELS / "ablate_color_test.npz")
    # كل صيغة = (هل نضع بصمة CLIP كما هي؟، الأعمدة الإضافية). نوحّد مقياس الإضافات فقط ونترك CLIP كما هو،
    # لأن توحيد مقياس بصمة CLIP نفسها يغيّر أثر التنظيم ويُضعف خط الأساس (ظهر ذلك في التشغيل الأول: 0.697 بدل 0.727).
    variants = {
        "A) CLIP وحده": (True, None, None),
        "B) CLIP + الألوان": (True, c_tr, c_te),
        "C) CLIP + درجات المفاهيم": (True, k_tr, k_te),
        "D) CLIP + الألوان + المفاهيم": (True, np.hstack([c_tr, k_tr]), np.hstack([c_te, k_te])),
        "E) الألوان + المفاهيم وحدها (20 رقماً)": (False, np.hstack([c_tr, k_tr]), np.hstack([c_te, k_te])),
        "F) المفاهيم وحدها (16 رقماً)": (False, k_tr, k_te),
    }
    preds, rows = {}, {}
    print(f"\n{'الصيغة':<40}{'الدقة':>8}{'فاصل 95٪':>17}{'macro-F1':>10}")
    for name, (use_clip, x_tr_extra, x_te_extra) in variants.items():
        parts_tr, parts_te = [], []
        if use_clip:
            parts_tr.append(e_tr)
            parts_te.append(e_te)
        if x_tr_extra is not None:
            sc = StandardScaler().fit(x_tr_extra)
            w = 0.05 if use_clip else 1.0               # وزن صغير لئلا تطغى الإضافات على بصمة CLIP
            parts_tr.append(w * sc.transform(x_tr_extra))
            parts_te.append(w * sc.transform(x_te_extra))
        a, b = np.hstack(parts_tr), np.hstack(parts_te)
        head, _ = fit_head(a, y_tr)
        p = head.predict(b)
        preds[name] = p
        k = int((p == y_te).sum())
        lo, hi = wilson(k, len(y_te))
        f1 = f1_score(y_te, p, average="macro", labels=LABELS)
        rows[name] = {"accuracy": k / len(y_te), "accuracy_ci95": [lo, hi], "macro_f1": f1}
        print(f"{name:<40}{k / len(y_te):>8.3f}{f'[{lo:.3f}–{hi:.3f}]':>17}{f1:>10.3f}")
    base = "A) CLIP وحده"
    print("\nهل الفرق عن CLIP وحده حقيقي؟ (McNemar، الدلالة عند p < 0.05)")
    for name in variants:
        if name == base:
            continue
        a, b, p = mcnemar(y_te, preds[base], preds[name])
        print(f"- {name}: CLIP وحده صحيح وحده في {a}، والصيغة وحدها صحيحة في {b}، p = {p:.4f}"
              + ("  (فرق حقيقي)" if p < 0.05 else "  (لا يمكن الجزم بوجود فرق)"))
        rows[name]["mcnemar_vs_clip_only"] = {"only_clip": a, "only_variant": b, "p": float(p)}
    print("\nمدى مطابقة الرأس المفهوم لقرار CLIP (Fidelity): نسبة صور الاختبار التي يعطي فيها الرأس الصغير الحكم نفسه")
    for name in variants:
        if name.startswith(("E)", "F)")):
            agree = float((preds[name] == preds[base]).mean())
            rows[name]["fidelity_to_clip"] = agree
            print(f"- {name}: {agree:.3f}")
    (MODELS / "ablation_cues.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nحُفظت النتائج في:", MODELS / "ablation_cues.json")


if __name__ == "__main__":
    main()
