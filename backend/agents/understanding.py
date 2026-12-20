"""وكيل الفهم: يقترح مشاعر الطفل (سعادة/حزن) من كلامه. اقتراح فقط، والبالغ يؤكد.
النموذج: multilingual-E5-small يحوّل الجملة إلى بصمة معنى، ثم LogisticRegression يصنّفها."""
import re
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from backend.config import SPLITS, MODELS, EMOTIONS

E5_NAME = "intfloat/multilingual-e5-small"
MODEL_FILE = MODELS / "understanding_e5.joblib"
_enc = {}

# قوائم الكلمات لم تعد تدخل في القرار؛ نبقيها فقط لسكربت المقارنة
SAD_WORDS = ["حزين", "حزينة", "أبكي", "بكيت", "زعلان", "زعلانة", "وحيد", "وحيدة", "ضاعت", "ضاع",
             "أفتقد", "أفتقده", "أفتقدها", "تمزقت", "تمزق", "انكسرت", "انكسر", "خسرنا", "خسرت",
             "سافر", "سافرت", "غاب", "غابت", "انتهى", "انتهت", "لم", "لن"]
HAPPY_WORDS = ["سعيد", "سعيدة", "مبسوط", "مبسوطة", "فرحان", "فرحانة", "أحب", "أحببت", "لعب", "لعبنا",
               "ألعب", "ضحكنا", "هدفاً", "هدف", "الملاهي", "جائزة", "فزت", "فزنا", "هدية", "أول"]


def _load_data(names):
    frames = [pd.read_json(SPLITS / f"{n}.jsonl", lines=True) for n in names]
    df = pd.concat(frames)
    return df[df["emotion"].isin(EMOTIONS)]


def _has(text, words):
    tokens = re.findall(r"\w+", text)
    return any(w in tokens for w in words)


def embed(texts):
    """يحوّل الجمل إلى بصمات معنى (متوسط تمثيلات الكلمات ثم تطبيع)."""
    import torch
    from transformers import AutoModel, AutoTokenizer
    if "m" not in _enc:                       # يتحمّل مرة واحدة فقط
        _enc["t"] = AutoTokenizer.from_pretrained(E5_NAME)
        _enc["m"] = AutoModel.from_pretrained(E5_NAME).eval()
    tok, mdl = _enc["t"], _enc["m"]
    out = []
    for i in range(0, len(texts), 16):
        batch = ["query: " + t for t in texts[i:i + 16]]     # E5 يتوقع هذه البادئة
        enc = tok(batch, padding=True, truncation=True, max_length=64, return_tensors="pt")
        with torch.no_grad():
            h = mdl(**enc).last_hidden_state
        m = enc["attention_mask"].unsqueeze(-1)
        out.append(torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=-1).numpy())
    return np.vstack(out)


def train(names=("train",)):
    """يدرّب المصنِّف على بصمات E5 ويحفظه."""
    df = _load_data(names)
    clf = LogisticRegression(max_iter=2000, C=10).fit(embed(df["child_text"].tolist()), df["emotion"])
    joblib.dump(clf, MODEL_FILE)
    return clf


def _model():
    return joblib.load(MODEL_FILE) if MODEL_FILE.exists() else train(("train", "val"))


def suggest_emotion(text):
    """يرجع (المشاعر المقترحة، الثقة). الثقة المنخفضة تعني أن البالغ يراجع بعناية."""
    clf = _model()
    probs = clf.predict_proba(embed([text]))[0]
    i = int(probs.argmax())
    return clf.classes_[i], float(probs[i])


def extract_cause(text):
    """السبب = كلام الطفل نفسه مختصراً؛ لا نخترع سبباً. البالغ يعدّله ويؤكده."""
    text = re.sub(r"^(أنا\s+)?(سعيد|سعيدة|حزين|حزينة|مبسوط|مبسوطة)\s+(لأن|بسبب)\s+", "", text.strip())
    return text.rstrip(".،!؟ ")