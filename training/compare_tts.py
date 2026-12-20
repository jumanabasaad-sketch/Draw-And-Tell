"""مقارنة أصوات القراءة بتقييم بشري أعمى (MOS): كل مستمعة تقيّم ملفات بأسماء عشوائية دون أن تعرف أي صوت هو.
الخطوات:
  1) python -m training.compare_tts --make     ينتج data/tts_test/blind/*.mp3 + key.json (سري) + ratings_template.csv
  2) توزَّع مجلد blind وratings_template.csv على 3 مستمعات عربيات على الأقل؛ كل واحدة تنسخ القالب باسمها
     (ratings_اسم.csv) وتملأ عمودي naturalness وclarity (1–5) وتعيده إليكِ إلى data/tts_test/ratings/
  3) python -m training.compare_tts --score    يحسب MOS لكل صوت وفاصل ثقة bootstrap واختبار Wilcoxon مقابل صوتنا
الأصوات المرشّحة (edge-tts): الحالي ar-SA-HamedNeural، وar-SA-ZariyahNeural، وar-EG-ShakirNeural، وar-AE-HamdanNeural
(تُتجاهل الأصوات غير المتاحة). الجمل هي مشاهد من قصتنا نفسها."""
import asyncio
import csv
import glob
import json
import random
import sys
from collections import defaultdict
import numpy as np
from scipy.stats import wilcoxon
from backend.config import MODELS, ROOT

OURS = "ar-SA-HamedNeural"
CANDIDATES = [OURS, "ar-SA-ZariyahNeural", "ar-EG-ShakirNeural", "ar-AE-HamdanNeural"]
SENTENCES = [
    "كان الجو لطيفاً في الحديقة، وجلس سامي على مقعدٍ خشبي ومعه ورقة رسمه.",
    "نظرت أمه إلى سامي بحنان، ثم اقتربت وجلست إلى جانبه.",
    "لم تسأله أسئلة كثيرة، بل قالت: «أنا هنا، وأحب أن أسمعك».",
    "تنفّس سامي بعمق، ثم قال بصوتٍ خافت: «لعبتي انكسرت».",
    "فهمت أمه أن سامي يشعر بالحزن، وهذا شعور يمرّ على كل الناس، ويخفّ حين نحكي عنه.",
    "رفع سامي عينيه أخيراً، وقال: «شكراً»، وكان في صوته دفءٌ جديد.",
]
DIR = ROOT / "data" / "tts_test"


async def _synth(voice, text, path, rate="-10%"):
    import edge_tts
    data = b""
    async for ch in edge_tts.Communicate(text, voice, rate=rate).stream():
        if ch["type"] == "audio":
            data += ch["data"]
    path.write_bytes(data)


async def _available():
    import edge_tts
    have = {v["ShortName"] for v in await edge_tts.list_voices()}
    return [v for v in CANDIDATES if v in have]


def make():
    voices = asyncio.run(_available())
    print("الأصوات المتاحة:", voices)
    (DIR / "blind").mkdir(parents=True, exist_ok=True)
    (DIR / "ratings").mkdir(exist_ok=True)
    items = [(v, i) for v in voices for i in range(len(SENTENCES))]
    random.Random(0).shuffle(items)
    key = {}
    for n, (v, i) in enumerate(items, 1):
        fid = f"clip_{n:03d}"
        asyncio.run(_synth(v, SENTENCES[i], DIR / "blind" / f"{fid}.mp3"))
        key[fid] = {"voice": v, "sentence": i}
        print("  ", fid, flush=True)
    (DIR / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(DIR / "ratings_template.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file_id", "naturalness", "clarity"])
        for fid in sorted(key):
            w.writerow([fid, "", ""])
    print(f"\nجاهز: {len(key)} مقطعاً في {DIR / 'blind'}. لا تُرِي key.json لأي مستمعة.")


def bootstrap_ci(x, n=2000, seed=0):
    rng = np.random.RandomState(seed)
    m = [np.mean(rng.choice(x, len(x))) for _ in range(n)]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def score(ratings_dir=None, key_path=None):
    key = json.loads((key_path or DIR / "key.json").read_text(encoding="utf-8"))
    rows = defaultdict(lambda: defaultdict(dict))        # [metric][voice][(rater, sentence)] = rating
    raters = set()
    for f in sorted(glob.glob(str((ratings_dir or DIR / "ratings") / "ratings_*.csv"))):
        rater = f.rsplit("ratings_", 1)[1][:-4]
        with open(f, encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if r["file_id"] in key:
                    for m in ("naturalness", "clarity"):
                        if r[m].strip():
                            k = key[r["file_id"]]
                            rows[m][k["voice"]][(rater, k["sentence"])] = float(r[m])
                            raters.add(rater)
    if not raters:
        raise SystemExit("لا توجد ملفات تقييم في data/tts_test/ratings")
    out = {"raters": sorted(raters)}
    for m in ("naturalness", "clarity"):
        print(f"\n== {m} (MOS من 5) | عدد المستمعات: {len(raters)} ==")
        out[m] = {}
        for v, d in rows[m].items():
            x = np.array(list(d.values()))
            lo, hi = bootstrap_ci(x)
            row = {"mos": float(x.mean()), "ci95": [lo, hi], "n": int(len(x))}
            if v != OURS and OURS in rows[m]:
                common = sorted(set(d) & set(rows[m][OURS]))
                a = np.array([rows[m][OURS][c] for c in common])
                b = np.array([d[c] for c in common])
                row["wilcoxon_p_vs_ours"] = float(wilcoxon(a, b).pvalue) if len(common) >= 6 and np.any(a != b) else None
                row["mean_diff_ours_minus_other"] = float((a - b).mean())
            out[m][v] = row
            p = row.get("wilcoxon_p_vs_ours")
            print(f"{v:<24} {row['mos']:.2f} [{lo:.2f}–{hi:.2f}] n={len(x)}" + ("" if p is None else f"  p={p:.3f} ({'فرق' if p < 0.05 else 'لا فرق مؤكد'} عن صوتنا)"))
        best = max(out[m], key=lambda v: out[m][v]["mos"])
        print(f"أعلى متوسط: {best}" + ("  ← هو صوتنا الحالي، نُبقيه." if best == OURS else f"  ← يتفوّق على صوتنا ({out[m][OURS]['mos']:.2f}) فننظر في التبديل إن كان الفرق دالاً."))
    (MODELS / "tts_comparison.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nحُفظت النتائج في models/tts_comparison.json")
    if len(raters) < 3:
        print("تنبيه: أقل من 3 مستمعات؛ الأرقام استكشافية.")


if __name__ == "__main__":
    if "--make" in sys.argv:
        make()
    elif "--score" in sys.argv:
        score()
    else:
        print(__doc__)
