# Implementation Status — Learning Intelligence

Last update: 2026-11-30 · Branch at audit: `fix/testset-slug` · Phase: **steps 1–2 done (uncommitted); next = step 3, needs approval + open decisions**
Read first: `UNIFIED_SPECIFICATION.md` (equations, decisions), `MODEL_INTEGRATION_MAP.md` (code evidence), `DEPENDENCY_PLAN.md`.

## Model status
| Model | Status | Priority |
|---|---|---|
| Knowledge Graph (Subject→Topic) | PARTIAL | P0 (use as-is), prerequisites P1 |
| Observation adapter | MISSING | P0 |
| Learner Digital Twin | MISSING | P0 |
| BKT | MATH DONE (`intelligence/models_math/bkt.py`), not wired | P0 |
| Confidence (Beta evidence) | MATH DONE (`confidence.py`, exact Beta quantile), not wired | P0 |
| Forgetting | MATH DONE (`forgetting.py`, no default rates), not wired | P0 (priors) |
| Revision scheduler | PARTIAL (Leitner) | P0 adaptive arm |
| Next Best Action | PARTIAL (dashboard weak-topic rule) | P0 rules v1 |
| Rasch | EXISTING (per test), characterization-tested | P1 harden |
| PFA | MISSING | P1 benchmark |
| Experiment engine | MISSING | P1 |
| AI Teacher context | PARTIAL | P1 |
| RAG | BLOCKED (no verified corpus/provenance) | P2 |
| 2PL/3PL | BLOCKED (data) | P2 |
| DINA/DINO | BLOCKED (no Q-matrix) | P2 |
| Contextual bandit | MISSING | P3 |
| DKT | BLOCKED (data) | P3 |

## Proposed implementation order (each step = one small PR, tests included)
1. **Rasch characterization tests** — lock current certificate scoring before anything touches it. No behaviour change.
2. **Pure math package** `intelligence/models_math/`: `bkt.py`, `forgetting.py`, `confidence.py` (exact Beta quantile) + unit tests. No Django, no DB.
3. **Twin schema**: `LearnerSkillState`, `LearnerSkillEvent`, `ModelParameterSet` (additive migration only) + observation adapter + `rebuild` command that replays history. Hook on Test submit only.
4. **Read path**: knowledge map with confidence inside existing dashboard API (behind feature flag); UI shows "taxminiy" for low confidence.
5. Hooks for Sprint / Loop Sprint / Revision answers; Arena at weight 0.5.
6. **NBA v1 rules** + `Recommendation` log, replacing the inner logic of `dashboard/api.py` weak-topic picker (same response shape + new fields).
7. **Adaptive revision arm** + `Experiment`/`ExperimentAssignment`; Leitner stays control.
8. Loop topic/question selection from NBA; AI explanation prompts receive Twin context (no PII).
9. Offline benchmark command (BKT vs PFA vs baseline; needs `requirements/ml.txt`).

Smallest end-to-end vertical slice = steps 2+3+4 on Tests only.

## Open decisions (need user)
- Merge `sprint.UserMistakeNotebook` into `RevisionItem` (duplicate mistake stores) or keep both?
- App name `intelligence` OK? Expose via existing dashboard API (preferred) or new `/api/intelligence/*`?
- Arena weight 0.5 vs exclude entirely in v1.
- Feature flag mechanism: reuse `core.SystemFeatureFlags` (add a boolean) — needs a migration.

## Data blockers / unknowns (ASSUMPTION until measured)
- Question→Topic tagging coverage in prod: unknown; run `analytics.prediction.tagging_status()` on prod read-only (needs authorization).
- Answers per topic per learner: memory snapshot 2026-11-29 shows very low activity (WAL-3 = 6, D30 2.6 %) — not re-verified here. Implication: parameter fitting, PFA comparison, 2PL and experiments will be underpowered for months; ship with literature priors and say so in UI/docs.

## Log
- 2026-11-30 — Phase 0–2: specs reconciled, repo audited, 4 docs written. No application code changed. `ospromt.md` not found in repo.
- 2026-11-30 — Step 1: `backend/tests/test_rasch.py` (10 tests) pins current Rasch/certificate outputs. Step 2: `backend/intelligence/models_math/{bkt,forgetting,confidence}.py` (stdlib only, versioned `*-1.0.0`) + `backend/tests/test_intelligence_math.py` (17 tests). `intelligence` is a plain package, not in INSTALLED_APPS yet (no models). Full suite: 1044 tests OK, 28 skipped. Nothing committed.
- Notes for step 3: forgetting has no default λ — must come from `ModelParameterSet`; BKT weight must be in (0, 1] (exclude, don't pass 0); `evidence()` takes `(correct, weight, age_days)`.
