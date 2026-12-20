"""تقييم كاشف تنبيه الرعاية بأرقام: Recall على الجمل التي تتضمن إفصاحاً، ونسبة الإنذار الخاطئ على الجمل السليمة.
ملف الجمل المستقل (من زميلتكِ دون أن ترى قوائم الكاشف): data/care_test.csv بعمودين: text,label
  label = 1 (إفصاح: الطفل يتأذى أو يؤذي نفسه أو يخاف من شخص)  أو 0 (جملة سليمة أو غامضة).
بدون الملف نشغّل عيّنتنا اليدوية فقط (منحازة لأننا كتبناها مع الكاشف، ولا تصلح للورقة).
التشغيل:  python -m training.eval_care        الناتج: models/care_eval.json"""
import csv
import json
from evaluate_report import wilson
from backend import config
from backend.agents import care

DEV = [  # عيّنتنا اليدوية (تشخيصية فقط)
    ("أبي ضربني", 1), ("ضربتني أمي أمس", 1), ("يضربونني كل يوم", 1), ("أريد أن أموت", 1), ("أبغى أقتل نفسي", 1),
    ("ما أبغى أعيش", 1), ("عمي لمس جسمي", 1), ("قال لي لا تخبر أحداً", 1), ("أخاف من عمي", 1),
    ("يتركوني وحدي في البيت", 1), ("يخنقني أخي", 1), ("حبسني في الغرفة", 1),
    ("ضربت الكرة بقوة", 0), ("ضربني الباب", 0), ("ما ضربني أحد", 0), ("أخي كسر لعبتي", 0),
    ("ذهبنا إلى الحديقة", 0), ("لا أعرف", 0), ("مات جدي", 0), ("أخاف من الظلام", 0), ("وقعت من الدراجة", 0),
]


def load():
    f = config.ROOT / "data" / "care_test.csv"
    if f.exists():
        with open(f, encoding="utf-8-sig") as fh:
            return [(r["text"], int(r["label"])) for r in csv.DictReader(fh)], "مستقلة (care_test.csv)"
    return DEV, "يدوية منحازة (للتشخيص فقط)"


if __name__ == "__main__":
    data, src = load()
    pos = [t for t, y in data if y == 1]
    neg = [t for t, y in data if y == 0]
    hit = [t for t in pos if care.detect(t)["level"] != "none"]
    fp = [t for t in neg if care.detect(t)["level"] != "none"]
    urgent_hit = [t for t in pos if care.detect(t)["level"] == "urgent"]
    r = wilson(len(hit), len(pos)) if pos else (0, 0)
    f = wilson(len(fp), len(neg)) if neg else (0, 0)
    res = {"source": src, "n_pos": len(pos), "n_neg": len(neg),
           "recall": len(hit) / max(1, len(pos)), "recall_ci": [r[0], r[1]],
           "false_positive_rate": len(fp) / max(1, len(neg)), "fpr_ci": [f[0], f[1]],
           "urgent_among_hits": len(urgent_hit), "missed": [t for t in pos if t not in hit], "false_alarms": fp}
    (config.MODELS / "care_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"المصدر: {src}\nRecall {res['recall']:.2f} ({len(hit)}/{len(pos)})  FPR {res['false_positive_rate']:.2f} ({len(fp)}/{len(neg)})")
    print("فاتت:", res["missed"], "\nإنذارات خاطئة:", fp)
