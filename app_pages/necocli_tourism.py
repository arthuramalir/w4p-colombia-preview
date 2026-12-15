"""Source-linked tourism governance case for Necoclí."""

import csv
from pathlib import Path

import pandas as pd
import streamlit as st

from app_pages.research_ui import listening_record
from perception_analysis import load_perceptions


ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "gruposocial data"
PLAN = "2022 Necoclí tourism plan (Plantur), Table 7"
STUDY = "Necoclí tourism and agroindustry VTEIC study, printed pp. 147–149"
INDICATORS = "Grupo Social · Resumen Indicadores Urabá"

BASELINE = [
    ("Rural population", 2025, "31,202 (68.1%)", "82,060 (61.4%)", "216,378 (39.6%)", "DNP TerriData (2025)"),
    ("Youth aged 14–28", 2025, "10,919 (23.8%)", "30,948 (23.2%)", "137,071 (25.1%)", "DANE (2018), as cited"),
    ("Unemployment rate", 2023, "15.9%", "—", "12.1%", "Antioquia Cómo Vamos / Comfenalco (2024)"),
    ("Labor informality rate", 2023, "81.5%", "—", "58.1%", "Antioquia Cómo Vamos / Comfenalco (2024)"),
    ("Businesses per 1,000 residents", 2024, "27", "19", "24", "CCU (2025) / DANE (2025)"),
]

# Action numbers, horizons and reference amounts follow the published plan.
# The crosswalk is an interpretation of the W4P records and the plan.
ACTIONS = [
    (3, "Design a cycling route from Punta Caribana to El Totumo", "Punta Caribana–El Totumo",
     "Route operators and local guides to consult", 3, 30_000_000, (251,),
     "The routes prototype documents tourism itineraries. The cycling alignment, permissions and operating readiness are unverified.", 84),
    (8, "Help inbound agencies assemble and sell three planned tourism products", "Necoclí",
     "Inbound travel agencies and local operators", 1, 30_000_000, (251, 260),
     "The routes and operator network overlap with package design. Confirm which routes are bookable, who gets paid, and whether bookings repeat.", 84),
    (13, "Create a host network with volunteer students", "Necoclí",
     "Schools in Colegios Amigos del Turismo and grade 10–11 volunteers", 3, None, (258,),
     "The livelihoods lab is adjacent youth support. A tourism-specific referral or pathway from volunteering to paid roles is unverified.", 85),
    (22, "Create a tourism website to improve destination visibility", "Necoclí",
     "Vitrina operators and the tourism coordination table to consult", 6, 100_000_000, (250, 268),
     "Vitrina records an existing showcase. Check who operates it and trace inquiries through to confirmed, paid bookings before adding another channel.", 86),
    (24, "Train tourism providers in digital tools and marketing", "Necoclí",
     "Tourism providers and the operator network to consult", 3, 90_000_000, (250, 260),
     "The showcase and network offer a way to reach providers. Training delivery, uptake and operator readiness are unverified.", 87),
    (28, "Study visitor carrying capacity at tourism sites", "Sites included in the proposed tourism products",
     "Site stewards and environmental authorities to consult", 6, 40_000_000, (251,),
     "Routes give a starting list of sites. Capacity limits and approvals are unverified in the linked records.", 87),
]

READINGS = {
    23: ("Supports outreach and operator partnerships",
         "The account describes difficulty becoming known to tourists and hotels. It also cites low visitor numbers and the town’s image, and identifies a need for equipment."),
    31: ("Challenges a visibility-only explanation",
         "A tourism account reports lower earnings and customers with limited purchasing power, alongside interest in marketing, sales and training. These are the account’s explanations."),
    33: ("Supports testing lower-cost marketing and partner referrals",
         "The account raises advertising cost and brand positioning and expresses interest in alliances and reaching international visitors."),
    34: ("Challenges a promotion-only response",
         "The account describes reputational problems, public utilities and waste management, alongside interest in stronger promotion and coordination."),
    65: ("Suggests some providers need support to participate",
         "A tourism account cites limited sector knowledge and resources and asks for training and financial support. It leaves transport and care needs open."),
}

PILOTS = [
    {
        "name": "Turn inquiries into bookings",
        "barrier": "Small operators may lose customers because offers are hard to find or inquiries go unanswered.",
        "evidence": "Plantur actions 22 and 24, Vitrina #250, operator network #260, and Listening #23, #31, #33 and #34.",
        "test": "For eight weeks, use the existing showcase to log inquiries for two ready-to-sell routes. Ask six volunteer operators to adopt a common response and booking process. Log a four-week baseline first and track visitor demand and weekly disruptions.",
        "cost": "Illustrative COP 3.0M · COP 2.0M for setup and coordination + COP 1.0M for operator onboarding and tracking. Assumes the existing platform and operator devices are available.",
        "review": "Review after eight weeks. Consider extending if at least four operators log the full inquiry-to-payment trail and the group sees at least ten paid bookings through the tested process. Compare conversion with the baseline and check whether demand, prices or route cancellations explain changes.",
    },
    {
        "name": "Open paid roles on community-led routes",
        "barrier": "Even with bookable routes, rural women and young adults may face barriers to entering paid tourism roles. The binding barrier needs to be confirmed with prospective participants.",
        "evidence": "Plantur actions 8, 13 and 28, routes #251 and livelihoods lab #258, VTEIC community partnerships, and Listening #23, #34 and #65.",
        "test": "For eight weeks, work with two willing route operators and recruit up to 12 adults who are out of paid work at baseline. Confirm site permissions, expected demand, participant barriers and paid roles before starting. Test travel support only if field checks identify travel as a barrier.",
        "cost": "Illustrative COP 6.0M · COP 2.4M for coordination and onboarding + up to COP 1.2M for confirmed access needs + COP 2.4M for paid trial shifts. Replace all amounts with local quotes before approval.",
        "review": "Review after eight weeks. Consider extending if at least six participants complete a paid trial shift and operators can document demand and a credible way to pay for repeat shifts. Separate shifts funded by the pilot from commercially funded shifts.",
    },
]

st.title("Necoclí tourism portfolio")
st.write("Where should the portfolio test first to expand paid-work opportunities for women and young adults?")
mapping, portfolio, listening, decisions = st.tabs(["Mapping", "Tourism portfolio", "Listening", "Decisions"])

with mapping:
    st.subheader("Necoclí and its regional context")
    st.dataframe(
        [dict(zip(("Indicator", "Reference year", "Necoclí", "Urabá Norte", "Urabá", "Source cited in table"), row))
         for row in BASELINE],
        hide_index=True, alt="Necoclí and Urabá territorial baseline indicators",
    )
    st.caption(f"Transcribed from {INDICATORS}. The dash represents an unavailable figure in the table. "
               "Youth figures use the table’s 14–28 age band. Underlying indicator definitions and denominators await verification.")
    image_path = next(DELIVERY.glob("04_Indicadores/**/02_Resumen_Indicadores_Urabá.png"), None)
    if image_path:
        with st.expander("Inspect the original indicator table"):
            st.image(str(image_path), alt="Original Spanish Urabá indicator comparison supplied by Grupo Social")

with portfolio:
    st.subheader("Where the tourism plan overlaps with W4P")
    st.caption("Selected actions. Partners include actors named in the plan and candidates to consult for this case. "
               "Durations are from the plan. Prices are 2022 COP reference estimates. A missing amount was unstated.")
    with (ROOT / "processed" / "protots.csv").open(encoding="utf-8-sig", newline="") as source:
        prototypes = {int(row["id"]): row for row in csv.DictReader(source)}
    for number, action, place, partners, years, budget, ids, assessment, printed_page in ACTIONS:
        with st.expander(f"Action {number} · {action}"):
            st.write(f"**Location** · {place}  \n**Potential partners** · {partners}")
            reference = f"COP {budget:,}" if budget is not None else "Unstated"
            st.write(f"**Plan horizon** · {years} yr  \n**2022 reference budget** · {reference}")
            for record_id in ids:
                prototype = prototypes.get(record_id)
                if prototype:
                    st.write(f"**W4P prototype #{record_id}** · {prototype['name'].strip()} "
                             f"({prototype['date'] or 'undated'})")
                else:
                    st.warning(f"W4P prototype #{record_id} is unavailable in the current export.")
            st.write(assessment)
            page_range = "84–85" if number == 8 else str(printed_page)
            st.caption(f"{PLAN}, printed p. {page_range} · W4P Mapping export, processed/protots.csv")

with listening:
    st.subheader("What the accounts suggest about the intervention ideas")
    st.write("The competitiveness study proposes stronger digital promotion, sustainable packages and partnerships "
             "with local communities. The accounts below test the reasoning behind those ideas through reported "
             "experience. Their English summaries are case interpretations.")
    st.caption(STUDY)
    accounts = load_perceptions().set_index("record_id", drop=False)
    for record_id, (label, interpretation) in READINGS.items():
        with st.expander(f"#{record_id} · {label}"):
            st.write(interpretation)
            if record_id in accounts.index:
                account = accounts.loc[record_id].copy()
                account["record_key"] = f"perceptions:{record_id}"
                account["event_date"] = pd.to_datetime(account["event_date"], errors="coerce")
                listening_record(account)
            else:
                st.warning("This account is unavailable in the current Listening export.")
    st.markdown("**Perspectives to hear before choosing a pilot**")
    st.write("Ask rural women and young adults outside paid tourism work what prevents them from joining. "
             "Ask community hosts and site stewards how they want routes governed and income shared. "
             "Ask visitors and booking intermediaries where purchases fall through. The current accounts "
             "leave care, transport, site capacity and actual visitor willingness to pay unresolved.")

with decisions:
    st.subheader("Compare two bounded pilots")
    st.caption("Pilot sizes, budgets, and continuation thresholds are illustrative working assumptions. "
               "Agree them with participants and operators before committing funds.")
    pilot_tabs = st.tabs([pilot["name"] for pilot in PILOTS])
    for container, pilot in zip(pilot_tabs, PILOTS):
        with container:
            st.markdown(f"**Barrier** · {pilot['barrier']}")
            st.markdown(f"**Evidence** · {pilot['evidence']}")
            st.markdown(f"**Test and participation** · {pilot['test']}")
            st.markdown(f"**Cost assumptions** · {pilot['cost']}")
            st.markdown(f"**Continue or revise** · {pilot['review']}")
    st.markdown("**12-month follow-up**")
    st.write("Record baseline paid-work status for the participant cohort and follow up at 12 months. Report "
             "the eligible baseline cohort, number reached and number in paid work separately, including breakdowns "
             "for women and young adults. Keep paid pilot shifts, bookings and longer-term employment in distinct fields.")
    st.page_link("app_pages/employment_outcome.py", label="Open the dashboard’s employment outcome")
