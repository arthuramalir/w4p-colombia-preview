#!/usr/bin/env python
"""Perception analysis — recorded voices against the semantic map and SISBEN.

Read-only analysis behind the "What people think" page. The module keeps three
layers separate:

1. **What the programme recorded** — 65 perception records with a zone, gender,
   age, occupation and programme-assigned topics.
2. **What the record text mentions** — a transparent lexical screen over the
   same 14-issue vocabulary used by the semantic map. This is a mention screen,
   not independent coding, and it says nothing about salience or stance.
3. **What the references say** — weighted sex and age distributions from the
   DNP SISBEN IV 2022 municipal sample for Necoclí (registered/eligible), and a
   separate DANE 2026 general-population projection. The two are never merged.

The module does not estimate prevalence, representativeness, response rates or
effects. All comparisons are descriptive.

Sources
-------
raw/perceptions.json
raw/session-listenings.json
raw/colombia_search/uraba/sisben_personas_uraba.csv
raw/colombia_search/benchmarks/dane_population_reference.csv
analysis/embeddings/claims_index.csv
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
ANALYSIS = ROOT / "analysis"
RAW = ROOT / "raw"

PERCEPTIONS_FILE = RAW / "perceptions.json"
SESSIONS_FILE = RAW / "session-listenings.json"
SISBEN_FILE = RAW / "colombia_search" / "uraba" / "sisben_personas_uraba.csv"
POPULATION_FILE = (RAW / "colombia_search" / "benchmarks"
                   / "dane_population_reference.csv")
POPULATION_SUMMARY_FILE = (RAW / "colombia_search" / "benchmarks"
                           / "dane_population_reference_summary.csv")
POPULATION_YEAR = 2026
CLAIMS_INDEX = ANALYSIS / "embeddings" / "claims_index.csv"

# ── the controlled 14-issue vocabulary ───────────────────────────────────────
# Labels mirror app_pages/thematic_map.py so the two pages agree.
ISSUE_ORDER = [
    "gobernanza", "turismo", "comercializacion", "formacion", "empleo", "agro",
    "ambiente", "financiacion", "infraestructura", "juventud", "territorio",
    "etnicidad", "salud", "genero",
]
ISSUE_LABELS = {
    "gobernanza": "Governance", "turismo": "Tourism",
    "comercializacion": "Commercialisation", "formacion": "Training",
    "empleo": "Employment", "agro": "Agriculture", "ambiente": "Environment",
    "financiacion": "Finance", "infraestructura": "Infrastructure",
    "juventud": "Youth", "territorio": "Territory", "etnicidad": "Ethnicity",
    "salud": "Health", "genero": "Gender",
}
# ── programme topic -> semantic issue crosswalk ──────────────────────────────
# "Direct" means the two labels describe the same domain. "Partial" means the
# topic is related but is not the same construct, so no claim count is shown.
# "None" means the semantic map has no equivalent. This is an analyst's
# crosswalk, not a programme code.
PERCEPTION_TOPIC_BRIDGE: dict[str, dict] = {
    "Agriculture": {
        "issue": "agro", "bridge": "Direct",
        "note": "Agricultural production and rural livelihoods.",
    },
    "Commercialization": {
        "issue": "comercializacion", "bridge": "Direct",
        "note": "Sales, prices and market access.",
    },
    "Education": {
        "issue": "formacion", "bridge": "Direct",
        "note": "Education and training.",
    },
    "Youth inclusion": {
        "issue": "juventud", "bridge": "Direct",
        "note": "Youth-specific inclusion.",
    },
    "Gender equality and inclusion": {
        "issue": "genero", "bridge": "Direct",
        "note": "Gender equality and inclusion.",
    },
    "Innovation and new technologies": {
        "issue": "empleo", "bridge": "Partial",
        "note": "The issue vocabulary puts innovation under employment; "
                "technology also sits under infrastructure.",
    },
    "Services": {
        "issue": "empleo", "bridge": "Partial",
        "note": "Service-sector work; the map has no separate services issue.",
    },
    "Materials industry": {
        "issue": "empleo", "bridge": "Partial",
        "note": "Manufacturing work; the map has no separate industry issue.",
    },
    "Food products processing": {
        "issue": "agro", "bridge": "Partial",
        "note": "Agro-food value chain; also employment.",
    },
    "Business services": {
        "issue": "empleo", "bridge": "Partial",
        "note": "Business-service work; the map has no separate services issue.",
    },
    "Transversal activities": {
        "issue": None, "bridge": "None",
        "note": "No semantic-map equivalent.",
    },
}

# ── lexical terms for the 14 issues ─────────────────────────────────────────
# The controlled vocabulary lives in build_embeddings.py. These are Spanish
# surface forms used only to detect *mention* in cleaned perception text. The
# screen is intentionally transparent and can be audited term by term.
ISSUE_TERMS: dict[str, tuple[str, ...]] = {
    "gobernanza": (
        "gobernanza", "participacion", "asociatividad", "liderazgo", "alianzas",
        "comunidad", "organizacion", "confianza", "articulacion", "capital social",
        "municipio", "apoyo municipal", "centralismo", "mesa",
    ),
    "turismo": (
        "turismo", "turista", "turistas", "gastronomia", "hospitalidad",
        "hotel", "restaurante", "rutas turisticas",
    ),
    "comercializacion": (
        "comercializacion", "comercializar", "comercializa", "mercadeo",
        "abastecimiento", "ingresos", "cadena", "exportacion", "venta",
        "ventas", "precio", "precios", "cliente", "clientes", "mercado",
        "intermediario", "intermediarios", "bodega", "punto de venta",
    ),
    "formacion": (
        "formacion", "asistencia tecnica", "capacitacion", "educacion",
        "talento", "diagnostico", "aprender", "curso", "entrenamiento",
        "conocimientos", "administracion", "taller", "talleres",
    ),
    "empleo": (
        "empleo", "emprendimiento", "emprendedor", "emprendedores", "negocio",
        "negocios", "formalizacion", "trabajo", "mano de obra",
    ),
    "agro": (
        "agro", "agricultura", "agricultor", "agricultores", "agropecuario",
        "ganaderia", "produccion", "productividad", "cacao", "platano",
        "platanero", "pesca", "semilla", "riego", "suelo", "cultivo",
        "finca", "campesino", "campesinos",
    ),
    "ambiente": (
        "clima", "ambiente", "ambiental", "sostenibilidad", "sostenible",
        "residuos", "economia circular", "recursos naturales",
        "cambio climatico", "drenaje", "contaminacion",
    ),
    "financiacion": (
        "financiacion", "financiamiento", "credito", "prestamo", "inversion",
        "presupuesto", "subsidio", "capital", "recursos economicos", "dinero",
        "maquinaria", "banco",
    ),
    "infraestructura": (
        "infraestructura", "transporte", "comunicacion", "conectividad",
        "servicios publicos", "logistica", "tecnologia", "internet", "via",
        "vias", "carretera", "energia", "agua",
    ),
    "juventud": (
        "juventud", "joven", "jovenes", "adolescente", "adolescentes",
    ),
    "territorio": (
        "territorio", "economia rural", "ordenamiento", "desarrollo local",
        "vereda", "rural",
    ),
    "etnicidad": (
        "etnicidad", "afro", "afrodescendiente", "afrodescendientes",
        "indigena", "indigenas", "identidad cultural", "resguardo",
    ),
    "salud": (
        "salud", "nutricion", "bienestar", "enfermedad", "medico",
    ),
    "genero": (
        "genero", "mujer", "mujeres", "equidad de genero", "igualdad de genero",
        "cuidados",
    ),
}

# ── standard facilitator prompts embedded in retos/oportunidades ─────────────
# 57 of the 65 records mix the interview script into the answer field. These
# patterns remove the five recurring questions before the lexical screen; the
# raw fields themselves are never altered.
PROMPT_PATTERNS = tuple(re.compile(p, flags=re.IGNORECASE) for p in (
    r"¿?Cu[aá]les son los principales problemas que identifica en la "
    r"comercializaci[oó]n de sus productos/servicios\?",
    r"¿?En cu[aá]l proceso podr[ií]a implementar una tecnolog[ií]a\?",
    r"En qu[eé] temas le gustar[ií]a profundizar y qu[eé] cree son importantes "
    r"para mejorar su negocio\?",
    r"¿?Cu[aá]les son los principales desaf[ií]os que enfrent[oó] o enfrenta "
    r"al momento de emprender\?",
    r"¿?Qu[eé] oportunidades le gustar[ií]a tener para que su negocio crezca\?",
))

# ── display mappings (raw values are lower-case and underscore-coded) ───────
AGE_LABELS = {
    "less than 20": "Under 20",
    "between 20-29": "20–29",
    "between 30-39": "30–39",
    "between 40-49": "40–49",
    "between 50-65": "50–65",
    "more than 65": "Over 65",
}
AGE_ORDER = [
    "Under 20", "20–29", "30–39", "40–49", "50–65", "Over 65", "Not recorded",
]
OCCUPATION_LABELS = {
    "campo": "Campo (field)",
    "turismo": "Tourism",
    "produccion_alimentos": "Food production",
    "autonomo": "Self-employed",
    "servicios": "Services",
    "estudiante": "Student",
}
GENDER_LABELS = {"woman": "Women", "man": "Men"}
SISBEN_SEX_LABELS = {1: "Men", 2: "Women"}
SISBEN_AGE_BANDS = {
    1: "0–5", 2: "6–11", 3: "12–17",
    4: "18–28", 5: "29–59", 6: "60+",
}
SISBEN_ADULT_BANDS = (4, 5, 6)


# ── text helpers ────────────────────────────────────────────────────────────
def _load_redact() -> dict[str, str]:
    path = ROOT / "redact_names.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


_REDACT = _load_redact()


def strip_html(text: object) -> str:
    """Unescape entities, drop tags, and collapse whitespace."""
    if not isinstance(text, str):
        return ""
    text = html.unescape(text).replace("\xa0", " ")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def redact(text: str) -> str:
    """Replace known real names. The source file still contains them."""
    if not isinstance(text, str):
        return text
    for bad, good in _REDACT.items():
        text = re.sub(re.escape(bad), good, text, flags=re.IGNORECASE)
    return text


def strip_prompts(text: str) -> tuple[str, bool]:
    """Remove the standard facilitator questions; return (clean, had_prompt)."""
    cleaned = text
    had_prompt = False
    for pattern in PROMPT_PATTERNS:
        cleaned, n = pattern.subn(" ", cleaned)
        had_prompt = had_prompt or n > 0
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, had_prompt


def fold(text: str) -> str:
    """Lower-case and strip accents so Spanish terms match consistently."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _mentions(term: str, text: str) -> bool:
    """Whole-word match on folded text (terms are already folded)."""
    return re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", text) is not None


# ── loaders ─────────────────────────────────────────────────────────────────
def load_perceptions() -> pd.DataFrame:
    """One row per individual perception record, with prompts stripped.

    Names are redacted at load. The raw text is kept for audit; `text_clean`
    is the version used by the lexical screen.
    """
    if not PERCEPTIONS_FILE.exists():
        raise FileNotFoundError(f"Perception records not found: {PERCEPTIONS_FILE}")

    raw = json.loads(PERCEPTIONS_FILE.read_text(encoding="utf-8")).get("data", [])
    rows = []
    for rec in raw:
        attrs = rec.get("attributes", {})
        zones = [
            z.get("attributes", {}).get("name", "")
            for z in (attrs.get("zones", {}) or {}).get("data", []) or []
        ]
        topics = [
            t.get("attributes", {}).get("name", "")
            for t in (attrs.get("topics", {}) or {}).get("data", []) or []
        ]
        topics = [t for t in topics if t]

        retos_raw = redact(strip_html(attrs.get("retos", "")))
        oportunidades_raw = redact(strip_html(attrs.get("oportunidades", "")))
        retos_clean, retos_prompt = strip_prompts(retos_raw)
        oportunidades_clean, oportunidades_prompt = strip_prompts(oportunidades_raw)
        gender_raw = (attrs.get("gender") or "").strip().lower()
        age_raw = (attrs.get("age") or "").strip().lower()
        occupation_raw = (attrs.get("occupation") or "").strip().lower()

        rows.append({
            "record_id": int(rec.get("id")),
            "zone": zones[0] if zones else "No zone",
            "gender": GENDER_LABELS.get(gender_raw, "Not recorded"),
            "age": AGE_LABELS.get(age_raw, "Not recorded"),
            "occupation": OCCUPATION_LABELS.get(occupation_raw, "Not recorded"),
            "topics": topics,
            "topics_text": ", ".join(topics) if topics else "No topic",
            "retos_raw": retos_raw,
            "oportunidades_raw": oportunidades_raw,
            "retos_clean": retos_clean,
            "oportunidades_clean": oportunidades_clean,
            "text_clean": f"{retos_clean} {oportunidades_clean}".strip(),
            "had_prompts": retos_prompt or oportunidades_prompt,
            "residual_question": "?" in f"{retos_clean} {oportunidades_clean}",
            "created": attrs.get("createdAt"),
            "event_date": attrs.get("date"),
            "date_basis": "source date" if attrs.get("date") else "undated",
            "zones": zones,
            "networks": [
                n.get("attributes", {}).get("name", "")
                for n in (
                    ([attrs["network"]["data"]] if isinstance((attrs.get("network") or {}).get("data"), dict)
                     else (attrs.get("network") or {}).get("data", []) or [])
                )
            ],
        })

    return pd.DataFrame(rows).sort_values("record_id").reset_index(drop=True)


def load_semantic_claims() -> pd.DataFrame:
    """Distinct verified claims with their controlled issue and zone."""
    if not CLAIMS_INDEX.exists():
        return pd.DataFrame()
    claims = pd.read_csv(CLAIMS_INDEX, dtype=str)
    claims["issue"] = claims["issue"].fillna("unmapped").str.strip()
    claims["zone"] = claims["zone"].fillna("Unassigned").str.strip()
    return claims


def load_sisben_reference() -> dict:
    """Weighted SISBEN IV 2022 distributions for Necoclí (cod_mpio 5490)."""
    if not SISBEN_FILE.exists():
        return {}
    data = pd.read_csv(SISBEN_FILE)
    nec = data[data["cod_mpio"].eq(5490)].copy()
    for col in ("fex", "per001", "per002"):
        nec[col] = pd.to_numeric(nec[col], errors="coerce")
    nec = nec.dropna(subset=["fex", "per001", "per002"])

    weighted = float(nec["fex"].sum())
    adults = nec[nec["per002"].isin(SISBEN_ADULT_BANDS)]
    weighted_adults = float(adults["fex"].sum())

    def _sex(frame: pd.DataFrame) -> pd.DataFrame:
        counts = frame.groupby("per001")["fex"].sum().reindex([1, 2]).fillna(0.0)
        total = counts.sum()
        return pd.DataFrame({
            "Group": [SISBEN_SEX_LABELS[i] for i in counts.index],
            "Weighted": counts.values,
            "Share": counts.values / total if total else 0.0,
        })

    def _age(frame: pd.DataFrame) -> pd.DataFrame:
        # Only the bands present in the frame: the adult view has three bands,
        # not six empty rows. This keeps the non-alignment visible.
        bands = [b for b in SISBEN_AGE_BANDS if b in set(frame["per002"].dropna())]
        counts = frame.groupby("per002")["fex"].sum().reindex(bands).fillna(0.0)
        total = counts.sum()
        return pd.DataFrame({
            "Band": [SISBEN_AGE_BANDS[i] for i in counts.index],
            "Weighted": counts.values,
            "Share": counts.values / total if total else 0.0,
        })

    under18 = float(
        nec[nec["per002"].isin((1, 2, 3))]["fex"].sum()
    )
    return {
        "rows": int(nec["size"].sum()),
        "adult_rows": int(adults["size"].sum()),
        "weighted_people": weighted,
        "weighted_adults": weighted_adults,
        "under18_share": under18 / weighted if weighted else 0.0,
        "adult_share": weighted_adults / weighted if weighted else 0.0,
        "sex_all": _sex(nec),
        "sex_adults": _sex(adults),
        "age_all": _age(nec),
        "age_adults": _age(adults),
    }


def load_population_reference(year: int = POPULATION_YEAR) -> dict:
    """DANE projected general population for Necoclí, by area and age.

    This is a third frame, not a replacement for SISBEN. DANE projects the
    resident population from CNPV 2018; SISBEN covers the registered,
    eligibility-targeted population; the perception records are a purposive
    listening sample. The loader returns the 2026 municipal 'Total' area so the
    three frames can be shown side by side without combining them.
    """
    if not POPULATION_FILE.exists():
        return {}
    data = pd.read_csv(POPULATION_FILE)
    data["anio"] = pd.to_numeric(data["anio"], errors="coerce")
    nec = data[(data["municipio"] == "Necoclí")
               & (data["anio"] == year)
               & (data["area"] == "Total")].copy()
    if nec.empty:
        return {}

    def _sex(frame: pd.DataFrame) -> pd.DataFrame:
        counts = (frame.groupby("sex")["population"].sum()
                  .reindex(["Mujeres", "Hombres"]).fillna(0.0))
        total = counts.sum()
        return pd.DataFrame({
            "Group": ["Women", "Men"],
            "People": counts.values,
            "Share": counts.values / total if total else 0.0,
        })

    def _age(frame: pd.DataFrame, scheme: str, order: list[str]) -> pd.DataFrame:
        rows = frame[(frame["band_scheme"] == scheme)
                     & (frame["sex"] == "Total")]
        counts = (rows.set_index("age_band")["population"]
                  .reindex(order).fillna(0.0))
        total = counts.sum()
        return pd.DataFrame({
            "Band": counts.index,
            "People": counts.values,
            "Share": counts.values / total if total else 0.0,
        })

    total = float(nec[(nec["band_scheme"] == "total")
                      & (nec["sex"] == "Total")]["population"].sum())
    women = float(nec[(nec["band_scheme"] == "total")
                      & (nec["sex"] == "Mujeres")]["population"].sum())
    adults = nec[(nec["band_scheme"] == "sisben")
                 & (nec["age_band"] != "0-17")]
    adults_total = float(adults[adults["sex"] == "Total"]["population"].sum())
    women_adults = float(adults[adults["sex"] == "Mujeres"]["population"].sum())

    return {
        "year": year,
        "total": total,
        "women": women,
        "women_share": women / total if total else 0.0,
        "adults_18plus": adults_total,
        "adult_share": adults_total / total if total else 0.0,
        "women_adults": women_adults,
        "women_adult_share": (women_adults / adults_total
                              if adults_total else 0.0),
        "sex_adults": _sex(adults),
        "age_adults": _age(nec, "perception_adult",
                           ["18-19", "20-29", "30-39", "40-49", "50-65",
                            "over 65"]),
        "age_all": _age(nec, "perception",
                        ["under 20", "20-29", "30-39", "40-49", "50-65",
                         "over 65"]),
    }


def load_attendance_context() -> dict:
    """Session/attendance counts from the raw listening export."""
    if not SESSIONS_FILE.exists():
        return {}
    raw = json.loads(SESSIONS_FILE.read_text(encoding="utf-8")).get("data", [])
    rows = []
    for rec in raw:
        attrs = rec.get("attributes", {})
        zones = [
            z.get("attributes", {}).get("name", "")
            for z in (attrs.get("zones", {}) or {}).get("data", []) or []
        ]
        diversity = attrs.get("diversity_table") or {}
        total = diversity.get("total") if isinstance(diversity, dict) else None
        try:
            total = int(total) if total is not None else None
        except (TypeError, ValueError):
            total = None
        rows.append({"zone": zones[0] if zones else "No zone", "attendance": total})

    sessions = pd.DataFrame(rows)
    attendance = sessions["attendance"]
    nec = sessions[sessions["zone"].eq("Necoclí")]
    by_zone = (
        sessions.groupby("zone")
        .agg(
            sessions=("zone", "size"),
            with_attendance=("attendance", lambda s: int(s.notna().sum())),
            attendances=("attendance", lambda s: int(s.fillna(0).sum())),
        )
        .reset_index()
        .rename(columns={"zone": "Zone", "sessions": "Sessions",
                         "with_attendance": "With attendance total",
                         "attendances": "Recorded attendances"})
    )
    return {
        "sessions": int(len(sessions)),
        "zoned": int((sessions["zone"] != "No zone").sum()),
        "with_attendance": int(attendance.notna().sum()),
        "attendances": int(attendance.fillna(0).sum()),
        "necocli_sessions": int(len(nec)),
        "necocli_with_attendance": int(nec["attendance"].notna().sum()),
        "necocli_attendances": int(nec["attendance"].fillna(0).sum()),
        "by_zone": by_zone,
    }


# ── semantic-map comparisons ────────────────────────────────────────────────
def issue_claim_table(claims: pd.DataFrame, zone: str = "Necoclí") -> pd.DataFrame:
    """Necoclí claims per controlled issue, with share of mapped claims."""
    if claims.empty:
        return pd.DataFrame(columns=["issue", "issue_label", "claims", "claim_share"])
    zoned = claims[claims["zone"].eq(zone)]
    mapped = zoned[zoned["issue"].isin(ISSUE_ORDER)]
    counts = mapped["issue"].value_counts().reindex(ISSUE_ORDER).fillna(0).astype(int)
    total = int(counts.sum())
    return pd.DataFrame({
        "issue": ISSUE_ORDER,
        "issue_label": [ISSUE_LABELS[i] for i in ISSUE_ORDER],
        "claims": counts.values,
        "claim_share": counts.values / total if total else 0.0,
    })


def perception_issue_hits(perc: pd.DataFrame) -> pd.DataFrame:
    """Long table: one row per (record, issue) with at least one term hit."""
    rows = []
    for rec in perc.itertuples():
        text = fold(rec.text_clean)
        for issue in ISSUE_ORDER:
            found = [term for term in ISSUE_TERMS[issue] if _mentions(term, text)]
            if found:
                rows.append({
                    "record_id": rec.record_id,
                    "issue": issue,
                    "issue_label": ISSUE_LABELS[issue],
                    "matched_terms": ", ".join(found),
                    "n_terms": len(found),
                })
    return pd.DataFrame(
        rows, columns=["record_id", "issue", "issue_label", "matched_terms", "n_terms"]
    )


def issue_emphasis_table(
    perc: pd.DataFrame,
    claims: pd.DataFrame,
    hits: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Claims share vs record share for each issue.

    Claims are mutually exclusive (one issue per claim). Perception records are
    multi-label, so record shares do not sum to 100%. The pp difference is an
    emphasis difference between two documentation layers, not a population gap.
    """
    if hits is None:
        hits = perception_issue_hits(perc)
    claim_table = issue_claim_table(claims)
    record_counts = (
        hits.groupby("issue")["record_id"].nunique()
        .reindex(ISSUE_ORDER).fillna(0).astype(int)
    )
    n_records = len(perc)
    out = claim_table.copy()
    out["records"] = record_counts.values
    out["record_share"] = record_counts.values / n_records if n_records else 0.0
    out["diff_pp"] = (out["record_share"] - out["claim_share"]) * 100
    direct = {
        meta["issue"] for meta in PERCEPTION_TOPIC_BRIDGE.values()
        if meta["bridge"] == "Direct" and meta["issue"]
    }
    out["direct_bridge"] = out["issue"].isin(direct)
    out["status"] = [
        "Both layers" if c > 0 and r > 0
        else "Documents only" if c > 0
        else "Records only" if r > 0
        else "Neither"
        for c, r in zip(out["claims"], out["records"])
    ]
    return out.sort_values("claim_share", ascending=False).reset_index(drop=True)


def topic_bridge_table(perc: pd.DataFrame, claims: pd.DataFrame) -> pd.DataFrame:
    """Records per programme topic and the topic's semantic-map bridge."""
    counts = Counter(topic for topics in perc["topics"] for topic in topics)
    claim_table = issue_claim_table(claims).set_index("issue")
    rows = []
    for topic, n in counts.most_common():
        meta = PERCEPTION_TOPIC_BRIDGE.get(topic, {
            "issue": None, "bridge": "Not mapped",
            "note": "No crosswalk entry for this topic.",
        })
        issue = meta["issue"]
        rows.append({
            "topic": topic,
            "records": int(n),
            "record_share": n / len(perc) if len(perc) else 0.0,
            "issue": issue,
            "issue_label": ISSUE_LABELS.get(issue, "—") if issue else "—",
            "claims": (
                int(claim_table.loc[issue, "claims"])
                if issue and meta["bridge"] == "Direct" and issue in claim_table.index
                else None
            ),
            "bridge": meta["bridge"],
            "note": meta["note"],
        })
    return pd.DataFrame(rows)


def record_issue_matrix(
    perc: pd.DataFrame,
    hits: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """65 × 14 binary matrix, ordered by coverage count (display order only)."""
    if hits is None:
        hits = perception_issue_hits(perc)
    matrix = pd.DataFrame(0, index=perc["record_id"].tolist(), columns=ISSUE_ORDER)
    for row in hits.itertuples():
        matrix.loc[row.record_id, row.issue] = 1
    coverage = matrix.sum(axis=1)
    order = coverage.sort_values(ascending=False).index
    return matrix.loc[order]


def record_coverage_table(
    perc: pd.DataFrame,
    hits: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """One row per record with the issues the cleaned text mentions."""
    if hits is None:
        hits = perception_issue_hits(perc)
    by_record = (
        hits.groupby("record_id")["issue_label"]
        .apply(lambda s: sorted(set(s)))
        .to_dict()
    )
    out = perc[["record_id", "gender", "age", "occupation", "topics"]].copy()
    out["issues_mentioned"] = out["record_id"].map(by_record).apply(
        lambda v: v if isinstance(v, list) else []
    )
    out["n_issues"] = out["issues_mentioned"].apply(len)
    # Keep the audit flag as a readable column, not as a raw boolean duplicating
    # it. The source frame still carries `had_prompts`.
    out["raw_text"] = perc.set_index("record_id")["had_prompts"].reindex(
        out["record_id"]
    ).map({True: "Contains prompts", False: "Prompt-free"}).values
    out = out.rename(columns={
        "record_id": "Record", "gender": "Gender", "age": "Age",
        "occupation": "Occupation", "topics": "Programme topics",
        "issues_mentioned": "Issues mentioned", "n_issues": "# issues",
        "raw_text": "Raw text",
    })
    return out.sort_values(["# issues", "Record"], ascending=[False, True]) \
              .reset_index(drop=True)


def coverage_stats(
    perc: pd.DataFrame,
    claims: pd.DataFrame,
    hits: pd.DataFrame | None = None,
) -> dict:
    """Headline counts for the semantic-map tab."""
    if hits is None:
        hits = perception_issue_hits(perc)
    topics = sorted({t for ts in perc["topics"] for t in ts})
    mentioned = set(hits["issue"]) if not hits.empty else set()
    missing = [ISSUE_LABELS[i] for i in ISSUE_ORDER if i not in mentioned]
    bridges = Counter(meta["bridge"] for meta in PERCEPTION_TOPIC_BRIDGE.values())
    direct_issues = {
        meta["issue"] for meta in PERCEPTION_TOPIC_BRIDGE.values()
        if meta["bridge"] == "Direct" and meta["issue"]
    }
    per_record = hits.groupby("record_id")["issue"].nunique() if not hits.empty \
        else pd.Series(dtype=int)
    n_issues = per_record.reindex(perc["record_id"]).fillna(0).astype(int)

    if claims.empty:
        claim_stats = {
            "all_claims": 0, "zone_claims": 0, "mapped_claims": 0,
            "unmapped_claims": 0, "other_zone_claims": 0,
            "unassigned_claims": 0, "endpoint_counts": {},
        }
    else:
        zoned = claims[claims["zone"].eq("Necoclí")]
        mapped = zoned[zoned["issue"].isin(ISSUE_ORDER)]
        claim_stats = {
            "all_claims": int(len(claims)),
            "zone_claims": int(len(zoned)),
            "mapped_claims": int(len(mapped)),
            "unmapped_claims": int(zoned["issue"].eq("unmapped").sum()),
            "other_zone_claims": int(
                (~claims["zone"].isin(["Necoclí", "Unassigned"])).sum()
            ),
            "unassigned_claims": int(claims["zone"].eq("Unassigned").sum()),
            "endpoint_counts": mapped["source_endpoint"].value_counts().to_dict()
            if "source_endpoint" in mapped.columns else {},
        }

    return {
        **claim_stats,
        "n_records": int(len(perc)),
        "n_topics": len(topics),
        "n_issues_mentioned": len(mentioned),
        "missing_issues": missing,
        "n_direct_topics": bridges.get("Direct", 0),
        "n_partial_topics": bridges.get("Partial", 0),
        "n_none_topics": bridges.get("None", 0),
        "n_direct_issues": len(direct_issues),
        "n_no_bridge_issues": len(ISSUE_ORDER) - len(direct_issues),
        "n_records_with_prompts": int(perc["had_prompts"].sum()),
        "n_prompt_free": int((~perc["had_prompts"]).sum()),
        "n_residual_questions": int(perc["residual_question"].sum()),
        "median_issues": float(n_issues.median()),
        "min_issues": int(n_issues.min()),
        "max_issues": int(n_issues.max()),
        "n_zero_issue_records": int((n_issues == 0).sum()),
    }


# ── demographic tables ──────────────────────────────────────────────────────
def perception_demographics(perc: pd.DataFrame) -> dict:
    """Unweighted counts for the recorded sample."""
    def _counts(series: pd.Series, order: list[str] | None = None) -> pd.DataFrame:
        counts = series.value_counts()
        if order:
            counts = counts.reindex([g for g in order if g in counts.index])
        return pd.DataFrame({
            "Group": counts.index,
            "Records": counts.values.astype(int),
            "Share": counts.values / len(series) if len(series) else 0.0,
        })

    occupation = _counts(perc["occupation"])
    return {
        "n_records": int(len(perc)),
        "sex": _counts(perc["gender"], ["Women", "Men", "Not recorded"]),
        "age": _counts(perc["age"], AGE_ORDER),
        "occupation": occupation,
        "zone": _counts(perc["zone"]),
    }
