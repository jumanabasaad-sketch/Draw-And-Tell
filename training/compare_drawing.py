"""مقارنة عادلة لتصنيف الرسمة (سعادة/حزن) على KIDO: نفس صور التدريب (1200) ونفس صور الاختبار (1632) ونفس المقاييس.

الطرق المقارَنة:
  1) CLIP بلا تدريب (zero-shot)
  2) CLIP + انحدار لوجستي                  <- طريقتنا
  3) ResNet50 مجمّد + نفس الرأس             <- يعزل أثر النموذج الأساسي
  4) MobileNetV2 مجمّد + نفس الرأس
  5) MobileNetV2 مضبوط بالكامل (fine-tuning) <- طريقة PandaSays (Popescu وآخرون 2022)

التشغيل:
  python -m training.compare_drawing --smoke    (تجربة سريعة للتأكد أن كل شيء يعمل)
  python -m training.compare_drawing            (المقارنة الكاملة، تأخذ نحو 30 دقيقة على المعالج)
"""
import copy
import gc
import json
import random
import sys
import time
import numpy as np
from PIL import Image
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from evaluate_report import wilson, bootstrap_f1, LABELS

PER_CLASS = 600                      # نفس عدد صور التدريب في train_drawing
SMOKE = "--smoke" in sys.argv
EPOCHS = 1 if SMOKE else 6
NAMES = {"resnet": "microsoft/resnet-50", "mobilenet": "google/mobilenet_v2_1.0_224"}
Y2I = {"سعادة": 0, "حزن": 1}


def collect(split, limit=None):
    from backend.config import KIDO_DIR, KIDO_LABELS
    files, labels = [], []
    for cls, ar in KIDO_LABELS.items():
        folder = next(p for p in (KIDO_DIR / split).iterdir() if p.name.lower() == cls)
        imgs = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
        if limit:
            imgs = random.sample(imgs, min(limit, len(imgs)))
        files += imgs
        labels += [ar] * len(imgs)
    return files, np.array(labels)


def load_uint8(files, size=224):
    """يقرأ الصور ويصغّرها إلى 224×224 ويخزّنها كأرقام صغيرة (uint8) لتوفير الذاكرة."""
    return np.stack([np.asarray(Image.open(f).convert("RGB").resize((size, size))) for f in files])


def _norm(name):
    import torch
    from transformers import AutoImageProcessor
    p = AutoImageProcessor.from_pretrained(name)
    return (torch.tensor(p.image_mean).view(1, 3, 1, 1), torch.tensor(p.image_std).view(1, 3, 1, 1))


def prep(batch_uint8, mean, std, train=False):
    import torch
    b = torch.from_numpy(batch_uint8).permute(0, 3, 1, 2).float() / 255
    if train:                                             # تضخيم بيانات خفيف: قلب أفقي وتغيير إضاءة
        flip = torch.rand(len(b)) < 0.5
        b[flip] = b[flip].flip(-1)
        b = (b * (0.8 + 0.4 * torch.rand(len(b), 1, 1, 1))).clamp(0, 1)
    return (b - mean) / std


def features(key, x, cache):
    """بصمة (متجه) لكل صورة من نموذج مجمّد بلا تدريب."""
    if cache is not None and cache.exists():
        return np.load(cache)["x"]
    import torch
    from transformers import AutoModel
    mean, std = _norm(NAMES[key])
    model = AutoModel.from_pretrained(NAMES[key]).eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(x), 32):
            out.append(model(pixel_values=prep(x[i:i + 32], mean, std)).pooler_output.flatten(1).numpy())
    f = np.vstack(out)
    f = f / np.linalg.norm(f, axis=1, keepdims=True)      # نفس تطبيع بصمات CLIP
    if cache is not None:
        np.savez(cache, x=f)
    return f


def fit_head(x_tr, y_tr):
    """نفس طريقة train_drawing: نختار C على 20٪ من التدريب (وليس من test)."""
    idx = np.random.RandomState(0).permutation(len(y_tr))
    cut = int(0.8 * len(idx))
    a, b = idx[:cut], idx[cut:]
    best_c, best_f = None, -1
    for c in [0.1, 1, 10, 100]:
        m = LogisticRegression(C=c, max_iter=2000).fit(x_tr[a], y_tr[a])
        f = f1_score(y_tr[b], m.predict(x_tr[b]), average="macro")
        if f > best_f:
            best_c, best_f = c, f
    return LogisticRegression(C=best_c, max_iter=2000).fit(x_tr, y_tr), best_c


def finetune_mobilenet(x_tr, y_tr, x_te):
    """ضبط MobileNetV2 كاملاً على صور التدريب. نختار أفضل جولة على 20٪ من التدريب، لا على test."""
    import torch
    import torch.nn.functional as F
    from transformers import AutoModelForImageClassification
    torch.manual_seed(0)
    name = NAMES["mobilenet"]
    mean, std = _norm(name)
    model = AutoModelForImageClassification.from_pretrained(name, num_labels=2, ignore_mismatched_sizes=True)
    y = np.array([Y2I[v] for v in y_tr])
    idx = np.random.RandomState(0).permutation(len(y))
    cut = int(0.8 * len(idx))
    tr_i, va_i = idx[:cut], idx[cut:]
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4, weight_decay=1e-4)

    def predict(x):
        model.eval()
        outs = []
        with torch.no_grad():
            for i in range(0, len(x), 64):
                outs.append(F.softmax(model(pixel_values=prep(x[i:i + 64], mean, std)).logits, dim=1).numpy())
        return np.vstack(outs)

    best_f, best_state = -1, None
    for ep in range(EPOCHS):
        model.train()
        perm = np.random.RandomState(ep).permutation(tr_i)
        t0 = time.time()
        for i in range(0, len(perm), 16):
            bi = perm[i:i + 16]
            loss = F.cross_entropy(model(pixel_values=prep(x_tr[bi], mean, std, train=True)).logits,
                                   torch.tensor(y[bi]))
            opt.zero_grad()
            loss.backward()
            opt.step()
        f = f1_score(y[va_i], predict(x_tr[va_i]).argmax(1), average="macro")
        print(f"  جولة {ep + 1}/{EPOCHS}: macro-F1 على التحقق = {f:.3f}  ({time.time() - t0:.0f} ث)", flush=True)
        if f > best_f:
            best_f, best_state = f, copy.deepcopy(model.state_dict())
    model.load_state_dict(best_state)
    p = predict(x_te)
    return np.array(["سعادة", "حزن"])[p.argmax(1)]


def mcnemar(y, pred_a, pred_b):
    """هل الفرق بين طريقتين حقيقي أم صدفة؟ نقارن الحالات التي اختلفتا فيها فقط (اختبار McNemar الدقيق)."""
    a_ok, b_ok = pred_a == y, pred_b == y
    only_a, only_b = int((a_ok & ~b_ok).sum()), int((~a_ok & b_ok).sum())
    n = only_a + only_b
    p = binomtest(min(only_a, only_b), n, 0.5).pvalue if n else 1.0
    return only_a, only_b, float(p)


def summarize(results, y, ours="CLIP + انحدار لوجستي (طريقتنا)"):
    print("\n" + "=" * 78)
    print(f"{'الطريقة':<34}{'الدقة':>8}{'فاصل 95٪':>17}{'macro-F1':>10}{'الزمن':>8}")
    rows = {}
    for name, (pred, secs) in results.items():
        k = int((pred == y).sum())
        lo, hi = wilson(k, len(y))
        f1 = f1_score(y, pred, average="macro", labels=LABELS)
        flo, fhi = bootstrap_f1(y, pred, n_boot=1000)
        print(f"{name:<34}{k / len(y):>8.3f}{f'[{lo:.3f}–{hi:.3f}]':>17}{f1:>10.3f}{secs:>7.0f}ث")
        rows[name] = {"accuracy": k / len(y), "accuracy_ci95": [lo, hi], "macro_f1": f1,
                      "macro_f1_ci95": [flo, fhi], "seconds": secs}
    if ours in results:
        print("\nهل الفرق عن طريقتنا حقيقي؟ (McNemar، الدلالة عند p < 0.05)")
        for name, (pred, _) in results.items():
            if name == ours:
                continue
            a, b, p = mcnemar(y, results[ours][0], pred)
            print(f"- {name}: طريقتنا وحدها صحيحة في {a}، والأخرى وحدها صحيحة في {b}، p = {p:.4f}"
                  + ("  (فرق حقيقي)" if p < 0.05 else "  (لا يمكن الجزم بوجود فرق)"))
            rows[name]["mcnemar_vs_ours"] = {"only_ours": a, "only_other": b, "p": p}
    return rows


def main():
    from backend.config import MODELS
    random.seed(0)
    tr_files, y_tr = collect("train", PER_CLASS)          # نفس العينة العشوائية في train_drawing
    te_files, y_te = collect("test")
    if SMOKE:                                             # تجربة صغيرة للتأكد من سلامة الكود فقط
        pick = lambda y, k: np.concatenate([np.where(y == c)[0][:k] for c in LABELS])
        i_tr, i_te = pick(y_tr, 16), pick(y_te, 24)
        tr_files, y_tr = [tr_files[i] for i in i_tr], y_tr[i_tr]
        te_files, y_te = [te_files[i] for i in i_te], y_te[i_te]
    print(f"صور التدريب: {len(y_tr)} | صور الاختبار: {len(y_te)} | وضع التجربة السريعة: {SMOKE}")
    results = {}

    if not SMOKE:                                         # CLIP: نستعمل البصمات المحفوظة من train_drawing
        import joblib
        from backend.agents import drawing
        emb_te, emb_tr = np.load(MODELS / "emb_test.npz")["x"], np.load(MODELS / "emb_train.npz")["x"]
        assert len(emb_te) == len(y_te) and len(emb_tr) == len(y_tr), "عدد الصور لا يطابق البصمات المحفوظة"
        head = joblib.load(MODELS / "drawing_head.joblib")
        ok = (head.predict(emb_tr) == y_tr).mean()
        print(f"فحص تطابق صور التدريب مع البصمات المحفوظة: {ok:.3f} (يجب أن يكون مرتفعاً)")
        t0 = time.time()
        zs = drawing._zero_shot(emb_te, ["a happy drawing by a child", "a sad drawing by a child"])
        results["CLIP بلا تدريب"] = (np.array(["سعادة", "حزن"])[zs.argmax(1)], time.time() - t0)
        results["CLIP + انحدار لوجستي (طريقتنا)"] = (head.predict(emb_te), 0.0)
        drawing._cache.clear()
        gc.collect()

    print("\nتحميل الصور وتصغيرها…", flush=True)
    x_tr, x_te = load_uint8(tr_files), load_uint8(te_files)

    for key, label in (("resnet", "ResNet50 مجمّد + رأس"), ("mobilenet", "MobileNetV2 مجمّد + رأس")):
        t0 = time.time()
        print(f"\n{label}: استخراج البصمات…", flush=True)
        c_tr = None if SMOKE else MODELS / f"cmp_{key}_train.npz"
        c_te = None if SMOKE else MODELS / f"cmp_{key}_test.npz"
        f_tr, f_te = features(key, x_tr, c_tr), features(key, x_te, c_te)
        head, c = fit_head(f_tr, y_tr)
        print(f"  C المختار = {c}")
        results[label] = (head.predict(f_te), time.time() - t0)

    print("\nMobileNetV2 مضبوط بالكامل (طريقة PandaSays)…", flush=True)
    t0 = time.time()
    results["MobileNetV2 مضبوط (PandaSays)"] = (finetune_mobilenet(x_tr, y_tr, x_te), time.time() - t0)

    rows = summarize(results, y_te)
    if not SMOKE:
        (MODELS / "drawing_comparison.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\nحُفظت النتائج في:", MODELS / "drawing_comparison.json")


if __name__ == "__main__":
    main()
