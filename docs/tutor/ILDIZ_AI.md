# Ildiz AI — Personal AI Tutor

Status (2026-12-10): implemented on branch `feat/ildiz-ai-tutor`, **not deployed**, gated
off by default (panel flag `ildiz_ai_tutor`: `is_enabled=False`, `admin_only=True`).

Core loop:

```
Assessment / Sprint / Revision answers
  -> intelligence.observations -> intelligence.twin.apply_observations   (only mastery write path, unchanged)
  -> tutor.context.build_context   (read-only, labelled: verified / estimate / recommendation / student)
  -> tutor.chat (LLM answer)  and  tutor.plans (NBA-based plan, LLM may only order/phrase)
  -> student accepts plan -> home DailyPlanCard -> task links into existing modules
  -> real answers there -> Twin -> evidence shown on the task (tutor.plans.task_evidence)
```

## 1. Audit — what already existed

| Area | Found | Used how |
|---|---|---|
| Chatbot | AI Mentor: `learning/api.py:MentorStreamAPI` (SSE, stateless, frontend kept history), prompt + lesson RAG in `learning/services.py` | Kept as-is (flag off). Ildiz AI reuses its rate limit (`_mentor_rate_limited`), daily AI cap (`_mentor_ai_allowed`, free/PRO), lesson RAG (`_build_mentor_context`) and rule-based fallback (`build_mentor_reply`) |
| LLM provider | `core/ai_client.py`: Groq chain + Ollama fallback, circuit breaker, dead-model memory, `AIUsageLog` | `ask_groq_stream` (chat), `ask_groq` JSON mode (plan phrasing), `_log_ai_usage` (endpoint `tutor_chat`) |
| Digital Twin | `intelligence/twin.py` (BKT + confidence, idempotent per source answer, forgetting discount on read) | Read via `knowledge_map`; never written by the tutor |
| Diagnosis | `intelligence/diagnosis.error_hypotheses` | "repeated errors" line in context |
| NBA | `intelligence/nba.decide` (pure) / `next_best_action` (logs) | Plans call `decide` (pure) per subject with `exclude_topic_ids` to get distinct topics; context shows `decide` |
| Revision | `tests_app.RevisionItem` + `revision.due_q` | Revision tasks + due count |
| Assessments | `tests_app.Attempt` (score, correct/wrong, `is_cheating_flagged`) | Verified "last results" + this-week vs last-week |
| Learning Loop | `learning_loop.DailyLearningLoop` (stage machine), Sprint, Revision | Task links go to the existing modules (`/sprint?topic_id=…`, `/tests/revision`, `/dashboard/diagnostic`, `/tests`) so evidence is produced by the existing write path |
| Dashboard | `dashboard/api.home_api` + `frontend/src/app/dashboard/page.tsx` (pastel design) | New `DailyPlanCard` inserted after "Keyingi qadam"; nothing else changed |
| Flags | `panel.FeatureFlag` (is_enabled / admin_only beta, public via `panel.api.features_public_api`) | New key `ildiz_ai_tutor`; server gate `tutor/flags.py` |
| Notifications | `core.Notification`, Telegram `telegrambot.mascot.send_mascot_message`, streak reminders | Opt-in `send_plan_reminders` command uses both |
| Analytics | `analytics.tracking.track_once` (`ProductEvent`) | `tutor_plan_generated / accepted / task_completed` |
| Account deletion | `accounts/deletion.py` anonymises (profile row kept) | Now also deletes tutor chat, notes, settings |

Not found / missing before this work: server-side chat history, tutor memory, student learning
settings (goal, daily minutes, exam), learning plans, home plan UI.

## 2. New components

Backend app `backend/tutor/`:

- `models.py` — `TutorProfile` (student-provided settings, reminders opt-in), `TutorMemory`
  (explicit notes, max 50), `TutorMessage` (chat, 30-day retention), `LearningPlan`
  (proposed/active/archived/cancelled; partial unique constraint: one active plan per
  profile + type + period_start), `LearningPlanTask` (status = plan bookkeeping only).
- `context.py` — Student Context Engine. Sections: settings, assessments (verified),
  knowledge (estimate), revision (verified), next_action (recommendation), plan, memory.
  Cached 60 s per learner+subject, busted by version counter on every tutor write. One
  failing source is skipped, not fatal. No names/usernames/phones.
- `plans.py` — Plan Engine. Daily = revision (if due) + carry-over (≤2, never a penalty) +
  NBA topics per subject + mixed filler, fitted to `daily_minutes` by priority. Weekly =
  interleaved NBA topics over 6 days, revision every other day, checkpoint on day 7. Exam =
  first 7 days like weekly + weekly checkpoints until the exam date (≤90 days), objective
  states results are not guaranteed. LLM: JSON mode, may only reorder/re-prioritise/resize
  given candidate ids (daily) or phrase title/objective (weekly/exam); `validate_ai_plan`
  rejects unknown/duplicate ids, bad priority/duration types, over-budget plans, markup.
  Any rejection -> rule-based plan (`generated_by='rules'`).
- `chat.py` — intent router (plan / "eslab qol:" memory / free chat), system prompt
  (behaviour policy, fact vs estimate labels, injection guard, no diagnosis, no guarantees),
  history (last 6 turns), streaming + fallback, usage logging.
- `api.py`, `urls.py` — `/api/tutor/…` (below). `admin.py` (plans only — chat not exposed).
- `management/commands/send_plan_reminders.py` — opt-in, once per day per student.

Frontend:

- `src/lib/tutor.ts` — types, SSE client, plan/task actions, Uzbek date formatting.
- `src/components/dashboard/DailyPlanCard.tsx` — loading skeleton, error + retry, empty state
  ("Bugungi shaxsiy rejangiz hali yaratilmagan." + "AI orqali reja tuzish"), progress bar,
  tasks with optimistic toggle (rollback on error), start/continue links (mark `started`),
  Twin evidence badge, 7-day mini chart, "Rejani AI bilan muhokama qilish".
- `src/components/tutor/PlanProposalCard.tsx` — plan inside chat: accept, 409 -> "Almashtirish"
  (keeps completed tasks), regenerate.
- `src/app/mentor/page.tsx` — when the flag is on: Ildiz AI title, server history (with plan
  cards), tutor prompts, `?intent=plan|discuss`, clear = server delete. Flag off = old mentor.
- `src/app/dashboard/page.tsx` — renders `DailyPlanCard` when the flag is on.

## 3. API (`/api/tutor/`, JWT, every query scoped to `request.user`'s profile)

| Method | Path | Purpose |
|---|---|---|
| GET | `status/` | `{enabled}` for this user |
| POST | `chat/stream/` | SSE: `{delta}` chunks, `{plan}` on plan intent, `[DONE]` |
| GET/DELETE | `chat/history/?conversation=<id>` | one thread's last 50 messages (404 if not yours) / DELETE clears all own threads |
| GET | `chat/conversations/` | own threads, newest first (max 50; oldest dropped; 30-day retention) |
| DELETE | `chat/conversations/<id>/` | delete one own thread (404 otherwise) |
| GET/PATCH | `settings/` | goal, daily_minutes (10-240), exam_target, exam_date, explanation_style, reminders_enabled (whitelist) |
| GET/POST | `memory/` | list / add note (max 300 chars, 50 notes) |
| DELETE | `memory/<id>/` | delete own note |
| GET | `context/` | transparency: what the tutor knows, with kind/source/as_of |
| GET | `plans/today/` | today's tasks + evidence + progress + proposed plan id + 7-day completion |
| GET | `plans/?status=&type=&page=` | history (20/page) |
| POST | `plans/generate/` | `{plan_type, exam_target?, exam_date?, for_tomorrow?}` -> proposed (15/day) |
| GET/PATCH | `plans/<id>/` | detail (+evidence) / edit title, objective |
| POST | `plans/<id>/accept/` | `{replace?}`; 409 `active_plan_exists` without consent |
| POST | `plans/<id>/archive/` | cancel |
| PATCH/DELETE | `tasks/<id>/` | status (transition table), duration, priority, scheduled_date / delete pending task |
| GET | `admin/stats/?days=` | superadmin (+panel MFA): aggregated engagement + AI error rate, latency, estimated tokens |

## 4. Task states (spec §8)

`assigned` / `started` / `completed` are the student's plan bookkeeping (`LearningPlanTask.status`).
`assessment_recorded` / `improvement_observed` come only from `LearnerSkillEvent` rows written by the
Twin after the task started (`plans.task_evidence`, `plans.learning_state`). Ticking a task writes no
observation, no event, no mastery. Tested in `LearningLoopIntegrationTests.test_full_cycle`.

## 5. Security and privacy

- Flag gate on every endpoint (`TutorEnabled`); ownership in every lookup (IDOR tests).
- Whitelisted writes (mass-assignment test). Status transitions validated server-side.
- LLM gets topic titles, scores, task types — no names, usernames, phone numbers (tests assert).
- Student text is the `user` message; context is fenced and declared "data, not instructions".
- LLM output for plans is validated; LLM never executes actions.
- Chat retention 30 days; account deletion wipes chat, notes, settings.
- Admin stats are aggregate only; Django admin shows plans, not chat or notes.

## 6. Cost and performance

- One shared model chain; no per-student model. History capped at 6 turns, context at 3,500 chars.
- Context cached 60 s; intelligence is read (Twin, NBA), not recomputed.
- Plan/remember intents skip the chat LLM entirely; plan phrasing is one small JSON call, skipped
  when the student is over the daily AI cap.
- Existing per-minute rate limit + free/PRO daily AI cap reused; plan generation 15/day.
- `AIUsageLog` rows with endpoint `tutor_chat` (tokens estimated at ~4 chars/token because Groq
  streaming has no usage block); `admin/stats/` reports error rate, latency, tokens per active user.

## 7. Tests

`backend/tests/test_tutor.py` — 37 tests (gate, context, intents, validator, plan engine, plan API,
IDOR, mass assignment, rate limit, Twin integration cycle, chat streaming/fallback/history/memory,
retention, account deletion, reminders). All LLM calls mocked.

Results on 2026-12-10: `manage.py test tests.test_tutor` 37 OK; full suite `manage.py test
--parallel 4` 1309 OK (28 skipped) — run before the last two small context/prompt fixes, which were
re-verified with the 37 tutor tests. `tsc --noEmit`: 0 errors (after `next dev` generated route
types; before that only the pre-existing `LayoutProps` typegen error). No frontend test runner exists in the project; UI was checked
manually in a local browser (empty state, chat plan proposal, accept, home card, task toggle,
personal-data questions answered from Twin data, no invented scores).

## 8. Deploy (not done)

Backend + frontend changed, migration `tutor.0001_initial` (new tables only, reversible):

```bash
cd /opt/ilmildizi && \
git pull origin main && \
docker compose up -d --build --no-deps web frontend && \
docker compose exec nginx nginx -s reload
```

(web migrates on start.) Then: flag stays beta (superadmin only) -> check in prod -> panel
Feature Flags: `ildiz_ai_tutor` admin_only off + enabled. Optional cron (17:00 Tashkent):
`python manage.py send_plan_reminders`. Twin flag `enable_learner_twin` must stay on for
knowledge/evidence (already on in prod).

Rollback: turn `ildiz_ai_tutor` off (UI and API disappear, old mentor returns). Full code
rollback: revert the merge; `migrate tutor zero` drops only tutor tables.

## 9. Known limitations / next steps

- Conversation memory = last 6 turns + explicit notes; no LLM summarisation of older chats.
- Intent router is keyword-based (Uzbek); unusual phrasings fall through to normal chat.
- Token counts for streaming are estimates; cost per student uses those estimates.
- Weekly/exam plans schedule 7 days of tasks; later weeks hold checkpoints and are refreshed by
  regenerating (with consent), not automatically.
- Task evidence for `new_topic` / `checkpoint` tasks counts any answer in the subject since start.
- Admin stats have an API but no panel page yet.
- Tasks are not auto-completed from evidence (deliberate: student keeps control; evidence shown).
