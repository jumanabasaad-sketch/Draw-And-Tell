"""يصدّر حزمة صغيرة تسمح بإعادة إنتاج نتائج الرسمة الرئيسية بدون صور KIDO (بصمات CLIP والتسميات ونتائج zero-shot فقط).
تُرفع models/repro_bundle.npz إلى GitHub (حجمها نحو 6MB). لا تحوي صوراً ولا بيانات أطفال.
التشغيل (على جهازكِ مرة واحدة):  python -m training.export_repro_bundle"""
import random
import numpy as np
from backend import config
from backend.agents import drawing
from training.compare_drawing import collect, PER_CLASS

if __name__ == "__main__":
    random.seed(0)
    _, y_tr = collect("train", PER_CLASS)
    _, y_te = collect("test")
    e_tr, e_te = np.load(config.MODELS / "emb_train.npz")["x"], np.load(config.MODELS / "emb_test.npz")["x"]
    assert len(e_tr) == len(y_tr) and len(e_te) == len(y_te)
    zs = drawing._zero_shot(e_te, ["a happy drawing by a child", "a sad drawing by a child"])
    zs_pred = np.array(["سعادة", "حزن"])[zs.argmax(1)]
    out = config.MODELS / "repro_bundle.npz"
    np.savez_compressed(out, emb_train=e_tr.astype("float32"), y_train=y_tr, emb_test=e_te.astype("float32"), y_test=y_te, zs_pred_test=zs_pred)
    print(f"{out}  ({out.stat().st_size / 1e6:.1f}MB)  train={len(y_tr)} test={len(y_te)}")
