"""إحصاءات KIDO للورقة: عدد الصور لكل فئة في كل split + أبعاد الصور. شغّلي: python -m training.dataset_stats"""
import json, collections
from PIL import Image
from backend.config import KIDO_DIR
out, sizes = {}, collections.Counter()
for split in sorted(p for p in KIDO_DIR.iterdir() if p.is_dir()):
    out[split.name] = {}
    for cls in sorted(p for p in split.iterdir() if p.is_dir()):
        imgs = [f for f in cls.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")]
        out[split.name][cls.name] = len(imgs)
        for f in imgs[:50]:
            sizes[Image.open(f).size] += 1
for s, c in out.items(): print(s, c, "المجموع", sum(c.values()))
print("أكثر الأبعاد شيوعاً (من عينة):", sizes.most_common(3))
(KIDO_DIR.parent / "kido_stats.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
