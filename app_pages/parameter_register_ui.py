"""Reusable parameter evidence/review interface; no inferred numerical confidence."""
import json
import pandas as pd
import streamlit as st
from financial_layer.parameter_register import BASES, register_rows, review_parameter, snapshot, save_snapshot


def render_register(parameters, proposal, directory):
    st.subheader('3 · Parameter evidence and review register')
    st.caption('Review quantities, prices and decision preferences separately. A source reference or graph ID '
               'is an annotation until inspected. Recorded reviews are attributed judgments, not automatic verification. '
               'Changing a value, unit or proposal scope makes its existing review stale.')
    st.session_state.setdefault('care_parameter_reviews', {})
    reviews = st.session_state.care_parameter_reviews
    rows = register_rows(parameters, reviews)
    st.dataframe(pd.DataFrame([{'Parameter': r['label'], 'Value': r['value'], 'Unit': r['unit'],
                               'Use': r['role'], 'Status': r['status'],
                               'Basis': (r['review'] or {}).get('basis', 'Extracted source quantity' if r.get('source') else 'Unresolved' if r['value'] is None else 'Decision preference' if r['role'] == 'Decision preference' else 'Planning assumption')}
                              for r in rows]), hide_index=True, width='stretch',
                 alt='Current portfolio parameters, evidence basis and review status')
    selected = st.selectbox('Parameter to inspect or review', [p['id'] for p in parameters],
                            format_func=lambda pid: next(p['label'] for p in parameters if p['id'] == pid), key='care_register_selected')
    parameter = next(p for p in parameters if p['id'] == selected)
    st.write('**Scope:** ' + parameter['scope'])
    if parameter.get('source'):
        st.json(parameter['source'], expanded=False)
    previous = reviews.get(selected)
    if previous:
        with st.expander('Recorded review, including sensitivity range'):
            st.json(previous)
    if parameter['value'] is None:
        st.info('No estimate is available for this parameter. Documentary barriers do not supply an employment '
                'effect. Keep it unresolved until an applicable estimate or explicit elicitation is available.')
    else:
        with st.form('care_parameter_review_' + selected):
            basis = st.selectbox('Evidence basis', BASES, key='care_basis_' + selected)
            source = st.text_input('Source document / quote / study reference', key='care_source_' + selected)
            graph_ref = st.text_input('Semantic claim or nested graph reference (optional)', key='care_graph_' + selected)
            evidence_date = st.text_input('Evidence date (YYYY-MM-DD; required for source-backed inputs)', key='care_date_' + selected)
            reviewer = st.text_input('Reviewer name or accountable role', key='care_reviewer_' + selected)
            rationale = st.text_area('Rationale, applicability, exclusions and contrary evidence', key='care_reason_' + selected)
            low = st.number_input('Sensitivity low (same units)', value=float(parameter['value']), key='care_low_' + selected)
            high = st.number_input('Sensitivity high (same units)', value=float(parameter['value']), key='care_high_' + selected)
            st.caption('A sensitivity range is not statistical confidence and is not converted to a Bayesian variance.')
            if st.form_submit_button('Record review of this value and scope'):
                try:
                    reviews[selected] = review_parameter(parameter, basis=basis, source=source, graph_ref=graph_ref,
                        reviewer=reviewer, evidence_date=evidence_date, rationale=rationale, low=low, high=high)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    record = snapshot(parameters, reviews, proposal)
    current = sum(r['status'] == 'Review recorded' for r in record['parameters'])
    st.write(f"**{current} of {len(parameters)} inputs have a current recorded review.** "
             'This is evidence coverage, not a funding recommendation or institutional approval.')
    st.download_button('Download parameter register and proposal snapshot', json.dumps(record, ensure_ascii=False, indent=2),
                       'care_parameter_register.json', 'application/json', key='care_register_download')
    if st.button('Save local register snapshot', key='care_register_save'):
        try:
            path = save_snapshot(record, directory)
            st.success('Saved an immutable local draft: ' + path.name)
        except (OSError, ValueError) as exc:
            st.error(str(exc))
    files = sorted(directory.glob('care-parameters-*.json'), key=lambda p: p.stat().st_mtime, reverse=True) if directory.exists() else []
    if files:
        with st.expander(f'Saved local snapshots ({len(files)})'):
            chosen = st.selectbox('Saved snapshot', files, format_func=lambda p: p.name, key='care_register_saved')
            st.download_button('Download saved snapshot', chosen.read_bytes(), chosen.name, 'application/json')
    st.caption('Snapshots stay local under the existing ignored governance-case directory. '
               'Saving does not publish, approve expenditure or alter source evidence.')
