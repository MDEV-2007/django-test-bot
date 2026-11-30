# Model Integration Map

Equations and symbols: see `UNIFIED_SPECIFICATION.md §4`. Paths are relative to `backend/`.
Status: **EXISTING** verified in code · **PARTIAL** some implementation · **MISSING** · **BLOCKED** needs data/dependency first.
Proposed new code lives in one Django app, `intelligence/` (pure-math subpackage `intelligence/models_math/` with no Django imports). Name is a proposal; nothing is created yet.

## 0. Evidence inventory (what the code has today)

| Area | Verified location | Facts |
|---|---|---|
| Items | `tests_app/models.py:67` `Question` | one `topic` FK (nullable), `subject`, `difficulty` easy/medium/hard (author-set), `question_type`, `content_version`, `source`, `verified_by/at`, `explanation`, `explanation_draft` |
| Skill taxonomy | `learning/models.py:4` `Topic` | flat Subject→Topic; no parent, no prerequisites. CEFR: `ExamSection.skill` |
| Test answers | `tests_app/models.py` `AttemptAnswer` | `is_correct`, `answered_at`, `time_spent_sec`, `question_version`, `ai_score` |
| Sprint/Loop answers | `sprint/models.py:139` `QuizSessionAnswer` | modes: sprint, blitz, loop_sprint, loop_arena; `is_correct`, `revenge_*`, `answered_at` |
| Arena answers | `battles/models.py:53` `BattlePlayerAnswer` | `is_correct`, `response_time_ms` |
| Class battles | `core/models.py:295` `ClassBattleParticipant.answers` | JSON blob, not row-level |
| Mistakes | `tests_app/models.py` `RevisionItem` + `sprint/models.py:59` `UserMistakeNotebook` | **two stores for the same fact**; Sprint writes both (`sprint/services.py:59`) |
| Revision schedule | `tests_app/revision.py` | Leitner `BOX_DAYS=[0,1,3,7]`, mastered at box 4; per question, not per skill |
| Mastery display | `analytics/services.py:36` `compute_mastery` | raw % correct per subject/topic, AttemptAnswer only |
| Radar | `analytics/services.py:91` `compute_skill_radar` | 6 axes, `is_proxy` flags, `None` when no data |
| Score prediction | `analytics/prediction.py` + `ScorePrediction` | weighted average, `MIN_ANSWERS=50`, volume/coverage confidence; explicitly "not ML" |
| Rasch | `tests_app/services/rasch.py` | `calculate_item_difficulties` (per test, cache 300 s), `estimate_theta` (bisection), 70-point scale; called from `tests_app/api.py:1229,1414`, `feedback.py:336`, `certificate_render.py:85` |
| Item analysis | `tests_app/services/item_analysis.py:13` `analyze_mock_items` | per mock test |
| Recommendation | `dashboard/api.py:22-60` | rule: most-wrong unmastered RevisionItem topic → else most-wrong AttemptAnswer topic; returns `reason`, `priority` |
| Learning Loop | `learning_loop/models.py:7`, `views.py` | stages WARMUP→SPRINT→CLEANUP→ARENA→COMPLETED; topic = most questions not recently used; questions picked by id order, not by learner state |
| Events | `analytics/models.py:46` `ProductEvent`, `analytics/tracking.py` | allow-list (`paywall_view`, `premium_view`, `checkout_view`, `loop_open`, `loop_warmup_continue`, `loop_exit`, `parent_invoice_sent`), `dedup_key` unique (idempotent), props allow-list |
| Daily activity | `analytics/models.py:30` `DailyActivity` | retention base |
| AI | `core/ai_client.py` (`ask_groq`, `ask_groq_json`, usage → `panel.AIUsageLog`); `sprint/ai_service.py` + `MistakeExplanationCache`; `tests_app/explanation_drafts.py` (drafts reviewed in panel); `tests_app/feedback.py` + `AIFeedback`; open-answer/writing grading `tests_app/services/grading.py`, `writing.py` | no tutor session, no RAG, no retrieval index |
| Background work | `core/background.py` ThreadPoolExecutor; cron-style management commands (`send_streak_reminders`, etc.) | **no Celery** |
| Pseudonymisation | `eduexport/auth.py` HMAC | reusable pattern |
| Experiments | — | **none** |
| Tests | `backend/tests/` (106 files) incl. `test_revision.py`, `test_score_prediction.py`, `test_study_analytics.py` | no Rasch unit test found by name |

## 1. Per-model map

### 1.1 Knowledge Graph — **PARTIAL**
- Spec: A §3.2; B §1.5 (Q-matrix), §2.12 (prerequisites).
- Input: Subject, Topic, Question.topic.
- Output: skill id per item; later prerequisite edges and multi-skill weights.
- DB: reuse `Subject`, `Topic`, `Question.topic`. Later (P1): `SkillPrerequisite(from_topic, to_topic, source, verified_by)`; (P2) `ItemSkill(question, topic, weight)` = Q-matrix.
- Service: `intelligence/graph.py` `skill_for(question)` (v1 returns `question.topic_id`).
- Feature: all; untagged questions produce no skill evidence.
- Deps: none. **Data risk: tagging coverage unknown** — measure with existing `analytics.prediction.tagging_status()` before P0 ships.
- Tests: untagged question → no observation; CEFR section skill mapping.
- Limits: 1 skill/question cannot express DINA; Topic granularity varies by author.

### 1.2 Observation adapter (Twin input) — **MISSING** (sources EXISTING)
- Normalises AttemptAnswer, QuizSessionAnswer, BattlePlayerAnswer into `Observation(profile_id, question_id, skill_id, correct, ts, source, weight, question_version)`.
- No new answer table; read-only functions + a signal/hook after each grading write.
- Weights v1 [ENG]: test/sprint/revision 1.0; Arena 0.5 (speed pressure, A §8.5); skipped answers excluded; `revenge_*` retries excluded (same item, immediate repeat = not independent evidence); ClassBattle JSON excluded v1.
- Tests: each source maps correctly; duplicates (same answer processed twice) are idempotent.

### 1.3 Learner Digital Twin — **MISSING**
- Spec: A §3.3; B §6–7.
- DB (new, P0): `LearnerSkillState(profile, topic, p_mastery, conf_alpha, conf_beta, confidence, attempts, correct, last_practiced_at, model_version, updated_at)` unique (profile, topic, model_version).
  `LearnerSkillEvent` (append-only history: observation ref, prior, posterior, model_version) — needed for reproducibility and replay; replaces A's `learner_skill_history`.
- `error_patterns`, `forgetting_rate`, `learning_history` from A: not stored in v1 (derivable or BLOCKED).
- Service: `intelligence/twin.py` `apply_observation()`, `state_for(profile)`, `rebuild(profile, model_version)` (replay from history).
- API: `GET /api/intelligence/profile/` (or embed in existing `dashboard_api` to avoid a new endpoint — preferred).
- Tests: replay determinism; version isolation; concurrent updates (select_for_update).

### 1.4 BKT — **MISSING**
- Spec: B §1.1 equations; A §4.1.
- Input: ordered observations per (profile, skill); params (L0,T,G,S) per skill or population.
- Output: `p_mastery`, `P(next correct)`.
- DB: `LearnerSkillState.p_mastery`; params in `ModelParameterSet(name, version, params JSON, dataset_version, trained_at, metrics JSON, code_version)` (B §7).
- Service: `intelligence/models_math/bkt.py` pure functions.
- Feature: Test results, Sprint, Loop, Revision, Dashboard knowledge map.
- Tests: hand-computed updates; monotonicity (correct never lowers posterior with G<1-S); bounds [0,1]; guard G+S<1; tempered weights.
- Validation: next-answer AUC / log-loss / Brier vs majority & PFA on time-split (B §5). Limits: no forgetting, assumes skill tagging correct, params not identifiable on small data.

### 1.5 PFA — **MISSING**, P1
- Spec: B §1.2. Input: per-skill prior success/failure counts. Output: P(correct) — **prediction only**.
- Service: offline `intelligence/models_math/pfa.py` (fit with SciPy L2-regularised logistic or a small hand-written Newton/IRLS) + management command `intel_benchmark`.
- DB: `ModelParameterSet` only. No user-facing output.
- Tests: synthetic data recovers known coefficients (test fixture only, never written to DB); time-split leakage test.
- **BLOCKED for real conclusions** until enough tagged answers per skill.

### 1.6 Rasch / IRT — **EXISTING (Rasch, per test)**; 2PL/3PL **MISSING/BLOCKED**
- Spec: B §1.4; A §4.4. Existing code satisfies 1PL score for mock certificates.
- Gaps: `b` recomputed per test from that test's takers (not linked across tests), no SE of θ, no item/person fit, no DIF, no tests found.
- Integration: (P1) persist `ItemParameter(question, b, se, n, model_version)` from aggregated AttemptAnswer; BKT may use `b` to set per-item G/S priors later; NBA uses `b` for difficulty. Do not change certificate scoring without a separate decision.
- Tests to add first: characterization tests for `estimate_theta` and `calculate_item_difficulties` before any change.

### 1.7 DINA / DINO — **BLOCKED**
- Needs Q-matrix (`ItemSkill`) with ≥2 attributes per item, expert validation, and enough responses per attribute pattern. None exist. A §4.5 diagnostic-hypothesis behaviour can be approximated in v1 by NBA rule "low confidence → diagnostic items".

### 1.8 Forgetting model — **MISSING**
- Spec: A §4.3, B §1.3. Input: `last_practiced_at`, successful review count, subject category. Output: `R(t)`, `p_recall = P(L)·R(t)`.
- DB: nothing new in v1 (computed at read). λ priors in `ModelParameterSet`.
- Tests: R(0)=1, monotone decreasing, spacing effect lowers λ.
- Validation (P2): fit λ by survival/logistic model on revision outcomes vs elapsed time; calibration curve.

### 1.9 Confidence / Uncertainty — **PARTIAL** (heuristics exist: `ScorePrediction.confidence`, `predict()` insufficient state, radar `is_proxy`)
- New: Beta-evidence confidence per skill (UNIFIED §4). Stored in `LearnerSkillState`.
- Validation: Brier score + reliability diagram of `P(next correct)` by confidence bucket.
- Tests: 2 correct → confidence ≈ 0.30; more evidence → narrower interval; old evidence decays.

### 1.10 Revision Scheduler — **PARTIAL** (`tests_app/revision.py` Leitner + `RevisionItem.due_at`)
- Keep `RevisionItem` as the only due-queue. Adaptive policy only computes `due_at` differently (feature-flag/experiment arm). Fixed Leitner stays as control.
- Merge decision needed: `UserMistakeNotebook` duplicates `RevisionItem` (see IMPLEMENTATION_STATUS open decisions).
- A §8.4: when the item comes due, prefer a sibling question of the same topic not yet seen (needs pool ≥2 per topic).
- Tests: existing `tests/test_revision.py` must stay green; cap per day; never schedule < 1 day.

### 1.11 Adaptive Decision Engine / NBA — **PARTIAL** (`dashboard/api.py` weak-topic rule)
- v1 = deterministic rules (UNIFIED §5) wrapping the existing rule. Output contract fields from A §5.
- DB: `Recommendation(profile, action_type, target_topic, reason, expected_duration_s, difficulty, confidence, model_version, shown_at, accepted_at, skipped_at)` — enables A §11 `recommendation_shown/accepted/skipped`.
- API: extend existing dashboard payload; `POST .../recommendations/<id>/feedback/` only when UI uses it.
- Tests: each rule branch; cold-start user; no infinite "weakest topic" loop (A §5).
- Utility formula & bandit: offline only (P2/P3).

### 1.12 AI Teacher / RAG — **PARTIAL**
- Existing: mistake explanations (`sprint/ai_service.py`, cached), AI feedback per attempt (`tests_app/feedback.py`), explanation drafts with human review (`tests_app/explanation_drafts.py`), open-answer grading.
- P1: pass Twin context (skill, mastery band, confidence band — no PII) into existing explanation prompts; responses never update mastery; student's follow-up answer is graded by normal path.
- RAG: **BLOCKED** until materials carry provenance (`Question.source/verified_by` exist for questions; lessons/cheat sheets lack verification fields).
- Tests: prompt builder strips PII; AI output cannot reach `LearnerSkillState` (no write path).

### 1.13 Learning Evaluation / Experiment Engine — **MISSING**
- DB (P1): `Experiment(key, hypothesis, arms JSON, status, started_at)`, `ExperimentAssignment(experiment, profile, arm, assigned_at)` (deterministic hash of pseudonymous id). Outcomes are computed from existing answer tables, not copied.
- First study: Adaptive vs Fixed revision (A §14), outcome = correctness on **new** items of the same topic at 7 and 30 days.
- Stats: two-proportion test / bootstrap CI, effect size (Cohen's h). Requires power analysis; with current traffic likely underpowered → report as such.

## 2. Feature integration matrix

| Feature | Writes observations | Reads | Status of hook |
|---|---|---|---|
| Tests (`tests_app/api.py` submit) | AttemptAnswer → BKT | Rasch, NBA on results page | hook MISSING |
| Learning Loop Warmup | none (reading) | NBA picks topic instead of `_topic_with_questions` | MISSING |
| Loop Sprint / Sprint | QuizSessionAnswer → BKT | question choice by mastery/difficulty | MISSING |
| Loop Cleanup / Errors-Revision | revision outcome → BKT + scheduler | due queue | PARTIAL (Leitner) |
| Arena / Battles | BattlePlayerAnswer (w=0.5) | difficulty matching (P2) | MISSING |
| Dashboard | — | knowledge map with confidence, next action | PARTIAL |
| Rewards | — | reward on mastery gain / retained review (P2, after validation) | MISSING |
| AI Teacher | — (never writes) | Twin summary for prompts | PARTIAL |

## 3. Event mapping (reuse `ProductEvent`, add names to allow-list only)

| A §11 event | Existing | Action |
|---|---|---|
| loop_viewed | `loop_open` | reuse name |
| loop_started (intentional) | `loop_warmup_continue` | reuse |
| loop_completed | stage COMPLETED (model state) | add event |
| sprint_*, revision_*, arena_* | none | add as needed |
| answer_submitted / answer_evaluated | answer rows themselves | **do not duplicate as events**; answer tables are the source of truth |
| recommendation_shown/accepted/skipped | none | `Recommendation` row timestamps (+ optional event) |
| reward_granted | `DailyChestClaim` etc. | derive |
Schema version: add `props.v` (allow-listed key) when the first new event ships.
