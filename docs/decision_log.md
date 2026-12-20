# Decision log (every choice vs. alternatives, same data)

| Decision | Alternatives & numbers | Why |
|---|---|---|
| Drawing classifier = CLIP + LogReg | zero-shot 0.659; ResNet50 frozen 0.657; MobileNetV2 fine-tuned 0.658; frozen 0.639; ours **0.727** (McNemar p ≤ 1.2e-7) | Highest accuracy, lowest cost, no fine-tuning |
| Cues explain, do not decide | +colors 0.729 (p=.74); +concepts 0.733 (p=.17); both 0.735 (p=.079); cues only 0.703 (p=.034); 16 concepts only 0.700 (p=.015) | Using cues as classifier loses ~2.7 pts; keep CLIP as decider, cues only explain (fidelity ≈0.80) |
| Text guard on uninformative phrases | 9/20 neutral phrases got confidence ≥0.70 (e.g. "لا أعرف" → حزن 0.94); guard blocks 20/20, 0/16 real sentences blocked | A model alone over-claims; guard prevents it (biased set – TODO independent) |
| Safety agent: stem matching | exact match recall 40% → stem 73% → 93% → ~97% on author-written set (tuned on it; **not reportable**); FPR ≈4% | Exact match missed inflections; false positives cost little because cause is replaced by a neutral sentence |
| Care alert instead of failing | v1 showed "safety check failed" on disclosures | Adult gets calm alert + hotlines; child never hears the phrase |
| Story engine = templates | 1,280-story grid: safe_rate 1.0, cause verbatim, name present; optional LLM baseline `eval_story.py --llm` | Deterministic, auditable, cannot add content the adult did not confirm |
| One male voice (HamedNeural) | `compare_tts.py` blind MOS (TODO ≥3 listeners) | Consistency; plain text (no diacritics gain) |
| Whisper size | `compare_stt.py` WER on 20 recorded sentences (TODO) | pick by WER vs. latency |
| Specialist accounts auto-approved | admin-approval flag `REQUIRE_SPECIALIST_APPROVAL=1` | Usability; real gate = parent's share |
| Research data opt-in, anonymous export | — | Privacy: no raw child records to developers |
