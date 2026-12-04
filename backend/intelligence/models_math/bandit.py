"""Multi-armed bandits for future action-choice experiments (spec B §1.9). Not used for
production decisions: the spec requires offline evaluation and a controlled experiment
first, and rewards must be learning outcomes, not engagement.

stats: {arm: (pulls, total_reward)} with rewards in [0, 1].
"""
import math

MODEL_VERSION = 'bandit-1.0.0'


def epsilon_greedy(stats, rng, epsilon=0.1):
    arms = list(stats)
    if rng.random() < epsilon:
        return rng.choice(arms)
    return max(arms, key=lambda a: stats[a][1] / stats[a][0] if stats[a][0] else 0.0)


def ucb1(stats, c=math.sqrt(2)):
    """UCB(a) = mean(a) + c * sqrt(ln N / n_a); untried arms first."""
    for arm, (n, _) in stats.items():
        if n == 0:
            return arm
    total = sum(n for n, _ in stats.values())
    return max(stats, key=lambda a: stats[a][1] / stats[a][0] + c * math.sqrt(math.log(total) / stats[a][0]))


def thompson(stats, rng):
    """Beta(1 + successes, 1 + failures) sample per arm."""
    return max(stats, key=lambda a: rng.betavariate(1 + stats[a][1], 1 + stats[a][0] - stats[a][1]))


def replay(policy, logged):
    """Offline replay estimate (Li et al. 2011): logged = [(action, reward)] collected under a
    uniformly random logging policy; count only rounds where policy agrees. Returns (value, n)."""
    stats, total, matched = {}, 0.0, 0
    arms = sorted({a for a, _ in logged})
    for arm in arms:
        stats[arm] = (0, 0.0)
    for action, reward in logged:
        if policy(stats) != action:
            continue
        n, r = stats[action]
        stats[action] = (n + 1, r + reward)
        total += reward
        matched += 1
    return (total / matched if matched else None), matched


def evaluate_all(logged, seed=42):
    """Run all policies on logged data. Returns {policy_name: (avg_reward, n_matched)}."""
    import random as _random
    rng = _random.Random(seed)
    arms = sorted({a for a, _ in logged})
    if len(arms) < 2:
        return {}

    def _eg(stats):
        return epsilon_greedy(stats, rng, 0.1)

    def _eg2(stats):
        return epsilon_greedy(stats, rng, 0.2)

    def _ucb(stats):
        return ucb1(stats)

    def _ts(stats):
        return thompson(stats, rng)

    return {
        'epsilon_greedy_01': replay(_eg, logged),
        'epsilon_greedy_02': replay(_eg2, logged),
        'ucb1': replay(_ucb, logged),
        'thompson': replay(_ts, logged),
    }
