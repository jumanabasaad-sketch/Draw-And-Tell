"""يعيد إنتاج النتيجة الرئيسية للرسمة من models/repro_bundle.npz فقط (يعمل في Colab بلا صور ولا GPU):
الدقة مع فاصل Wilson، macro-F1 مع bootstrap، المقارنة مع CLIP بلا تدريب باختبار McNemar، والمعايرة، ومنحنى التعلّم.
ثم يعرض جدول المقارنة مع الطرق الأخرى من models/drawing_comparison.json إن وُجد (نتائج حُسبت على الصور الأصلية).
التشغيل:  python -m training.reproduce_results [مسار_الحزمة]"""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from evaluate_report import wilson, bootstrap_f1
from training.analyze_head import tune_c, calibration, learning_curve, SIZES

ROOT = Path(__file__).resolve().parent.parent


def main(path=None):
    b = np.load(path or ROOT / "models" / "repro_bundle.npz")
    x_tr, y_tr, x_te, y_te, zs = b["emb_train"], b["y_train"], b["emb_test"], b["y_test"], b["zs_pred_test"]
    C = tune_c(x_tr, y_tr)
    pred = LogisticRegression(C=C, max_iter=2000).fit(x_tr, y_tr).predict(x_te)
    k, n = int((pred == y_te).sum()), len(y_te)
    lo, hi = wilson(k, n)
    flo, fhi = bootstrap_f1(y_te, pred)
    print(f"صور التدريب {len(y_tr)} | صور الاختبار {n} | C المختار {C}")
    print(f"\nCLIP + انحدار لوجستي: الدقة {k / n:.3f} [{lo:.3f}–{hi:.3f}] | macro-F1 {f1_score(y_te, pred, average='macro'):.3f} [{flo:.3f}–{fhi:.3f}]")
    zk = int((zs == y_te).sum())
    only_a, only_b = int(((pred == y_te) & (zs != y_te)).sum()), int(((pred != y_te) & (zs == y_te)).sum())
    p = binomtest(min(only_a, only_b), only_a + only_b, 0.5).pvalue
    print(f"CLIP بلا تدريب: الدقة {zk / n:.3f} | McNemar: نحن وحدنا {only_a}، هم وحدهم {only_b}، p = {p:.2g}")
    cal = calibration(x_tr, y_tr, x_te, y_te, C)
    cal.pop("_pred"), cal.pop("_conf")
    print(f"\nالمعايرة: ECE = {cal['raw']['ECE']:.3f} (بعد مقياس الحرارة {cal['temperature']['ECE']:.3f})")
    for r in cal["buckets"]:
        if r["n"]:
            print(f"  ثقة {r['range'][0]:.1f}–{r['range'][1]:.1f}: n={r['n']:>4} دقة فعلية {r['accuracy']:.3f}")
    comp = ROOT / "models" / "drawing_comparison.json"
    if comp.exists():
        print("\nالمقارنة مع الطرق الأخرى (محسوبة على الصور الأصلية، من drawing_comparison.json):")
        for name, r in json.loads(comp.read_text(encoding="utf-8")).items():
            m = r.get("mcnemar_vs_ours")
            print(f"  {name:<34} دقة {r['accuracy']:.3f} [{r['accuracy_ci95'][0]:.3f}–{r['accuracy_ci95'][1]:.3f}]" + (f"  p={m['p']:.2g}" if m else ""))
    return {"accuracy": k / n, "ci95": [lo, hi], "zero_shot_accuracy": zk / n, "mcnemar_p": p}


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
