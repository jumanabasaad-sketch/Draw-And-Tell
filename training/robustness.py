"""متانة رأس الرسمة: هل تبقى الدقة إذا صوّر الأهل الرسمة بالجوال أو تغيّرت الإضاءة؟
نأخذ 600 صورة اختبار (300 من كل فئة، عيّنة ثابتة)، نطبّق على كل صورة تحويلاً واقعياً، ونقيس الدقة بنفس الرأس،
ونختبر الفرق عن الصور الأصلية بـMcNemar (مزدوج: نفس الصور). لا تدريب جديد.
يحتاج تشغيل CLIP نحو 600 × 11 مرة: قد يأخذ 10–20 دقيقة على المعالج. أغلقي PyCharm والمتصفح أولاً (الذاكرة).
التشغيل:  python -m training.robustness [--smoke]        الناتج: models/robustness.json"""
import io
import json
import random
import sys
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from scipy.stats import binomtest
from sklearn.metrics import f1_score
from evaluate_report import wilson

N_PER_CLASS = 300
SMOKE = "--smoke" in sys.argv


def _noise(img, sigma, seed=0):
    a = np.asarray(img).astype(np.float32)
    a += np.random.RandomState(seed).randn(*a.shape) * sigma
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _jpeg(img, q):
    b = io.BytesIO()
    img.save(b, "JPEG", quality=q)
    return Image.open(io.BytesIO(b.getvalue())).convert("RGB")


def _crop(img, frac=0.8):
    w, h = img.size
    dx, dy = int(w * (1 - frac) / 2), int(h * (1 - frac) / 2)
    return img.crop((dx, dy, w - dx, h - dy)).resize((w, h))


def _phone_photo(img):
    """تقليد تصوير ورقة بالجوال: ميل لوني دافئ، إضاءة أخفض مع تظليل أطراف، ضجيج، ضغط JPEG، ميل بسيط."""
    a = np.asarray(img).astype(np.float32) * np.array([1.0, 0.95, 0.85]) * 0.85
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    a *= (1 - 0.25 * np.clip(r - 0.4, 0, 1))[..., None]
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).rotate(3, fillcolor=(235, 230, 215))
    return _jpeg(_noise(out, 6), 50)


TRANSFORMS = {
    "الأصل (بلا تحويل)": lambda im: im,
    "قلب أفقي": ImageOps.mirror,
    "إضاءة أخفض (×0.6)": lambda im: ImageEnhance.Brightness(im).enhance(0.6),
    "إضاءة أعلى (×1.4)": lambda im: ImageEnhance.Brightness(im).enhance(1.4),
    "تباين أقل (×0.6)": lambda im: ImageEnhance.Contrast(im).enhance(0.6),
    "ضجيج (σ=12)": lambda im: _noise(im, 12),
    "ضغط JPEG (جودة 20)": lambda im: _jpeg(im, 20),
    "ضبابية": lambda im: im.filter(ImageFilter.GaussianBlur(2)),
    "دوران 10°": lambda im: im.rotate(10, fillcolor=(255, 255, 255)),
    "قص 80٪ من الوسط": _crop,
    "تدرّج رمادي": lambda im: ImageOps.grayscale(im).convert("RGB"),
    "تصوير جوال (محاكاة مركّبة)": _phone_photo,
}


def evaluate(y, preds):
    clean = preds["الأصل (بلا تحويل)"]
    out = {}
    for name, p in preds.items():
        k = int((p == y).sum())
        lo, hi = wilson(k, len(y))
        row = {"accuracy": k / len(y), "ci95": [lo, hi], "macro_f1": float(f1_score(y, p, average="macro"))}
        if name != "الأصل (بلا تحويل)":
            a_ok, b_ok = clean == y, p == y
            only_clean, only_t = int((a_ok & ~b_ok).sum()), int((~a_ok & b_ok).sum())
            n = only_clean + only_t
            row["mcnemar_vs_clean"] = {"only_clean": only_clean, "only_transformed": only_t,
                                       "p": float(binomtest(min(only_clean, only_t), n, 0.5).pvalue) if n else 1.0}
        out[name] = row
    return out


def main():
    import joblib
    from backend.config import MODELS
    from backend.agents import drawing
    from training.compare_drawing import collect
    random.seed(0)
    files, y = collect("test")
    rng = np.random.RandomState(0)
    n = 12 if SMOKE else N_PER_CLASS
    idx = np.concatenate([rng.choice(np.where(y == c)[0], n, replace=False) for c in ["سعادة", "حزن"]])
    files, y = [files[i] for i in idx], y[idx]
    head = joblib.load(MODELS / "drawing_head.joblib")
    preds = {}
    for name, tf in TRANSFORMS.items():
        embs = []
        for i in range(0, len(files), 16):
            batch = [tf(Image.open(f).convert("RGB").resize((256, 256))) for f in files[i:i + 16]]
            embs.append(drawing.embed_images(batch))
        preds[name] = head.predict(np.vstack(embs))
        print(f"  {name}: دقة {(preds[name] == y).mean():.3f}", flush=True)
    res = evaluate(y, preds)
    print(f"\n{'التحويل':<30}{'الدقة':>8}{'فاصل 95٪':>17}{'p (McNemar)':>14}")
    for name, r in res.items():
        p = r.get("mcnemar_vs_clean", {}).get("p")
        print(f"{name:<30}{r['accuracy']:>8.3f}{f'[{r['ci95'][0]:.3f}–{r['ci95'][1]:.3f}]':>17}{'' if p is None else f'{p:.3f}':>14}")
    worst = min((k for k in res if k != "الأصل (بلا تحويل)"), key=lambda k: res[k]["accuracy"])
    print(f"\nأضعف تحويل: {worst} (دقة {res[worst]['accuracy']:.3f} مقابل {res['الأصل (بلا تحويل)']['accuracy']:.3f} للأصل).")
    if not SMOKE:
        (MODELS / "robustness.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("حُفظت النتائج في models/robustness.json")


if __name__ == "__main__":
    main()
