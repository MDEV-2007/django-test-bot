# IlmIldizi Learning Intelligence — Unified Specification

Version: 0.1 (2026-11-30) · Status: design, no code yet
Sources reconciled:
- **A** = `ospromt/ILMILDIZI — UNIVERSAL LEARNING INTELLIGENCE.md` (architecture, modules, product behaviour)
- **B** = `ospromt/ILMILDIZI MATHEMATICAL & SCIENTIFIC SPECIFICATION.md` (equations, estimation, validation)
- `ospromt.md` referenced in the request **does not exist** in the repo (searched whole tree); nothing was taken from it.

Labels: **[SCI]** established method in the literature · **[ENG]** engineering decision · **[HYP]** IlmIldizi design hypothesis that must be tested before it is presented as effective.

---

## 1. One engine, one loop

A defines *what* the engine does; B defines *how each number is computed*. They are one system:

```
ASSESS ──► UNDERSTAND ──► DECIDE ──► TEACH ──► PRACTICE ──► MEASURE ──► ADAPT
 Rasch/IRT   BKT (+conf)   NBA utility  AI Teacher   Sprint/Loop   Eval/Exp     Forgetting +
 item params  Digital Twin  (rules v1)  (RAG, LLM)   Revision      engine       Revision sched.
```

Single authoritative write path (A §6 rule 9, B §1.1):

```
any graded answer (Test, Sprint, Loop, Revision, Arena*)
   └─► Observation (learner, item, skill(s), correct, ts, source, weight)
         └─► BKT update  ──► LearnerSkillState (mastery, confidence, last_practiced_at, model_version)
                               ├─► Forgetting model → retention(t)  (derived, not stored as truth)
                               ├─► Revision scheduler → due_at
                               └─► NBA → Recommendation (logged with reason + model_version)
AI Teacher reads the state; it never writes mastery.
```
\* Arena evidence is down-weighted / excluded in v1 (A §8.5: competition is never sole evidence).

## 2. Shared vocabulary (one mapping, used by every model)

| A concept | B symbol | Repo entity today | Unified decision |
|---|---|---|---|
| Subject | — | `tests_app.Subject` | reuse |
| Domain / Concept | — | none | **[ENG]** defer; not needed for P0 |
| Skill (knowledge component) | `k`, Q-matrix column | `learning.Topic` (1 per question via `Question.topic`); CEFR `ExamSection.skill` | **v1 skill = Topic.** Multi-skill (Q-matrix) later |
| Learning item | `j` | `tests_app.Question` (+`content_version`) | reuse, keep `question_version` on observations |
| Learner | `i` | `accounts.Profile` | reuse; pseudonymous ID for exports/AI prompts |
| Observation | `X_ij`, `Y_ik` | `AttemptAnswer`, `sprint.QuizSessionAnswer`, `battles.BattlePlayerAnswer` | read-side adapter, **no new answer table** |
| mastery_probability | `P(L_t)` | none (only `% correct` in `analytics.compute_mastery`) | BKT posterior |
| confidence | posterior uncertainty | `ScorePrediction.confidence` (volume heuristic) | **separate** Beta-posterior measure, §4 |
| retention_estimate | `R(t)` | none | forgetting model, derived at read time |
| ability | `θ_i` | `rasch.estimate_theta` (per attempt) | reuse; per-attempt only |
| item difficulty | `b_j` | `rasch.calculate_item_difficulties` (per test, cached) | reuse; promote to stored params later |

## 3. Model set and priority (B §10 classes)

| Model | Role | Priority | Why |
|---|---|---|---|
| BKT | authoritative mastery per (learner, skill) | **P0** | closed-form update, interpretable, works on tiny data with priors [SCI] |
| Confidence / uncertainty | how much to trust mastery | **P0** | A §3.3 + B §1.6 hard requirement |
| Forgetting `R(t)=e^{-λt}` | retention, revision urgency | **P0** (population λ prior) | needed by scheduler and NBA; per-learner λ is P2 |
| Revision scheduler | when to revisit | **P0** (adaptive layer over existing Leitner) | existing `RevisionItem` already schedules |
| Next Best Action | what to do next | **P0** (deterministic rules) | A §5 "boshlang'ich versiyada deterministik"; utility formula is [HYP] |
| Rasch/1PL | item difficulty, ability | **EXISTING**, P1 to harden | already used for mock certificates |
| PFA | predictive benchmark vs BKT | **P1** | B §1.2: prediction model, never mastery |
| Experiment engine | prove learning gain | **P1** | Adaptive vs Fixed revision is the first study |
| AI Teacher + RAG | explain/tutor using state | **P1** (context-aware explanation), RAG **P2** | AI pieces exist; no verified corpus yet |
| 2PL/3PL | discrimination, guessing | **P2** | needs ≥ several hundred responses per item |
| DINA/DINO | multi-attribute diagnosis | **P2/BLOCKED** | needs validated multi-skill Q-matrix |
| Contextual bandit | learn action policy | **P3** | offline eval + experiment first (B §1.9) |
| DKT / transformers | sequence KT | **P3/BLOCKED** | data volume; must beat BKT/PFA (B §1.10) |

## 4. Core equations (canonical forms; parameter names fixed here)

**BKT** (per skill k; Corbett & Anderson 1995) [SCI]
```
post_c = P(L)(1-S) / [P(L)(1-S) + (1-P(L))G]
post_w = P(L)S     / [P(L)S     + (1-P(L))(1-G)]
P(L)'  = post + (1-post)·T
P(correct) = P(L)(1-S) + (1-P(L))G
```
Constraints [ENG]: `G ≤ 0.3`, `S ≤ 0.2` (degeneracy guard, Baker et al. 2008); for single-choice items `G` prior ≈ 1/num_options. Defaults v1 (population, all skills): `L0=0.2, T=0.1, G=0.2, S=0.1` — **literature-typical priors, not calibrated on IlmIldizi data.** Observation weight `w∈(0,1]` applied by tempering the likelihood ([ENG], used for Arena/speed-pressured answers).

**Confidence** (B §1.6) [ENG on SCI basis]
BKT gives a point estimate, not a posterior over parameters, so confidence is computed from evidence separately:
`α = 1 + Σ w·correct·d(t)`, `β = 1 + Σ w·(1-correct)·d(t)` with recency decay `d(t)=e^{-λt}`; `confidence = 1 - (q97.5 - q2.5)` of Beta(α,β).
Two correct answers → Beta(3,1) → 95% interval ≈ [0.29, 0.99] → confidence ≈ 0.30 (satisfies A §3.3 example). Not a function of `attempts_count` alone (B §1.6).

**Forgetting** (Ebbinghaus form; B §1.3) [SCI form, HYP parameters]
`R(t) = e^{-λ t}`, `t` = days since last practice. v1: one population λ per subject-category with a spacing effect `λ_n = λ_0 / (1 + κ·n_successful_reviews)` [HYP]. Retention **does not overwrite** `P(L)`; it is combined only at read time: `p_recall = P(L)·R(t)` (B notes BKT does not model forgetting; this keeps BKT state reproducible).
**Symbol collision fixed:** A/B both use λ (forgetting) and λ (cost weight in utility). Here λ = forgetting rate only; utility uses `w_C`, `w_R`.

**Revision scheduler** (B §1.7) [HYP]
Due when predicted `p_recall` falls below target `r* = 0.8`: `t_due = ln(P(L)/r*) / λ_n` (if `P(L) ≤ r*` → due now). Daily cap (e.g. 20 items) and min interval 1 day prevent overload. Control arm = existing Leitner `BOX_DAYS=[0,1,3,7]`.

**Rasch** (existing, B §1.4) [SCI]
`P = 1/(1+e^{-(θ-b)})`; `b = ln((N-R+0.5)/(R+0.5))` per test; θ by matching expected raw score (bisection). Note: `b` from raw p-values is a PROX-like approximation, not JML/CML/MML calibration — documented as limitation.

**PFA** (Pavlik et al. 2009) [SCI]
`P(Y=1) = σ(β_k + γ_k·S_ik + ρ_k·F_ik)` (β_0 folded into β_k). Fitted offline, time-ordered split; output = predicted P(correct), used for benchmarking BKT (AUC, log-loss, Brier) only.

**DINA/DINO** [SCI] — `η_ij = Π_k α_ik^{q_jk}` (DINA, conjunctive) / `ω_ij = 1-Π_k(1-α_ik)^{q_jk}` (DINO, disjunctive); `P(X=1|α) = (1-s_j)^η · g_j^{1-η}`. Requires Q-matrix → BLOCKED.

**NBA utility** (B §1.8) — **design hypothesis only** [HYP]
`U(a) = (E[ΔM(a)] - w_C·C(a) - w_R·R(a)) / T(a)`, `a* = argmax U`. v1 ships deterministic, explainable rules that approximate this ordering (§5); the formula is evaluated offline before it is used.

## 5. NBA v1 rules (deterministic, logged)
Candidate actions mapped to existing features: Revision (due items), Sprint on skill, Learning Loop, diagnostic mini-test (low confidence), new topic (prerequisite-free, unattempted), Arena (only when nothing else due).
Order: (1) due revisions with `p_recall < r*` → Revision; (2) skill with `confidence < 0.4` and recent activity → diagnostic Sprint; (3) skill with `P(L) < 0.6` and `confidence ≥ 0.4` → targeted Sprint/Loop; (4) else next untouched topic in target subject; (5) else Arena/mixed (interleaving).
Output contract (A §5): `action_type, target_skill, reason, expected_duration, difficulty, confidence, model_version`. Replaces nothing: wraps `dashboard.api` "weak topic" logic, which becomes rule (3).

## 6. Hard rules carried from both documents
1. LLM never writes mastery, never adds AI items to the bank without review (existing `explanation_drafts` review flow is the pattern).
2. Every computed value stores `model_version`; old and new model outputs are never mixed (B §7).
3. Time-ordered train/test splits; no future answers in features (B §5).
4. Engagement ≠ learning; rewards and reports must not present unproven gains (A §11).
5. Dashboard shows mastery only with its confidence; low confidence → "taxminiy / ma'lumot yetarli emas" (pattern already used by `compute_skill_radar` `is_proxy`, `predict` `insufficient`).
6. Privacy: AI prompts and exports carry no name/phone; pseudonymous ID (reuse eduexport HMAC approach).
7. Math is pure Python modules, no Django imports, deterministic and unit-tested (B §4).

## 7. Conflicts between A and B (and resolution)
| # | Conflict | Resolution |
|---|---|---|
| 1 | λ used for forgetting rate (A §4.3, B §1.3) and cost weight (B §1.8) | λ = forgetting only; utility weights `w_C, w_R` |
| 2 | A Phase 2 lists PFA under "skill mastery estimation"; B says PFA ≠ mastery | BKT is authoritative; PFA benchmark only |
| 3 | A: BKT + Forgetting as one baseline; B: BKT has no forgetting | keep BKT state pure; combine at read time `P(L)·R(t)` |
| 4 | A: `confidence` is one Twin field; B: posterior/CI/Brier | Beta-evidence confidence (stored) + calibration (Brier/ECE) as evaluation |
| 5 | A hierarchy Subject→Domain→Concept→Skill→Item; B DINA needs multi-skill Q-matrix; repo has 1 Topic/question | v1 skill = Topic; Domain/Concept and Q-matrix deferred; DINA BLOCKED |
| 6 | A IRT example is 2PL; repo implements Rasch; B lists 1/2/3PL | keep Rasch (A §4.4 "audit, don't duplicate"); 2PL only after data/fit check |
| 7 | A asks Celery/NumPy/SciPy/sklearn/PyTorch/pgvector/ClickHouse; B asks pandas/statsmodels | none needed for P0; see DEPENDENCY_PLAN |
| 8 | A Phase-0 docs (AUDIT.md etc.) + B ten docs vs this run's four docs | user instruction wins; content consolidated into the four files |
| 9 | A event list (`loop_started`…) vs repo `loop_open`, `loop_warmup_continue`, `loop_exit` | map, don't rename: `loop_open`=`loop_viewed`, `loop_warmup_continue`=`loop_started` (intentional) |
| 10 | A §8.4 "distinguish memorising a question from real mastery" vs current revision re-asks the **same** question | scheduler targets the skill; re-test with a different item from the same topic when available |
| 11 | B §1.7 "mathematical optimisation" of schedule vs no data to calibrate | threshold rule with population priors now; optimisation is P2 after experiment data |
| 12 | A "AI Teacher uses RAG over verified materials"; no verified corpus/provenance per material exists | RAG P2; P1 uses verified `Question.explanation` + topic cheat sheets only |
