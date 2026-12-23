#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): the statistics behind every reported number.

Decisions (docs/BENCHMARK.md, "Statistics"; review "Robustness protocol" and "Threats to validity"):

  main interval      a Bayesian credible interval from a hierarchical model with a random effect per cluster
                     (building by default; walk on request). bayes_evals (Bowyer et al. 2025) installs in the stats
                     environment but has no clustered model (only independent Beta-Bernoulli and an unclustered paired
                     comparison), so the model is our own:
                       proportion   beta-binomial: k_c ~ Binomial(n_c, p_c), p_c ~ Beta(mu kappa, (1 - mu) kappa);
                                    estimand mu (the mean accuracy over clusters drawn from the same population);
                                    prior mu ~ Beta(1, 1), ICC rho = 1 / (1 + kappa) ~ Uniform(0, 1)
                       paired diff  Dirichlet-multinomial over (A right & B wrong, A wrong & B right, same) per cluster,
                                    mean shares m ~ Dirichlet(1, 1, 1), same ICC prior; estimand m_A - m_B = acc_A - acc_B
                       stratified   (balanced accuracy and other means of per-class proportions) the per-stratum posteriors
                                    combined by Monte Carlo with comonotone coupling (conservative; see hier_stratified)
                     posteriors by deterministic quadrature on a refined grid (no MCMC, no seed dependence beyond the
                     Monte-Carlo combination of strata, which uses a fixed seed).
                     Fractional counts (the mean of 3 samples per item) enter the same likelihoods through the gamma
                     function (a quasi-likelihood; the mean of 3 samples varies less than one Bernoulli answer, so this
                     is conservative).
  unclustered        Wilson score interval (one item per cluster, or a single unclustered proportion)
  sensitivity check  cluster bootstrap: resample clusters, then items within each drawn cluster (two-stage), 2,000
                     resamples, seed 20261209; percentile interval. A disagreement with the main interval is flagged
                     (endpoints differ by more than 25% of the main interval's width, or the bootstrap interval is
                     narrower than half of it).
  comparisons        paired differences on the same items (Bayesian paired model; bootstrap check), two-sided
                     posterior tail probability 2 min(P(d > 0), P(d < 0)) as the p-value; Holm over a pre-specified
                     list, Benjamini-Hochberg for exploratory breakdowns.
  ranks              rank intervals from the joint cluster bootstrap (every model scored on the same resamples).
  power              smallest detectable paired difference per family by simulation on the test split's cluster
                     structure, with the discordance and ICC taken from trial-run outputs (validate / power below).

  $PYS scripts/final_stats.py validate --out results/scores/stats_validation   # coverage simulation
  $PYS scripts/final_stats.py selftest

PYS = .venv_stats/bin/python (numpy, scipy, scikit-learn, statsmodels, numpyro, bayes_evals,
open_clip; requirements/stats.txt). The functions also run in the main environment (numpy + scipy).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.special import expit, gammaln, logit
from scipy.stats import norm

SEED = 20261209
BOOT = 2000
ALPHA = 0.05
DRAWS = 4000
MIN_CLUSTERS = 5            # fewer clusters: the interval is reported but marked unreliable
LOGK = (math.log(0.05), math.log(1e5))
EDGE = 12.0                 # logit grid half-range (p from 6e-6 to 1 - 6e-6)
FLAG_SHIFT, FLAG_NARROW = 0.25, 0.5


# ── priors ────────────────────────────────────────────────────────────────────
def log_prior_kappa(logk, prior="uniform_icc"):
    """Log prior density of log kappa. uniform_icc: rho = 1/(1 + kappa) ~ U(0, 1), i.e. p(kappa) = (1 + kappa)^-2;
    bda: p(mu, kappa) ~ kappa^(-3/2) (Gelman et al., BDA3 ch. 5, (alpha + beta)^(-5/2)); loguniform: flat in log kappa."""
    k = np.exp(logk)
    if prior == "uniform_icc":
        return logk - 2 * np.log1p(k)
    if prior == "bda":
        return -0.5 * logk
    if prior == "loguniform":
        return np.zeros_like(logk)
    if prior == "beta13_icc":          # rho ~ Beta(1, 3): p(kappa) ~ kappa^2 / (1 + kappa)^4
        return 3 * logk - 4 * np.log1p(k)
    raise ValueError(prior)


# ── unclustered ───────────────────────────────────────────────────────────────
def wilson(k, n, alpha=ALPHA):
    """Wilson score interval for k successes in n (k may be fractional)."""
    if n <= 0:
        return None
    z = norm.ppf(1 - alpha / 2)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(max(p * (1 - p) / n + z * z / (4 * n * n), 0.0)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


# ── grouped data ──────────────────────────────────────────────────────────────
def _groups(*arrays):
    """Unique rows of per-cluster count vectors with their multiplicities (clusters with identical counts share one
    likelihood evaluation)."""
    rows = defaultdict(int)
    for r in zip(*[np.asarray(a, float) for a in arrays]):
        rows[tuple(round(x, 9) for x in r)] += 1
    return [(np.array(k), c) for k, c in rows.items()]


def _weighted_quantiles(values, weights, qs):
    order = np.argsort(values)
    v, w = values[order], weights[order]
    c = np.cumsum(w)
    c = c / c[-1]
    return [float(np.interp(q, c, v)) for q in qs]


# ── hierarchical proportion (beta-binomial) ───────────────────────────────────
def _bb_logpost(groups, lm, lk, prior):
    mu = expit(lm)[:, None]
    kap = np.exp(lk)[None, :]
    a, b = mu * kap, (1 - mu) * kap
    base = gammaln(kap) - gammaln(a) - gammaln(b)
    ll = np.zeros((lm.size, lk.size))
    for (k, n), c in groups:
        ll += c * (gammaln(k + a) + gammaln(n - k + b) - gammaln(n + kap) + base)
    # mu ~ Beta(1, 1) in logit coordinates: density mu (1 - mu)
    lp = (np.log(mu) + np.log1p(-mu)) + log_prior_kappa(lk, prior)[None, :]
    return ll + lp


def _refine(marg, grid, n_new, pad=2, tol=1e-12):
    keep = np.nonzero(marg > tol * marg.max())[0]
    lo, hi = max(keep[0] - pad, 0), min(keep[-1] + pad, grid.size - 1)
    return np.linspace(grid[lo], grid[hi], n_new)


def hier_proportion(k, n, alpha=ALPHA, prior="uniform_icc", draws=0, seed=SEED):
    """Posterior of mu for per-cluster counts k (successes, may be fractional) out of n.

    Returns {"mean", "median", "ci", "pooled", "n", "clusters", "method"} (+ "draws" when draws > 0)."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    keep = n > 0
    k, n = k[keep], n[keep]
    if not n.size:
        return None
    out = {"pooled": float(k.sum() / n.sum()), "n": float(n.sum()), "clusters": int(n.size)}
    groups = _groups(k, n)
    lm = np.linspace(-EDGE, EDGE, 241)
    lk = np.linspace(*LOGK, 50)
    lp = _bb_logpost(groups, lm, lk, prior)
    post = np.exp(lp - lp.max())
    lm = _refine(post.sum(1), lm, 801)
    lk = _refine(post.sum(0), lk, 80)
    lp = _bb_logpost(groups, lm, lk, prior)
    post = np.exp(lp - lp.max())
    post /= post.sum()
    marg = post.sum(1)
    step = lm[1] - lm[0]
    edges = np.concatenate([[lm[0] - step / 2], lm + step / 2])
    cdf = np.concatenate([[0.0], np.cumsum(marg)])
    q = lambda p: float(expit(np.interp(p, cdf, edges)))
    out.update(mean=float((marg * expit(lm)).sum()), median=q(0.5), ci=[q(alpha / 2), q(1 - alpha / 2)],
               method="hierarchical beta-binomial" + ("" if n.size >= MIN_CLUSTERS else f" (< {MIN_CLUSTERS} clusters)"))
    if draws:
        rng = np.random.default_rng(seed)
        idx = rng.choice(marg.size, size=draws, p=marg)
        out["draws"] = expit(lm[idx] + rng.uniform(-step / 2, step / 2, size=draws))
    return out


def proportion(k, n, clustered=True, **kw):
    """Main interval for a proportion: hierarchical when the data are clustered (some cluster has > 1 item), else
    Wilson."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    if not clustered or (n.size and n.max() <= 1):
        tot_k, tot_n = float(k.sum()), float(n.sum())
        if tot_n <= 0:
            return None
        return {"pooled": tot_k / tot_n, "mean": tot_k / tot_n, "median": tot_k / tot_n, "ci": wilson(tot_k, tot_n),
                "n": tot_n, "clusters": int((n > 0).sum()), "method": "Wilson"}
    return hier_proportion(k, n, **kw)


# ── hierarchical paired difference (Dirichlet-multinomial) ────────────────────
def _dm_logpost(groups, ls, lr, lk, prior):
    s = expit(ls)[:, None, None]
    r = expit(lr)[None, :, None]
    kap = np.exp(lk)[None, None, :]
    mu_, mv_, mz_ = s * r, s * (1 - r), (1 - s) + 0 * r
    au, av, az = kap * mu_, kap * mv_, kap * mz_
    base = gammaln(kap) - gammaln(au) - gammaln(av) - gammaln(az)
    ll = np.zeros((ls.size, lr.size, lk.size))
    for (u, v, n), c in groups:
        ll += c * (gammaln(u + au) + gammaln(v + av) + gammaln(n - u - v + az) - gammaln(n + kap) + base)
    # m ~ Dirichlet(1, 1, 1) -> p(s, r) ~ s; in logit coordinates times s (1 - s) r (1 - r)
    lp = (2 * np.log(s) + np.log1p(-s)) + (np.log(r) + np.log1p(-r)) + log_prior_kappa(lk, prior)[None, None, :]
    return ll + lp


def hier_paired(u, v, n, alpha=ALPHA, prior="uniform_icc", draws=0, seed=SEED):
    """Posterior of d = acc_A - acc_B from per-cluster counts: u = A right & B wrong, v = A wrong & B right, n = items
    (fractional counts allowed). Returns {"diff" (observed), "mean", "ci", "p_gt0", "p_two_sided", ...}."""
    u, v, n = (np.asarray(x, float) for x in (u, v, n))
    keep = n > 0
    u, v, n = u[keep], v[keep], n[keep]
    if not n.size:
        return None
    groups = _groups(u, v, n)
    ls, lr, lk = np.linspace(-EDGE, EDGE, 81), np.linspace(-EDGE, EDGE, 81), np.linspace(*LOGK, 30)
    lp = _dm_logpost(groups, ls, lr, lk, prior)
    post = np.exp(lp - lp.max())
    ls = _refine(post.sum((1, 2)), ls, 91)
    lr = _refine(post.sum((0, 2)), lr, 91)
    lk = _refine(post.sum((0, 1)), lk, 40)
    lp = _dm_logpost(groups, ls, lr, lk, prior)
    post = np.exp(lp - lp.max())
    post /= post.sum()
    m2 = post.sum(2)                                            # (s, r)
    s, r = expit(ls)[:, None], expit(lr)[None, :]
    d = (s * (2 * r - 1)).ravel()
    w = m2.ravel()
    lo, med, hi = _weighted_quantiles(d, w, [alpha / 2, 0.5, 1 - alpha / 2])
    p_gt = float(w[d > 0].sum())
    p_lt = float(w[d < 0].sum())
    out = {"diff": float((u.sum() - v.sum()) / n.sum()), "mean": float((w * d).sum()), "median": med, "ci": [lo, hi],
           "p_gt0": p_gt, "p_two_sided": float(min(1.0, 2 * min(p_gt, p_lt))), "n": float(n.sum()),
           "clusters": int(n.size),
           "method": "hierarchical Dirichlet-multinomial (paired)" + ("" if n.size >= MIN_CLUSTERS else f" (< {MIN_CLUSTERS} clusters)")}
    if draws:
        rng = np.random.default_rng(seed)
        out["draws"] = d[rng.choice(d.size, size=draws, p=w)]
    return out


# ── stratified (balanced accuracy and other means of per-class proportions) ───
COUPLING = "comonotone"


def hier_stratified(strata, alpha=ALPHA, prior="uniform_icc", seed=SEED, paired=False, coupling=None):
    """strata: list of per-stratum cluster counts, (k, n) for a proportion or (u, v, n) for a paired difference.
    The statistic is the unweighted mean over strata (balanced accuracy = mean recall over gold classes). Its posterior
    combines the per-stratum hierarchical posteriors. coupling "comonotone" (default) pairs the strata's posterior
    draws by rank: the maximal positive dependence, which bounds the spread of the mean from above, so the interval is
    conservative whatever the (unmodelled) correlation of the building effects across classes; "independent" pairs
    them at random (narrower; undercovers when classes share building effects: coverage validation 0.91-0.97)."""
    coupling = coupling or COUPLING
    fn = hier_paired if paired else hier_proportion
    posts = [fn(*s, alpha=alpha, prior=prior, draws=DRAWS, seed=seed + i) for i, s in enumerate(strata)]
    posts = [p for p in posts if p]
    if not posts:
        return None
    draws = [np.sort(p["draws"]) if coupling == "comonotone" else p["draws"] for p in posts]
    d = np.mean(draws, axis=0)
    obs = float(np.mean([p["diff" if paired else "pooled"] for p in posts]))
    out = {("diff" if paired else "pooled"): obs, "mean": float(d.mean()), "median": float(np.median(d)),
           "ci": [float(np.quantile(d, alpha / 2)), float(np.quantile(d, 1 - alpha / 2))], "strata": len(posts),
           "clusters": max(p["clusters"] for p in posts), "n": float(sum(p["n"] for p in posts)),
           "method": f"stratified ({len(posts)}, {coupling}) " + posts[0]["method"]}
    if paired:
        p_gt, p_lt = float((d > 0).mean()), float((d < 0).mean())
        out.update(p_gt0=p_gt, p_two_sided=float(min(1.0, 2 * min(p_gt, p_lt))))
    return out


# ── cluster bootstrap ─────────────────────────────────────────────────────────
class Resampler:
    """Index resamples of records grouped by cluster: clusters with replacement, then (two_stage) records within each
    drawn cluster with replacement. One Resampler per record set: every model scored on the same resamples (paired
    differences and rank intervals use the same draws)."""

    _cache = {}

    def __init__(self, clusters, B=BOOT, seed=SEED, two_stage=True):
        clusters = list(clusters)
        key = (tuple(clusters), B, seed, two_stage)
        self.B, self.n = B, len(clusters)
        if key in Resampler._cache:
            self.samples = Resampler._cache[key]
            return
        by = defaultdict(list)
        for i, c in enumerate(clusters):
            by[c].append(i)
        groups = [np.array(v) for _, v in sorted(by.items(), key=lambda kv: str(kv[0]))]
        rng = np.random.default_rng(seed)
        out = []
        for _ in range(B):
            pick = rng.integers(0, len(groups), size=len(groups))
            if two_stage:
                out.append(np.concatenate([g[rng.integers(0, g.size, size=g.size)] for g in (groups[j] for j in pick)]))
            else:
                out.append(np.concatenate([groups[j] for j in pick]))
        self.samples = out
        Resampler._cache[key] = out
        self.n_clusters = len(groups)

    def distribution(self, stat):
        """stat(index array) -> float or None, for every resample."""
        vals = [stat(ix) for ix in self.samples]
        return np.array([v for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))], float)


def percentile_ci(dist, alpha=ALPHA):
    if dist is None or not len(dist):
        return None
    return [float(np.quantile(dist, alpha / 2)), float(np.quantile(dist, 1 - alpha / 2))]


def bootstrap_p(dist):
    """Two-sided bootstrap p-value of a difference: 2 min(share <= 0, share >= 0)."""
    if dist is None or not len(dist):
        return None
    return float(min(1.0, 2 * min((dist <= 0).mean(), (dist >= 0).mean())))


def cluster_bootstrap(values, clusters, B=BOOT, seed=SEED, two_stage=True, stat=None):
    """Percentile interval of stat (default: mean) over a cluster bootstrap of item-level values."""
    values = np.asarray(values, float)
    rs = Resampler(clusters, B, seed, two_stage)
    stat = stat or (lambda ix: float(values[ix].mean()))
    return percentile_ci(rs.distribution(stat))


def disagreement(main_ci, boot_ci):
    """Flag when the bootstrap check disagrees with the main interval (see module doc)."""
    if not main_ci or not boot_ci:
        return None
    w = main_ci[1] - main_ci[0]
    if w <= 0:
        return abs(boot_ci[0] - main_ci[0]) > 1e-9 or abs(boot_ci[1] - main_ci[1]) > 1e-9
    wb = boot_ci[1] - boot_ci[0]
    return bool(max(abs(boot_ci[0] - main_ci[0]), abs(boot_ci[1] - main_ci[1])) > FLAG_SHIFT * w or wb < FLAG_NARROW * w)


# ── multiplicity ──────────────────────────────────────────────────────────────
def holm(pvals):
    """Holm step-down adjusted p-values (same order as given; None stays None)."""
    idx = [i for i, p in enumerate(pvals) if p is not None]
    m = len(idx)
    adj = [None] * len(pvals)
    running = 0.0
    for rank, i in enumerate(sorted(idx, key=lambda i: pvals[i])):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def benjamini_hochberg(pvals):
    """BH step-up adjusted p-values (q-values; same order as given; None stays None)."""
    idx = [i for i, p in enumerate(pvals) if p is not None]
    m = len(idx)
    adj = [None] * len(pvals)
    running = 1.0
    for rank, i in reversed(list(enumerate(sorted(idx, key=lambda i: pvals[i])))):
        running = min(running, pvals[i] * m / (rank + 1))
        adj[i] = min(1.0, running)
    return adj


# ── ranks ─────────────────────────────────────────────────────────────────────
def rank_intervals(score_dists, higher_is_better=True, alpha=ALPHA):
    """score_dists: {model: bootstrap distribution on the SAME resamples (equal length)}. Rank 1 = best; ties take
    the best rank. Returns {model: {"rank_ci": [lo, hi], "median_rank": r}}."""
    names = list(score_dists)
    if not names:
        return {}
    mat = np.vstack([score_dists[m] for m in names])          # models x resamples
    if not higher_is_better:
        mat = -mat
    ranks = np.empty_like(mat)
    for j in range(mat.shape[1]):
        col = mat[:, j]
        ranks[:, j] = [1 + int((col > x + 1e-12).sum()) for x in col]
    return {m: {"rank_ci": [int(np.quantile(ranks[i], alpha / 2, method="lower")),
                            int(np.quantile(ranks[i], 1 - alpha / 2, method="higher"))],
                "median_rank": float(np.median(ranks[i]))} for i, m in enumerate(names)}


# ── power ─────────────────────────────────────────────────────────────────────
def simulate_paired(sizes, delta, discord, icc, rng):
    """Per-cluster (u, v, n) for a test structure (items per cluster), a true difference delta = m_u - m_v, a
    discordance s = m_u + m_v and a cluster ICC (Dirichlet-multinomial with kappa = 1/icc - 1)."""
    s = max(discord, abs(delta) + 1e-6)
    mu_, mv_ = (s + delta) / 2, (s - delta) / 2
    m = np.array([mu_, mv_, 1 - s])
    kap = (1 / icc - 1) if icc > 0 else None
    u, v = [], []
    for n in sizes:
        p = rng.dirichlet(kap * m) if kap else m
        x = rng.multinomial(n, p)
        u.append(x[0]); v.append(x[1])
    return np.array(u, float), np.array(v, float), np.array(sizes, float)


def detect_bootstrap(u, v, n, alpha, B, rng):
    """Cluster bootstrap (clusters only, then multinomial within: equivalent to the two-stage draw for counts) of the
    paired difference; detected when the percentile interval excludes 0."""
    C = n.size
    pick = rng.integers(0, C, size=(B, C))
    uu, vv, nn = u[pick], v[pick], n[pick]
    # second stage: items within each drawn cluster with replacement
    probs = np.stack([uu / np.maximum(nn, 1), vv / np.maximum(nn, 1)], -1)
    draws_u = rng.binomial(nn.astype(int), np.clip(probs[..., 0], 0, 1))
    rest = nn - draws_u
    pv = np.clip(probs[..., 1] / np.maximum(1 - probs[..., 0], 1e-12), 0, 1)
    draws_v = rng.binomial(rest.astype(int), pv)
    d = (draws_u.sum(1) - draws_v.sum(1)) / nn.sum(1)
    lo, hi = np.quantile(d, [alpha / 2, 1 - alpha / 2])
    return lo > 0 or hi < 0


def power_curve(sizes, discord, icc, deltas=None, sims=400, B=400, alpha=ALPHA, m_comparisons=1, seed=SEED):
    """Power of the paired cluster-bootstrap test for each true difference (Bonferroni alpha / m: the first Holm step,
    the conservative end). Returns [(delta, power)] and the smallest delta with power >= 0.8."""
    deltas = deltas if deltas is not None else [round(x, 3) for x in np.arange(0.02, 0.41, 0.02)]
    rng = np.random.default_rng(seed)
    a = alpha / m_comparisons
    curve = []
    for dlt in deltas:
        hits = sum(detect_bootstrap(*simulate_paired(sizes, dlt, discord, icc, rng), a, B, rng) for _ in range(sims))
        curve.append((dlt, hits / sims))
    mdd = next((d for d, p in curve if p >= 0.8), None)
    return {"curve": curve, "mdd80": mdd, "alpha_per_test": a, "sims": sims, "B": B, "clusters": len(sizes),
            "items": int(sum(sizes)), "discordance": discord, "icc": icc}


def estimate_discord_icc(a, b, clusters):
    """Trial-run estimates for the power simulation from two models' item scores (0/1 or fractions) on the same
    items: discordance share and the ICC of the paired outcome (one-way ANOVA estimator on the discordance indicator,
    floored at 0.01)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    disc = np.abs(a - b)
    by = defaultdict(list)
    for x, c in zip(disc, clusters):
        by[c].append(x)
    groups = [np.array(v) for v in by.values()]
    k = len(groups)
    N = sum(g.size for g in groups)
    grand = disc.mean()
    if k < 2 or N <= k:
        return float(grand), 0.05
    msb = sum(g.size * (g.mean() - grand) ** 2 for g in groups) / (k - 1)
    msw = sum(((g - g.mean()) ** 2).sum() for g in groups) / (N - k)
    n0 = (N - sum(g.size ** 2 for g in groups) / N) / (k - 1)
    icc = (msb - msw) / (msb + (n0 - 1) * msw) if (msb + (n0 - 1) * msw) > 0 else 0.0
    return float(grand), float(min(max(icc, 0.01), 0.9))


# ── one-call summary used by the scorer ───────────────────────────────────────
def summarize_proportion(values, clusters, bootstrap=True, B=BOOT, seed=SEED):
    """values: per-item scores in [0, 1] (0/1, or the mean of samples); clusters: per-item cluster ids."""
    values = np.asarray(values, float)
    if not values.size:
        return None
    by_k, by_n = defaultdict(float), defaultdict(float)
    for x, c in zip(values, clusters):
        by_k[c] += x
        by_n[c] += 1
    cl = sorted(by_n, key=str)
    main = proportion([by_k[c] for c in cl], [by_n[c] for c in cl])
    out = {"value": float(values.mean()), "n": int(values.size), "clusters": len(cl), "ci": main["ci"],
           "method": main["method"], "posterior_mean": main["mean"]}
    if bootstrap and len(cl) >= 2:
        b = cluster_bootstrap(values, clusters, B, seed)
        out["boot_ci"] = b
        out["flag"] = disagreement(main["ci"], b)
    return out


def summarize_stratified(values, strata, clusters, bootstrap=True, B=BOOT, seed=SEED):
    """Mean over strata of per-stratum mean scores (balanced accuracy when strata = gold classes)."""
    values = np.asarray(values, float)
    strata = list(strata)
    if not values.size:
        return None
    by = defaultdict(lambda: (defaultdict(float), defaultdict(float)))
    for x, s, c in zip(values, strata, clusters):
        by[s][0][c] += x
        by[s][1][c] += 1
    levels = sorted(by, key=str)
    obs = float(np.mean([sum(by[s][0].values()) / sum(by[s][1].values()) for s in levels]))
    out = {"value": obs, "n": int(values.size), "clusters": len(set(clusters)), "strata": len(levels),
           "smallest_stratum": int(min(sum(by[s][1].values()) for s in levels))}
    if len(levels) == 1:
        s = levels[0]
        cl = sorted(by[s][1], key=str)
        main = proportion([by[s][0][c] for c in cl], [by[s][1][c] for c in cl])
    else:
        main = hier_stratified([([by[s][0][c] for c in sorted(by[s][1], key=str)],
                                 [by[s][1][c] for c in sorted(by[s][1], key=str)]) for s in levels], seed=seed)
    out.update(ci=main["ci"], method=main["method"])
    if bootstrap and out["clusters"] >= 2:
        sa = np.array([levels.index(s) for s in strata])
        rs = Resampler(clusters, B, seed)

        def stat(ix):
            vals = [values[ix][sa[ix] == j] for j in range(len(levels))]
            vals = [v.mean() for v in vals if v.size]
            return float(np.mean(vals)) if len(vals) == len(levels) else None
        b = percentile_ci(rs.distribution(stat))
        out["boot_ci"] = b
        out["flag"] = disagreement(out["ci"], b)
    return out


def summarize_paired(a, b, clusters, strata=None, bootstrap=True, B=BOOT, seed=SEED):
    """Paired difference a - b of per-item scores on the same items (optionally balanced over strata)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if not a.size:
        return None
    strata = list(strata) if strata is not None else [0] * a.size
    levels = sorted(set(strata), key=str)
    st = []
    for s in levels:
        U, V, N = defaultdict(float), defaultdict(float), defaultdict(float)
        for x, y, ss, c in zip(a, b, strata, clusters):
            if ss == s:
                U[c] += max(x - y, 0.0)
                V[c] += max(y - x, 0.0)
                N[c] += 1
        cl = sorted(N, key=str)
        st.append(([U[c] for c in cl], [V[c] for c in cl], [N[c] for c in cl]))
    main = hier_paired(*st[0]) if len(st) == 1 else hier_stratified(st, paired=True, seed=seed)
    sa = np.array([levels.index(s) for s in strata])
    obs = float(np.mean([a[sa == j].mean() - b[sa == j].mean() for j in range(len(levels))]))
    out = {"diff": obs, "n": int(a.size), "clusters": len(set(clusters)), "ci": main["ci"], "p": main["p_two_sided"],
           "p_gt0": main["p_gt0"], "method": main["method"]}
    if bootstrap and out["clusters"] >= 2:
        rs = Resampler(clusters, B, seed)

        def stat(ix):
            vals = []
            for j in range(len(levels)):
                m = sa[ix] == j
                if not m.any():
                    return None
                vals.append(a[ix][m].mean() - b[ix][m].mean())
            return float(np.mean(vals))
        dist = rs.distribution(stat)
        out["boot_ci"] = percentile_ci(dist)
        out["boot_p"] = bootstrap_p(dist)
        out["flag"] = disagreement(out["ci"], out["boot_ci"])
    return out


# ── coverage validation ───────────────────────────────────────────────────────
def _sim_clusters(rng, C, sizes, mu, sigma, gen):
    """Per-cluster accuracies from a beta (ICC-parametrised) or logit-normal population and Bernoulli items."""
    if gen == "beta":
        icc = sigma
        if icc <= 0:
            p = np.full(C, mu)
        else:
            kap = 1 / icc - 1
            p = rng.beta(mu * kap, (1 - mu) * kap, size=C)
        truth = mu
    else:
        b0 = logit(mu)
        p = expit(b0 + sigma * rng.standard_normal(C))
        # population mean accuracy E[expit(b0 + sigma Z)] by quadrature
        z, w = np.polynomial.hermite_e.hermegauss(80)
        truth = float((w * expit(b0 + sigma * z)).sum() / w.sum())
    n = rng.choice(sizes, size=C, replace=True)
    k = rng.binomial(n, p)
    return k.astype(float), n.astype(float), truth


def count_bootstrap(k, n, B, rng, two_stage=True):
    """Cluster bootstrap of a pooled proportion from per-cluster counts (binary items): clusters with replacement, then
    (two-stage) items within each drawn cluster, i.e. Binomial(n_c, k_c / n_c) -- the same distribution as resampling
    the 0/1 items, vectorised for the coverage simulation."""
    pick = rng.integers(0, n.size, size=(B, n.size))
    kk, nn = k[pick], n[pick]
    if two_stage:
        kk = rng.binomial(nn.astype(int), np.clip(kk / np.maximum(nn, 1), 0, 1))
    return kk.sum(1) / nn.sum(1)


def validate(out, reps=300, C=50, seed=SEED, B=1000, only=None):
    """Coverage of 95% intervals on simulated clustered data (~50 clusters): hierarchical (two priors), two-stage and
    cluster-only bootstrap, naive Wilson; paired differences; balanced accuracy over 2 strata."""
    rng = np.random.default_rng(seed)
    sizes_s2 = np.array([4, 6, 8, 8, 10, 12, 12, 14, 16, 20, 24, 30])       # cells per building (Stage 2-like spread)
    sizes_s1 = np.array([5, 8, 10, 12, 15, 18, 20, 25, 30, 40])              # points per building (Stage 1-like)
    scenarios = []
    for gen, sig in (("beta", 0.0), ("beta", 0.05), ("beta", 0.15), ("logitnormal", 0.5), ("logitnormal", 1.0)):
        for mu in (0.5, 0.8, 0.95):
            for C_, sizes, label in ((C, sizes_s2, "S2-like"), (C, sizes_s1, "S1-like"), (12, sizes_s2, "12 clusters")):
                scenarios.append((gen, sig, mu, C_, sizes, label))
    rows = []
    t0 = time.time()
    if only == "balanced":
        scenarios = []
    for gen, sig, mu, C_, sizes, label in scenarios:
        cov = defaultdict(list)
        width = defaultdict(list)
        for r in range(reps):
            k, n, truth = _sim_clusters(rng, C_, sizes, mu, sig, gen)
            res = {"hier_uniform_icc": hier_proportion(k, n)["ci"], "hier_bda": hier_proportion(k, n, prior="bda")["ci"],
                   "wilson_naive": wilson(k.sum(), n.sum())}
            res["boot_two_stage"] = percentile_ci(count_bootstrap(k, n, B, rng, True))
            res["boot_clusters_only"] = percentile_ci(count_bootstrap(k, n, B, rng, False))
            for m, ci in res.items():
                cov[m].append(ci[0] <= truth <= ci[1])
                width[m].append(ci[1] - ci[0])
        rows.append({"generator": gen, "spread": sig, "mu": mu, "clusters": C_, "sizes": label,
                     **{f"cov_{m}": float(np.mean(v)) for m, v in cov.items()},
                     **{f"width_{m}": float(np.mean(v)) for m, v in width.items()}})
        print(f"{time.time() - t0:7.0f}s {gen} {sig} mu={mu} C={C_} {label}: "
              + " ".join(f"{m}={np.mean(v):.3f}" for m, v in cov.items()), flush=True)
    # paired differences
    prow = []
    for disc, icc, dlt in (() if only == "balanced" else ((0.2, 0.05, 0.0), (0.2, 0.05, 0.08), (0.35, 0.15, 0.1), (0.1, 0.02, 0.03), (0.3, 0.3, 0.0))):
        cov = defaultdict(list)
        for r in range(reps):
            u, v, n = simulate_paired(rng.choice(sizes_s2, size=C), dlt, disc, icc, rng)
            h = hier_paired(u, v, n)
            cov["hier_paired"].append(h["ci"][0] <= dlt <= h["ci"][1])
            pick = rng.integers(0, C, size=(B, C))
            uu, vv, nn = u[pick], v[pick], n[pick]
            du = rng.binomial(nn.astype(int), np.clip(uu / nn, 0, 1))
            dv = rng.binomial((nn - du).astype(int), np.clip(vv / np.maximum(nn - uu, 1e-12), 0, 1))
            ci = percentile_ci((du.sum(1) - dv.sum(1)) / nn.sum(1))
            cov["boot_two_stage"].append(ci[0] <= dlt <= ci[1])
        prow.append({"discordance": disc, "icc": icc, "delta": dlt, **{f"cov_{m}": float(np.mean(v)) for m, v in cov.items()}})
        print("paired", prow[-1], flush=True)
    # balanced accuracy, two strata with correlated cluster effects (shared random effect)
    brow = []
    for mus, sig in (((0.9, 0.6), 0.5), ((0.7, 0.4), 1.0), ((0.95, 0.5), 0.3), ((0.8, 0.6), 0.0)):
        cov, width = defaultdict(list), defaultdict(list)
        z, w = np.polynomial.hermite_e.hermegauss(80)
        truth = float(np.mean([(w * expit(logit(m) + sig * z)).sum() / w.sum() for m in mus]))
        for r in range(reps):
            e = sig * rng.standard_normal(C)
            vals, strata, cl = [], [], []
            for c in range(C):
                for j, m in enumerate(mus):
                    nn = int(rng.choice(sizes_s2) // 2 + 1)
                    x = rng.random(nn) < expit(logit(m) + e[c])
                    vals += list(x.astype(float)); strata += [j] * nn; cl += [c] * nn
            s = summarize_stratified(vals, strata, cl, B=B, seed=seed + r)
            Resampler._cache.clear()
            cov["hier_stratified"].append(s["ci"][0] <= truth <= s["ci"][1])
            cov["boot_two_stage"].append(s["boot_ci"][0] <= truth <= s["boot_ci"][1])
            for cp in ("independent", "comonotone"):
                strat_counts = []
                for j in range(len(mus)):
                    kk, nn = defaultdict(float), defaultdict(float)
                    for x, st, c in zip(vals, strata, cl):
                        if st == j:
                            kk[c] += x
                            nn[c] += 1
                    strat_counts.append(([kk[c] for c in sorted(nn)], [nn[c] for c in sorted(nn)]))
                h = hier_stratified(strat_counts, seed=seed + r, coupling=cp)
                cov[f"hier_{cp}"].append(h["ci"][0] <= truth <= h["ci"][1])
                width[f"hier_{cp}"].append(h["ci"][1] - h["ci"][0])
        brow.append({"class_means": mus, "shared_logit_sd": sig, "truth": truth, **{f"cov_{m}": float(np.mean(v)) for m, v in cov.items()},
                     **{f"width_{m}": float(np.mean(v)) for m, v in width.items()}})
        print("balanced", brow[-1], flush=True)
    res = {"reps": reps, "B": B, "seed": seed, "proportion": rows, "paired": prow, "balanced": brow}
    out = Path(out)
    if only == "balanced":
        out.parent.mkdir(parents=True, exist_ok=True)
        out.with_suffix(".json").write_text(json.dumps(res, indent=1) + "\n")
        L = ["# Coverage of the balanced-accuracy interval: independent vs comonotone coupling of the class posteriors", "",
             f"{reps} replicates, 50 clusters, two classes whose logit accuracies share one building effect (SD given; 0 = no "
             f"building effect), bootstrap {B} resamples, seed {seed}. Nominal 0.95.", "",
             "| class means | shared logit SD | truth | independent | comonotone (used) | two-stage bootstrap | width independent / comonotone / bootstrap |",
             "|---|---|---|---|---|---|---|"]
        for r in brow:
            L.append(f"| {r['class_means']} | {r['shared_logit_sd']} | {r['truth']:.3f} | {r['cov_hier_independent']:.3f} | "
                     f"{r['cov_hier_comonotone']:.3f} | {r['cov_boot_two_stage']:.3f} | {r['width_hier_independent']:.3f} / "
                     f"{r['width_hier_comonotone']:.3f} / — |")
        out.with_suffix(".md").write_text("\n".join(L) + "\n")
        print(out.with_suffix(".md"))
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(res, indent=1) + "\n")
    meths = ["hier_uniform_icc", "hier_bda", "boot_two_stage", "boot_clusters_only", "wilson_naive"]
    L = ["# Coverage of 95% intervals on simulated clustered data", "",
         f"{reps} replicates per scenario, bootstrap {B} resamples, seed {seed}. Clusters draw their size from a Stage 2-"
         "like (4-30 items) or Stage 1-like (5-40) list; cluster accuracies from a beta population (spread = ICC) or a "
         "logit-normal one (spread = SD of the logit; a misspecified case for the beta-binomial). Truth = the population "
         "mean accuracy. Nominal coverage 0.95; Monte-Carlo SE of a coverage near 0.95 with "
         f"{reps} replicates is about {math.sqrt(0.95 * 0.05 / reps):.3f}.", "",
         "| generator | spread | mu | clusters | sizes | " + " | ".join(meths) + " | width (hier / two-stage / clusters-only) |",
         "|" + "---|" * (6 + len(meths))]
    for r in rows:
        L.append(f"| {r['generator']} | {r['spread']} | {r['mu']} | {r['clusters']} | {r['sizes']} | "
                 + " | ".join(f"{r['cov_' + m]:.3f}" for m in meths)
                 + f" | {r['width_hier_uniform_icc']:.3f} / {r['width_boot_two_stage']:.3f} / {r['width_boot_clusters_only']:.3f} |")
    L += ["", "## Paired differences (50 clusters, Stage 2-like sizes)", "",
          "| discordance | ICC | true difference | hierarchical paired | two-stage bootstrap |", "|---|---|---|---|---|"]
    for r in prow:
        L.append(f"| {r['discordance']} | {r['icc']} | {r['delta']} | {r['cov_hier_paired']:.3f} | {r['cov_boot_two_stage']:.3f} |")
    L += ["", "## Balanced accuracy over two classes with a shared cluster effect (50 clusters)", "",
          "| class means | shared logit SD | truth | stratified hierarchical | two-stage bootstrap |", "|---|---|---|---|---|"]
    for r in brow:
        L.append(f"| {r['class_means']} | {r['shared_logit_sd']} | {r['truth']:.3f} | {r['cov_hier_stratified']:.3f} | {r['cov_boot_two_stage']:.3f} |")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"))


def selftest():
    # Wilson against a textbook value (k = 81, n = 263 -> [0.2553, 0.3662])
    lo, hi = wilson(81, 263)
    assert abs(lo - 0.2553) < 5e-4 and abs(hi - 0.3662) < 5e-4, (lo, hi)
    # one cluster per item -> the hierarchical posterior approaches Beta(k + 1, n - k + 1)
    from scipy.stats import beta
    k, n = np.r_[np.ones(30), np.zeros(70)], np.ones(100)
    h = hier_proportion(k, n)
    b = beta(31, 71).interval(0.95)
    assert abs(h["ci"][0] - b[0]) < 0.02 and abs(h["ci"][1] - b[1]) < 0.02, (h["ci"], b)
    # strongly clustered data -> wider than Wilson
    k, n = np.r_[np.full(10, 20.0), np.zeros(10)], np.full(20, 20.0)
    h = hier_proportion(k, n)
    w = wilson(k.sum(), n.sum())
    assert h["ci"][1] - h["ci"][0] > 2 * (w[1] - w[0]), (h["ci"], w)
    # paired: no discordance -> difference concentrated at 0
    p = hier_paired(np.zeros(20), np.zeros(20), np.full(20, 10.0))
    assert p["ci"][0] < 0 < p["ci"][1] and abs(p["ci"][0] + p["ci"][1]) < 0.01 and p["p_two_sided"] > 0.5, p
    # a clear paired difference is detected
    p = hier_paired(np.full(30, 4.0), np.full(30, 1.0), np.full(30, 12.0))
    assert p["ci"][0] > 0 and p["p_two_sided"] < 0.01, p
    # Holm / BH on a known example
    assert [round(x, 4) for x in holm([0.01, 0.04, 0.03, 0.005])] == [0.03, 0.06, 0.06, 0.02]
    assert [round(x, 4) for x in benjamini_hochberg([0.01, 0.04, 0.03, 0.005])] == [0.02, 0.04, 0.04, 0.02]
    print("final_stats selftest: ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("--out", required=True)
    v.add_argument("--reps", type=int, default=300)
    v.add_argument("--boot", type=int, default=1000)
    v.add_argument("--only", choices=("balanced",), help="only the balanced-accuracy block")
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    if a.cmd == "validate":
        validate(a.out, reps=a.reps, B=a.boot, only=a.only)
    else:
        selftest()


if __name__ == "__main__":
    main()
