"""أي «مفاهيم» يراها CLIP في الرسمة تفرّق فعلاً بين السعيدة والحزينة؟
لا نختار المفاهيم بحدسنا: نقيس تشابه كل مفهوم مع بصمات صور التدريب (emb_train.npz)، ونحسب حجم الفرق |d| بين الفئتين،
ثم نتحقق على صور الاختبار (emb_test.npz) أن الفرق بالاتجاه نفسه. نستعمل في الشرح فقط المفاهيم التي صمدت في الفحصين.
التشغيل (أوقفي الخادم قبلها):   python -m training.concept_stats
النتيجة: models/concept_stats.json"""
import json
import random
import numpy as np
from sklearn.metrics import roc_auc_score
from training.compare_drawing import collect

# (نص إنجليزي يفهمه CLIP، عبارة عربية للشرح)
CONCEPTS = {
    "a smiling face": "وجوه مبتسمة", "a crying face with tears": "وجه يبكي أو دموع",
    "a bright sun": "شمس", "rain and dark clouds": "مطر أو غيوم داكنة",
    "colorful flowers": "زهور ملوّنة", "a rainbow": "قوس قزح",
    "children playing together": "أطفال يلعبون معاً", "a lonely person alone": "شخص وحده",
    "a red heart": "قلب", "a broken heart": "قلب مكسور",
    "a green tree": "شجرة", "a house": "منزل",
    "bright colorful picture": "ألوان زاهية", "dark gloomy picture": "ألوان قاتمة",
    "a sad drawing": "طابع حزين عام", "a happy drawing": "طابع سعيد عام",
}


def main():
    from backend.config import MODELS
    from backend.agents import drawing
    random.seed(0)
    _, y_tr = collect("train", 600)
    _, y_te = collect("test")
    e_tr, e_te = np.load(MODELS / "emb_train.npz")["x"], np.load(MODELS / "emb_test.npz")["x"]
    assert len(e_tr) == len(y_tr) and len(e_te) == len(y_te), "عدد الصور لا يطابق البصمات المحفوظة"
    import torch
    model, proc = drawing._clip()
    texts = list(CONCEPTS)
    with torch.no_grad():
        t = model.get_text_features(**proc(text=[f"a drawing of {c}" if not c.startswith("a drawing") else c for c in texts],
                                           return_tensors="pt", padding=True))
    t = (t / t.norm(dim=-1, keepdim=True)).numpy()
    s_tr, s_te = 100 * e_tr @ t.T, 100 * e_te @ t.T       # تشابه كل صورة مع كل مفهوم
    out, keep = {}, 0
    print(f"{'المفهوم':<28}{'|d| تدريب':>10}{'|d| اختبار':>11}{'AUC اختبار':>12}  يميل إلى")
    for j, c in enumerate(texts):
        def d(s, y):
            a, b = s[y == "سعادة", j], s[y == "حزن", j]
            return float((a.mean() - b.mean()) / (np.sqrt((a.var() + b.var()) / 2) or 1))
        d_tr, d_te = d(s_tr, y_tr), d(s_te, y_te)
        auc = float(roc_auc_score(y_te == "سعادة", s_te[:, j]))
        ok = abs(d_tr) >= 0.3 and abs(d_te) >= 0.2 and np.sign(d_tr) == np.sign(d_te)
        keep += ok
        out[c] = {"arabic": CONCEPTS[c], "d_train": d_tr, "d_test": d_te, "auc_test": auc, "use": bool(ok),
                  "leans": "سعادة" if d_tr > 0 else "حزن",
                  "mean": {"سعادة": float(s_tr[y_tr == "سعادة", j].mean()), "حزن": float(s_tr[y_tr == "حزن", j].mean())},
                  "std": float(s_tr[:, j].std())}
        print(f"{c:<28}{abs(d_tr):>10.2f}{abs(d_te):>11.2f}{auc:>12.3f}  {out[c]['leans']}" + ("  ← مفيد" if ok else ""))
    out = {"concepts": out, "text_vectors": t.tolist()}
    (MODELS / "concept_stats.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"\nصمد {keep} من {len(texts)} مفهوماً في فحصَي التدريب والاختبار. حُفظت النتائج في:", MODELS / "concept_stats.json")


if __name__ == "__main__":
    main()
