# Dependency Plan

Inspected: `backend/requirements.txt` → `requirements/prod.txt` → `requirements/base.txt`, `requirements/dev.txt`. No `pyproject.toml` or lock file in `backend/`. No import of numpy, scipy, pandas, sklearn, statsmodels or torch anywhere in backend code (grep, 2026-11-30).

## Already installed and reused

| Package | Reused for |
|---|---|
| Python stdlib `math`, `statistics`, `random`, `hashlib`/`hmac` | BKT, forgetting, Beta-interval approximation, deterministic experiment assignment |
| Django 6.1 ORM + PostgreSQL (prod) / SQLite (local) | Twin state, history, parameters, recommendations |
| djangorestframework | intelligence fields on existing APIs |
| redis (Django cache) | cache derived knowledge map (same pattern as `analytics.services.bust_cache`) |
| `core/background.py` ThreadPoolExecutor | post-answer Twin updates off the request path if needed |
| Management commands + cron (existing pattern) | nightly recompute, benchmarks, parameter fitting |
| `core/ai_client.py` (Groq) | AI Teacher; stays outside the math engine |

## Decision per package suggested in A §9 / B §4

| Package | Needed? | When | Reason |
|---|---|---|---|
| NumPy | **No for P0**, yes for P1 offline | PFA/BKT fitting, benchmarks | vectorised likelihoods; P0 updates are scalar closed-form |
| SciPy | **No for P0**, yes for P1 offline | `optimize.minimize` (BKT MLE, PFA L2 logistic), `stats.beta.ppf` (exact credible interval), `stats` tests for experiments | one library covers fitting + stats; replaces statsmodels |
| scikit-learn | No | — | AUC, log-loss, Brier, logistic are a few lines or SciPy; avoid ~30 MB dep for metrics |
| pandas | No | — | ORM `values()` + NumPy suffice at current data size |
| statsmodels | No | — | SciPy.stats covers two-proportion/bootstrap/effect size |
| Celery | No | — | existing ThreadPool + management commands + cron; revisit only if per-answer updates exceed request budget |
| PyTorch | No | P3, BLOCKED | DKT only after data volume and BKT/PFA baseline beaten (B §1.10) |
| pgvector | No | P2, BLOCKED | RAG needs verified corpus first; Postgres full-text search is the first retrieval option |
| ClickHouse, Prometheus/Grafana | No | — | infra change; out of scope without explicit authorization |
| pyBKT / py-irt / girth | No | — | small math, we need versioned, reviewable code; external fitters can be used locally for cross-checking only |

## Recommended addition (only when P1 starts, needs approval)

New file `backend/requirements/ml.txt` (NOT included in `prod.txt` initially):
```
-r base.txt
numpy==<pin at install time>
scipy==<pin at install time>
```
Purpose: offline fitting/benchmark commands run locally or as a one-off job. Production runtime keeps zero new deps until a fitted-parameter path is proven. Pins chosen at install time against the deployed Python version (not guessed here).

Beta credible interval in P0 without SciPy: exact quantile by bisection on the regularized incomplete beta (continued-fraction evaluation, `math.lgamma`; ~30 lines). The normal approximation is **not** used: for Beta(3,1) it gives confidence ≈ 0.37 instead of the exact 0.30, i.e. it overstates confidence exactly in the small-sample case B §1.6 forbids. Unit test against closed forms (Beta(a,1) CDF = x^a → Beta(3,1) 95% interval [0.292, 0.992]). Swap to `scipy.stats.beta.ppf` only if SciPy later enters prod.
