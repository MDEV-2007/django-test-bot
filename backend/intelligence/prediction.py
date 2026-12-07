"""Phase 4: Predictive Intelligence — dropout risk & learner segmentation.

Feature extraction from DailyActivity + Twin + Revision data.
Logistic regression for disengagement risk (pure Python, no external ML deps).
k-means clustering for learner segments with silhouette validation.

NEVER surface risk scores to students (self-fulfilling prophecy).
"""
import math
import random
from collections import defaultdict
from datetime import date, timedelta

from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.utils import timezone

from intelligence.models import LearnerSkillEvent, LearnerSkillState, Recommendation
from intelligence.twin import TWIN_VERSION

DISENGAGEMENT_DAYS = 14
MIN_HISTORY_DAYS = 30
RISK_MODEL_VERSION = 'risk-logreg-1.0.0'
SEGMENT_MODEL_VERSION = 'segments-kmeans-1.0.0'


def extract_features(profile, as_of=None):
    """Extract predictive features for one learner as of a given date.
    Returns dict of feature name -> float, or None if insufficient history."""
    from analytics.models import DailyActivity
    from tests_app.models import RevisionAttempt

    as_of = as_of or date.today()
    cutoff_30 = as_of - timedelta(days=30)
    cutoff_7 = as_of - timedelta(days=7)
    cutoff_14 = as_of - timedelta(days=14)

    activity = DailyActivity.objects.filter(profile=profile, date__lte=as_of)
    first_day = activity.aggregate(mn=Min('date'))['mn']
    if not first_day or (as_of - first_day).days < MIN_HISTORY_DAYS:
        return None

    days_30 = activity.filter(date__gt=cutoff_30).count()
    days_7 = activity.filter(date__gt=cutoff_7).count()
    days_14 = activity.filter(date__gt=cutoff_14).count()

    last_active = activity.aggregate(mx=Max('date'))['mx']
    gap = (as_of - last_active).days if last_active else 999

    total_days = activity.count()
    span = max((as_of - first_day).days, 1)
    regularity = total_days / span

    states = LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION)
    mastery_avg = states.aggregate(avg=Avg('p_mastery'))['avg'] or 0.0
    mastery_trend = _mastery_trend(profile, as_of)

    topics_touched = states.count()
    low_mastery_count = states.filter(p_mastery__lt=0.4).count()

    rev_30 = RevisionAttempt.objects.filter(
        profile=profile, answered_at__date__gt=cutoff_30)
    rev_total = rev_30.count()
    rev_correct = rev_30.filter(is_correct=True).count()
    revision_compliance = rev_total / max(topics_touched, 1)

    recs_30 = Recommendation.objects.filter(
        profile=profile, shown_at__date__gt=cutoff_30)
    recs_shown = recs_30.count()
    recs_accepted = recs_30.filter(accepted_at__isnull=False).count()
    rec_acceptance = recs_accepted / max(recs_shown, 1)

    return {
        'days_active_30': days_30,
        'days_active_7': days_7,
        'days_active_14': days_14,
        'gap_days': gap,
        'regularity': regularity,
        'mastery_avg': mastery_avg,
        'mastery_trend': mastery_trend,
        'topics_touched': topics_touched,
        'low_mastery_ratio': low_mastery_count / max(topics_touched, 1),
        'revision_total_30': rev_total,
        'revision_accuracy_30': rev_correct / max(rev_total, 1),
        'revision_compliance': revision_compliance,
        'rec_acceptance_rate': rec_acceptance,
        'account_age_days': span,
    }


FEATURE_NAMES = [
    'days_active_30', 'days_active_7', 'days_active_14', 'gap_days',
    'regularity', 'mastery_avg', 'mastery_trend', 'topics_touched',
    'low_mastery_ratio', 'revision_total_30', 'revision_accuracy_30',
    'revision_compliance', 'rec_acceptance_rate', 'account_age_days',
]


def _mastery_trend(profile, as_of):
    """Slope of mastery over last 30 days from Twin events."""
    cutoff = as_of - timedelta(days=30)
    events = LearnerSkillEvent.objects.filter(
        profile=profile, model_version=TWIN_VERSION,
        observed_at__date__gt=cutoff, observed_at__date__lte=as_of,
    ).order_by('observed_at').values_list('p_after', flat=True)
    vals = list(events[:200])
    if len(vals) < 3:
        return 0.0
    n = len(vals)
    x_mean = (n - 1) / 2
    y_mean = sum(vals) / n
    num = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(vals))
    den = sum((i - x_mean) ** 2 for i in range(n))
    return num / den if den else 0.0


def features_to_vector(feat_dict):
    """Convert feature dict to list in FEATURE_NAMES order."""
    return [feat_dict.get(k, 0.0) for k in FEATURE_NAMES]


def build_dataset(as_of=None):
    """Build labeled dataset from historical data, ordered by account creation date
    (earliest first) for temporal validation splits.
    Label: 1 if learner was inactive for DISENGAGEMENT_DAYS after as_of, 0 otherwise.
    Returns list of (features_vector, label) tuples."""
    from accounts.models import Profile
    from analytics.models import DailyActivity

    as_of = as_of or (date.today() - timedelta(days=DISENGAGEMENT_DAYS))
    label_end = as_of + timedelta(days=DISENGAGEMENT_DAYS)

    profiles = Profile.objects.filter(
        daily_activity__date__lte=as_of,
    ).distinct().order_by('user__date_joined')

    dataset = []
    for profile in profiles.iterator():
        feat = extract_features(profile, as_of)
        if feat is None:
            continue
        future_active = DailyActivity.objects.filter(
            profile=profile, date__gt=as_of, date__lte=label_end).exists()
        label = 0 if future_active else 1
        dataset.append((features_to_vector(feat), label))

    return dataset


# --- Logistic regression (pure Python) ---

def _sigmoid(z):
    if z > 500:
        return 1.0
    if z < -500:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def _dot(w, x):
    return sum(wi * xi for wi, xi in zip(w, x))


def _normalize(dataset):
    """Z-score normalize features. Returns (normalized_dataset, means, stds)."""
    if not dataset:
        return [], [], []
    n_features = len(dataset[0][0])
    means = [0.0] * n_features
    stds = [0.0] * n_features
    n = len(dataset)
    for x, _ in dataset:
        for j in range(n_features):
            means[j] += x[j]
    means = [m / n for m in means]
    for x, _ in dataset:
        for j in range(n_features):
            stds[j] += (x[j] - means[j]) ** 2
    stds = [math.sqrt(s / n) if s > 0 else 1.0 for s in stds]
    normalized = []
    for x, y in dataset:
        nx = [(x[j] - means[j]) / stds[j] for j in range(n_features)]
        normalized.append((nx, y))
    return normalized, means, stds


def train_logistic(dataset, epochs=200, lr=0.01, l2=0.01):
    """Train logistic regression with L2 regularization.
    Returns (weights, bias, means, stds, metrics)."""
    if not dataset:
        return None
    normalized, means, stds = _normalize(dataset)
    n_features = len(normalized[0][0])
    w = [0.0] * n_features
    b = 0.0
    n = len(normalized)

    for epoch in range(epochs):
        grad_w = [0.0] * n_features
        grad_b = 0.0
        loss = 0.0
        for x, y in normalized:
            p = _sigmoid(_dot(w, x) + b)
            err = p - y
            for j in range(n_features):
                grad_w[j] += err * x[j] / n + l2 * w[j]
            grad_b += err / n
            loss += -(y * math.log(max(p, 1e-15)) + (1 - y) * math.log(max(1 - p, 1e-15)))
        loss /= n
        for j in range(n_features):
            w[j] -= lr * grad_w[j]
        b -= lr * grad_b

    metrics = _evaluate(normalized, w, b)
    return w, b, means, stds, metrics


def predict_risk(features_dict, weights, bias, means, stds):
    """Predict dropout risk for one learner. Returns probability [0, 1]."""
    x = features_to_vector(features_dict)
    nx = [(x[j] - means[j]) / stds[j] for j in range(len(x))]
    return _sigmoid(_dot(weights, nx) + bias)


def _evaluate(normalized, w, b):
    """AUC, accuracy, log-loss on dataset."""
    preds = []
    total_loss = 0.0
    correct = 0
    for x, y in normalized:
        p = _sigmoid(_dot(w, x) + b)
        preds.append((p, y))
        total_loss += -(y * math.log(max(p, 1e-15)) + (1 - y) * math.log(max(1 - p, 1e-15)))
        if (p >= 0.5) == bool(y):
            correct += 1
    n = len(normalized)
    auc = _auc(preds)
    return {
        'auc': round(auc, 4),
        'accuracy': round(correct / n, 4) if n else 0,
        'log_loss': round(total_loss / n, 4) if n else 0,
        'n': n,
        'positives': sum(1 for _, y in normalized if y),
        'negatives': sum(1 for _, y in normalized if not y),
    }


def _auc(preds):
    """Compute AUC from (predicted_prob, actual_label) pairs."""
    if not preds:
        return 0.0
    pos = [(p, y) for p, y in preds if y == 1]
    neg = [(p, y) for p, y in preds if y == 0]
    if not pos or not neg:
        return 0.5
    concordant = 0
    tied = 0
    for pp, _ in pos:
        for np, _ in neg:
            if pp > np:
                concordant += 1
            elif pp == np:
                tied += 1
    total = len(pos) * len(neg)
    return (concordant + 0.5 * tied) / total


# --- k-means clustering (pure Python) ---

def kmeans(data, k=4, max_iter=50, seed=42):
    """k-means clustering. data = list of feature vectors.
    Returns (assignments, centroids)."""
    if not data or k < 1:
        return [], []
    rng = random.Random(seed)
    n = len(data)
    dim = len(data[0])
    if n <= k:
        return list(range(n)), [list(d) for d in data]

    indices = rng.sample(range(n), k)
    centroids = [list(data[i]) for i in indices]
    assignments = [0] * n

    for _ in range(max_iter):
        changed = False
        for i in range(n):
            dists = [_sq_dist(data[i], c) for c in centroids]
            best = dists.index(min(dists))
            if assignments[i] != best:
                assignments[i] = best
                changed = True

        new_centroids = [[0.0] * dim for _ in range(k)]
        counts = [0] * k
        for i in range(n):
            c = assignments[i]
            counts[c] += 1
            for j in range(dim):
                new_centroids[c][j] += data[i][j]
        for c in range(k):
            if counts[c]:
                for j in range(dim):
                    new_centroids[c][j] /= counts[c]
            else:
                new_centroids[c] = list(centroids[c])
        centroids = new_centroids
        if not changed:
            break

    return assignments, centroids


def _sq_dist(a, b):
    return sum((ai - bi) ** 2 for ai, bi in zip(a, b))


def silhouette_score(data, assignments, k):
    """Average silhouette coefficient. Returns float in [-1, 1]."""
    n = len(data)
    if n < 2 or k < 2:
        return 0.0

    clusters = defaultdict(list)
    for i, c in enumerate(assignments):
        clusters[c].append(i)

    total = 0.0
    for i in range(n):
        ci = assignments[i]
        same = clusters[ci]
        if len(same) <= 1:
            continue
        a_i = sum(_sq_dist(data[i], data[j]) ** 0.5 for j in same if j != i) / (len(same) - 1)
        b_i = float('inf')
        for ck in range(k):
            if ck == ci or not clusters[ck]:
                continue
            avg_d = sum(_sq_dist(data[i], data[j]) ** 0.5 for j in clusters[ck]) / len(clusters[ck])
            b_i = min(b_i, avg_d)
        if b_i == float('inf'):
            continue
        s_i = (b_i - a_i) / max(a_i, b_i) if max(a_i, b_i) > 0 else 0
        total += s_i

    return total / n


def find_best_k(data, k_range=range(2, 7), seed=42):
    """Try multiple k values, return best k by silhouette score."""
    best_k, best_score = 2, -1
    results = {}
    for k in k_range:
        if k >= len(data):
            break
        assignments, centroids = kmeans(data, k, seed=seed)
        score = silhouette_score(data, assignments, k)
        results[k] = round(score, 4)
        if score > best_score:
            best_score = score
            best_k = k
    return best_k, results


def segment_learners(profiles=None, k=None):
    """Cluster active learners into segments.
    Returns (assignments, centroids, feature_data, profile_ids, silhouette, k)."""
    from accounts.models import Profile

    if profiles is None:
        profiles = Profile.objects.filter(
            daily_activity__date__gt=date.today() - timedelta(days=60),
        ).distinct()

    data = []
    pids = []
    for profile in profiles.iterator():
        feat = extract_features(profile)
        if feat is None:
            continue
        data.append(features_to_vector(feat))
        pids.append(profile.id)

    if len(data) < 4:
        return None

    normalized, means, stds = _normalize([(d, 0) for d in data])
    norm_data = [x for x, _ in normalized]

    if k is None:
        k, _ = find_best_k(norm_data)

    assignments, centroids = kmeans(norm_data, k)
    sil = silhouette_score(norm_data, assignments, k)

    return {
        'assignments': assignments,
        'centroids': centroids,
        'means': means,
        'stds': stds,
        'profile_ids': pids,
        'silhouette': round(sil, 4),
        'k': k,
        'feature_names': FEATURE_NAMES,
    }


def describe_segments(result):
    """Generate human-readable segment descriptions from clustering result."""
    if result is None:
        return []
    segments = []
    k = result['k']
    assignments = result['assignments']
    centroids = result['centroids']
    pids = result['profile_ids']

    for c in range(k):
        members = [i for i, a in enumerate(assignments) if a == c]
        if not members:
            continue
        centroid = centroids[c]
        profile_ids = [pids[i] for i in members]

        feat_summary = {}
        for j, name in enumerate(FEATURE_NAMES):
            raw_vals = [centroids[c][j] * result['stds'][j] + result['means'][j]]
            feat_summary[name] = round(raw_vals[0], 3)

        label = _auto_label(feat_summary)
        segments.append({
            'segment_id': c,
            'label': label,
            'size': len(members),
            'profile_ids': profile_ids,
            'centroid_features': feat_summary,
        })
    return segments


def _auto_label(feat):
    """Heuristic label based on centroid features."""
    gap = feat.get('gap_days', 0)
    days_30 = feat.get('days_active_30', 0)
    mastery = feat.get('mastery_avg', 0)
    trend = feat.get('mastery_trend', 0)

    if gap > 10:
        return 'at_risk'
    if days_30 > 20 and mastery > 0.7:
        return 'high_performer'
    if days_30 > 15 and trend > 0:
        return 'steady_learner'
    if days_30 < 5:
        return 'inactive'
    return 'developing'


def temporal_validation(dataset, n_folds=5):
    """Temporal cross-validation: train on earlier data, test on later.
    Returns list of fold metrics."""
    if len(dataset) < 20:
        return []
    fold_size = len(dataset) // n_folds
    results = []
    for i in range(1, n_folds):
        train = dataset[:fold_size * i]
        test = dataset[fold_size * i:fold_size * (i + 1)]
        if not test or sum(y for _, y in train) < 2 or sum(y for _, y in test) < 1:
            continue
        result = train_logistic(train)
        if result is None:
            continue
        w, b, means, stds, _ = result
        norm_test = []
        for x, y in test:
            nx = [(x[j] - means[j]) / stds[j] for j in range(len(x))]
            norm_test.append((nx, y))
        metrics = _evaluate(norm_test, w, b)
        results.append({'fold': i, **metrics})
    return results
