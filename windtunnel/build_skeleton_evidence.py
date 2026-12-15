#!/usr/bin/env python
"""
M1 step 1 — evidence-backing pass: bind the 108 institutional causal claims
to the causal skeleton.

Each claim is hand-classified (read in full, one by one) as bearing on:
  L*/M*/R*/B*  a skeleton link, mechanism, or loop   -> role: supports |
                                                       contradicts | qualifies
  context:*    territorial causality (the world the program operates in)
               -> the exogenous-driver inventory the M2 engine needs
  candidate:*  a mechanism/link the skeleton is MISSING (with its evidence)

The classification dict below is the curated artifact (classified_by tag).
The script joins it to semantic_evidence.csv, validates every id against the
skeleton tables, applies PRE-REGISTERED verdict rules, and writes:
  data/claim_link_map.csv        claim -> bears_on + quote (audit table)
  data/skeleton_warrant.csv      per skeleton object: evidence counts + verdict
  SKELETON_EVIDENCE.md           the M1 evidence report

Run:  python build_skeleton_evidence.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
W4P = HERE.parent
ANALYSIS = W4P / "analysis"
DATA = HERE / "data"
CLASSIFIED_BY = "mimo (full read of 108 claims), 2026-10-20"


def md_table(df: pd.DataFrame) -> str:
    """Minimal markdown table (avoids the tabulate dependency)."""
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |",
             "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |")
    return "\n".join(lines)

# ─── Pre-registered verdict rules (declared before computing, M0 discipline) ──
# corroborated : >=2 supports, 0 contradicts
# partial      : 1 support, 0 contradicts
# contested    : contradicts >= supports and >=1 contradict
# floating     : no supports, no contradicts (qualifies alone do not lift it)
RULES = {"corroborated": ">=2 supports, 0 contradicts",
         "partial": "1 support, 0 contradicts",
         "contested": ">=1 contradict and contradicts >= supports",
         "floating": "no supports and no contradicts"}

# ─── Curated mapping: claim_id -> (bears_on, role, note) ─────────────────────
# Skeleton objects: L1..L5 links, M_* mechanisms, R*/B* loops.
# context:* clusters feed the M2 exogenous drivers. candidate:* = missing.
M: dict[str, tuple[str, str, str]] = {
    # — skeleton: trust/participation engine —
    "batch_03_p00-11:24": ("L2", "supports", "trust enables knowledge sharing, collective participation, risk-taking — primary L2 evidence"),
    "batch_03_p00-11:25": ("L2", "supports", "ASITAPUR rotary fund worked precisely because of group cohesion and joint work"),
    "batch_03_p00-11:26": ("L2", "supports", "weak-trust organizations fragment and depend on permanent external support"),
    "batch_02:55": ("L2", "supports", "institutional distrust -> isolated individual ventures (sign-consistent, inverted framing)"),
    "batch_05:24": ("L4", "supports", "positive W4P prototype results generated credibility and trust — primary L4/R2 evidence"),
    "batch_05:92": ("L4", "supports", "positive prior program results generated high trust among actors"),
    "batch_12:51": ("L4", "qualifies", "prototype success requires post-implementation marketing — scope condition on R2"),
    "batch_03_p00-11:51": ("M_trust_presence", "supports", "practice change works when knowledge comes from a local person relating directly to families — CMO evidence"),
    # — skeletons loops with direct rationale —
    "batch_04:25": ("R3_documentation_funding", "supports", "records are the base of traceability because they demonstrate quality — the institutional why behind L5"),
    "batch_03_p12-23:135": ("M_demonstration", "supports", "community endorsement legitimizes results - social analog of seeing peers succeed (mapped 2026-10-28)"),
    # — candidate mechanisms the skeleton lacks —
    "batch_02:19": ("L6", "supports", "transport and care costs make jobs unsustainable - care-burden relation (mapped 2026-10-28)"),
    "batch_02:21": ("L6", "supports", "family responsibilities shape women's educational/labor trajectories (mapped 2026-10-28)"),
    "batch_02:39": ("L6", "supports", "care duties, economic limits, family contexts -> training/permanence/job search (mapped 2026-10-28)"),
    "batch_03_p24-35:74": ("L6", "supports", "household/care prioritization pushes women's business role to second plane (mapped 2026-10-28)"),
    "batch_16a:9": ("L6", "qualifies", "women's care role -> men's greater participation - substitution channel; stated +1 endpoint is men's participation (mapped 2026-10-28)"),
    "batch_07:35": ("L7", "supports", "intrafamily violence and economic control limit women's business capacity - STATED sign -1 (mapped 2026-10-28)"),
    "batch_15a:33": ("L7", "qualifies", "women's leadership is essential for heritage and responsible tourism - the asset side (mapped 2026-10-28)"),
    "batch_18:70": ("M_key_person", "supports", "single-promoter dependency concentrates knowledge -> model unsustainability (mapped 2026-10-28)"),
    "batch_01_p54-64:28": ("candidate:finance_governance_capacity", "candidate", "credit without financial-management capacity worsens outcomes - complementary-capacity condition; mapped LEAVE OUT 2026-10-28 (CIB condition + Law 2294 scenario)"),
    # — context: climate shocks (the exogenous driver with measured nonlinearity) —
    "batch_01_p00-14:14": ("context:climate", "context", "climate variability -> environmental/social/economic impacts"),
    "batch_01_p00-14:17": ("context:climate", "context", "disrupted farm dynamics -> crop damage, rural fragility"),
    "batch_01_p15-29:16": ("context:climate", "context", "Jan 2026 floods -> drainage damage across visited farms"),
    "batch_01_p15-29:23": ("context:climate", "context", "waterlogged soils BLOCK all other interventions — bottleneck/prerequisite structure"),
    "batch_01_p15-29:26": ("context:climate", "context", ">12h waterlogging harms bunch, >36h total loss — measured dose-response threshold"),
    "batch_01_p15-29:33": ("context:climate", "context", "inability to drain identified as ROOT CAUSE of other production problems"),
    "batch_03_p24-35:100": ("context:climate", "context", "river changes -> floods impact agriculture and water systems"),
    "batch_03_p24-35:105": ("context:climate", "context", "extreme rain saturates soil, accelerates nutrient loss"),
    "batch_03_p24-35:106": ("context:climate", "context", "heavy rain degrades access roads -> inputs cannot reach collection points"),
    "batch_03_p24-35:107": ("context:climate", "context", "pest proliferation associated with climate variability"),
    "batch_12:56": ("context:climate", "context", "cloudiness increase affects banana fruit filling"),
    "batch_12:57": ("context:climate", "context", "floods -> bunch cycle damage above 12h"),
    "batch_12:58": ("context:climate", "context", "floods -> severe/total loss above 36h (second threshold measurement)"),
    "batch_15b:12": ("context:climate", "context", "producer worries derive from persistent winter-wave impacts"),
    "batch_16a:2": ("context:climate", "context", "roads, climate, transport -> production costs and lost market opportunities"),
    # — context: economic shocks —
    "batch_01_p00-14:33": ("context:economic_shock", "context", "family conflicts derive from crop loss, pressure, debt"),
    "batch_01_p30-41:17": ("context:economic_shock", "context", "cocoa price instability -> youth demotivation"),
    "batch_01_p30-41:18": ("context:economic_shock", "context", "cocoa prices -> generational renewal of producer families"),
    "batch_03_p24-35:78": ("context:economic_shock", "context", "tourism slowdown confined women to household activities"),
    "batch_03_p12-23:97": ("context:economic_shock", "context", "pandemic interrupted dynamics, caused youth migration"),
    "batch_14:7": ("context:economic_shock", "context", "community tourism service ceased after economic dynamics changed"),
    "batch_14:8": ("context:economic_shock", "context", "tourism decline -> youth out-migration"),
    "batch_15b:21": ("context:economic_shock", "context", "pandemic and migration crisis -> negative employment impact"),
    # — context: crisis as coordination catalyst —
    "batch_01_p30-41:36": ("context:crisis_coordination", "context", "emergency context gave the Mesa a coordination-platform role"),
    "batch_01_p42-47:19": ("context:crisis_coordination", "context", "emergency reinforces articulating role; coordination is a recovery condition"),
    # — context: production & recovery —
    "batch_01_p00-14:12": ("context:production", "context", "low cocoa productivity <- inputs, density, practices"),
    "batch_01_p30-41:6": ("context:production", "context", "without farm management no technical intervention is sustainable"),
    "batch_01_p30-41:14": ("context:production", "context", "recovery estimates driven by inputs, post-harvest infrastructure, capital"),
    "batch_03_p12-23:13": ("context:production", "context", "correct input application -> productivity gains"),
    "batch_04:14": ("context:production", "context", "legumes -> erosion avoided, nitrogen fixed, extra income"),
    "batch_04:15": ("context:production", "context", "uncomposted organic matter harms soil nutrient availability"),
    "batch_12:92": ("context:production", "context", "recovery depends on crop/drainage rehab, technical strengthening, planning"),
    "batch_14:118": ("context:production", "context", "good milking practices -> milk quality improved"),
    "batch_18:86": ("context:production", "context", "crop improvements from correct input application"),
    # — context: food-safety/quality systems —
    "batch_04:1": ("context:quality", "context", "quality only if every actor complies 100% with all procedures"),
    "batch_04:6": ("context:quality", "context", "pesticides near harvest -> residues"),
    "batch_04:7": ("context:quality", "context", "physical hazards -> crop damage, pests, productivity loss"),
    "batch_04:11": ("context:quality", "context", "un disinfect ed tools -> disease transmission between plants and produce"),
    "batch_04:19": ("context:quality", "context", "regular cleaning is cheapest pest prevention"),
    # — context: environment —
    "batch_04:21": ("context:environment", "context", "humans as main cause of environmental destruction"),
    "batch_07:49": ("context:environment", "context", "deforestation <- lack of conservation programs and burning"),
    # — context: markets —
    "batch_02:52": ("context:market", "context", "fragmented structure -> competitive pressure between territorial actors"),
    "batch_02:61": ("context:market", "context", "more ventures without market -> saturation"),
    "batch_02:64": ("context:market", "context", "dispersed services, no articulation -> fragmented offer, weak logistics"),
    "batch_02:71": ("context:market", "context", "similar ventures concentrate -> price competition, margin loss"),
    "batch_03_p00-11:11": ("context:market", "context", "milk quality gain does not raise price without negotiated standard — benefit does not pass through"),
    "batch_10:48": ("context:market", "context", "conditions restrict access to wider markets and formal finance"),
    "batch_12:63": ("context:market", "context", "export production redirected to national market after climate impacts"),
    "batch_12:64": ("context:market", "context", "low-quality fruit supply -> significant price drop"),
    "batch_17:75": ("context:market", "context", "traveler environmental awareness pushes industry toward sustainability"),
    "batch_17:83": ("context:market", "context", "situation limits sector competitiveness and local economic contribution"),
    "batch_02:72": ("context:digital", "context", "low digital adoption -> low visibility toward tourist flows"),
    "batch_16b:2": ("context:digital", "context", "digital showcase contributes to local economic development"),
    "batch_16b:3": ("context:digital", "context", "digital showcase -> information access, visitor experience, sustainable tourism"),
    # — context: enterprise —
    "batch_01_p48-53:4": ("context:enterprise", "context", "dual income streams limit accelerated venture growth"),
    "batch_01_p48-53:10": ("context:enterprise", "context", "71.4% sectoral concentration -> market vulnerability"),
    "batch_05:90": ("context:enterprise", "context", "circular economy transformation -> incomes, sustainability, innovation"),
    "batch_15a:6": ("context:enterprise", "context", "clients lost to service inactivity and discontinuity"),
    "batch_15a:8": ("context:enterprise", "context", "cabin sales to private parties -> reduced operational capacity"),
    # — context: governance gaps —
    "batch_02:85": ("context:governance", "context", "many support initiatives, no results: articulation, duplication, no coordination"),
    "batch_02:87": ("context:governance", "context", "Cartagena institutional offer dispersed -> reduced impact"),
    "batch_03_p12-23:61": ("context:governance", "context", "weak articulation -> underused gastronomic potential"),
    "batch_09:15": ("context:governance", "context", "decision concentration in teaching staff limits student autonomy"),
    "batch_13:70": ("context:governance", "context", "good public-management projects lack continuity <- quadrennial government changes"),
    # — context: finance —
    "batch_01_p54-64:20": ("context:finance", "context", "CODESPA fund-administration model -> appropriation, lower intermediary costs, local capacity"),
    "batch_01_p54-64:41": ("context:finance", "context", "financial inclusion and productive investment condition value chains"),
    "batch_02:54": ("context:finance", "context", "informal financing -> less liquidity, more vulnerability"),
    "batch_03_p00-11:61": ("context:finance", "context", "no adapted credit system -> hinders growth and sustainability"),
    "batch_03_p00-11:72": ("context:finance", "context", "shared rules + community appropriation -> resource access, economic autonomy"),
    # — context: accompaniment (the program's own theory at work) —
    "batch_02:28": ("context:accompaniment", "context", "accompaniment and skill strengthening were the differential element in job insertion"),
    "batch_03_p00-11:59": ("context:accompaniment", "context", "promoter impact rises with standardized monitoring tools and materials"),
    "batch_11:31": ("context:accompaniment", "context", "COTUMAR consolidated experience via W4P/CODESPA strengthening — program-attributed"),
    "batch_11:38": ("context:accompaniment", "context", "initiative strengthened its model via CODESPA network accompaniment — program-attributed"),
    "batch_11:39": ("context:accompaniment", "context", "ventures strengthened via CODESPA/INTERACTUAR accompaniment — program-attributed"),
    "batch_12:74": ("context:accompaniment", "context", "technical accompaniment -> better decisions and productivity"),
    # — context: labor —
    "batch_02:13": ("context:labor", "context", "practical skills not formally recognized -> limit employment insertion"),
    "batch_02:37": ("context:labor", "context", "employment barriers are structural, not individual"),
    "batch_02:46": ("context:labor", "context", "critical problems -> sustained exclusion of caregivers, youth, informal workers"),
    "batch_02:62": ("context:labor", "context", "Redes de Barrio responded to low formal employability and mobility limits"),
    # — context: infrastructure —
    "batch_03_p12-23:140": ("context:infrastructure", "context", "unstable road infrastructure restricts tourist flow"),
    "batch_03_p24-35:29": ("context:infrastructure", "context", "ASITAPUR cocoa ships with high logistics costs due to distance"),
    "batch_14:11": ("context:infrastructure", "context", "open-air waste -> hinders tourism reactivation and territorial salubrity"),
    "batch_14:28": ("context:infrastructure", "context", "collection truck does not enter vereda -> open-air disposal or burning"),
    # — context: collective action / social capital —
    "batch_02:32": ("context:collective_action", "context", "social capital significantly influences employability"),
    "batch_03_p12-23:29": ("context:collective_action", "context", "collaboration -> immediate economic efficiencies"),
    "batch_03_p24-35:23": ("context:collective_action", "context", "collective action (rotary funds, associations) may effectively reduce costs and manage risk"),
    "batch_01_p42-47:11": ("context:collective_action", "context", "multi-actor participation identified a base for territorial articulation"),
    "batch_18:84": ("context:collective_action", "context", "joint purchase alliance -> lower input cost"),
    # — context: security —
    "batch_02:58": ("context:security", "context", "insecurity and extortion -> fear of making ventures visible"),
}


def main() -> None:
    ev = pd.read_csv(ANALYSIS / "semantic_evidence.csv")
    causal = ev[ev.claim_type == "causal_claim"].drop_duplicates(subset=["claim_id"])

    # validate: every curated id exists, every claim is curated
    missing = sorted(set(M) - set(causal.claim_id))
    uncurated = sorted(set(causal.claim_id) - set(M))
    if missing:
        print(f"✗ curated ids not in semantic_evidence.csv: {missing}"); sys.exit(1)
    if uncurated:
        print(f"✗ {len(uncurated)} causal claims not classified: {uncurated}"); sys.exit(1)

    skeleton_ids = set()
    for name in ("links", "mechanisms", "loops"):
        df = pd.read_csv(DATA / f"skeleton_{name}.csv")
        idcol = {"links": "link_id", "mechanisms": "mechanism_id", "loops": "loop_id"}[name]
        skeleton_ids.update(df[idcol])
    bad = sorted({b for b, _, _ in M.values() if b not in skeleton_ids
                  and not b.startswith(("context:", "candidate:"))})
    if bad:
        print(f"✗ bears_on ids not in skeleton: {bad}"); sys.exit(1)

    # join
    rows = []
    for _, c in causal.iterrows():
        bears_on, role, note = M[c.claim_id]
        rows.append({
            "claim_id": c.claim_id, "bears_on": bears_on, "role": role, "note": note,
            "modality": c.modality, "polarity": c.polarity,
            "subject_text": c.subject_text, "operator_text": c.operator_text,
            "object_text": c.object_text, "gloss_en": c.gloss_en,
            "themes": c.themes, "source_pdf": c.source_pdf, "source_page": c.source_page,
            "confidence": c.confidence, "classified_by": CLASSIFIED_BY,
        })
    cmap = pd.DataFrame(rows)
    DATA.mkdir(exist_ok=True)
    cmap.to_csv(DATA / "claim_link_map.csv", index=False, encoding="utf-8-sig")

    # ─── warrant per skeleton object ─────────────────────────────────────────
    warrant = []
    skel_meta = []
    for name, idcol in (("links", "link_id"), ("mechanisms", "mechanism_id"),
                        ("loops", "loop_id")):
        df = pd.read_csv(DATA / f"skeleton_{name}.csv")
        for _, r in df.iterrows():
            skel_meta.append((r[idcol], name, r.get("character", r.get("name", ""))))

    for oid, otype, desc in skel_meta:
        sub = cmap[cmap.bears_on == oid]
        n_sup = int((sub.role == "supports").sum())
        n_con = int((sub.role == "contradicts").sum())
        n_qua = int((sub.role == "qualifies").sum())
        if n_con >= 1 and n_con >= n_sup:
            verdict = "contested"
        elif n_sup >= 2:
            verdict = "corroborated"
        elif n_sup == 1:
            verdict = "partial"
        else:
            verdict = "floating"
        warrant.append({
            "object_id": oid, "object_type": otype, "n_support": n_sup,
            "n_contradict": n_con, "n_qualify": n_qua, "verdict": verdict,
            "modality_actual": int((sub.modality == "actual").sum()),
            "modality_conditional": int((sub.modality.isin(["conditional", "hypothetical"])).sum()),
            "claim_ids": ";".join(sub.claim_id), "description": str(desc)[:100],
        })

    # candidates carry their own evidence counts
    cand = cmap[cmap.bears_on.str.startswith("candidate:")]
    for bears_on, sub in cand.groupby("bears_on"):
        warrant.append({
            "object_id": bears_on, "object_type": "candidate",
            "n_support": len(sub), "n_contradict": 0,
            "n_qualify": int((sub.role == "qualifies").sum()),
            "verdict": "proposed", "modality_actual": int((sub.modality == "actual").sum()),
            "modality_conditional": int((sub.modality.isin(["conditional", "hypothetical"])).sum()),
            "claim_ids": ";".join(sub.claim_id),
            "description": "MISSING from skeleton — evidence present in corpus",
        })

    wdf = pd.DataFrame(warrant).sort_values(["object_type", "object_id"])
    wdf.to_csv(DATA / "skeleton_warrant.csv", index=False, encoding="utf-8-sig")

    # ─── report ──────────────────────────────────────────────────────────────
    ctx = cmap[cmap.bears_on.str.startswith("context:")]
    clusters = Counter(ctx.bears_on.str.replace("context:", "", regex=False))
    n_skel = int((cmap.bears_on.str.match(r"^[LMRB]")).sum())

    md = [f"# Skeleton evidence — M1 step 1\n",
          f"**Generated:** by `build_skeleton_evidence.py` · claims classified by: {CLASSIFIED_BY}\n",
          "**Method:** all 108 distinct institutional causal claims read in full and bound to "
          "skeleton objects. Verdict rules were pre-registered before computing "
          f"(`RULES` in the script): {RULES}.\n",
          "## Headline findings\n",
          f"1. **The corpus documents the territory, not the program.** "
          f"Only {n_skel}/108 claims bear on program mechanisms; {len(ctx)}/108 are territorial "
          "causality (context clusters below). The institution's own causal claims are almost "
          "entirely about the world it operates in — its *theory of itself* is under-documented. "
          "This is exactly what M1 stakeholder sessions must supply.\n",
          f"2. **B1 (Paperwork Trap) floats with zero evidence** — nobody documents their own "
          "reporting burden. Expected, and now confirmed: it is stakeholder question #1.\n",
          "3. **L2 and L4 are corroborated** by real quotes (trust→participation: 4 claims; "
          "prototypes→trust: 2 claims) — the growth engine R1/R2 has a warranted half.\n",
          "4. **No gender mechanism exists despite obj_gender being the primary objective** — "
          "6 claims (care burden) + 2 (gender constraints) form two ready-made candidate "
          "mechanisms with evidence already attached.\n",
          "5. **The climate cluster contains measured nonlinearity** (>12h/>36h waterlogging "
          "thresholds, a stated bottleneck: 'waterlogged soils prevent ANY other intervention') — "
          "the territory itself supplies tipping-point structure for the M2 exogenous drivers.\n",
          "## Warrant table (skeleton objects)\n",
          wdf[wdf.object_type != "candidate"][
              ["object_id", "object_type", "n_support", "n_contradict", "n_qualify",
               "verdict", "modality_conditional"]].pipe(md_table),
          "\n## Candidate additions (missing from skeleton, evidence in corpus)\n",
          wdf[wdf.object_type == "candidate"][
              ["object_id", "n_support", "n_qualify", "claim_ids"]].pipe(md_table),
          "\n## Context clusters — exogenous-driver inventory for the M2 engine\n",
          pd.DataFrame(sorted(clusters.items(), key=lambda x: -x[1]),
                       columns=["cluster", "n_claims"]).pipe(md_table),
          "\n## Stakeholder questions for M1 sessions (one per floating object)\n",
          "| Object | Question |\n|---|---|",
          "| L1 participation→trust | Does participation build trust here, or must trust come first? Which order have you seen? |",
          "| L3 reporting→capacity | Does filling W4P forms take time from delivery? Roughly how much? |",
          "| L5 records→burden | Is recording extra work, or part of the job? |",
          "| M_demonstration | Do women join because they saw someone like them join first? |",
          "| M_fatigue | At how many meetings per quarter do people stop coming? |",
          "| candidate:care_burden | Do care duties keep women from sessions? Which zones worst? |",
          "| candidate:key_person | If one promoter left, what stops? |",
    ]
    (HERE / "SKELETON_EVIDENCE.md").write_text("\n".join(md), encoding="utf-8")

    print(f"✓ {len(cmap)} claims classified (context {len(ctx)} | skeleton-bearing {n_skel} | "
          f"candidates {len(cand)})")
    print(f"✓ warrant -> data/skeleton_warrant.csv  ({len(wdf)} objects)")
    for v in ("corroborated", "partial", "contested", "floating", "proposed"):
        n = int((wdf.verdict == v).sum())
        if n:
            print(f"    {v}: {n}  ({', '.join(wdf[wdf.verdict == v].object_id)})")
    print("✓ report -> SKELETON_EVIDENCE.md")


if __name__ == "__main__":
    main()
