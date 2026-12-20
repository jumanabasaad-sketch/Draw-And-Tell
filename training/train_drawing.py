"""يدرّب رأساً صغيراً فوق CLIP على صور KIDO، ثم يقيسه على test مرة واحدة."""
import random
import joblib
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, classification_report
from tqdm import tqdm
from backend.config import KIDO_DIR, MODELS, KIDO_LABELS
from backend.agents.drawing import embed_images, HEAD_FILE

PER_CLASS = 600          # عدد صور التدريب من كل شعور (لتسريع التدريب على المعالج)
random.seed(0)


def collect(split, limit=None):
    files, labels = [], []
    for cls, ar in KIDO_LABELS.items():
        folder = next(p for p in (KIDO_DIR / split).iterdir() if p.name.lower() == cls)
        imgs = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
        if limit:
            imgs = random.sample(imgs, min(limit, len(imgs)))
        files += imgs
        labels += [ar] * len(imgs)
    return files, labels


def embed_all(files, cache_name):
    cache = MODELS / cache_name
    if cache.exists():
        return np.load(cache)["x"]
    out = []
    for i in tqdm(range(0, len(files), 32), desc=cache_name):
        batch = [Image.open(f).convert("RGB") for f in files[i:i + 32]]
        out.append(embed_images(batch))
    x = np.vstack(out)
    np.savez(cache, x=x)
    return x


tr_files, y_tr = collect("train", PER_CLASS)
te_files, y_te = collect("test")
x_tr = embed_all(tr_files, "emb_train.npz")
x_te = embed_all(te_files, "emb_test.npz")

# نختار قوة التنظيم C على جزء من التدريب (وليس من test)
idx = np.random.RandomState(0).permutation(len(y_tr))
cut = int(0.8 * len(idx))
a, b = idx[:cut], idx[cut:]
y_tr = np.array(y_tr)
best_c, best_f = None, -1
for c in [0.1, 1, 10, 100]:
    m = LogisticRegression(C=c, max_iter=2000).fit(x_tr[a], y_tr[a])
    f = f1_score(y_tr[b], m.predict(x_tr[b]), average="macro")
    print(f"C={c}: macro-F1 على التحقق = {f:.3f}")
    if f > best_f:
        best_c, best_f = c, f

final = LogisticRegression(C=best_c, max_iter=2000).fit(x_tr, y_tr)
pred = final.predict(x_te)
print(f"\nأفضل C = {best_c}")
print("macro-F1 على test:", round(f1_score(y_te, pred, average="macro"), 4), "(CLIP بلا تدريب: 0.6375)")
print(classification_report(y_te, pred))
joblib.dump(final, HEAD_FILE)
print("تم الحفظ:", HEAD_FILE)