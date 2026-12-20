# Draw & Tell – أرسم وأحكي

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/jumanabasaad-sketch/Draw-And-Tell/blob/main/notebooks/draw_and_tell_reproduce.ipynb)


CS 463 (NLP), Taibah University · Jumana Basaad, Asma Musaad · Supervisor: Dr. Sakhaa Alsaedi

**EN.** An adult uploads/draws a child's drawing and records or types the child's words. CLIP (drawing) and an E5 text model only *suggest* an emotion (happiness / sadness). The adult confirms emotion, cause and need; a safe Arabic story is built from the confirmed answers only and read aloud (ar-SA-HamedNeural). A care alert tells the adult when the words suggest harm. **Supportive, not diagnostic. Not tested with children.**

**AR.** يرفع البالغ رسمة الطفل (أو يرسمها) ويسجّل كلامه. النماذج تقترح الشعور فقط، والبالغ يؤكّد الشعور والسبب والحاجة، ثم تُبنى قصة عربية آمنة مما أكّده فقط وتُقرأ بصوت واحد. الأداة داعمة وليست تشخيصية ولم تُجرَّب على أطفال.

## Reproduce the main result (Colab)
Open `notebooks/draw_and_tell_reproduce.ipynb` (set `REPO` to this repo's URL), run all cells. It installs packages, loads `models/repro_bundle.npz` and prints accuracy 0.727 (Wilson 95% CI), macro-F1 CI, McNemar vs. zero-shot, calibration.
Locally: `python -m training.reproduce_results`.

## Run the app (Windows PowerShell)
```
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\.venv\Scripts\Activate.ps1          # prompt must show (.venv)
pip install -r requirements.txt
python -m uvicorn backend.main:app --port 8002     # window 1
cd frontend; npm install; npm run dev              # window 2 -> http://localhost:5173
```
Optional: `$env:STORE_SESSIONS="1"` (store sessions, only with guardian consent).

## Experiments
| Script | Output |
|---|---|
| `training/compare_drawing.py` | CLIP+LogReg vs. zero-shot / ResNet50 / MobileNetV2 (McNemar) |
| `training/ablation_cues.py` | cost of interpretable cues |
| `training/analyze_head.py` | calibration, error images, learning curve |
| `training/robustness.py` | 11 perturbations (`--smoke` first) |
| `training/neutral_test.py` | over-confidence on uninformative phrases |
| `training/eval_safety.py`, `eval_care.py`, `eval_story.py` | safety agent, care alert, story engine |
| `training/compare_stt.py`, `compare_tts.py`, `human_eval.py` | WER, blind MOS, explanation clarity + SUS |
Tests: `pip install -r requirements-dev.txt; python -m tests.test_accounts`.

## Structure
`backend/` FastAPI, agents (safety, care, guard), story engine, accounts · `frontend/` React · `training/` experiments · `paper/` LaTeX (xelatex) · `docs/` related work, decision log, video script · `notebooks/`.

## Main result (1,632 held-out KIDO drawings)
CLIP+LogReg **0.727** [0.705–0.748] vs. zero-shot 0.659, ResNet50 0.657, MobileNetV2-FT 0.658, MobileNetV2-frozen 0.639 (all McNemar p<1e-6).

## Limitations & ethics
- Two emotions; KIDO is not Saudi-specific; no child participants.
- Guard/safety word lists were developed with the authors' own examples; reported rates on them are optimistic until an independent set is evaluated.
- Communication profiles are an unvalidated design hypothesis.
- Real-child use requires ethics approval and guardian consent. Data: nothing stored by default; no audio; drawings only with explicit consent; guardian can delete; research use is a separate opt-in; no raw records to developers.
- Hotlines in the care alert (1919, 116111) were verified from sources; re-verify before deployment.
- KIDO: check its license before redistributing data (not included here).
