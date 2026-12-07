# IlmIldizi Intelligence Module Validation — 2026-12-07

## Module Status Matrix

| Module | Code | Unit Test | Math Correct | Real Data | Production | Evidence |
|--------|------|-----------|--------------|-----------|------------|----------|
| BKT | OK | OK | OK | Via Twin | Active | Sufficient |
| PFA | OK | OK | OK | Not wired | Inactive | N/A |
| Rasch/1PL IRT | OK | OK | OK | Via calibration | Active | Sufficient |
| 2PL IRT | OK | OK | OK | Via calibration | Active | Sufficient |
| 3PL IRT | OK | OK | OK | Needs 500+/item | Blocked | Insufficient |
| DKT | OK | OK (fixed) | OK | Needs 100K obs | Blocked | Insufficient |
| CDM/DINA | OK | OK (fixed) | OK | Needs Q-matrix | Blocked | Insufficient |
| Forgetting | OK | OK | OK | Via Twin | Active | Sufficient |
| Confidence | OK | OK | OK | Via Twin | Active | Sufficient |
| Predictive ML | OK (fixed) | OK | OK | Needs 30+ day users | Conditional | Partial |
| k-means Segments | OK | OK | OK | Needs active users | Conditional | Partial |
| Bandit/Experiment | OK | OK | OK | Not wired | Inactive | N/A |
| Digital Twin | OK | OK | OK | Active | Active | Sufficient |

## P0 Fixes Applied

### 1. CDM — Fake observation source (FIXED)
- **File:** `backend/intelligence/advanced_models.py:82-138`
- **Problem:** `build_cdm_production()` used `p_mastery > 0.5` as binary CDM observation. This is a BKT estimate, not real item-response data. CDM fitted on these would produce circular, unreliable mastery estimates.
- **Fix:** Now uses `correct/attempts` ratio from `LearnerSkillState`. Requires min 5 responses per item, 50% item coverage per learner, 10+ learners. Added Q-matrix field validation and model degeneracy detection.
- **Test:** `CDMRealDataTests` (4 tests)

### 2. DKT — Broken import + fake BKT baseline (FIXED)
- **File:** `backend/intelligence/models_math/dkt.py:216-258`
- **Problem:** `compare_dkt_bkt()` imported `predict` and `fit_single` from `bkt` module — these functions don't exist (ImportError). Even if import worked, BKT "baseline" was `sum(history)/len(history)`, which is just historical accuracy, not BKT at all. DKT "winning" against this fake baseline would fraudulently pass the evidence gate.
- **Fix:** Uses `fit_grid()` to train real BKT per skill, then `predict_correct()` + `update()` for sequential prediction. Added insufficient-data guard.
- **Test:** `DKTRealBKTComparisonTests` (3 tests including gradient verification)

### 3. Prediction normalization — Variance bias (FIXED)
- **File:** `backend/intelligence/prediction.py:162-182`
- **Problem:** `stds` array initialized to `[1.0, ...]` instead of `[0.0, ...]`. Final std = `sqrt((1.0 + sum_sq_dev) / n)` instead of `sqrt(sum_sq_dev / n)`. All z-scored features were systematically compressed toward 0, weakening the logistic regression model.
- **Fix:** Initialize to `[0.0]`. Zero-variance features still get `std=1.0` via the conditional.
- **Test:** `PredictionNormalizationTests` (3 tests)

### 4. Temporal validation — Random splits (FIXED)
- **File:** `backend/intelligence/prediction.py:121-145`
- **Problem:** `build_dataset()` iterated profiles with no ordering, making "temporal" folds in `temporal_validation()` random rather than time-ordered.
- **Fix:** Ordered by `user__date_joined`, so fold 1 trains on oldest users and tests on newer ones.
- **Test:** `TemporalValidationTests` (2 tests)

## Evidence Gates Assessment

All three Phase 5 evidence gates correctly return `ready: False`:

- **CDM:** No expert-validated Q-matrix exists for any subject. `has_qmatrix: False`.
- **DKT:** Observation count is well below 100K threshold. `observations: <100K`.
- **3PL:** No items have 500+ responses. `items_with_500_responses: 0`.

This is **correct behavior**. These models should NOT be production-enabled until real data thresholds are met.

## Intelligence Readiness Assessment

**Active in production (evidence-backed):**
- BKT knowledge tracing via Digital Twin
- Forgetting curve + spaced repetition scheduling
- Evidence-based confidence intervals
- Rasch/2PL IRT for item calibration

**Blocked (insufficient evidence):**
- 3PL IRT: needs 500+ responses per item on at least 10 items
- DKT: needs 100K+ observations and must beat real BKT
- CDM: needs expert-validated Q-matrix

**Not wired to production (by design):**
- PFA: prediction-only model, available as alternative
- Bandit/experiment: requires offline evaluation first
- Predictive ML: needs sufficient user history (30+ days)

## Overall Intelligence Status: DEVELOPMENT READY

Core models (BKT, IRT, forgetting, Twin) are production-active and evidence-backed. Advanced models (DKT, CDM, 3PL) are correctly gated behind evidence thresholds. The P0 bugs were in comparison/validation code, not in the active production pipeline.
