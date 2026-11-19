# eduexport / answer history / content versions: deploy runbook

Covers PRs #1–#4 (eduexport contract 1.1.0 → 1.4.0 → 1.5.0, answer-history protection,
content versions). **Prepared, not executed.** Every step below needs the owner's go-ahead;
real-data transfer to EduIntelligence stays off until the legal gate and a separate approval.

## 1. Merge order

1. #1 `feat/eduexport` → `main`
2. #2 `fix/answer-history-protection` → `main`
3. #3 `feat/eduexport-change-tracking`: retarget to `main`, merge (it contains #1)
4. #4 `feat/content-versioning`: retarget to `main`, merge (it contains #2 and #3)

Wait for green CI on `main` after each merge. Deploy once, after #4 (deploying in between
is also safe: every intermediate state was migrated and checked, see section 6).

## 2. Migrations (applied by the `web` container on start)

| App | Migration | What | Lock / cost |
|---|---|---|---|
| eduexport | 0001 | tombstone table | new table |
| tests_app | 0040 | `Question.is_archived`; FK `on_delete` changes (Python only) | ADD COLUMN with default: metadata only |
| tests_app | 0041 | `AttemptAnswer.selection_snapshot` (nullable JSON) | metadata only |
| battles | 0007 | `selected_choice` CASCADE → SET_NULL | no SQL |
| eduexport | 0002 | `ExportChange` table + triggers on attempt / attemptanswer | short lock while triggers are created |
| eduexport | 0003 | `ExportChange.txid` (db default 0) + index; triggers replaced | small table |
| tests_app | 0042 | content versions; `QuestionRevision` | ADD COLUMN ... CHECK (>= 0) on `attempt` and `attemptanswer`: **full scan under ACCESS EXCLUSIVE** (no rewrite) |

All additive: no column or table is dropped or rewritten, existing values are never
changed. Before deploying, size the scan in 0042:

```sql
SELECT relname, n_live_tup, pg_size_pretty(pg_total_relation_size(relid))
FROM pg_stat_user_tables WHERE relname IN ('tests_app_attempt', 'tests_app_attemptanswer');
```

Deploy off-peak; writes to these tables wait for the scan (seconds for a few million rows).

## 3. Backfills (once, after the deploy)

Both commands are idempotent, run in batches, and only write their own new columns. They
never change answers, grades, scores or selections.

Order:

1. `backfill_answer_snapshots`: first, so every older answer's chosen option is copied
   (`taken: "backfill"`) before teachers start editing options after the release. Answers
   are protected anyway: a copy is taken just before an option is edited or deleted.
2. `backfill_question_versions`: hashes every question at its current version 1 and records
   revision 1. Locks each question row like the editors do and skips a question an editor
   hashed meanwhile, so it is safe while teachers work.

```bash
cd /opt/ilmildizi && docker compose exec web python manage.py backfill_answer_snapshots
cd /opt/ilmildizi && docker compose exec web python manage.py backfill_question_versions
```

Re-running is safe at any time: each run touches only rows still without a snapshot/hash,
and the second run must print `0 ta ...`. If a run is interrupted, run it again.

### Monitoring (before, after and on re-run)

```sql
-- must stay identical before/after (answers, grades, scores, selections untouched)
SELECT count(*), sum(is_correct::int), count(selected_choice_id), count(grouped_option_id)
FROM tests_app_attemptanswer;
SELECT count(*), round(sum(coalesce(score,0))::numeric, 2), sum(correct_answers) FROM tests_app_attempt;

-- must reach 0 after the backfills
SELECT count(*) FROM tests_app_attemptanswer
WHERE selection_snapshot IS NULL AND (selected_choice_id IS NOT NULL OR grouped_option_id IS NOT NULL);
SELECT count(*) FROM tests_app_question WHERE content_hash = '';
SELECT count(*) FROM tests_app_question q WHERE NOT EXISTS (
  SELECT 1 FROM tests_app_questionrevision r WHERE r.question_id = q.id AND r.version = q.content_version);

-- old answers keep question_version NULL (never stamped retroactively)
SELECT count(*) FILTER (WHERE question_version IS NULL), count(*) FROM tests_app_attemptanswer;
```

Stop and investigate if any "must stay identical" number changes.

## 4. Change feed health (only once a consumer is connected)

```sql
-- writing transactions that hold the feed back (oldest first)
SELECT pid, now() - xact_start AS age, state, left(query, 80)
FROM pg_stat_activity WHERE backend_xid IS NOT NULL ORDER BY xact_start LIMIT 5;
-- change log size
SELECT count(*), max(changed_at) FROM eduexport_exportchange;
```

Recommended: `idle_in_transaction_session_timeout` (e.g. 5 min). Prune old changes after
the consumer has passed them: `manage.py eduexport_prune_changes --keep-days 90`.

## 5. Database restore / new cluster

After any `pg_dump` restore or move to a new PostgreSQL cluster, transaction ids restart.
The feed refuses old cursors with HTTP 409 `cursor_ahead`. The consumer must be reset:
EduIntelligence `docs/SYNC_ENGINE.md` → "Reset after a source database restore"
(`eduintel sync reset ...`). Reset even if no 409 appears.

## 6. Verified before merge (2026-11-19, local scratch PostgreSQL 16, never production)

- Fresh database: all migrations apply, triggers installed.
- Existing schema: database at `main` with data, then each merge #1 → #2 → #3 → #4 applied
  and migrated in turn. The checksum of attempts, answers, questions, options, tests and
  battle answers was identical at every step and after both backfills (run twice).
- `eduexport` 0003 → 0002 → 0003 reversible; triggers write `txid`.

## 7. Production deploy checklist (do not run without approval)

1. [ ] Owner approves the merge and the deploy window (off-peak).
2. [ ] Full PostgreSQL backup taken and a test restore verified.
3. [ ] Table sizes checked (section 2), monitoring numbers recorded (section 3).
4. [ ] PRs merged in order (section 1), CI green on `main`.
5. [ ] Deploy (backend only; no frontend changes in these PRs):

   ```bash
   cd /opt/ilmildizi && \
   git pull origin main && \
   docker compose up -d --build --no-deps web && \
   docker compose exec nginx nginx -s reload
   ```

   The `web` container migrates on start. Do not run a separate `migrate`.
6. [ ] `docker compose exec web python manage.py showmigrations tests_app eduexport battles`
   shows 0040–0042, eduexport 0001–0003, battles 0007 applied.
7. [ ] Backfills (section 3), second run prints 0, monitoring numbers unchanged.
8. [ ] Smoke test: take a test, results page, teacher edits a question's options (old
   answers still show the chosen option), panel answer-key review, admin delete of a test
   with attempts (archived, not deleted).
9. [ ] `EDUEXPORT_KEYS` stays empty (endpoint answers 404): no data leaves IlmIldizi.
10. [ ] Rollback plan: code rollback to the previous commit is safe (migrations are
    additive and old code ignores the new columns). Do not reverse migrations on
    production; reversing 0042/0041 would drop the version and snapshot columns.
