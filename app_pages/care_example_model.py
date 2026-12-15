"""Source evidence and invented aggregate pilot for the investment example."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = [
    ("batch_03_p24-35:66", "The barrier", "Unequal care responsibilities and limited time constrain women's economic participation."),
    ("batch_03_p24-35:75", "Where it appears", "The report names ASITAPUR, ACAMCOPAZ and ECOSOSTENIBLE when describing training barriers."),
    ("batch_03_p24-35:85", "A response already proposed", "The listening report proposes examining ways to reduce care barriers."),
    ("batch_07:12", "A proposal from co-creation", "A separate document proposes accessible care services for women entrepreneurs and young women workers."),
]
PILOT = pd.DataFrame([
    {"Arm": "Training as usual", "Assigned": 60, "Attended ≥2 sessions": 30,
     "Completed training": 24, "12-month follow-ups": 48, "In paid work": 16},
    {"Arm": "Training + care and access support", "Assigned": 60,
     "Attended ≥2 sessions": 44, "Completed training": 38,
     "12-month follow-ups": 50, "In paid work": 23},
])


def pilot_bounds() -> tuple[float, float]:
    """Assigned-cohort contrast bounds allowing all missing outcomes to differ."""
    usual, support = PILOT.iloc[0], PILOT.iloc[1]
    mu = usual.Assigned - usual["12-month follow-ups"]
    ms = support.Assigned - support["12-month follow-ups"]
    return (
        support["In paid work"] / support.Assigned - (usual["In paid work"] + mu) / usual.Assigned,
        (support["In paid work"] + ms) / support.Assigned - usual["In paid work"] / usual.Assigned,
    )


def scenario_result(scenario: str, cost: float) -> dict:
    """Impute missing work status under named assumptions; never probabilities."""
    usual, support = PILOT.iloc[0], PILOT.iloc[1]
    if scenario == "Cautious":
        u_missing, s_missing = 1.0, 0.0
    elif scenario == "Central":
        u_missing = usual["In paid work"] / usual["12-month follow-ups"]
        s_missing = support["In paid work"] / support["12-month follow-ups"]
    elif scenario == "Favourable":
        u_missing, s_missing = 0.0, 1.0
    else:
        raise ValueError(f"Unknown scenario: {scenario}")
    usual_work = usual["In paid work"] + (usual.Assigned - usual["12-month follow-ups"]) * u_missing
    support_work = support["In paid work"] + (support.Assigned - support["12-month follow-ups"]) * s_missing
    extra = float(support_work - usual_work)
    return {
        "additional_work": extra,
        "cost_per_additional_work": cost / extra if extra > 0 else None,
        "usual_missing_rate": u_missing,
        "support_missing_rate": s_missing,
    }


def load_evidence() -> pd.DataFrame:
    corpus = pd.read_csv(ROOT / "analysis/semantic_evidence.csv")
    ids = [row[0] for row in CLAIMS]
    selected = corpus[corpus.claim_id.isin(ids)].drop_duplicates("claim_id")
    missing = set(ids) - set(selected.claim_id)
    if missing:
        raise ValueError(f"Missing example evidence: {sorted(missing)}")
    return selected.set_index("claim_id").loc[ids].reset_index()


def load_budget() -> tuple[pd.Series, pd.DataFrame]:
    packages = pd.read_csv(ROOT / "financial_layer/data/packages.csv")
    package = packages[packages.package_id.eq("A2")].iloc[0]
    costs = pd.read_csv(ROOT / "financial_layer/data/cost_lines.csv")
    cash = costs[costs.package_id.eq("A2") & costs.cost_type.isin(["cash_direct", "cash_admin"])].copy()
    if int(cash.amount_base_cop.sum()) != int(package.cost_base_cop):
        raise ValueError("Example delivery budget does not reconcile to A2")
    return package, cash
