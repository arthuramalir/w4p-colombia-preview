#!/usr/bin/env python
"""Build the deterministic synthetic employment spine.

The spine has three replaceable files:

  1. employment_cohort_synthetic.csv
     person-level baseline/endline cohort, all baseline-eligible people out of
     paid work at support entry;
  2. employment_cost_ledger_synthetic.csv
     project-linked cost ledger (grant, investment, in-kind, participant time)
     whose grant lines reconcile exactly to packages.cost_base_cop;
  3. package_employment_effects.csv
     low/base/high incremental paid-work transition assumptions, with the base
     case computed from the cohort rather than typed in.

Everything is synthetic. The point is the schema and the arithmetic, not the
values. Re-running this script reproduces byte-stable inputs apart from the
UTF-8 BOM that the repository's CSVs already use.

Run:  python financial_layer/build_employment_spine_synthetic.py
"""

from __future__ import annotations

import random
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SEED = 20261031
COHORT_ID = "SYN-2027Q1"
BASELINE_START = date(2027, 1, 4)
ENDLINE_OFFSET_DAYS = 365

# Package cohorts and the 12-month transition rates the generator will realise.
# These are synthetic planning values, not observed programme outcomes.
PACKAGE_N = {"A1": 70, "A2": 60, "A3": 55, "A4": 50, "A5": 55, "A6": 40, "A7": 30}
COMPARISON_N = 120
TARGET_RATE = {
    "A1": 0.42, "A2": 0.38, "A3": 0.40, "A4": 0.36,
    "A5": 0.39, "A6": 0.44, "A7": 0.33, "COMPARISON": 0.24,
}
FOLLOWUP_RATE = {
    "A1": 0.84, "A2": 0.81, "A3": 0.83, "A4": 0.79,
    "A5": 0.82, "A6": 0.86, "A7": 0.80, "COMPARISON": 0.78,
}
WORK_TYPE_SHARES = (("employee", 0.58), ("self_employed", 0.34), ("employer", 0.08))
BASELINE_STATUS_SHARES = (
    ("unemployed", 0.55), ("inactive", 0.25), ("student", 0.12), ("care_work", 0.08)
)

CATEGORY_MAP = {
    "staff": "staff",
    "delivery": "delivery",
    "travel": "travel",
    "access": "access",
    "access_materials": "materials",
    "materials_support": "materials",
    "market_research": "delivery",
    "travel_materials": "materials",
    "testing": "materials",
    "market_linkage": "delivery",
    "testing_equipment": "materials",
    "space": "other",
    "participant_time": "other",
    "administration": "administration",
    "measurement": "measurement",
    "participation": "access",
    "communications_access": "access",
}


def _weighted_choice(rng: random.Random, choices: tuple[tuple[str, float], ...]) -> str:
    draw = rng.random()
    cumulative = 0.0
    for label, weight in choices:
        cumulative += weight
        if draw <= cumulative:
            return label
    return choices[-1][0]


def _split_demographics(n: int, rng: random.Random) -> tuple[list[str], list[str]]:
    """Return gender and youth labels with fixed counts but shuffled positions."""
    n_women = round(0.60 * n)
    n_young = round(0.40 * n)
    gender = ["women"] * n_women + ["not_women"] * (n - n_women)
    youth = ["young"] * n_young + ["not_young"] * (n - n_young)
    rng.shuffle(gender)
    rng.shuffle(youth)
    return gender, youth


def _zone_for(package_id: str, zones: list[str], index: int) -> str:
    return zones[index % len(zones)] if zones else "Necoclí"


def _slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).replace(" ", "").upper()


def build_cohort(packages: pd.DataFrame) -> pd.DataFrame:
    rng = random.Random(SEED)
    package_zones = {
        row.package_id: [z.strip() for z in str(row.zones).split(";") if z.strip()]
        for row in packages.itertuples()
    }
    rows: list[dict[str, object]] = []
    person_number = 0

    for package_id, cohort_n in list(PACKAGE_N.items()) + [("COMPARISON", COMPARISON_N)]:
        gender, youth = _split_demographics(cohort_n, rng)
        zones = package_zones.get(package_id, ["Necoclí"])
        n_followup = round(cohort_n * FOLLOWUP_RATE[package_id])
        n_transitions = round(n_followup * TARGET_RATE[package_id])

        followup_flags = [1] * n_followup + [0] * (cohort_n - n_followup)
        rng.shuffle(followup_flags)
        eligible_for_transition = [i for i, flag in enumerate(followup_flags) if flag == 1]
        transition_indices = set(rng.sample(eligible_for_transition, n_transitions))

        for i in range(cohort_n):
            person_number += 1
            person_id = f"SYN-W4P-{person_number:04d}"
            baseline_date = BASELINE_START + timedelta(days=(person_number * 7) % 84)
            endline_date = baseline_date + timedelta(days=ENDLINE_OFFSET_DAYS)
            is_supported = package_id != "COMPARISON"
            followup_completed = int(followup_flags[i])
            in_work = int(i in transition_indices) if followup_completed else None

            row: dict[str, object] = {
                "person_id": person_id,
                "cohort_id": COHORT_ID,
                "package_id": package_id if is_supported else "COMPARISON",
                "zone": _zone_for(package_id, zones, i),
                "baseline_date": baseline_date.isoformat(),
                "endline_date": endline_date.isoformat(),
                "gender_group": gender[i],
                "age_at_baseline": (
                    rng.randint(18, 29) if youth[i] == "young" else rng.randint(30, 58)
                ),
                "project_youth_group": youth[i],
                "in_paid_work_baseline": 0,
                "baseline_work_status": _weighted_choice(rng, BASELINE_STATUS_SHARES),
                "followup_completed": followup_completed,
                "in_paid_work_12m": in_work,
                "work_type_12m": None,
                "hours_week_12m": None,
                "monthly_earnings_cop_12m": None,
                "formal_contract_12m": None,
                "social_security_12m": None,
                "retained_6m": None,
                "arm": "supported" if is_supported else "comparison",
                "source": "synthetic_prototype",
                "provenance_class": "synthetic",
                "notes": "",
            }

            if not followup_completed:
                row["work_type_12m"] = "unknown"
                row["notes"] = "12-month follow-up not completed; outcome deliberately blank"
            elif in_work:
                work_type = _weighted_choice(rng, WORK_TYPE_SHARES)
                row["work_type_12m"] = work_type
                if work_type == "employee":
                    hours = rng.randint(35, 48)
                    earnings = rng.randint(180, 320) * 10_000
                    formal_p = 0.55
                elif work_type == "self_employed":
                    hours = rng.randint(25, 55)
                    earnings = rng.randint(120, 300) * 10_000
                    formal_p = 0.15
                else:
                    hours = rng.randint(40, 60)
                    earnings = rng.randint(250, 450) * 10_000
                    formal_p = 0.80
                row["hours_week_12m"] = hours
                row["monthly_earnings_cop_12m"] = earnings
                row["formal_contract_12m"] = int(rng.random() < formal_p)
                row["social_security_12m"] = int(
                    rng.random() < (0.55 + 0.35 * int(row["formal_contract_12m"]))
                )
                row["retained_6m"] = int(rng.random() < 0.75)
                row["notes"] = "Synthetic paid-work outcome; not observed"
            else:
                row["work_type_12m"] = "not_in_paid_work"
                row["notes"] = "Synthetic no-transition outcome; not observed"

            rows.append(row)

    cohort = pd.DataFrame(rows)
    return cohort


def build_cost_ledger(packages: pd.DataFrame) -> pd.DataFrame:
    cost_lines = pd.read_csv(DATA / "cost_lines.csv")
    package_zones = {
        row.package_id: [z.strip() for z in str(row.zones).split(";") if z.strip()]
        for row in packages.itertuples()
    }
    ledger_rows: list[dict[str, object]] = []
    quarters = ["2027Q1", "2027Q2", "2027Q3", "2027Q4"]

    for i, line in enumerate(cost_lines.itertuples(index=False)):
        package_id = str(line.package_id)
        zone = _zone_for(package_id, package_zones.get(package_id, []), i)
        cost_type_raw = str(line.cost_type)
        if cost_type_raw in {"cash_direct", "cash_admin"}:
            cost_type = "grant"
            amount = int(line.amount_base_cop)
            funder = "W4P pooled grant (synthetic)"
            recipient = "Delivery partner (synthetic)"
            instrument = "grant"
        elif cost_type_raw == "in_kind":
            cost_type = "in_kind"
            amount = 0
            funder = "Delivery partner (synthetic)"
            recipient = "Programme participants (synthetic)"
            instrument = "in_kind"
        elif cost_type_raw == "participant_time":
            cost_type = "participant_time"
            amount = 0
            funder = "Participants (unpriced)"
            recipient = "Programme (synthetic)"
            instrument = "time"
        else:
            raise ValueError(f"Unknown cost_type in cost_lines.csv: {cost_type_raw!r}")

        ledger_rows.append({
            "ledger_id": "LEDGER-2027Q1",
            "package_id": package_id,
            "project_id": f"PRJ-{_slug(zone)}-{package_id}",
            "zone": zone,
            "line_id": f"EL-{line.line_id}",
            "cost_category": CATEGORY_MAP.get(str(line.cost_category), "other"),
            "cost_type": cost_type,
            "description": line.description,
            "quantity": float(line.quantity),
            "unit": line.unit,
            "unit_cost_cop": float(line.unit_price_cop) if pd.notna(line.unit_price_cop) else None,
            "amount_cop": amount,
            "resource_value_cop": int(line.resource_value_cop),
            "currency": "COP",
            "price_year": 2026,
            "payment_date": f"2027-{['02-15', '05-15', '08-15', '11-15'][i % 4]}",
            "payment_quarter": quarters[i % 4],
            "funder": funder,
            "recipient": recipient,
            "instrument": instrument,
            "recoverable": 0,
            "repayment_amount_cop": 0,
            "provenance_class": "synthetic",
            "source_document": "financial_layer/data/cost_lines.csv",
            "source_page": str(line.line_id),
            "verified": 0,
            "notes": str(line.source_note),
        })

    # Investment principal is deliberately separate from grant cash. The
    # unrecovered portion enters only the "net resource cost" view.
    investments = [
        {
            "package_id": "A1",
            "line_id": "EL-A1-I01",
            "description": "Partner investment principal for A1 enterprises",
            "principal": 8_000_000,
            "repayment": 3_200_000,
            "zone": "Necoclí",
        },
        {
            "package_id": "A6",
            "line_id": "EL-A6-I01",
            "description": "Partner investment principal for A6 market linkage",
            "principal": 12_000_000,
            "repayment": 4_800_000,
            "zone": "El Totumo",
        },
    ]
    for item in investments:
        ledger_rows.append({
            "ledger_id": "LEDGER-2027Q1",
            "package_id": item["package_id"],
            "project_id": f"PRJ-{_slug(item['zone'])}-{item['package_id']}",
            "zone": item["zone"],
            "line_id": item["line_id"],
            "cost_category": "other",
            "cost_type": "investment",
            "description": item["description"],
            "quantity": 1.0,
            "unit": "instrument",
            "unit_cost_cop": float(item["principal"]),
            "amount_cop": int(item["principal"]),
            "resource_value_cop": 0,
            "currency": "COP",
            "price_year": 2026,
            "payment_date": "2027-03-31",
            "payment_quarter": "2027Q1",
            "funder": "Partner lender (synthetic)",
            "recipient": f"{item['package_id']} participating enterprises (synthetic)",
            "instrument": "loan",
            "recoverable": 1,
            "repayment_amount_cop": int(item["repayment"]),
            "provenance_class": "synthetic",
            "source_document": f"synthetic investment note {item['package_id']}",
            "source_page": "n/a",
            "verified": 0,
            "notes": (
                f"Principal {item['principal']:,}; expected repayment {item['repayment']:,}; "
                f"unrecovered {item['principal'] - item['repayment']:,}. Separate from grant."
            ),
        })

    return pd.DataFrame(ledger_rows)


def build_effect_table(cohort: pd.DataFrame) -> pd.DataFrame:
    comparison = cohort[
        cohort["arm"].eq("comparison") & cohort["followup_completed"].eq(1)
    ]
    comparison_rate = float(comparison["in_paid_work_12m"].mean())
    rows: list[dict[str, object]] = []

    for package_id, cohort_n in PACKAGE_N.items():
        supported = cohort[
            cohort["package_id"].eq(package_id) & cohort["followup_completed"].eq(1)
        ]
        supported_rate = float(supported["in_paid_work_12m"].mean())
        effect_pp = 100.0 * (supported_rate - comparison_rate)
        rows.append({
            "package_id": package_id,
            "case": "base",
            "effect_pp": round(effect_pp, 2),
            "n_supported": cohort_n,
            "n_comparison": COMPARISON_N,
            "method": "diff_in_proportions",
            "evidence_status": "synthetic",
            "source": "financial_layer/data/employment_cohort_synthetic.csv",
            "notes": (
                "Base case computed from the synthetic cohort. The comparison group is not "
                "randomised, so this is a scenario contrast, not a causal effect."
            ),
        })
        rows.append({
            "package_id": package_id,
            "case": "low",
            "effect_pp": round(max(effect_pp - 8.0, 0.0), 2),
            "n_supported": cohort_n,
            "n_comparison": COMPARISON_N,
            "method": "assumption",
            "evidence_status": "synthetic",
            "source": "stress case derived from the synthetic base",
            "notes": "Base minus 8 percentage points, floored at zero. Stress case, not a confidence bound.",
        })
        rows.append({
            "package_id": package_id,
            "case": "high",
            "effect_pp": round(effect_pp + 8.0, 2),
            "n_supported": cohort_n,
            "n_comparison": COMPARISON_N,
            "method": "assumption",
            "evidence_status": "synthetic",
            "source": "stress case derived from the synthetic base",
            "notes": "Base plus 8 percentage points. Upside stress case, not a forecast or probability.",
        })

    rows.append({
        "package_id": "M1",
        "case": "base",
        "effect_pp": 0.0,
        "n_supported": 0,
        "n_comparison": COMPARISON_N,
        "method": "assumption",
        "evidence_status": "synthetic",
        "source": "measurement package design",
        "notes": "Follow-up measurement: no paid-work effect assumed. It buys evidence, not transitions.",
    })
    for case in ("low", "high"):
        rows.append({
            "package_id": "M1",
            "case": case,
            "effect_pp": 0.0,
            "n_supported": 0,
            "n_comparison": COMPARISON_N,
            "method": "assumption",
            "evidence_status": "synthetic",
            "source": "measurement package design",
            "notes": "Measurement package: no paid-work effect assumed in any stress case.",
        })

    return pd.DataFrame(rows)


def validate(cohort: pd.DataFrame, ledger: pd.DataFrame, effects: pd.DataFrame, packages: pd.DataFrame) -> None:
    if cohort["person_id"].duplicated().any():
        raise ValueError("person_id must be unique")
    if not cohort["in_paid_work_baseline"].eq(0).all():
        raise ValueError("every cohort member must be out of paid work at baseline")
    completed = cohort["followup_completed"].eq(1)
    if cohort.loc[completed, "in_paid_work_12m"].isna().any():
        raise ValueError("completed follow-ups must have a 12-month outcome")
    if cohort.loc[~completed, "in_paid_work_12m"].notna().any():
        raise ValueError("missing follow-ups must not be coded as an outcome")

    grant = ledger[ledger["cost_type"].eq("grant")].groupby("package_id")["amount_cop"].sum()
    expected = packages.set_index("package_id")["cost_base_cop"]
    missing = sorted(set(expected.index) - set(grant.index))
    if missing:
        raise ValueError(f"ledger has no grant lines for packages: {missing}")
    mismatched = {
        package_id: (int(grant[package_id]), int(expected[package_id]))
        for package_id in expected.index
        if int(grant[package_id]) != int(expected[package_id])
    }
    if mismatched:
        raise ValueError(f"grant lines do not reconcile to package base cost: {mismatched}")

    if not set(effects["case"]).issubset({"low", "base", "high"}):
        raise ValueError("effect cases must be low/base/high")
    if effects.duplicated(subset=["package_id", "case"]).any():
        raise ValueError("effect table has duplicate package/case rows")


def main() -> None:
    packages = pd.read_csv(DATA / "packages.csv")
    cohort = build_cohort(packages)
    ledger = build_cost_ledger(packages)
    effects = build_effect_table(cohort)
    validate(cohort, ledger, effects, packages)

    cohort.to_csv(DATA / "employment_cohort_synthetic.csv", index=False, encoding="utf-8-sig")
    ledger.to_csv(DATA / "employment_cost_ledger_synthetic.csv", index=False, encoding="utf-8-sig")
    effects.to_csv(DATA / "package_employment_effects.csv", index=False, encoding="utf-8-sig")

    supported = cohort[cohort["arm"].eq("supported")]
    comparison = cohort[cohort["arm"].eq("comparison")]
    print(f"cohort -> {len(cohort)} people ({len(supported)} supported, {len(comparison)} comparison)")
    print(f"follow-up completed -> {int(cohort['followup_completed'].sum())}/{len(cohort)} "
          f"({cohort['followup_completed'].mean():.1%})")
    print(f"ledger -> {len(ledger)} lines; grant COP {int(ledger.loc[ledger.cost_type.eq('grant'), 'amount_cop'].sum()):,}; "
          f"investment principal COP {int(ledger.loc[ledger.cost_type.eq('investment'), 'amount_cop'].sum()):,}")
    print(f"effects -> {len(effects)} rows")
    base = effects[effects["case"].eq("base")]
    for row in base.itertuples(index=False):
        print(f"  {row.package_id}: {row.effect_pp:+.1f} pp  (n_supported={row.n_supported})")


if __name__ == "__main__":
    main()
