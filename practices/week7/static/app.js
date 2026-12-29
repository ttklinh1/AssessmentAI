const API = '';
let accessToken = sessionStorage.getItem('assessmentai_access_token') || '';
let reports = [];
let activeReport = null;
let decisionReportId = null;
const $ = (id) => document.getElementById(id);
if (accessToken) $('accessToken').value = accessToken;
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const statusLabel = s => ({awaiting_review:'Awaiting review',approved:'Approved',rejected:'Rejected',draft:'Draft'}[s] || s || 'Unknown');
function toast(message){const el=$('toast');el.textContent=message;el.className='toast show';clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.className='toast',3000)}
function errorPanel(title, message, code=''){
  return `<section class="inline-error" role="alert" aria-live="assertive">
    <div class="inline-error-icon" aria-hidden="true">!</div>
    <div class="inline-error-body"><h3>${esc(title)}</h3><p>${esc(message)}</p>
    ${code ? `<small>Error: ${esc(code)}</small>` : ''}</div>
  </section>`;
}
function showPageError(targetId, title, message, code=''){
  const target=$(targetId);
  if(!target)return;
  target.innerHTML=errorPanel(title,message,code);
}
function clearPageError(targetId){
  const target=$(targetId);
  if(target)target.innerHTML='';
}
function getErrorCode(error){
  return error?.code || (error?.status ? `HTTP_${error.status}` : 'REQUEST_FAILED');
}
async function request(path, options={}){const response=await fetch(API+path,{...options,headers:{'Content-Type':'application/json',...(accessToken?{Authorization:`Bearer ${accessToken}`}:{ }),...(options.headers||{})}});let data;try{data=await response.json()}catch{data={detail:response.statusText}}if(!response.ok){const detail=typeof data.detail==='string'?data.detail:JSON.stringify(data.detail||data);const error=new Error(detail||`HTTP ${response.status}`);error.status=response.status;error.code=data.error_code||data.code||`HTTP_${response.status}`;throw error}return data}
function setView(view){document.querySelectorAll('.page').forEach(x=>x.classList.remove('active-page'));$('view-'+view).classList.add('active-page');document.querySelectorAll('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.view===view));$('breadcrumbCurrent').textContent=({overview:'Overview',reports:'Reports',approval:'PM approval',evidence:'Evidence & sources'})[view];$('sidebar').classList.remove('open');if(view==='approval')renderApproval();if(view==='evidence')populateEvidenceSelect()}
function normalizeReport(row){return {...row,report:row.report||row.report_json||{}}}
function renderTable(target, rows){if(!rows.length){$(target).innerHTML='<div class="empty">No reports found. Generate a report to get started.</div>';return}$(target).innerHTML=`<table><thead><tr><th>Report</th><th>Project / sprint</th><th>Reviewer</th><th>Status</th><th>Updated</th><th></th></tr></thead><tbody>${rows.map(r=>`<tr><td><b>${esc(r.report?.title||r.report_id)}</b><br><small>${esc(r.report_id)}</small></td><td>${esc(r.project_key)} / ${esc(r.sprint_id)}</td><td>${esc(r.reviewer_id||'—')}</td><td><span class="status ${esc(r.state)}">${esc(statusLabel(r.state))}</span></td><td>${esc(formatDate(r.updated_at))}</td><td><button class="link-btn" data-open="${esc(r.report_id)}">Open →</button></td></tr>`).join('')}</tbody></table>`}
function formatDate(value){if(!value)return '—';const d=new Date(value);return Number.isNaN(d.getTime())?'—':d.toLocaleString()}
function renderOverview(){const count=s=>reports.filter(r=>r.state===s).length;$('statTotal').textContent=reports.length;$('statPending').textContent=count('awaiting_review');$('statApproved').textContent=count('approved');$('statRejected').textContent=count('rejected');renderTable('recentReports',reports.slice(0,5))}
function renderApproval(){const pending=reports.filter(r=>r.state==='awaiting_review');$('approvalQueue').innerHTML=pending.length?pending.map(r=>`<article class="approval-card"><div><h3>${esc(r.report?.title||r.report_id)}</h3><p>${esc(r.report_id)} · Reviewer: ${esc(r.reviewer_id||'Not assigned')} · ${esc(formatDate(r.created_at))}</p></div><div class="approval-actions"><button class="btn" data-open="${esc(r.report_id)}">Review report</button><button class="btn approve" data-decision="approved" data-id="${esc(r.report_id)}">Approve</button><button class="btn reject" data-decision="rejected" data-id="${esc(r.report_id)}">Reject</button></div></article>`).join(''):'<div class="panel empty">There are no reports awaiting review.</div>'}
async function loadReports(){
  clearPageError('overviewError');clearPageError('reportsError');clearPageError('approvalError');clearPageError('evidenceError');
  try{
    reports=(await request('/reports')).map(normalizeReport);
    renderOverview();renderTable('allReports',reports);renderApproval();populateEvidenceSelect();
  }catch(e){
    showPageError('overviewError','Could not load reports',e.message,getErrorCode(e));
    showPageError('reportsError','Could not load reports',e.message,getErrorCode(e));
    showPageError('approvalError','Could not load approval queue',e.message,getErrorCode(e));
  }
}
async function checkHealth(){try{await request('/health');$('healthDot').className='online';$('healthText').textContent='API connected'}catch{$('healthDot').className='offline';$('healthText').textContent='API unavailable'}}
async function generateReport(event){
  event.preventDefault();
  const form=event.currentTarget;
  const body={project_key:form.project_key.value.trim().toUpperCase(),sprint_id:Number(form.sprint_id.value)};
  const btn=$('generateBtn');btn.disabled=true;btn.textContent='Generating…';clearPageError('generateError');
  try{
    const result=await request('/workflows/weekly-report',{method:'POST',body:JSON.stringify(body)});
    toast(`Report created: ${result.report_id}`);
    await loadReports();
    if(result.report_id)openReport(result.report_id);
  }catch(e){
    showPageError('generateError','Weekly report generation failed',e.message,getErrorCode(e));
  }finally{btn.disabled=false;btn.textContent='Generate report →'}
}
function sectionList(items, empty){if(!Array.isArray(items)||!items.length)return `<div class="detail-row">${esc(empty)}</div>`;return `<div class="detail-list">${items.map(x=>`<div class="detail-row"><b>${esc(x.issue_key||'Source')}</b> — ${esc(x.summary||x.reason||x.supporting_quote||'')}<br>${esc(x.blocker||x.reason||x.status||x.source||'')}</div>`).join('')}</div>`}
function renderDetail(r){const d=r.report||{},p=d.progress||{},n=d.narrative||{};return `<div class="eyebrow">WEEKLY DELIVERY REPORT</div><h2 id="modalTitle">${esc(d.title||r.report_id)}</h2><div class="detail-meta"><span class="status ${esc(r.state)}">${esc(statusLabel(r.state))}</span><span class="muted">${esc(r.report_id)} · Reviewer: ${esc(r.reviewer_id||'—')}</span></div><div class="detail-grid"><div class="metric"><small>Total issues</small><b>${esc(p.total_issues??'—')}</b></div><div class="metric"><small>Completed</small><b>${esc(p.completed??'—')}</b></div><div class="metric"><small>Completion rate</small><b>${p.completion_rate==null?'—':esc((p.completion_rate*100).toFixed(1)+'%')}</b></div></div><div class="detail-section"><h3>Executive summary</h3><p>${esc(n.executive_summary||'No narrative available.')}</p></div><div class="detail-section"><h3>Progress</h3><p>${esc(n.progress_summary||'')}</p><div class="detail-row">Status breakdown: ${esc(JSON.stringify(p.status_breakdown||{}))}</div></div><div class="detail-section"><h3>Completed work</h3>${sectionList(d.completed_work,'No completed work evidenced.')}</div><div class="detail-section"><h3>Blockers</h3>${sectionList(d.blockers,'No blockers evidenced.')}</div><div class="detail-section"><h3>Risks</h3><p>${esc(n.risk_summary||'')}</p>${sectionList(d.risks,'No Jira risk fact identified.')}</div><div class="detail-section"><h3>Next steps</h3><p>${esc(n.next_steps_summary||'')}</p>${sectionList(d.next_steps,'No next steps identified.')}</div><div class="detail-section"><h3>Project context (RAG)</h3><p>${esc(d.project_context?.answer||'No project context returned.')}</p></div><div class="detail-section"><h3>Uncertain facts</h3>${sectionList((d.uncertain_facts||[]).map(x=>({summary:x})),'No uncertainty recorded.')}</div><div id="reportActionError"></div><div class="detail-actions">${r.state==='awaiting_review'?`<button class="btn approve" data-decision="approved" data-id="${esc(r.report_id)}">Approve</button><button class="btn reject" data-decision="rejected" data-id="${esc(r.report_id)}">Reject</button>`:''}${r.state==='approved'?`<button class="btn primary" data-action="send" data-id="${esc(r.report_id)}">Run send demo</button><button class="btn" data-action="update" data-id="${esc(r.report_id)}">Run update demo</button>`:''}<button class="btn" data-audit="${esc(r.report_id)}">View audit history</button></div><p class="muted">Note: the current Week 6 API send/update handlers are demo placeholders. They verify approval and write audit events; connect a real delivery or destination-system adapter before production use.</p><div id="auditContent"></div>`}
async function openReport(id){
  $('reportModal').hidden=false;
  $('reportDetail').innerHTML='<div class="loading">Loading report…</div>';
  try{const r=normalizeReport(await request('/reports/'+encodeURIComponent(id)));activeReport=r;$('reportDetail').innerHTML=renderDetail(r)}
  catch(e){$('reportDetail').innerHTML=errorPanel('Could not open report',e.message,getErrorCode(e))}
}
function openDecision(id,decision){const r=reports.find(x=>x.report_id===id);decisionReportId=id;$('decisionValue').value=decision;$('decisionTitle').textContent=decision==='approved'?'Approve weekly report':'Reject weekly report';$('decisionDescription').textContent=`${r?.report?.title||id} · Assigned reviewer: ${r?.reviewer_id||'not assigned'}`;$('decisionReviewer').value=r?.reviewer_id||'';$('decisionComment').value='';$('decisionSubmit').textContent=decision==='approved'?'Confirm approval':'Confirm rejection';$('decisionModal').hidden=false}
async function submitDecision(event){
  event.preventDefault();
  const body={decision:$('decisionValue').value,comment:$('decisionComment').value};
  clearPageError('decisionError');$('decisionSubmit').disabled=true;
  try{await request(`/reports/${encodeURIComponent(decisionReportId)}/review`,{method:'POST',body:JSON.stringify(body)});$('decisionModal').hidden=true;$('reportModal').hidden=true;toast(`Report ${body.decision}`);await loadReports()}
  catch(e){showPageError('decisionError','Unable to submit PM decision',e.message,getErrorCode(e))}
  finally{$('decisionSubmit').disabled=false}
}
async function reportAction(id,action){
  clearPageError('reportActionError');
  try{await request(`/reports/${encodeURIComponent(id)}/${action}`,{method:'POST'});toast(`${action} completed`);await loadReports();if(activeReport?.report_id===id)openReport(id)}
  catch(e){showPageError('reportActionError',`${action} blocked`,e.message,getErrorCode(e))}
}
async function showAudit(id){try{const data=await request(`/reports/${encodeURIComponent(id)}/audit`);$('auditContent').innerHTML=`<div class="detail-section"><h3>Audit history</h3>${data.events.map(x=>`<div class="detail-row"><b>${esc(x.action)}</b> · ${esc(x.actor_id)} · ${esc(x.from_state||'—')} → ${esc(x.to_state||'—')}<br>${esc(formatDate(x.timestamp))}${x.details?.comment?`<br>Comment: ${esc(x.details.comment)}`:''}</div>`).join('')||'No audit events.'}</div>`}catch(e){showPageError('auditContent','Could not load audit history',e.message,getErrorCode(e))}}
function populateEvidenceSelect(){const select=$('evidenceReport');const current=select.value;select.innerHTML='<option value="">Select a report…</option>'+reports.map(r=>`<option value="${esc(r.report_id)}">${esc(r.report?.title||r.report_id)}</option>`).join('');if(reports.some(r=>r.report_id===current))select.value=current}
function renderEvidence(id){const r=reports.find(x=>x.report_id===id);if(!r){$('evidenceContent').innerHTML='<div class="empty">Select a report to inspect its evidence.</div>';return}const d=r.report||{},sources=d.sources||{},rag=sources.rag||[];const jira=sources.jira||{};$('evidenceContent').innerHTML=`<div class="evidence-block"><h3>Jira source</h3><div class="evidence-item">System: <b>${esc(jira.system||'Week 5 Mock Jira API')}</b><br>Project: ${esc(jira.project_key||r.project_key)} · Sprint: ${esc(jira.sprint_id??r.sprint_id)}<br>Tool: ${esc((jira.tools_used||[]).join(', ')||'get_sprint_issues')}</div>${(jira.issue_keys||[]).map(k=>`<div class="evidence-item"><b>${esc(k)}</b></div>`).join('')}</div><div class="evidence-block"><h3>RAG citations (${rag.length})</h3>${rag.length?rag.map(c=>`<div class="evidence-item"><b>${esc(c.document_id||'Document')}</b><br>Project: ${esc(c.project_id||'—')} · Page: ${esc(c.page??'—')}<br>Path: ${esc(c.source_path||'—')}<br>${esc(c.supporting_quote||'')}</div>`).join(''):'<div class="empty">No RAG citations returned.</div>'}</div>`}
document.addEventListener('click',e=>{const nav=e.target.closest('[data-view]');if(nav){setView(nav.dataset.view);return}const open=e.target.closest('[data-open]');if(open){openReport(open.dataset.open);return}const dec=e.target.closest('[data-decision]');if(dec){openDecision(dec.dataset.id,dec.dataset.decision);return}const action=e.target.closest('[data-action]');if(action){reportAction(action.dataset.id,action.dataset.action);return}const audit=e.target.closest('[data-audit]');if(audit)showAudit(audit.dataset.audit)});
$('generateForm').addEventListener('submit',generateReport);$('decisionForm').addEventListener('submit',submitDecision);$('refreshBtn').addEventListener('click',()=>{checkHealth();loadReports()});$('newReportBtn').addEventListener('click',()=>$('generatePanel').scrollIntoView({behavior:'smooth'}));$('menuBtn').addEventListener('click',()=>$('sidebar').classList.toggle('open'));$('closeModal').addEventListener('click',()=>$('reportModal').hidden=true);$('closeDecision').addEventListener('click',()=>$('decisionModal').hidden=true);$('reportModal').addEventListener('click',e=>{if(e.target===$('reportModal'))$('reportModal').hidden=true});$('decisionModal').addEventListener('click',e=>{if(e.target===$('decisionModal'))$('decisionModal').hidden=true});$('evidenceReport').addEventListener('change',e=>renderEvidence(e.target.value));
checkHealth();loadReports();

$('saveToken').addEventListener('click',()=>{accessToken=$('accessToken').value.trim();if(accessToken){sessionStorage.setItem('assessmentai_access_token',accessToken);$('authStatus').textContent='Token active for this session';checkHealth();loadReports()}else{$('authStatus').textContent='Paste a valid token first'}});
