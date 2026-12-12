import sys
from sklearn.metrics import f1_score, classification_report
from backend.agents import understanding as u

# python -m evaluate_understanding        -> يقيس على val (للتجربة)
# python -m evaluate_understanding test   -> النهائي: يدرّب على train+val ويقيس على test مرة واحدة
final = "test" in sys.argv
u.train(("train", "val") if final else ("train",))
df = u._load_data(["test" if final else "val"])
pred = [u.suggest_emotion(t)[0] for t in df["child_text"]]
print("المجموعة:", "test" if final else "val", "| العدد:", len(df))
print("macro-F1:", round(f1_score(df["emotion"], pred, average="macro"), 3))
print(classification_report(df["emotion"], pred))
print(u.extract_cause("أنا حزين لأن صديقي لم يلعب معي"))