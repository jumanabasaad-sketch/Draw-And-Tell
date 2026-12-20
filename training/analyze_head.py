"""تحليل رأس الرسمة بأرقام (بلا نماذج ثقيلة، يعمل في دقائق على البصمات المحفوظة):
  1) المعايرة: هل ثقة 90٪ تعني فعلاً 90٪ صحة؟ (ECE وBrier وجدول الشرائح) + هل تحسّنها مقياس الحرارة؟
  2) دقة كل شريحة ثقة: تتحقق من صياغة الحكم في الواجهة (واضح ≥0.80، متوسط 0.70–0.80، قليلاً 0.60–0.70)
  3) تحليل الأخطاء: مصفوفة الخلط، وأكثر الأخطاء ثقةً تُنسخ صورها إلى figures/errors لننظر إليها
  4) منحنى التعلّم: الدقة عند 50…1200 رسمة لـCLIP مقابل ResNet50 وMobileNetV2 المجمّدين (نفس الرأس ونفس البروتوكول)
المتطلبات: models/emb_train.npz وemb_test.npz (من train_drawing)، وcmp_resnet_*.npz وcmp_mobilenet_*.npz (من compare_drawing).
التشغيل:  python -m training.analyze_head        الناتج: models/head_analysis.json + figures/*.png"""
import json
import shutil
import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold
from evaluate_report import wilson

LABELS = ["سعادة", "حزن"]
SIZES = [50, 100, 200, 400, 800, 1200]
N_DRAWS = 10


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + np.exp(-z))


def ece(conf, correct, bins=10):
    """متوسط الفرق بين الثقة والدقة الفعلية في شرائح الثقة، مرجَّحاً بعدد العينات."""
    edges = np.linspace(0.5, 1.0, bins + 1)
    total, e = len(conf), 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf >= lo) & (conf < hi if hi < 1 else conf <= hi)
        if m.any():
            e += m.sum() / total * abs(correct[m].mean() - conf[m].mean())
    return float(e)


def fit_temperature(z, y01):
    """T واحد يقلّل خسارة اللوغاريتم على بيانات خارج التدريب (out-of-fold)."""
    def nll(t):
        p = np.clip(_sig(z / t), 1e-6, 1 - 1e-6)
        return float(-(y01 * np.log(p) + (1 - y01) * np.log(1 - p)).mean())
    return float(minimize_scalar(nll, bounds=(0.2, 10), method="bounded").x)


def calibration(emb_tr, y_tr, emb_te, y_te, C):
    y01_tr = (y_tr == LABELS[1]).astype(int)
    y01_te = (y_te == LABELS[1]).astype(int)
    oof = np.zeros(len(y_tr))
    for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(emb_tr, y01_tr):
        m = LogisticRegression(C=C, max_iter=2000).fit(emb_tr[a], y01_tr[a])
        oof[b] = m.decision_function(emb_tr[b])
    T = fit_temperature(oof, y01_tr)
    head = LogisticRegression(C=C, max_iter=2000).fit(emb_tr, y01_tr)
    z_te = head.decision_function(emb_te)
    out = {"T": T, "n_test": int(len(y_te))}
    for name, z in (("raw", z_te), ("temperature", z_te / T)):
        p1 = _sig(z)
        pred = (p1 >= 0.5).astype(int)
        conf = np.where(pred == 1, p1, 1 - p1)
        ok = (pred == y01_te).astype(float)
        out[name] = {"accuracy": float(ok.mean()), "ECE": ece(conf, ok), "Brier": float(((p1 - y01_te) ** 2).mean()),
                     "mean_confidence": float(conf.mean())}
        if name == "raw":
            out["buckets"] = []
            for lo, hi in [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]:
                m = (conf >= lo) & (conf < hi)
                n = int(m.sum())
                lo_ci, hi_ci = wilson(int(ok[m].sum()), n) if n else (0, 0)
                out["buckets"].append({"range": [lo, min(hi, 1.0)], "n": n, "accuracy": float(ok[m].mean()) if n else None,
                                       "mean_conf": float(conf[m].mean()) if n else None, "ci95": [lo_ci, hi_ci]})
            out["selective"] = []
            for tau in (0.5, 0.6, 0.7, 0.8, 0.9):
                m = conf >= tau
                out["selective"].append({"tau": tau, "coverage": float(m.mean()), "accuracy": float(ok[m].mean()) if m.any() else None})
            out["_pred"], out["_conf"] = pred, conf
    return out


def errors(pred01, conf, y_te, files_te, outdir, top=20):
    y01 = (y_te == LABELS[1]).astype(int)
    cm = confusion_matrix(y01, pred01, labels=[0, 1])
    wrong = np.where(pred01 != y01)[0]
    order = wrong[np.argsort(-conf[wrong])][:top]
    info = []
    if outdir is not None and files_te is not None:
        outdir.mkdir(parents=True, exist_ok=True)
    for r, i in enumerate(order, 1):
        info.append({"rank": r, "true": LABELS[y01[i]], "pred": LABELS[pred01[i]], "conf": float(conf[i]), "file": str(files_te[i]) if files_te is not None else ""})
        if outdir is not None and files_te is not None:
            shutil.copy(files_te[i], outdir / f"{r:02d}_حقيقي-{LABELS[y01[i]]}_توقع-{LABELS[pred01[i]]}_{conf[i]:.2f}{files_te[i].suffix}")
    return {"confusion_matrix(rows=true سعادة,حزن; cols=pred)": cm.tolist(), "n_errors": int(len(wrong)), "most_confident_errors": info}


def learning_curve(feats, y_tr, y_te, C_by_name):
    """feats = {اسم: (x_tr, x_te)}. نفس الأحجام ونفس السحبات العشوائية لكل الطرق."""
    res = {n: {s: [] for s in SIZES} for n in feats}
    for s in SIZES:
        for d in range(N_DRAWS):
            rng = np.random.RandomState(1000 * s + d)
            idx = np.concatenate([rng.choice(np.where(y_tr == c)[0], s // 2, replace=False) for c in LABELS])
            for n, (x_tr, x_te) in feats.items():
                m = LogisticRegression(C=C_by_name[n], max_iter=2000).fit(x_tr[idx], y_tr[idx])
                p = m.predict(x_te)
                res[n][s].append((float((p == y_te).mean()), float(f1_score(y_te, p, average="macro", labels=LABELS))))
    out = {}
    for n in feats:
        out[n] = {str(s): {"acc_mean": float(np.mean([a for a, _ in v])), "acc_sd": float(np.std([a for a, _ in v])),
                           "f1_mean": float(np.mean([f for _, f in v]))} for s, v in res[n].items()}
    return out


def tune_c(x_tr, y_tr):
    idx = np.random.RandomState(0).permutation(len(y_tr))
    cut = int(0.8 * len(idx))
    a, b = idx[:cut], idx[cut:]
    best = max([0.1, 1, 10, 100], key=lambda c: f1_score(y_tr[b], LogisticRegression(C=c, max_iter=2000).fit(x_tr[a], y_tr[a]).predict(x_tr[b]), average="macro"))
    return best


def main():
    import random
    from backend.config import MODELS, ROOT
    from training.compare_drawing import collect, PER_CLASS
    random.seed(0)
    _, y_tr = collect("train", PER_CLASS)
    te_files, y_te = collect("test")
    emb = {"CLIP (طريقتنا)": (np.load(MODELS / "emb_train.npz")["x"], np.load(MODELS / "emb_test.npz")["x"])}
    for key, label in (("resnet", "ResNet50 مجمّد"), ("mobilenet", "MobileNetV2 مجمّد")):
        f_tr, f_te = MODELS / f"cmp_{key}_train.npz", MODELS / f"cmp_{key}_test.npz"
        if f_tr.exists() and f_te.exists():
            emb[label] = (np.load(f_tr)["x"], np.load(f_te)["x"])
    x_tr, x_te = emb["CLIP (طريقتنا)"]
    C = tune_c(x_tr, y_tr)
    print(f"C المختار لـCLIP = {C}")

    cal = calibration(x_tr, y_tr, x_te, y_te, C)
    pred, conf = cal.pop("_pred"), cal.pop("_conf")
    print("\n== المعايرة ==")
    for k in ("raw", "temperature"):
        print(f"{k:>12}: دقة {cal[k]['accuracy']:.3f} | ECE {cal[k]['ECE']:.3f} | Brier {cal[k]['Brier']:.3f} | متوسط الثقة {cal[k]['mean_confidence']:.3f}")
    print(f"T = {cal['T']:.2f}")
    print("\nشرائح الثقة (الثقة ← الدقة الفعلية):")
    for b in cal["buckets"]:
        if b["n"]:
            print(f"  {b['range'][0]:.1f}–{b['range'][1]:.1f}: n={b['n']:>4}  دقة {b['accuracy']:.3f} [{b['ci95'][0]:.2f}–{b['ci95'][1]:.2f}]  متوسط الثقة {b['mean_conf']:.3f}")
    print("\nالتغطية مقابل الدقة (لو امتنعنا عن الحكم تحت العتبة):")
    for s in cal["selective"]:
        print(f"  ثقة ≥ {s['tau']:.1f}: تغطية {s['coverage']:.2f} ودقة {s['accuracy']:.3f}")

    err = errors(pred, conf, y_te, te_files, ROOT / "figures" / "errors")
    print(f"\nعدد الأخطاء: {err['n_errors']} من {len(y_te)}. صور أكثر 20 خطأً ثقةً في figures/errors (انظري إليها: ما الذي يجمعها؟)")

    lc = learning_curve({n: v for n, v in emb.items()}, y_tr, y_te, {n: tune_c(v[0], y_tr) for n, v in emb.items()})
    print("\n== منحنى التعلّم (متوسط 10 سحبات، الدقة على 1632 صورة اختبار) ==")
    print(f"{'الحجم':>6} " + " ".join(f"{n:>22}" for n in lc))
    for s in SIZES:
        print(f"{s:>6} " + " ".join(f"{lc[n][str(s)]['acc_mean']:.3f}±{lc[n][str(s)]['acc_sd']:.3f}".rjust(22) for n in lc))
    ours = lc["CLIP (طريقتنا)"]
    for s in (100, 200):
        others = {n: lc[n][str(s)]["acc_mean"] for n in lc if n != "CLIP (طريقتنا)"}
        print(f"عند {s} رسمة: CLIP {ours[str(s)]['acc_mean']:.3f} مقابل " + "، ".join(f"{n} {a:.3f}" for n, a in others.items()))

    res = {"C": C, "calibration": cal, "errors": err, "learning_curve": lc}
    (MODELS / "head_analysis.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fd = ROOT / "figures"
        fd.mkdir(exist_ok=True)
        fig, ax = plt.subplots(figsize=(5, 4))
        bs = [b for b in cal["buckets"] if b["n"]]
        ax.plot([0.5, 1], [0.5, 1], "--", color="gray", label="معايرة مثالية")
        ax.plot([b["mean_conf"] for b in bs], [b["accuracy"] for b in bs], "o-", label="النموذج")
        ax.set_xlabel("confidence"); ax.set_ylabel("accuracy"); ax.legend(); fig.tight_layout()
        fig.savefig(fd / "reliability.png", dpi=200)
        fig, ax = plt.subplots(figsize=(5.5, 4))
        for n in lc:
            ax.errorbar(SIZES, [lc[n][str(s)]["acc_mean"] for s in SIZES], [lc[n][str(s)]["acc_sd"] for s in SIZES], marker="o", capsize=3, label=n)
        ax.set_xscale("log"); ax.set_xlabel("training drawings"); ax.set_ylabel("test accuracy"); ax.legend(); fig.tight_layout()
        fig.savefig(fd / "learning_curve.png", dpi=200)
        print("\nرُسمت figures/reliability.png وfigures/learning_curve.png")
    except ImportError:
        print("\n(ثبّتي matplotlib لرسم الشكلين: pip install matplotlib)")
    print("النتائج في:", MODELS / "head_analysis.json")


if __name__ == "__main__":
    main()
