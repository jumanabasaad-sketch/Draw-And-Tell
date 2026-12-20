"""تقييم بشري صغير لوضوح شرح حكم الرسمة + استبيان قابلية الاستخدام SUS. لا يحتاج خادماً: صفحات HTML تعمل بالمتصفح.
  1) python -m training.human_eval --make      يبني data/human_eval/explain_form.html (من صور data/samples) وsus_form.html
  2) ترسلين الملف لـ6–8 بالغات (ليس بالضرورة مختصات)؛ كل واحدة تملؤه وتضغط "حفظ" فينزل ملف JSON وترسله لكِ
  3) تضعين الملفات في data/human_eval/responses/  ثم:  python -m training.human_eval --score
التصميم: 3 صيغ للشرح (أ نسب فقط، ب نسب + شرح بسيط، ج + تفاصيل القياس). كل مقيِّمة ترى كل صورة بصيغة واحدة فقط
(مربع لاتيني حسب رمزها)، فلا تقارن الصيغ ببعضها. نقارن متوسطات المقيّمات بـWilcoxon المزدوج (يلزم ≥6 مقيّمات ليكون p<0.05 ممكناً).
نصوص SUS ترجمة عملية غير معتمدة رسمياً. المتوسط المرجعي لـSUS نحو 68 (Sauro 2011)."""
import base64
import glob
import io
import json
import sys
import numpy as np
from scipy.stats import wilcoxon
from backend.config import MODELS, ROOT

DIR = ROOT / "data" / "human_eval"
VARIANTS = {"A": "نسب فقط", "B": "نسب + شرح بسيط", "C": "نسب + شرح + تفاصيل القياس"}
QUESTIONS = [("clear", "الشرح واضح ومفهوم"), ("why", "فهمتُ لماذا حكم النظام بهذا الحكم")]
LIKERT = ["لا أوافق بشدة", "لا أوافق", "محايد", "أوافق", "أوافق بشدة"]
SUS_ITEMS = [
    "أعتقد أنني سأرغب في استخدام هذا النظام بشكل متكرر.", "وجدتُ النظام معقداً دون داعٍ.",
    "اعتقدتُ أن النظام سهل الاستخدام.", "أعتقد أنني سأحتاج إلى مساعدة شخص ذي خبرة تقنية لأتمكن من استخدام النظام.",
    "وجدتُ أن الوظائف المختلفة في النظام مدمجة بشكل جيد.", "اعتقدتُ أن هناك الكثير من التناقض في النظام.",
    "أتصور أن معظم الناس سيتعلمون استخدام هذا النظام بسرعة كبيرة.", "وجدتُ النظام مربكاً جداً في الاستخدام.",
    "شعرتُ بثقة كبيرة أثناء استخدام النظام.", "احتجتُ إلى تعلّم الكثير من الأمور قبل أن أتمكن من البدء باستخدام النظام.",
]


def variant_text(variant, drawing, sections):
    probs = drawing.get("probs") or {}
    head = f"سعادة {round(probs.get('سعادة', 0) * 100)}٪ · حزن {round(probs.get('حزن', 0) * 100)}٪"
    if variant == "A":
        return head
    keep = [s for s in sections if variant == "C" or s["level"] == "all"]
    return head + "\n" + "\n".join(f"{s['title']}: {s['body']}" for s in keep)


CSS = """body{font-family:Tahoma,Arial,sans-serif;max-width:680px;margin:0 auto;padding:14px;background:#f8f7fe;color:#2b2850;line-height:1.8}
.card{background:#fff;border-radius:16px;padding:16px;margin:14px 0;box-shadow:0 2px 10px rgba(70,55,160,.08)}
img{max-width:100%;border-radius:12px}.verdict{white-space:pre-line;background:#ece9fb;border-radius:12px;padding:10px;margin:8px 0}
.lk{display:flex;gap:6px;flex-wrap:wrap;margin:4px 0 10px}.lk label{border:2px solid #d5d0f0;border-radius:10px;padding:4px 8px;font-size:14px;cursor:pointer}
button{background:#5f4fc4;color:#fff;border:0;border-radius:12px;padding:12px 20px;font-size:18px}select,input{font-size:16px;padding:6px}"""


def _likert(name):
    return '<div class="lk">' + "".join(f'<label><input type="radio" name="{name}" value="{i + 1}"> {t}</label>' for i, t in enumerate(LIKERT)) + "</div>"


def build_explain_html(items):
    """items: [{image_b64, drawing, sections}]. يبني صفحة واحدة؛ الصيغة تُحدَّد برمز المقيّمة."""
    data = json.dumps([{"img": it["image_b64"], "txt": {v: variant_text(v, it["drawing"], it["sections"]) for v in VARIANTS}} for it in items], ensure_ascii=False)
    qs = json.dumps(QUESTIONS, ensure_ascii=False)
    return f"""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>تقييم وضوح الشرح</title><style>{CSS}</style><body>
<h1>تقييم وضوح الشرح</h1>
<p>سترين {len(items)} رسمات لأطفال، وتحت كل رسمة حكم صادر عن نظام آلي مع شرح. قيّمي الشرح فقط (لا صحة الحكم). لا توجد إجابة صحيحة.</p>
<div class="card">رمزكِ (يعطيه لكِ الباحث): <select id="code">{''.join(f'<option>{i}</option>' for i in range(1, 10))}</select></div>
<div id="items"></div><div class="card"><button onclick="save()">حفظ وإرسال الملف</button></div>
<script>
const ITEMS={data}, Q={qs}, V=["A","B","C"], LIK={json.dumps(LIKERT, ensure_ascii=False)};
const variantFor=(i,code)=>V[(i+Number(code))%3];
function render(){{const code=document.getElementById('code').value;
 document.getElementById('items').innerHTML=ITEMS.map((it,i)=>{{const v=variantFor(i,code);
  return `<div class="card"><b>رسمة ${{i+1}}</b><br><img src="data:image/jpeg;base64,${{it.img}}"><div class="verdict">${{it.txt[v]}}</div>`+
  Q.map(([k,t])=>`<div>${{t}}</div><div class="lk">`+LIK.map((l,j)=>`<label><input type="radio" name="${{k}}_${{i}}" value="${{j+1}}"> ${{l}}</label>`).join('')+'</div>').join('')+'</div>';}}).join('');}}
document.getElementById('code').onchange=render; render();
function save(){{const code=document.getElementById('code').value, out=[];
 for(let i=0;i<ITEMS.length;i++){{const r={{item:i,variant:variantFor(i,code)}};
  for(const [k] of Q){{const el=document.querySelector(`input[name="${{k}}_${{i}}"]:checked`); if(!el){{alert('أجيبي كل الأسئلة (رسمة '+(i+1)+')');return;}} r[k]=Number(el.value);}} out.push(r);}}
 const b=new Blob([JSON.stringify({{type:'explain',rater:code,responses:out}})],{{type:'application/json'}});
 const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='explain_rater'+code+'.json';a.click();}}
</script></body></html>"""


def build_sus_html():
    items = "".join(f'<div class="card"><div>{i + 1}. {t}</div>{_likert(f"s{i}")}</div>' for i, t in enumerate(SUS_ITEMS))
    return f"""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>استبيان قابلية الاستخدام</title><style>{CSS}</style><body><h1>استبيان قابلية الاستخدام</h1>
<p>بعد تجربة تطبيق «أرسم وأحكي» (ارسمي أو ارفعي رسمة، اكتبي كلام الطفل، أكّدي، واستمعي للقصة) أجيبي عن العبارات التالية.</p>
<div class="card">رمزكِ: <input id="code" size="6"></div>{items}
<div class="card"><button onclick="save()">حفظ</button></div>
<script>function save(){{const a=[];for(let i=0;i<10;i++){{const e=document.querySelector(`input[name="s${{i}}"]:checked`);if(!e){{alert('أجيبي العبارة '+(i+1));return;}}a.push(Number(e.value));}}
const b=new Blob([JSON.stringify({{type:'sus',rater:document.getElementById('code').value||'؟',answers:a}})],{{type:'application/json'}});
const l=document.createElement('a');l.href=URL.createObjectURL(b);l.download='sus_'+(document.getElementById('code').value||'x')+'.json';l.click();}}</script></body></html>"""


def sus_score(answers):
    odd = sum(a - 1 for a in answers[0::2])      # العبارات 1،3،5،7،9
    even = sum(5 - a for a in answers[1::2])     # العبارات 2،4،6،8،10
    return (odd + even) * 2.5


def boot(x, n=2000, seed=0):
    r = np.random.RandomState(seed)
    m = [np.mean(r.choice(x, len(x))) for _ in range(n)]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def score(resp_dir=None):
    files = sorted(glob.glob(str((resp_dir or DIR / "responses") / "*.json")))
    ex, sus = [], []
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        (ex if d["type"] == "explain" else sus).append(d)
    out = {}
    if ex:
        per = {v: [] for v in VARIANTS}                       # متوسط كل مقيّمة لكل صيغة
        for d in ex:
            for v in VARIANTS:
                vals = [np.mean([r[k] for k, _ in QUESTIONS]) for r in d["responses"] if r["variant"] == v]
                per[v].append(np.mean(vals) if vals else np.nan)
        print(f"== وضوح الشرح (متوسط سؤالين، 1–5) | المقيّمات: {len(ex)} ==")
        out["explain"] = {"raters": len(ex)}
        for v, name in VARIANTS.items():
            x = np.array([a for a in per[v] if not np.isnan(a)])
            lo, hi = boot(x)
            out["explain"][v] = {"name": name, "mean": float(x.mean()), "ci95": [lo, hi]}
            print(f"{v}) {name:<28} {x.mean():.2f} [{lo:.2f}–{hi:.2f}]")
        for a, b in (("B", "A"), ("C", "B"), ("C", "A")):
            xa, xb = np.array(per[a]), np.array(per[b])
            ok = ~np.isnan(xa) & ~np.isnan(xb)
            p = float(wilcoxon(xa[ok], xb[ok]).pvalue) if ok.sum() >= 6 and np.any(xa[ok] != xb[ok]) else None
            out["explain"][f"{a}_vs_{b}"] = {"mean_diff": float((xa[ok] - xb[ok]).mean()), "p": p}
            print(f"  {a} مقابل {b}: فرق المتوسط {(xa[ok] - xb[ok]).mean():+.2f}" + (f"، p = {p:.3f}" if p is not None else "  (أقل من 6 مقيّمات: لا اختبار)"))
        best = max("ABC", key=lambda v: out["explain"][v]["mean"])
        print(f"أعلى متوسط: صيغة {best} ({VARIANTS[best]}).")
    if sus:
        scores = np.array([sus_score(d["answers"]) for d in sus])
        lo, hi = boot(scores)
        out["sus"] = {"n": len(sus), "mean": float(scores.mean()), "ci95": [lo, hi], "scores": scores.tolist()}
        print(f"\n== SUS (0–100) | المشاركات: {len(sus)} ==\nالمتوسط {scores.mean():.1f} [{lo:.1f}–{hi:.1f}] (المتوسط المرجعي نحو 68؛ فوقه = أفضل من المتوسط)")
    if not out:
        raise SystemExit("لا توجد ملفات في data/human_eval/responses")
    (MODELS / "human_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("حُفظت النتائج في models/human_eval.json")


def make():
    from PIL import Image
    from backend.agents import drawing, explain
    files = sorted(p for p in (ROOT / "data" / "samples").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))[:8]
    if not files:
        raise SystemExit("ضعي صور الرسمات في data/samples أولاً")
    items = []
    for p in files:
        d = drawing.analyze(str(p))
        sections = explain.compose(d, {"emotion": "", "confidence": 0.0})
        sections = [s for s in sections if s["title"] != "كلام الطفل"]          # التقييم عن الرسمة فقط
        im = Image.open(p).convert("RGB")
        im.thumbnail((360, 360))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        items.append({"image_b64": base64.b64encode(buf.getvalue()).decode(), "drawing": d, "sections": sections})
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "responses").mkdir(exist_ok=True)
    (DIR / "explain_form.html").write_text(build_explain_html(items), encoding="utf-8")
    (DIR / "sus_form.html").write_text(build_sus_html(), encoding="utf-8")
    print(f"جاهز: {DIR / 'explain_form.html'} و{DIR / 'sus_form.html'}\nرموز المقيّمات 1–9 (كل رمز يرى توزيعاً مختلفاً للصيغ؛ وزّعي الرموز 1..8 على المقيّمات).")


if __name__ == "__main__":
    if "--make" in sys.argv:
        make()
    elif "--score" in sys.argv:
        score()
    else:
        print(__doc__)
