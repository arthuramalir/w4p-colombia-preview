"""Source-linked service costing, independent of the historical synthetic pilot."""
import hashlib
import json
from pathlib import Path
import re

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SESSION = 'Fase_de_escucha_sesion_6_b7daa77dc2'
REPORT = 'Informe_Fase_Escucha_W4_P_Necocli_Red_Codespa_12062026_92d54b63ec'


def source_facts():
    """Bounded deterministic extraction; raw evidence is retained for inspection."""
    records = []
    for stem, page in [(SESSION, 0), (REPORT, 31)]:
        path = ROOT / 'pdf_text' / stem / f'page_{page:04}.txt'
        text = path.read_text(encoding='utf-8')
        records.append({'source': stem + '.pdf', 'viewer_page': page + 1,
                        'text': text, 'sha256': hashlib.sha256(text.encode()).hexdigest()})
    match = re.search(r'Participantes:\s*(\d+)\.\s*Mujeres\s*(\d+)\s*Hombres\s*(\d+)', records[0]['text'])
    if not match or 'ACAMCOPAZ' not in records[0]['text']:
        raise ValueError('Source layout changed; review the session extraction before using it.')
    total, women, men = map(int, match.groups())
    if women + men != total:
        raise ValueError('Session attendance does not reconcile.')
    return {'organisation': 'ACAMCOPAZ', 'session_date': '2026-04-22',
            'session_attendance': total, 'women_at_session': women, 'men_at_session': men,
            'extraction_method': 'bounded_regex_and_source_reading_v1',
            'review_status': 'desk_inspected_not_independently_validated', 'sources': records}


def service_costs(sessions, hours, carers, rate, trips, fare, shared, setup):
    values = [sessions, hours, carers, rate, trips, fare, shared, setup]
    import math
    if any(not math.isfinite(float(v)) or v < 0 for v in values):
        raise ValueError('Cost inputs must be finite and nonnegative.')
    coordination_transport = shared + trips * fare
    care = sessions * hours * carers * rate + setup
    return {'shared_support_cop': coordination_transport, 'care_increment_cop': care,
            'combined_cop': coordination_transport + care}


def render_source_planning():
    st.subheader('Plan a funding adaptation around an existing initiative')
    st.write('Candidate anchor: ACAMCOPAZ’s existing training and organisational activities. '
             'The source reports an attendance barrier; the support service below is a proposal to specify and price, '
             'not an approved request or a new documented prototype.')
    facts = source_facts()
    st.info('Source-extracted session facts: 22 April 2026 · 13 attendees · 3 women · 10 men. '
            'These counts cover the listening session across the named organisations. They do not identify '
            'ACAMCOPAZ membership, unmet care demand or a target cohort.')
    with st.expander('Inspect source facts and the proposed response'):
        for src in facts['sources']:
            st.write(f"{src['source']} · PDF page {src['viewer_page']}")
            st.text(src['text'])
        st.caption('The session reports care-related attendance constraints. Its transport discussion concerns '
                   'agricultural products, so it cannot price or justify participant travel. The report recommends '
                   'examining care-barrier responses. Neither source specifies a provider, service tariff or employment effect. '
                   'Counts are extracted by a bounded parser; scope and relevance are desk interpretations.')
    st.markdown('**1 · Specify and price the service**')
    st.caption('All inputs below start at zero and are user-entered planning assumptions unless supported by an identified quote. '
               'No source count is automatically used as service demand. Shared costs mean additional coordination/transport '
               'for the existing programme; its full training budget remains outside this incremental comparison.')
    initiative = st.text_input('Existing activity / programme and responsible provider', key='care_plan_anchor')
    a, b = st.columns(2)
    with a:
        sessions = st.number_input('Supported sessions', min_value=0, value=0, key='care_plan_sessions')
        hours = st.number_input('Care hours per session, including setup time', min_value=0., value=0., key='care_plan_hours')
        carers = st.number_input('Care workers required per session', min_value=0, value=0, key='care_plan_carers')
        rate = st.number_input('All-in COP per care-worker hour', min_value=0., value=0., key='care_plan_rate')
    with b:
        trips = st.number_input('Total participant journeys to fund', min_value=0, value=0, key='care_plan_trips')
        fare = st.number_input('COP per funded journey', min_value=0., value=0., key='care_plan_fare')
        shared = st.number_input('Additional coordination / administration COP', min_value=0., value=0., key='care_plan_shared')
        setup = st.number_input('Additional care venue / materials / setup COP', min_value=0., value=0., key='care_plan_setup')
    demand = st.text_area('Care users, dependants, needs, safe capacity, service standard and uptake assumptions', key='care_plan_demand')
    quote = st.text_area('Price evidence: provider, quote date, inclusions and source reference', key='care_plan_quote')
    costs = service_costs(sessions, hours, carers, rate, trips, fare, shared, setup)
    specified = bool(initiative.strip() and demand.strip() and quote.strip() and sessions > 0 and hours > 0 and carers > 0 and rate > 0)
    st.code(f"Shared support = {shared:,.0f} + {trips} journeys × {fare:,.0f} = COP {costs['shared_support_cop']:,.0f}\n"
            f"Care addition = {sessions} sessions × {hours:g} hours × {carers} workers × {rate:,.0f} + {setup:,.0f} = COP {costs['care_increment_cop']:,.0f}\n"
            f"Combined additional funding = COP {costs['combined_cop']:,.0f}", language='text')
    if not specified:
        st.warning('Incomplete service proposal. Zero or missing inputs do not mean free delivery. '
                   'Identify the activity, care needs, quantities and price basis before interpreting this as a funding requirement.')
    else:
        st.caption('Specified user-entered draft; quote annotations and service feasibility have not been independently verified. '
                   'Rates should include applicable staffing overheads and delivery requirements; omitted items remain a costing risk.')
    st.markdown('**2 · Ask what additional outcome would justify the care addition**')
    threshold = st.number_input('Owner-set maximum COP per additional paid-work outcome', min_value=0., value=0., key='care_plan_threshold')
    cohort = st.number_input('Prospective eligible participants (not listening attendees)', min_value=0, value=0, key='care_plan_cohort')
    required = None
    if specified and threshold > 0 and cohort > 0:
        required = costs['care_increment_cop'] / threshold
        st.write(f"The care addition would need **{required:.2f} additional paid-work outcomes** beyond shared support "
                 f"to meet that threshold—equivalent to a **{100 * required / cohort:.2f} percentage-point** improvement "
                 f"across {cohort} eligible participants.")
        if required > cohort:
            st.warning('This threshold requires more additional outcomes than the entire cohort can supply.')
        st.caption('This is a required-benefit calculation, not a predicted effect, a causal estimate or a guarantee. '
                   'The threshold is your decision criterion. Feasible gains also depend on baseline employment and eligibility.')
    else:
        st.caption('Complete the service proposal, cohort and decision threshold to calculate the required improvement. '
                   'Employment effects remain unknown rather than being inferred from mentions of care.')
    export = {'version': 'source_linked_care_plan_v1', 'facts': facts,
              'proposal': {'initiative': initiative, 'demand': demand, 'price_evidence_unverified': quote,
                           'status': 'user_entered_draft' if specified else 'incomplete',
                           'sessions': sessions, 'hours': hours, 'carers': carers, 'hourly_rate_cop': rate,
                           'journeys': trips, 'fare_cop': fare, 'coordination_cop': shared, 'setup_cop': setup},
              'costs': costs, 'threshold_cop': threshold, 'eligible_cohort': cohort,
              'required_incremental_outcomes': required, 'estimated_employment_effect': None}
    from app_pages.parameter_register_ui import render_register
    scope = json.dumps({'initiative': initiative, 'demand': demand, 'price_evidence': quote,
                        'horizon': '12 months for paid work; specified service sessions for costs'}, sort_keys=True)
    specs = [('sessions', 'Supported sessions', sessions, 'sessions'),
             ('hours', 'Care hours per session', hours, 'hours/session'),
             ('carers', 'Care workers per session', carers, 'workers/session'),
             ('rate', 'All-in care-worker rate', rate, 'COP/worker-hour'),
             ('journeys', 'Funded participant journeys', trips, 'journeys'),
             ('fare', 'Price per journey', fare, 'COP/journey'),
             ('shared', 'Additional coordination', shared, 'COP'),
             ('setup', 'Care setup and materials', setup, 'COP'),
             ('cohort', 'Prospective eligible cohort', cohort, 'people'),
             ('threshold', 'Maximum cost per additional outcome', threshold, 'COP/additional outcome')]
    parameters = [{'id': 'care.' + key, 'label': label, 'value': value, 'unit': unit,
                   'role': 'Decision preference' if key == 'threshold' else 'Planning input', 'scope': scope}
                  for key, label, value, unit in specs]
    for key, label, value in [('attendance', 'Listening-session attendance', facts['session_attendance']),
                              ('women', 'Women at listening session', facts['women_at_session'])]:
        parameters.append({'id': 'source.' + key, 'label': label, 'value': value, 'unit': 'attendees',
                           'role': 'Context only; excluded from costing and effect estimation',
                           'scope': 'Listening session, 2026-04-22; across named organisations',
                           'source': {'document': facts['sources'][0]['source'], 'viewer_page': 1,
                                      'sha256': facts['sources'][0]['sha256'], 'method': facts['extraction_method']}})
    parameters.append({'id': 'care.incremental_employment_effect', 'label': 'Effect of adding care beyond shared support',
                       'value': None, 'unit': 'percentage points', 'role': 'Unresolved outcome parameter', 'scope': scope})
    render_register(parameters, export, ROOT / 'analysis' / 'governance_cases' / 'CARE-NECOCLI-001' / 'parameter_register')
    st.download_button('Download source-linked funding proposal', json.dumps(export, ensure_ascii=False, indent=2),
                       'care_funding_proposal.json', 'application/json', key='care_plan_download')
    st.caption('This proposal is independent of the legacy O1/O2 synthetic example and saved decision records below. '
               'Its entered prices do not silently replace their assumptions.')
