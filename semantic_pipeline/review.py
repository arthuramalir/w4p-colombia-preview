"""Local, self-contained passage review. Exported decisions are never auto-gold."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path


def write_review_html(passages: list[dict], claims: list[dict], query: dict, output: Path) -> Path:
    claims_by = {c["passage_id"]: c for c in claims}
    data = [{"passage": p, "claim": claims_by[p["passage_id"]],
             "text_sha256": hashlib.sha256(p["text_es"].encode()).hexdigest()} for p in passages]
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    counts = query["counts"]
    summary = html.escape(" · ".join([f"{counts.get('reported_barriers', 0)} passages describing barriers",
                                      f"{counts.get('proposed_responses', 0)} proposed response" + ("" if counts.get('proposed_responses') == 1 else "s"),
                                      f"{counts.get('reported_actions', 0)} reported training actions"]))
    page = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Listening pipeline — passage review</title><style>
:root{color-scheme:light}body{font:17px/1.55 system-ui,sans-serif;color:#202a35;background:#f3f5f7;margin:0}
main{max-width:1040px;margin:auto;padding:36px 24px 80px}h1{font-size:32px;line-height:1.2}h2{font-size:23px}
p{max-width:85ch}.notice{background:#fff4d9;border-left:5px solid #b67500;padding:18px 22px;border-radius:5px}
.toolbar{display:flex;gap:14px;flex-wrap:wrap;margin:24px 0;align-items:end}label{display:block;font-size:14px;font-weight:650}
input,select,textarea,button{font:inherit;padding:9px;border:1px solid #abb6c0;border-radius:5px;background:white;color:#202a35}
button{cursor:pointer;background:#124e61;color:white;border:0;padding:12px 18px}input{max-width:100%;box-sizing:border-box}
article{background:white;border:1px solid #d7dfe5;padding:24px;margin:18px 0;border-radius:9px}.meta{font-size:13px;color:#536471;overflow-wrap:anywhere}
.badge{display:inline-block;background:#e7eef2;color:#274b5d;border-radius:4px;padding:3px 7px;font-size:12px;margin:3px}
blockquote{border-left:3px solid #7c9bac;margin:16px 0;padding:4px 16px;white-space:pre-wrap}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.5}
textarea{width:100%;box-sizing:border-box;min-height:80px}details{margin:16px 0}summary{cursor:pointer;font-weight:650}.review-fields{display:grid;grid-template-columns:1fr 1fr;gap:14px}.wide{grid-column:1/-1}
.muted{color:#586b76;font-size:14px}a{color:#135f78}.hidden{display:none}@media(max-width:650px){main{padding:20px 14px}.review-fields{grid-template-columns:1fr}article{padding:17px}h1{font-size:27px}}
</style></head><body><main>
<h1>What does the Listening pipeline preserve?</h1>
<p>This workspace compares draft interpretations with their original passages. It includes institutional reports and recorded Listening accounts. Source quotations, proposals and reported actions remain separate.</p>
<div class="notice"><strong>All annotations start as unreviewed drafts.</strong> Finding a quotation in a source verifies the text location. It does not verify the interpretation or the event described. English glosses are reading aids; check the Spanish before accepting a semantic interpretation.</div>
<p><a href="training_participation.html">Read the training-participation example</a> · <a href="benchmark/benchmark_report.md">Read retrieval and clustering diagnostics</a> · <a href="methods/method_comparison.md">Read extraction experiment status</a></p>
<p class="muted">Draft query: __SUMMARY__. Categories can overlap.</p>
<div class="toolbar"><div><label for="search">Search passages and English glosses</label><input id="search" type="search" placeholder="Care, training, transport…"></div><div><label for="split">Evaluation split</label><select id="split"><option value="">All</option><option>development</option><option>held_out</option></select></div><div><label for="kind">Source</label><select id="kind"><option value="">All</option></select></div><div><label for="reviewer">Reviewer name or identifier</label><input id="reviewer" autocomplete="off"></div><button id="export">Export review decisions</button></div>
<p id="count" aria-live="polite"></p><div id="cards"></div>
<p class="muted">Decisions stay in this page's memory until exported. Download the review file before closing. Exported decisions do not automatically become a gold evaluation set.</p>
</main><script id="dataset" type="application/json">__DATA__</script><script>
const data=JSON.parse(document.getElementById('dataset').textContent), decisions=new Map();
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const container=document.getElementById('cards');
for(const kind of [...new Set(data.map(d=>d.passage.source_kind))].sort()){const o=el('option',kind);o.value=kind;document.getElementById('kind').append(o);}
for(const item of data){const p=item.passage,c=item.claim,a=el('article');a.dataset.id=p.passage_id;a.id=p.passage_id;
  a.append(el('div',(p.split==='held_out'?'Held out':'Development')+' · '+(p.source_kind==='document'?'Institutional report':'Recorded Listening account'),'meta'));
  a.append(el('h2',p.gloss_en?(p.gloss_en.length>130?p.gloss_en.slice(0,127)+'…':p.gloss_en):(p.legacy_claim_ids||[]).join(', ')||p.source_record_key||p.passage_id));
  a.append(el('div',(p.legacy_claim_ids||[]).join(', ')||p.source_record_key,'meta'));
  a.append(el('div',p.passage_id+' | '+p.document_id,'meta'));
  const source=p.source_pdf? p.source_pdf+' · PDF viewer page '+(Number(p.source_page)+1):p.source_record_key+' · field: '+p.source_field;
  a.append(el('p',source,'meta'));
  a.append(el('blockquote',p.text_es));a.append(el('p',p.gloss_en||'English gloss unavailable. A bilingual reading is needed.'));
  a.append(el('p','English reading: '+(p.metadata?.gloss_en_method==='assistant_draft_translation_unreviewed'?'draft translation, awaiting bilingual review':'existing draft gloss, awaiting bilingual review')+'.','muted'));
  a.append(el('p','Legacy coding (unreviewed): '+(p.metadata?.legacy_issue||'no issue label')+' / '+(p.metadata?.legacy?.claim_type||'no claim type')+'. Question: '+(p.metadata?.question_context||'document passage'),'muted'));
  const tags=el('div');for(const [facet,values]of Object.entries(c.facets||{})){for(const value of values)tags.append(el('span',facet+': '+value,'badge'));}a.append(tags);
  const details=el('details'),s=el('summary','Inspect context and structured draft');details.append(s,el('blockquote',p.context_es||p.text_es),el('pre',JSON.stringify(c,null,2)));a.append(details);
  const fields=el('div',undefined,'review-fields');
  const dl=el('label','Interpretation decision'),select=el('select');for(const [value,text]of [['unreviewed','Unreviewed'],['accept_draft','Accept draft'],['corrected','Correct draft'],['needs_context','Need more context'],['reject','Reject draft']]){const o=el('option',text);o.value=value;select.append(o);}dl.append(select);fields.append(dl);
  const ll=el('label','Spanish reviewed?'),language=el('select');for(const [value,text]of [['pending','Pending bilingual review'],['reviewed','Reviewed against Spanish']]){const o=el('option',text);o.value=value;language.append(o);}ll.append(language);fields.append(ll);
  const nl=el('label','Notes / reasons for disagreement','wide'),notes=el('textarea');nl.append(notes);fields.append(nl);
  const cl=el('label','Corrected claim JSON (only for a correction)','wide'),correction=el('textarea');correction.placeholder='Copy and correct the structured draft above.';cl.append(correction);fields.append(cl);a.append(fields);
  const save=()=>decisions.set(p.passage_id,{passage_id:p.passage_id,claim_id:c.claim_id,text_sha256:item.text_sha256,decision:select.value,language_review:language.value,notes:notes.value,corrected_claim_json:correction.value});
  [select,language,notes,correction].forEach(n=>n.addEventListener('input',save));container.append(a);
}
function filter(){const term=document.getElementById('search').value.toLocaleLowerCase(),split=document.getElementById('split').value,kind=document.getElementById('kind').value;let count=0;for(const item of data){const p=item.passage,show=(!split||p.split===split)&&(!kind||p.source_kind===kind)&&(!term||(p.text_es+' '+(p.gloss_en||'')).toLocaleLowerCase().includes(term));const a=document.querySelector('article[data-id="'+p.passage_id+'"]');a.classList.toggle('hidden',!show);count+=show;}document.getElementById('count').textContent=count+' of '+data.length+' passages shown.';}
['search','split','kind'].forEach(id=>document.getElementById(id).addEventListener('input',filter));filter();
document.getElementById('export').addEventListener('click',()=>{const reviewer=document.getElementById('reviewer').value.trim();if(!reviewer){alert('Enter a reviewer identifier before exporting.');return;}const rows=[...decisions.values()].map(row=>({...row,reviewer,reviewed_at:new Date().toISOString(),is_gold:false}));if(!rows.length){alert('Record at least one decision first.');return;}for(const row of rows){if(row.decision==='corrected'){try{row.corrected_claim=JSON.parse(row.corrected_claim_json);}catch{alert('Invalid corrected JSON for '+row.passage_id);return;}}delete row.corrected_claim_json;}const blob=new Blob([rows.map(r=>JSON.stringify(r)).join('\n')+'\n'],{type:'application/x-ndjson'}),url=URL.createObjectURL(blob),link=el('a');link.href=url;link.download='semantic_review_decisions.jsonl';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
</script></body></html>'''
    output.mkdir(parents=True, exist_ok=True)
    target = output / "review.html"
    target.write_text(page.replace("__DATA__", payload).replace("__SUMMARY__", summary), encoding="utf-8")
    return target


def validate_reviews(rows: list[dict], passages: list[dict], claims: list[dict]) -> list[str]:
    from .schema import validate_claim
    texts = {p["passage_id"]: p["text_es"] for p in passages}
    claim_of = {c["passage_id"]: c for c in claims}
    errors, seen = [], set()
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            errors.append(f"review {number}: expected an object")
            continue
        prefix, pid = f"review {number}: ", row.get("passage_id")
        if pid not in texts:
            errors.append(prefix + "unknown passage")
            continue
        if pid in seen:
            errors.append(prefix + "duplicate decision; adjudicate explicitly")
        seen.add(pid)
        if row.get("text_sha256") != hashlib.sha256(texts[pid].encode()).hexdigest():
            errors.append(prefix + "source text hash mismatch")
        if row.get("claim_id") != claim_of[pid]["claim_id"]:
            errors.append(prefix + "claim identity mismatch")
        if not str(row.get("reviewer", "")).strip():
            errors.append(prefix + "reviewer is required")
        if row.get("decision") not in {"accept_draft", "corrected", "needs_context", "reject", "unreviewed"}:
            errors.append(prefix + "unknown decision")
        if row.get("is_gold") is not False:
            errors.append(prefix + "review decisions are not automatically gold")
        if row.get("language_review") not in {"pending", "reviewed"}:
            errors.append(prefix + "language review state is required")
        if row.get("decision") == "corrected":
            corrected = row.get("corrected_claim", {})
            if not isinstance(corrected, dict):
                errors.append(prefix + "corrected claim must be an object")
                continue
            errors.extend(prefix + e for e in validate_claim(corrected))
            if corrected.get("claim_id") != claim_of[pid]["claim_id"]:
                errors.append(prefix + "correction must preserve claim identity")
            if corrected.get("passage_id") != pid or corrected.get("text_es") != texts[pid]:
                errors.append(prefix + "correction must preserve passage and source text")
            if corrected.get("document_id") != claim_of[pid]["document_id"]:
                errors.append(prefix + "correction must preserve document identity")
            if corrected.get("evidence") != claim_of[pid]["evidence"]:
                errors.append(prefix + "source evidence and verification status are protected; use a separate source correction")
            if corrected.get("review", {}).get("is_gold") is not False or corrected.get("review", {}).get("status") == "adjudicated":
                errors.append(prefix + "corrections cannot promote nested review status to adjudicated gold")
    return errors
