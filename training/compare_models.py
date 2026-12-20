"""يقارن نماذج فهم المشاعر بتحقق متقاطع (cross-validation) على train+val. test لا يُلمس."""
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import RepeatedStratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from backend.config import MODELS
from backend.agents import understanding as u

df = u._load_data(["train", "val"]).reset_index(drop=True)
texts, y = df["child_text"].tolist(), df["emotion"].to_numpy()
cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=0)   # 25 تقسيماً لرقم أوثق
results = []


def report(name, scores):
    results.append({"النموذج": name, "macro-F1 (المتوسط)": round(scores.mean(), 3), "الانحراف": round(scores.std(), 3)})
    print(f"{name}: {scores.mean():.3f} ± {scores.std():.3f}")


# 1) خط الأساس: TF-IDF + LogReg
tfidf = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5)), LogisticRegression(max_iter=1000, C=5))
report("TF-IDF + LogReg", cross_val_score(tfidf, texts, y, cv=cv, scoring="f1_macro"))

# 2) الوكيل الحالي: كلمات صريحة أولاً ثم TF-IDF
scores = []
for tr, te in cv.split(texts, y):
    model = clone(tfidf).fit([texts[i] for i in tr], y[tr])
    pred = []
    for i in te:
        sad, happy = u._has(texts[i], u.SAD_WORDS), u._has(texts[i], u.HAPPY_WORDS)
        pred.append("حزن" if sad and not happy else "سعادة" if happy and not sad else model.predict([texts[i]])[0])
    scores.append(f1_score(y[te], pred, average="macro"))
report("الوكيل الحالي (كلمات + TF-IDF)", np.array(scores))


# 3) نماذج BERT: بصمة الجملة (متوسط الكلمات) ثم LogReg
def embed(model_name, prefix=""):
    import torch
    from transformers import AutoModel, AutoTokenizer
    tok, mdl = AutoTokenizer.from_pretrained(model_name), AutoModel.from_pretrained(model_name).eval()
    out = []
    for i in range(0, len(texts), 16):
        enc = tok([prefix + t for t in texts[i:i + 16]], padding=True, truncation=True, max_length=64, return_tensors="pt")
        with torch.no_grad():
            h = mdl(**enc).last_hidden_state
        m = enc["attention_mask"].unsqueeze(-1)
        out.append(torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=-1).numpy())
    return np.vstack(out)


BERTS = {
    "AraBERT (aubmindlab/bert-base-arabertv02) + LogReg": ("aubmindlab/bert-base-arabertv02", ""),
    "MARBERT (UBC-NLP/MARBERT) + LogReg": ("UBC-NLP/MARBERT", ""),
    "multilingual-E5-small + LogReg": ("intfloat/multilingual-e5-small", "query: "),
}
for name, (hf_name, prefix) in BERTS.items():
    cache = MODELS / ("emb_cmp_" + hf_name.split("/")[-1] + ".npy")
    try:
        X = np.load(cache) if cache.exists() else embed(hf_name, prefix)
        np.save(cache, X)
        report(name, cross_val_score(LogisticRegression(max_iter=2000, C=10), X, y, cv=cv, scoring="f1_macro"))
    except Exception as e:
        print(f"تعذّر {name}: {type(e).__name__}: {str(e)[:120]}")

# 4) كلمات صريحة + AraBERT (بدل TF-IDF في الاحتياطي)
ara_cache = MODELS / "emb_cmp_bert-base-arabertv02.npy"
if ara_cache.exists():
    X = np.load(ara_cache)
    scores = []
    for tr, te in cv.split(texts, y):
        clf = LogisticRegression(max_iter=2000, C=10).fit(X[tr], y[tr])
        pred = []
        for i in te:
            sad, happy = u._has(texts[i], u.SAD_WORDS), u._has(texts[i], u.HAPPY_WORDS)
            pred.append("حزن" if sad and not happy else "سعادة" if happy and not sad else clf.predict(X[i:i + 1])[0])
        scores.append(f1_score(y[te], pred, average="macro"))
    report("كلمات + AraBERT", np.array(scores))

table = pd.DataFrame(results).sort_values("macro-F1 (المتوسط)", ascending=False)
print("\n", table.to_string(index=False))
table.to_csv(MODELS / "compare_results.csv", index=False, encoding="utf-8-sig")
print("\nحُفظت النتائج في models/compare_results.csv")