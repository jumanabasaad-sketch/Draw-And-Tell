"""وكيل الرسمة: CLIP يقترح مشاعر الرسمة وعناصرها. اقتراح فقط، والبالغ يؤكد."""
import joblib
import numpy as np
import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor
from backend.config import MODELS, ELEMENTS
from backend.agents import explain

CLIP_NAME = "openai/clip-vit-base-patch32"
HEAD_FILE = MODELS / "drawing_head.joblib"   # يُنشأ بعد التدريب
_cache = {}


def _clip():
    if "model" not in _cache:
        _cache["model"] = CLIPModel.from_pretrained(CLIP_NAME).eval()
        _cache["proc"] = CLIPProcessor.from_pretrained(CLIP_NAME)
    return _cache["model"], _cache["proc"]


def embed_images(images):
    """يحوّل صوراً إلى متجهات أرقام (بصمة لكل صورة)."""
    model, proc = _clip()
    with torch.no_grad():
        feats = model.get_image_features(**proc(images=images, return_tensors="pt"))
    feats = feats / feats.norm(dim=-1, keepdim=True)
    return feats.numpy()


def _zero_shot(emb, texts):
    """يقارن بصمة الصورة بنصوص ويرجع احتمال كل نص."""
    model, proc = _clip()
    with torch.no_grad():
        t = model.get_text_features(**proc(text=texts, return_tensors="pt", padding=True))
    t = (t / t.norm(dim=-1, keepdim=True)).numpy()
    logits = 100 * emb @ t.T
    e = np.exp(logits - logits.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)


def analyze(image_path):
    """يرجع اقتراحات: المشاعر + الثقة + العناصر. لا شيء منها نهائي."""
    image = Image.open(image_path).convert("RGB")
    emb = embed_images([image])
    if HEAD_FILE.exists():                       # الرأس المدرَّب على صور KIDO
        head = joblib.load(HEAD_FILE)
        probs = head.predict_proba(emb)[0]
        i = int(probs.argmax())
        emotion, conf = head.classes_[i], float(probs[i])
    else:                                        # بديل مؤقت قبل التدريب
        probs = _zero_shot(emb, ["a happy drawing by a child", "a sad drawing by a child"])[0]
        emotion, conf = ("سعادة", "حزن")[int(probs.argmax())], float(probs.max())
    names = list(ELEMENTS)
    ep = _zero_shot(emb, [f"a drawing of {ELEMENTS[n]}" for n in names])[0]
    top = [names[j] for j in np.argsort(-ep)[:3] if ep[j] > 0.2]
    return {"emotion": emotion, "confidence": conf, "elements": top, "explanation": explain.explain(emb, image_path),
            "probs": {c: float(q) for c, q in zip(list(head.classes_) if HEAD_FILE.exists() else ["سعادة", "حزن"], probs)}}