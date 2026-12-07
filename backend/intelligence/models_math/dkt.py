"""Deep Knowledge Tracing — minimal RNN (Phase 5). Pure Python, no external ML deps.

Single-layer Elman RNN with sigmoid output. Trained by BPTT on learner sequences.
Input: one-hot(skill, correct/incorrect) → hidden → P(next correct per skill).

This is a *shadow model*: it runs alongside BKT and must beat it on held-out log-loss
before it replaces BKT in production. Evidence gate: 100K+ observations.
"""
import math
import random

MODEL_VERSION = 'dkt-rnn-1.0.0'


def _sig(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def _tanh(z):
    z = max(-30.0, min(30.0, z))
    e = math.exp(2 * z)
    return (e - 1) / (e + 1)


class DKTModel:
    """Minimal Elman RNN for knowledge tracing.
    n_skills: number of distinct skills.
    hidden_size: RNN hidden dimension.
    Input dimension: 2 * n_skills (one-hot skill x {correct, incorrect}).
    Output dimension: n_skills (P(correct) per skill)."""

    def __init__(self, n_skills, hidden_size=32, seed=42):
        self.n_skills = n_skills
        self.hidden_size = hidden_size
        rng = random.Random(seed)

        def rand_mat(rows, cols, scale=0.1):
            return [[rng.gauss(0, scale) for _ in range(cols)] for _ in range(rows)]

        input_dim = 2 * n_skills
        self.W_ih = rand_mat(hidden_size, input_dim)
        self.W_hh = rand_mat(hidden_size, hidden_size)
        self.b_h = [0.0] * hidden_size
        self.W_out = rand_mat(n_skills, hidden_size)
        self.b_out = [0.0] * n_skills

    def forward_sequence(self, sequence):
        """sequence: [(skill_idx, is_correct), ...].
        Returns list of (output_probs, hidden_state) per timestep."""
        h = [0.0] * self.hidden_size
        results = []
        for skill, correct in sequence:
            x = self._encode(skill, correct)
            h_new = [0.0] * self.hidden_size
            for i in range(self.hidden_size):
                z = self.b_h[i]
                for j in range(len(x)):
                    z += self.W_ih[i][j] * x[j]
                for j in range(self.hidden_size):
                    z += self.W_hh[i][j] * h[j]
                h_new[i] = _tanh(z)
            h = h_new
            out = [0.0] * self.n_skills
            for i in range(self.n_skills):
                z = self.b_out[i]
                for j in range(self.hidden_size):
                    z += self.W_out[i][j] * h[j]
                out[i] = _sig(z)
            results.append((list(out), list(h)))
        return results

    def predict_next(self, history):
        """Given history [(skill, correct), ...], predict P(correct) per skill."""
        if not history:
            return [0.5] * self.n_skills
        results = self.forward_sequence(history)
        return results[-1][0]

    def _encode(self, skill, correct):
        x = [0.0] * (2 * self.n_skills)
        if correct:
            x[skill] = 1.0
        else:
            x[self.n_skills + skill] = 1.0
        return x


def train_dkt(sequences, n_skills, hidden_size=32, epochs=20, lr=0.01, seed=42):
    """Train DKT on learner sequences.
    sequences: [[(skill_idx, is_correct), ...], ...] per learner.
    Returns trained DKTModel and training metrics."""
    model = DKTModel(n_skills, hidden_size, seed)
    best_loss = float('inf')

    for epoch in range(epochs):
        total_loss = 0.0
        n_preds = 0
        rng = random.Random(seed + epoch)
        order = list(range(len(sequences)))
        rng.shuffle(order)

        for seq_idx in order:
            seq = sequences[seq_idx]
            if len(seq) < 2:
                continue
            results = model.forward_sequence(seq[:-1])
            grads = _compute_gradients(model, seq, results)
            _apply_gradients(model, grads, lr)

            for t in range(len(seq) - 1):
                skill_next, correct_next = seq[t + 1]
                p = results[t][0][skill_next]
                p = max(1e-12, min(1 - 1e-12, p))
                total_loss += -(correct_next * math.log(p) + (1 - correct_next) * math.log(1 - p))
                n_preds += 1

        avg_loss = total_loss / max(n_preds, 1)
        if avg_loss < best_loss:
            best_loss = avg_loss

    return model, {'log_loss': round(best_loss, 4), 'n_sequences': len(sequences), 'epochs': epochs}


def _compute_gradients(model, seq, results):
    """BPTT through the full Elman RNN (output + hidden layers)."""
    n_skills = model.n_skills
    hidden = model.hidden_size
    input_dim = 2 * n_skills
    T = len(seq) - 1
    if T <= 0:
        return {
            'W_out': [[0.0] * hidden for _ in range(n_skills)],
            'b_out': [0.0] * n_skills,
            'W_ih': [[0.0] * input_dim for _ in range(hidden)],
            'W_hh': [[0.0] * hidden for _ in range(hidden)],
            'b_h': [0.0] * hidden,
        }

    grad_W_out = [[0.0] * hidden for _ in range(n_skills)]
    grad_b_out = [0.0] * n_skills
    grad_W_ih = [[0.0] * input_dim for _ in range(hidden)]
    grad_W_hh = [[0.0] * hidden for _ in range(hidden)]
    grad_b_h = [0.0] * hidden

    dh_next = [0.0] * hidden

    for t in range(T - 1, -1, -1):
        skill_next, correct_next = seq[t + 1]
        p = results[t][0][skill_next]
        p = max(1e-12, min(1 - 1e-12, p))
        dl_dp = -correct_next / p + (1 - correct_next) / (1 - p)
        dp_dz = p * (1 - p)
        dl_dz = dl_dp * dp_dz

        h = results[t][1]
        for j in range(hidden):
            grad_W_out[skill_next][j] += dl_dz * h[j]
        grad_b_out[skill_next] += dl_dz

        dh = [0.0] * hidden
        for j in range(hidden):
            dh[j] = dl_dz * model.W_out[skill_next][j] + dh_next[j]

        dtanh = [dh[i] * (1.0 - h[i] * h[i]) for i in range(hidden)]

        x = model._encode(seq[t][0], seq[t][1])
        for i in range(hidden):
            for j in range(input_dim):
                grad_W_ih[i][j] += dtanh[i] * x[j]
            grad_b_h[i] += dtanh[i]

        h_prev = results[t - 1][1] if t > 0 else [0.0] * hidden
        for i in range(hidden):
            for j in range(hidden):
                grad_W_hh[i][j] += dtanh[i] * h_prev[j]

        dh_next = [0.0] * hidden
        for j in range(hidden):
            for i in range(hidden):
                dh_next[j] += dtanh[i] * model.W_hh[i][j]

        max_norm = 5.0
        norm = sum(d * d for d in dh_next) ** 0.5
        if norm > max_norm:
            scale = max_norm / norm
            dh_next = [d * scale for d in dh_next]

    return {
        'W_out': grad_W_out, 'b_out': grad_b_out,
        'W_ih': grad_W_ih, 'W_hh': grad_W_hh, 'b_h': grad_b_h,
    }


def _apply_gradients(model, grads, lr):
    """Apply gradients to all parameter matrices with gradient clipping."""
    max_grad = 1.0
    for i in range(model.n_skills):
        for j in range(model.hidden_size):
            g = max(-max_grad, min(max_grad, grads['W_out'][i][j]))
            model.W_out[i][j] -= lr * g
        g = max(-max_grad, min(max_grad, grads['b_out'][i]))
        model.b_out[i] -= lr * g

    input_dim = 2 * model.n_skills
    for i in range(model.hidden_size):
        for j in range(input_dim):
            g = max(-max_grad, min(max_grad, grads['W_ih'][i][j]))
            model.W_ih[i][j] -= lr * g
        for j in range(model.hidden_size):
            g = max(-max_grad, min(max_grad, grads['W_hh'][i][j]))
            model.W_hh[i][j] -= lr * g
        g = max(-max_grad, min(max_grad, grads['b_h'][i]))
        model.b_h[i] -= lr * g


def compare_dkt_bkt(sequences, n_skills, train_ratio=0.7, seed=42):
    """Compare DKT vs real BKT on held-out sequences.
    Both models trained on the same train split, evaluated on the same test split.
    Returns comparison metrics."""
    from . import evaluation
    from .bkt import BKTParams, predict_correct, update, fit_grid

    if len(sequences) < 10:
        return {'error': 'insufficient_data', 'n_sequences': len(sequences)}

    rng = random.Random(seed)
    indices = list(range(len(sequences)))
    rng.shuffle(indices)
    split = int(len(indices) * train_ratio)
    train_idx = indices[:split]
    test_idx = indices[split:]

    train_seqs = [sequences[i] for i in train_idx]
    test_seqs = [sequences[i] for i in test_idx]

    model, train_metrics = train_dkt(train_seqs, n_skills, seed=seed)

    bkt_train_by_skill = {}
    for seq in train_seqs:
        for skill, correct in seq:
            bkt_train_by_skill.setdefault(skill, []).append([(correct, 1.0)])
    bkt_params = {}
    for skill in range(n_skills):
        skill_seqs = bkt_train_by_skill.get(skill, [])
        if len(skill_seqs) >= 5:
            bkt_params[skill] = fit_grid(skill_seqs)
        else:
            bkt_params[skill] = BKTParams()

    dkt_y, dkt_p, bkt_y, bkt_p = [], [], [], []
    for seq in test_seqs:
        if len(seq) < 2:
            continue
        results = model.forward_sequence(seq[:-1])
        for t in range(len(seq) - 1):
            skill, correct = seq[t + 1]
            dkt_y.append(correct)
            dkt_p.append(max(1e-12, min(1 - 1e-12, results[t][0][skill])))

        bkt_mastery = {}
        for t in range(1, len(seq)):
            skill, correct = seq[t]
            params = bkt_params.get(skill, BKTParams())
            p_m = bkt_mastery.get(skill, params.p_init)
            bkt_y.append(correct)
            bkt_p.append(max(1e-12, min(1 - 1e-12, predict_correct(p_m, params))))
            bkt_mastery[skill] = update(p_m, correct, params)

    result = {}
    if dkt_y:
        result['dkt'] = evaluation.report(dkt_y, dkt_p)
    if bkt_y:
        result['bkt'] = evaluation.report(bkt_y, bkt_p)
    result['dkt_wins'] = (result.get('dkt', {}).get('log_loss', 999) <
                          result.get('bkt', {}).get('log_loss', 999))
    return result
