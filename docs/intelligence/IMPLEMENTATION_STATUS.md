# Implementation Status — Learning Intelligence

Last update: 2026-11-30 · Branch at audit: `fix/testset-slug` · Phase: **steps 1–6 deployed + flag ON (2026-12-01); Knowledge Graph tagging tool built; step 7 deferred**
Read first: `UNIFIED_SPECIFICATION.md` (equations, decisions), `MODEL_INTEGRATION_MAP.md` (code evidence), `DEPENDENCY_PLAN.md`.

## Model status
| Model | Status | Priority |
|---|---|---|
| Knowledge Graph (Subject→Topic) | PARTIAL: Tarix list approved (26 topics), AI-suggest + admin review tool; other subjects pending | P0 |
| Observation adapter | DONE: Tests, Sprint/Blitz/Loop-Sprint, Revision (`intelligence/observations.py`) | P0 |
| Learner Digital Twin | DONE (Tests + Sprint + Revision), behind `enable_learner_twin` (default off) | P0 |
| BKT | DONE, wired via Twin (Tests) | P0 |
| Confidence (Beta evidence) | DONE, stored on state (no recency decay yet) | P0 |
| Forgetting | MATH DONE (`forgetting.py`, no default rates), not wired | P0 (priors) |
| Revision scheduler | PARTIAL (Leitner) | P0 adaptive arm |
| Next Best Action | DONE v1 rules (`intelligence/nba.py`, `nba-rules-1.0.0`), flag-gated | P0 |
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

## Decisions (user, 2026-11-30)
- Mistake stores: keep both `UserMistakeNotebook` and `RevisionItem` for now; merge is a separate later PR.
- App `intelligence`; expose via existing dashboard API (no new `/api/intelligence/*` endpoints).
- Arena answers: excluded from mastery in v1 (overrides the 0.5 weight proposed in the map).
- Feature flag: new boolean on `core.SystemFeatureFlags` (one migration).

## Data blockers / unknowns (ASSUMPTION until measured)
- Question→Topic tagging coverage in prod: unknown; run `analytics.prediction.tagging_status()` on prod read-only (needs authorization).
- Answers per topic per learner: memory snapshot 2026-11-29 shows very low activity (WAL-3 = 6, D30 2.6 %) — not re-verified here. Implication: parameter fitting, PFA comparison, 2PL and experiments will be underpowered for months; ship with literature priors and say so in UI/docs.

## Log
- 2026-11-30 — Phase 0–2: specs reconciled, repo audited, 4 docs written. No application code changed. `ospromt.md` not found in repo.
- 2026-11-30 — Step 1: `backend/tests/test_rasch.py` (10 tests) pins current Rasch/certificate outputs. Step 2: `backend/intelligence/models_math/{bkt,forgetting,confidence}.py` (stdlib only, versioned `*-1.0.0`) + `backend/tests/test_intelligence_math.py` (17 tests). `intelligence` is a plain package, not in INSTALLED_APPS yet (no models). Full suite: 1044 tests OK, 28 skipped. Nothing committed.
- Notes for step 3: forgetting has no default λ — must come from `ModelParameterSet`; BKT weight must be in (0, 1] (exclude, don't pass 0); `evidence()` takes `(correct, weight, age_days)`.
- 2026-11-30 — Step 3 (branch `feat/intelligence-twin`, stacked on PR #20): `intelligence` app registered; models `ModelParameterSet`, `LearnerSkillState`, `LearnerSkillEvent` (migration `intelligence/0001`, additive); flag `SystemFeatureFlags.enable_learner_twin` (migration `core/0012`, default False, togglable via existing admin flag API). Twin version `bkt-1.0.0+confidence-1.0.0`. Hooks: `tests_app/api.py` finish_api and `classroom/grading.py` call `schedule_attempt` (on_commit + background pool; flag checked in worker). Excluded from evidence: untagged, AI-graded (`open_written`, `writing_task`), skipped, incomplete. Repair/backfill: `manage.py intel_rebuild_twin --profile N | --all`. Tests: `tests/test_learner_twin.py` (11). Full suite 1055 OK, 28 skipped.
- Notes for step 4: live updates apply answers in arrival order, rebuild in canonical order (completed_at, attempt, answer) — run `--all` once after enabling the flag on prod to backfill history. Confidence evidence has no recency decay yet (needs λ). No admin/UI view of the Twin yet.
- 2026-11-30 — Step 4 (branch `feat/intelligence-dashboard`, stacked on #21): `twin.knowledge_map(profile, subject)` (one indexed query, top 8 topics by evidence, scoped to the dashboard's selected subject); `GET /api/dashboard/home/` returns `knowledge_map` only when the flag is on (key absent otherwise; failures logged, never break the page). `LOW_CONFIDENCE = 0.4` [ENG] → item flagged `is_estimate`, UI shows "taxminiy · N javob" instead of a percentage. Frontend: `components/dashboard/KnowledgeMapCard.tsx`, rendered in `app/dashboard/page.tsx` before "Keyingi qadam". Not cached: home_api has no cache layer and the query is per-profile indexed. Verified in the local browser with seeded demo account `demo_teacher1` (local SQLite; flag enabled there, Twin rebuilt for that profile). Tests: +3 in `tests/test_learner_twin.py`.
- 2026-11-30 — Step 5 (branch `feat/intelligence-practice`, stacked on #22): new append-only `tests_app.RevisionAttempt` (migration `tests_app/0046`; profile, revision_item, question, is_correct, box_before, due_at_before, answered_at) written by `revision_check_api` for graded reviews only (self-reported "master" not logged). Revision history before this migration does not exist and cannot be recovered. Sprint hook in `sprint/services.submit_quiz_answer` for first answers in sprint/blitz/loop_sprint; `loop_arena` excluded (Arena decision); revenge retries update the same row and are not evidence. Twin: `schedule_source/record_source`; `rebuild` merges all sources by (observed_at, source, source_id). Event source choices extended (migration `intelligence/0002`, choices only). Limitation: a revision review re-asks the same question, so a correct review partly reflects recall of that answer; weight kept at 1.0 [ENG], revisit with data. Tests: +5 (19 in `tests/test_learner_twin.py`). Full suite 1063 OK, 28 skipped.
- 2026-11-30 — Step 6 (branch `feat/intelligence-nba`, stacked on #23): `intelligence/nba.py` rules in order revision (due Leitner items) → diagnostic (confidence < 0.4) → practice (mastery < 0.6) → new_topic (unpractised topic with questions) → mixed; topics skipped in the last 24 h are not re-proposed. Model `intelligence.Recommendation` (migration `intelligence/0003`) logs action, target topic, reason, duration, confidence, rule inputs (`context`), `model_version`; an identical unanswered recommendation within 24 h is reused instead of re-logged. `POST /api/dashboard/recommendations/<id>/feedback/` (`accepted`/`skipped`, owner-only, first answer wins). Dashboard `next_action` field when the flag is on; UI shows it as the featured "Keyingi qadam" card (replacing the old weak-topic/suggested-topic cards, `suggested_topic` stays in the API), click → accepted, clicking the Arena card instead → skipped. Links reuse existing routes: `/tests/revision`, `/sprint?autostart=true&topic_id=…`, `/study`. Thresholds 0.4/0.6 and durations are [ENG], not calibrated. Verified locally in the browser (demo account): card rendered, click logged `accepted_at`. Tests: `tests/test_next_best_action.py` (13).
- 2026-12-01 — Prod after deploy + flag ON: rebuild 527 learners / 2434 events, only 252 learners with any state. Root cause: 19% of questions have a topic (430/2243) and only 16 topics exist (Tarix 3 coarse; Tarix has 1450 untagged). 47 real test sets, 1254 random. Mixed mocks mean tagging must be per question, never per set.
- 2026-12-01 — Knowledge Graph tagging (branch `feat/topic-taxonomy`): approved Tarix list (26 topics, 2 reused) in `intelligence/data/taxonomy_tarix.json` (draft + evidence: `TAXONOMY_TARIX_DRAFT.md`); `manage.py intel_seed_topics <file> [--dry-run]` (additive, idempotent by slug). `intelligence.TopicSuggestion` (migration `intelligence/0004`, one per question): `topic_suggest.generate` asks Groq to pick a number from the subject's list (set titles as context), invalid/unsure answers dropped, stops after 3 consecutive misses; nothing changes until an admin accepts in panel `/panel/topic-tagging` (accept with optional override / reject; accept never overwrites an existing topic; cross-subject topic refused). Panel API under `/api/panel/topic-suggestions/…` + `/api/panel/intelligence/rebuild/` (background rebuild of all learners). Tests: `tests/test_topic_tagging.py` (13). Browser check of the panel page not done: panel requires MFA enrollment for the local demo admin.
- 2026-12-01 — No subject experts exist (only demo teachers); owner bulk-approved 21 AI explanation drafts by mistake → reverted (`revert_explanation_approvals`, PR #27); drafts contained clear history errors. AI warning label on every unverified explanation (revision, Sprint, cheat sheet, Loop warmup: PRs #28, #29). Review pages got a "Bilmayman" skip.
- 2026-12-01 — Owner approved (branch `feat/autotag-and-taxonomies`): topic lists for Ona tili (9), Matematika (10), Biologiya (10, 3 reused), Rus tili (6) as drafted; knowledge map shows "O'zlashtirilgan" instead of ≥95%; **auto-tagging without review** via `manage.py intel_autotag_topics --subject X --limit N [--apply|--revert]`: two Groq runs per question (second with the topic list shuffled), topic applied only if both agree and the question is still untagged, recorded as an accepted `TopicSuggestion` with `model_name` prefix `auto:`; `--revert` undoes all auto tags not changed since. Trial mode (default) saves nothing. Cost: 2 calls × 13 s per question; Groq daily token limits mean batches of ~50–100 per day. Topic tags affect only which skill an answer counts for, never shown as facts to students.
- 2026-12-01 — Step 8 (branch `feat/loop-adaptive-topic`): Learning Loop topic comes from the Twin when the flag is on — `learning_loop.views._twin_topic` calls `nba.decide(..., revision=False, exclude_topic_ids=[previous topic])` (uncertain → weak → next unpractised topic) and falls back to the old rotation when the Twin has no topic or picks one without questions; used for today's first loop, subject switch and next cycle. `intel_autotag_topics` now prints each question as soon as it finishes. Tests: `tests/test_loop_twin_topic.py` (5). Full suite 1114 OK, 28 skipped. Question choice inside the topic is unchanged (random from the topic, then the subject).
- 2026-12-01 — Autonomous round (PRs #32–#34, deployed, prod `b2f4e76`):
  - Autotag: own Groq model `GROQ_TAGGING_MODEL=qwen/qwen3.8-27b` in prod `backend/.env` (backup `/root/backend.env.bak-2026-12-01-0004`), stops after 3 unanswered questions, skips image-only questions; umbrella topic "O'zbekiston tarixi (IV-XV asrlar)" (300 q) is never offered and its questions are re-tagged (revert restores it, `TopicSuggestion.previous_topic`).
  - CEFR: Ingliz tili Listening/Reading/Writing topics; `intel_tag_cefr_skills --apply` tagged all 75 CEFR questions in prod (rule-based, no AI).
  - Benchmark (`intel_benchmark`, prod, 3135 obs, 262 learners, 80/20 time split): baseline log-loss 0.674 / Brier 0.240; BKT literature priors 0.818 / 0.290, ECE 0.181 (overconfident, worse than baseline); PFA 0.664 / 0.239; ML-fitted BKT 0.695 / 0.248, ECE 0.083 → saved as `ModelParameterSet bkt/bkt-1.0.0` (L0 0.1, T 0.02, G 0.3, S 0.2 — three at grid edges) and applied with `intel_rebuild_twin --all`. Interpretation: with coarse topics and ~5 answers per learner-topic, history barely predicts the next answer (AUC ≈ 0.55 for all models); finer tagging and more data are needed before mastery numbers mean much. PFA params saved for reference (prediction only).
  - Tarix autotag batch with qwen: 45/50 applied (mostly umbrella re-tags into U1–U6), Twin rebuilt with fitted BKT → 3885 events (was 2800). Log `/root/autotag-tarix-2026-12-01-0032.log`.
  - AI Mentor gets Twin context (topic names/bands, no PII). `SCIENTIFIC_REFERENCES.md` added. `intel_duplicate_questions`: prod has 299 groups / 614 extra copies (Tarix 479, Ona tili 90, Matematika 45) — same text and options.

- 2026-12-01 — Round 2 (PR #36, deployed, prod `5e937cb`): events (A §11), experiment engine + adaptive-revision arm (A §14, B §1.7; **no experiment created**), item-bank IRT (`intel_calibrate_items`: 28 479 responses, 918 items, 509 learners; held-out AUC Rasch 0.618 / 2PL 0.631, outfit misfit Rasch 355 vs 2PL 107 items → 2PL saved as `ModelParameterSet irt`), Loop question choice near P(correct)≈0.7 (verified on prod), error diagnosis v1 (hypotheses → NBA/Mentor), DINA/DINO math + EM, bandits + offline replay. Full suite 1150 OK.

- 2026-12-01 — Round 3 (PR #38, deployed, prod `2acefae`): Mentor uses only published lessons / human explanations and ends replies with a source line; mastery XP reward behind `enable_mastery_rewards` (off); Arena rounds by difficulty near players' ELO (verified on prod). Duplicate archiving deliberately not automated (copies belong to different mock test sets). Full suite 1160 OK. Tarix batch: 35 applied, stopped by the daily Groq quota as designed (re-tags of umbrella questions move evidence, so Twin events stay 3885).

- 2026-12-01 — Round 4, owner approved the blocker list (PR #40, prod `f88a3db`):
  - **Experiment `adaptive-revision` started** in prod (arms leitner / adaptive, started 2026-12-01 01:28 UTC); report: `intel_experiment_report adaptive-revision`.
  - **Duplicates**: `--archive-safe --apply` archived 568 copies that are in no real test set (all 299 groups keep their real-test copies; 0 real sets touched; attempts use the test set, not Question.is_archived, so open random attempts keep working). Ids: `/root/duplicates-archived-2026-12-01-0236.txt`; undo with `intel_duplicate_questions --restore <ids>`.
  - **DINA** with a provisional topic Q-matrix added to the benchmark. Prod (time split): baseline log-loss 0.680, BKT(fitted) 0.692, PFA 0.674 (AUC 0.576, best), DINA 0.686 (AUC 0.517).
  - Still not done, with reason: expert review (permission does not create subject experts; approving AI drafts without one is what produced the 21 wrong explanations); DKT (3k topic-level observations, every model at AUC ≤ 0.58 — a neural model would overfit; spec B §1.10 rule).

- 2026-12-01 — PR #45 (merged 7dcdd6d, deployed, verified on prod: migration intelligence 0007 applied, `/review` 200, Matematika adapter threshold 0.65): subject adapters in taxonomy JSONs (`intelligence/adapters.py`) used by NBA weak threshold, Mentor prompt and explanation-draft cleaning; `SubjectReviewer` + `/api/review/` + `/review` page + `intel_reviewer add|remove|list`; Loop selects items over the whole difficulty range (van der Corput order) while Twin confidence < 0.4, and stage 5 shows mastery before → now plus the next NBA goal. Full suite 1183 OK, 28 skipped.

## Spec coverage (final)
| Item | State |
|---|---|
| Audit, unified spec, integration map, dependency plan | DONE |
| Knowledge Graph (5 subjects + CEFR skills, umbrella re-tag, AI tagging with agreement) | DONE (tagging continues in daily batches) |
| Twin, BKT (ML-fitted), confidence, forgetting math | DONE |
| PFA, benchmark, calibration metrics | DONE |
| Rasch (certificates) + item-bank Rasch/2PL | DONE |
| NBA rules + tracking + events | DONE |
| Tests, Sprint, Revision, Dashboard, Loop (topic + difficulty), AI Mentor integration | DONE |
| Error diagnosis v1 | DONE (hypotheses only) |
| Experiment engine + adaptive revision arm | DONE, `adaptive-revision` RUNNING in prod (owner-approved) |
| DINA/DINO | DONE; DINA benchmarked with a provisional topic Q-matrix (multi-skill Q-matrix still needs experts) |
| Contextual bandits | DONE as math + replay; not used for decisions (spec says offline first) |
| DKT | NOT BUILT on purpose: spec B §1.10 forbids adding it without data and a baseline it beats; benchmark AUC ≈ 0.55–0.63 on 3k–28k responses |
| AI Teacher grounded in verified material + source line (RAG over published lessons and human explanations) | DONE (PR #38); a larger verified corpus needs content owners |
| Rewards for mastery (A §8.7) | DONE as code, flag `enable_mastery_rewards` OFF (economy decision) |
| Arena rounds of similar difficulty (A §8.5) | DONE (PR #38), live with the Twin flag |
| Scientific references | DONE |
| Subject adapters (A §4: threshold, AI rules, validation per subject) | DONE (PR #45) |
| Subject reviewer role (`/review`, own subjects only) | DONE (PR #45); no reviewers assigned yet |
| Learning Loop cycle: diagnostic spread when uncertain, end summary + next goal (A §8.2) | DONE (PR #45) |

## Blockers / need an owner decision
- **Experiment engine / adaptive revision (step 7)**: consent and data-minimisation decision for learners (many are minors) + traffic too low for 7/30-day statistics. Not built.
- **Expert review**: no subject teachers (reviewer role exists: `manage.py intel_reviewer add USER SUBJECT`); AI explanation drafts stay unreviewed (students see them with the AI warning). Topic tags come from two-run AI agreement, spot-checked only.
- **Duplicate questions** (614 copies): merging/archiving is a content decision (attempt history points at specific copies); report only.
- **Rewards tied to mastery gain**, **Arena difficulty matching**: product decisions (economy, competition); Arena excluded from mastery by decision.
- **2PL/3PL, DINA/DINO, DKT, contextual bandits**: blocked by data volume / missing Q-matrix (see MODEL_INTEGRATION_MAP).
- **Groq quota**: free tier 200k tokens/day per model; autotag runs ~50 questions per batch; remaining Tarix untagged ≈ 1.3k questions → daily batches.
