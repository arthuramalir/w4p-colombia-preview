"""Analysis estimators for the field-instrument stand-ins (M1 rehearsal).

These are the functions the portfolio-optimization module would run on REAL
instrument data once collected. test_recovery.py runs them on the synthetic
stand-ins and compares against ground_truth.json - which this module never
reads. Same code path, later: swap the CSV.

Every estimator returns a plain dict of named estimates. No tuning against
ground truth lives here; tolerances are pre-registered in test_recovery.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def recover_trust(survey: pd.DataFrame) -> dict:
    """Zone trust levels (pre wave) and per-session gain (pre -> post)."""
    out: dict[str, float] = {}
    for zone, g in survey.groupby("zone"):
        pre = g[[f"pre_i{j}" for j in range(1, 6)]].mean(axis=1) / 5.0
        out[f"trust_{zone}"] = float(pre.mean())
    post_cols = [f"post_i{j}" for j in range(1, 6)]
    responded = survey[survey[post_cols].notna().any(axis=1) & (survey.n_sessions > 0)]
    if len(responded):
        pre = responded[[f"pre_i{j}" for j in range(1, 6)]].mean(axis=1) / 5.0
        post = responded[post_cols].mean(axis=1) / 5.0
        n = responded.n_sessions.replace(0, np.nan)
        out["trust_gain_per_session"] = float(((post - pre) / n).mean())
        # ceiling-aware (iteration 2, declared before first run): OLS slope of
        # raw change on exposure, sub-ceiling rows only - fixed bias sits in
        # the intercept, so the slope is the per-session gain
        sub = responded[post < 0.96]
        if len(sub) >= 10:
            pre_s = sub[[f"pre_i{j}" for j in range(1, 6)]].mean(axis=1) / 5.0
            post_s = sub[post_cols].mean(axis=1) / 5.0
            out["trust_gain_slope"] = float(np.polyfit(sub.n_sessions.astype(float),
                                                       (post_s - pre_s).to_numpy(), 1)[0])
            out["n_subceiling"] = float(len(sub))
        out["n_survey_respondents"] = float(len(responded))
    return out


def recover_trust_panel(survey: pd.DataFrame) -> dict:
    """v2 estimator: per-session gain from EARLY adjacent waves (n=1 -> n=2).

    Pre-declared rule: use the earliest adjacent pair, where the 5-point
    battery has headroom in every zone (max latent 0.92 at n=2). Fixed bias
    is constant across post waves, so it cancels in the difference.
    """
    icols = [f"item_{j}" for j in range(1, 6)]
    s = survey.copy()
    s["score"] = s[icols].mean(axis=1) / 5.0
    wide = s.pivot_table(index="person_id", columns="n_at_wave", values="score")
    out: dict[str, float] = {}
    if 1 in wide.columns and 2 in wide.columns:
        d = (wide[2] - wide[1]).dropna()
        out["trust_gain_waves"] = float(d.mean())
        out["n_gain_pairs"] = float(len(d))
    if "final" in set(survey.wave.astype(str)):
        fin = s[survey.wave.astype(str) == "final"]
        out["final_at_ceiling_share"] = float((fin[icols].mean(axis=1) / 5 >= 0.96).mean())
    base = s[s.wave == 0]
    for zone, g in base.groupby("zone"):
        out[f"trust0_{zone}"] = float((g[icols].mean(axis=1) / 5).mean())
    return out


def _logdiff(log_a: "np.ndarray", log_b: "np.ndarray") -> "np.ndarray":
    """log(exp(log_a) - exp(log_b)), stable for log_b < log_a (floor avoids
    -inf when both CDFs saturate and the true difference underflows)."""
    return log_a + np.log1p(-np.exp(np.clip(log_b - log_a, -700, -1e-12)))


def recover_trust_gain_ordinal(survey: pd.DataFrame) -> dict:
    """v3 estimator: censored-ordinal (Tobit-style) item model for the gain.

    Measurement model comes from the BATTERY'S SCORING RULE (declared from the
    instrument spec, not from truth): x = clip(latent + item_noise, 0, 1),
    y = clip(round(5x), 1, 5), so thresholds sit at 0.3/0.5/0.7/0.9 and the
    saturated y=5 rows carry information instead of being destroyed by it.

    Latent: L_ik = t_i + gain*k + bias for k>=1 (baseline k=0 has no bias),
    t_i ~ N(zone_mu, sigma_t) integrated out on a grid. Free: gain, bias,
    sigma_item, sigma_t, zone means. No ground-truth values are read here.
    """
    from scipy.optimize import minimize
    from scipy.special import log_ndtr, logsumexp

    icols = [f"item_{j}" for j in range(1, 6)]
    d = survey.dropna(subset=icols, how="all")
    zones = sorted(d.zone.unique())
    zidx = {z: i for i, z in enumerate(zones)}
    people = []
    for pid, g in d.groupby("person_id"):
        k = g.n_at_wave.to_numpy(float)
        y = g[icols].to_numpy(float).ravel()
        kk = np.repeat(k, len(icols))
        ok = ~np.isnan(y)
        people.append((zidx[g.zone.iloc[0]], kk[ok], y[ok].astype(int)))
    n_item = sum(len(p[2]) for p in people)

    base0 = d[d.n_at_wave == 0]
    mu0 = [float(base0[base0.zone == z][icols].mean(axis=1).mean() / 5) if (base0.zone == z).any()
           else 0.45 for z in zones]
    grid = np.linspace(-1, 2, 61)
    logw = np.log(2 / (len(grid) - 1)) + np.zeros(len(grid))

    def nll(theta: np.ndarray) -> float:
        mu = theta[:len(zones)]
        gain, bias, s_item, s_t = theta[len(zones):]
        s_item = max(s_item, 1e-3)
        s_t = max(s_t, 1e-3)
        thr = (0.3, 0.5, 0.7, 0.9)
        total = 0.0
        for zi, kk, y in people:
            M = len(y)
            onehot = np.zeros((M, 5))
            onehot[np.arange(M), y - 1] = 1.0
            lat = grid[:, None] + (gain * kk + bias * (kk >= 1))[None, :]      # (G, M)
            logC = np.stack([log_ndtr((t - lat) / s_item) for t in thr], axis=-1)  # (G, M, 4)
            # bins: y=1 below 0.3 | 2,3,4 between thresholds | y=5 above 0.9
            # (1-Phi(a) = Phi(-a) exactly, so the top bin is stable)
            logp = np.concatenate([
                logC[..., :1],
                _logdiff(logC[..., 1:4], logC[..., 0:3]),
                log_ndtr((lat - 0.9) / s_item)[..., None]], axis=-1)           # (G, M, 5)
            ll_items = (logp * onehot[None, :, :]).sum(axis=(1, 2))
            log_prior = -0.5 * ((grid - mu[zi]) / s_t) ** 2 - np.log(s_t * np.sqrt(2 * np.pi))
            total += logsumexp(ll_items + log_prior + logw)
        return -total / max(n_item, 1)

    best, best_f = None, np.inf
    for g0 in (0.02, 0.08, 0.25):
        x0 = np.array(mu0 + [g0, 0.05, 0.20, 0.10])
        bounds = [(0.0, 1.0)] * len(zones) + [(0.0, 1.0), (-0.1, 0.4), (0.05, 0.6), (0.02, 0.5)]
        r = minimize(nll, x0, method="L-BFGS-B", bounds=bounds)
        if r.fun < best_f:
            best, best_f = r, r.fun
    gain, bias, s_item, s_t = best.x[len(zones):]
    return {"trust_gain_ordinal": float(gain), "bias_ordinal": float(bias),
            "sigma_item": float(s_item), "sigma_t": float(s_t),
            "mu_necocli_ordinal": float(best.x[zidx.get("necocli", 0)]),
            "n_persons_ordinal": float(len(people)), "n_items_ordinal": float(n_item),
            "ordinal_converged": bool(best.success)}


def recover_fatigue(panel: pd.DataFrame) -> dict:
    """Continuation rate by within-quarter count; breakpoint = largest drop.

    Registers the fatigue threshold the funder would see as 'attendance
    collapses after k sessions in a quarter'.
    """
    p = panel.sort_values(["person_id", "quarter", "session_id"])
    # continuation: did a person who reached k sessions in a quarter reach k+1?
    reached = p.groupby(["person_id", "quarter"]).size()
    cont = {}
    for k in range(1, 6):
        at_k = reached[reached >= k]
        if not len(at_k):
            continue
        # person-quarters reaching k+1 among those reaching k
        cont[k] = float((reached[at_k.index] >= k + 1).mean())
    if len(cont) < 3:
        return {"fatigue_breakpoint": float("nan"), "continuation": cont}
    ks = sorted(cont)
    # breakpoint = the count at which continuation FIRST collapses: the drop
    # into cont[k] (suppression at k sessions makes cont[k] the first low one)
    drops = {k: cont[k - 1] - cont[k] for k in ks if k - 1 in cont}
    bp = max(drops, key=drops.get) if drops else float("nan")
    return {"fatigue_breakpoint": float(bp), "continuation": cont,
            "max_drop": float(max(drops.values())) if drops else float("nan")}


def recover_referral(panel: pd.DataFrame) -> dict:
    """Share of first-time attendances with a recorded inviter (post-fingerprint)."""
    first = panel[panel.first_time == True]  # noqa: E712
    if not len(first):
        return {"referral_share": float("nan")}
    return {"referral_share": float(first.invited_by.notna().mean()),
            "n_first_times": float(len(first))}


def recover_burden(audit: pd.DataFrame) -> dict:
    """OLS slopes: crowding-out (delivery on form hours) + recording cost."""
    x = (audit.form_hours / 20.0).to_numpy()
    y = audit.delivery_ratio.to_numpy()
    crowd = float(np.polyfit(x, y, 1)[0])
    rec = float(np.polyfit(audit.records_written.to_numpy(float),
                           audit.form_hours.to_numpy(float), 1)[0])
    return {"crowding_out_g": crowd, "recording_cost": rec, "n_weeks": float(len(audit))}


def recover_roster(roster: pd.DataFrame) -> dict:
    """Tie density per loop type + funding concentration (portfolio risk)."""
    orgs = sorted(set(roster.respondent_org) | set(roster.alter_org))
    # respondent x alter-org pairs (excluding own org): use unique respondents
    denom = roster.respondent_id.nunique() * (len(orgs) - 1)
    out = {f"density_{t}": float((roster.tie_type == t).sum() / denom)
           for t in ["thematic", "infrastructure", "institutional", "funding"]}
    fund = roster[roster.tie_type == "funding"]
    out["funding_hub_share"] = float((fund.alter_org == "org_a").mean()) if len(fund) else float("nan")
    deg = roster.alter_org.value_counts(normalize=True)
    out["alter_hhi"] = float((deg ** 2).sum())
    out["n_ties"] = float(len(roster))
    return out


def recover_adoption(docs: pd.DataFrame) -> dict:
    """Institutionalization rate as a document scan would report it."""
    return {"adoption_rate": float(docs.adopted.mean()),
            "by_org": {k: float(v) for k, v in docs.groupby("partner_id").adopted.mean().items()}}


def l1_direction(survey: pd.DataFrame) -> dict:
    """Negative control: can the survey distinguish participation->trust from
    trust->participation? Both regressions are computed; if both associate,
    the direction is NOT identifiable by this design (expected result)."""
    att = survey[survey.attended_session]
    pre = att[[f"pre_i{j}" for j in range(1, 6)]].mean(axis=1).to_numpy() / 5.0
    post = att[[f"post_i{j}" for j in range(1, 6)]].mean(axis=1).to_numpy() / 5.0
    n = att.n_sessions.to_numpy(float)
    ok = ~np.isnan(post)
    r_change = float(np.corrcoef(n[ok], (post - pre)[ok])[0, 1]) if ok.sum() > 3 else float("nan")
    # trust -> participation: pre-trust vs attended (needs non-attenders in sample)
    all_pre = survey[[f"pre_i{j}" for j in range(1, 6)]].mean(axis=1).to_numpy() / 5.0
    attended = survey.attended_session.to_numpy(float)
    r_join = float(np.corrcoef(all_pre, attended)[0, 1])
    # ceiling-aware sign check (same sub-ceiling subset as recover_trust)
    sub = ok & (post < 0.96)
    r_change_sub = (float(np.corrcoef(n[sub], (post - pre)[sub])[0, 1])
                    if sub.sum() > 3 else float("nan"))
    return {"r_attendance_to_change": r_change,
            "r_attendance_to_change_subceiling": r_change_sub,
            "r_pretrust_to_attendance": r_join,
            "both_associate": bool(abs(r_change) > 0.3 and abs(r_join) > 0.15)}


ESTIMATORS = {
    "trust_survey": recover_trust,
    "trust_panel": lambda df: {**recover_trust_panel(df), **recover_trust_gain_ordinal(df)},
    "attendance_panel": lambda df: {**recover_fatigue(df), **recover_referral(df)},
    "forms_audit": recover_burden,
    "learning_roster": recover_roster,
    "adoption_records": recover_adoption,
}
