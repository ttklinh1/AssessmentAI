/* Week 6 UI enhancement: per-issue Jira source and linked RAG citations.
   Load this file AFTER app.js. It overrides only report detail/evidence rendering.
*/
(function () {
  "use strict";

  const htmlEsc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));

  const valueOrDash = (value) =>
    value === null || value === undefined || value === "" ? "—" : value;

  function safeHttpUrl(value) {
    if (!value) return null;
    try {
      const url = new URL(String(value), window.location.origin);
      return ["http:", "https:"].includes(url.protocol) ? url.href : null;
    } catch {
      return null;
    }
  }

  function sourceLink(url, label) {
    const safe = safeHttpUrl(url);
    return safe
      ? `<a class="issue-source-link" href="${htmlEsc(safe)}" target="_blank" rel="noopener noreferrer">${htmlEsc(label || "Open source")} ↗</a>`
      : "";
  }

  function issueKeyOf(item) {
    return item?.issue_key || item?.key || item?.jira_issue_key || "";
  }

  function citationsForIssue(item, report) {
    const direct =
      item?.sources?.rag_citations ||
      item?.sources?.citations ||
      item?.rag_citations ||
      item?.citations ||
      [];

    if (Array.isArray(direct) && direct.length) return direct;

    const globalSources = report?.sources || {};
    const globalRag = Array.isArray(globalSources.rag)
      ? globalSources.rag
      : Array.isArray(globalSources.rag_citations)
        ? globalSources.rag_citations
        : [];

    const key = issueKeyOf(item);
    if (!key) return [];

    // Only attach report-level citations when the backend explicitly maps
    // the citation/evidence to this issue. Never attach all project citations.
    return globalRag.filter((citation) => {
      const keys = [
        ...(Array.isArray(citation?.related_issue_keys) ? citation.related_issue_keys : []),
        ...(Array.isArray(citation?.issue_keys) ? citation.issue_keys : []),
        ...(Array.isArray(citation?.supported_issue_keys) ? citation.supported_issue_keys : []),
        ...(citation?.issue_key ? [citation.issue_key] : []),
        ...(citation?.related_issue ? [citation.related_issue] : [])
      ].map(String);
      return keys.includes(String(key));
    });
  }

  function jiraSourceForIssue(item, report) {
    const issueSources = item?.sources || {};
    const jira = issueSources.jira || item?.jira_source || item?.source_details || {};
    const reportJira = report?.sources?.jira || {};

    return {
      system: jira.system || reportJira.system || "Jira",
      tool_name: jira.tool_name || jira.tool || reportJira.tool_name ||
        (Array.isArray(reportJira.tools_used) ? reportJira.tools_used.join(", ") : "") ||
        "get_sprint_issues",
      project_id: jira.project_id || jira.project_key || item?.project_id ||
        reportJira.project_key || report?.project_key,
      sprint_id: jira.sprint_id ?? item?.sprint_id ?? reportJira.sprint_id ?? report?.sprint_id,
      issue_key: jira.issue_key || issueKeyOf(item),
      url: jira.url || jira.issue_url || item?.url || item?.issue_url
    };
  }

  function renderCitation(citation, index) {
    const documentId = citation?.document_id || citation?.doc_id || "Document";
    const quote = citation?.supporting_quote || citation?.quote || "";
    const passage = citation?.passage || "";
    const path = citation?.source_path || citation?.path || "";
    const lines = citation?.start_line != null || citation?.end_line != null
      ? `Lines ${valueOrDash(citation.start_line)}–${valueOrDash(citation.end_line)}`
      : null;
    const location = [
      citation?.evidence_id ? `Evidence: ${citation.evidence_id}` : null,
      citation?.chunk_index != null ? `Chunk: ${citation.chunk_index}` : null,
      citation?.page != null ? `Page: ${citation.page}` : null,
      lines
    ].filter(Boolean).join(" · ");

    return `<article class="issue-citation">
      <div class="issue-citation-heading">
        <strong>${htmlEsc(documentId)}</strong>
        ${citation?.title ? `<span>${htmlEsc(citation.title)}</span>` : ""}
      </div>
      ${location ? `<div class="issue-source-meta">${htmlEsc(location)}</div>` : ""}
      ${quote ? `<blockquote>${htmlEsc(quote)}</blockquote>` : ""}
      ${passage && passage !== quote ? `<details class="issue-passage"><summary>View supporting passage</summary><p>${htmlEsc(passage)}</p></details>` : ""}
      ${path ? `<div class="issue-source-path">Path: ${htmlEsc(path)}</div>` : ""}
      ${sourceLink(citation?.url || citation?.source_url, "Open evidence source")}
    </article>`;
  }

  function renderIssueSource(item, report) {
    const key = issueKeyOf(item);
    const jira = jiraSourceForIssue(item, report);
    const citations = citationsForIssue(item, report);
    const issueSummary = item?.summary || item?.reason || "";
    const status = item?.status || item?.state || "";
    const assignee = item?.assignee || "";
    const dueDate = item?.due_date || item?.dueDate || "";

    return `<article class="issue-trace-card">
      <div class="issue-trace-top">
        <div>
          <div class="issue-trace-key">${htmlEsc(key || "Issue")}</div>
          ${issueSummary ? `<div class="issue-trace-summary">${htmlEsc(issueSummary)}</div>` : ""}
        </div>
        ${status ? `<span class="issue-status">${htmlEsc(status)}</span>` : ""}
      </div>
      <div class="issue-facts">
        ${assignee ? `<span><small>Assignee</small><b>${htmlEsc(assignee)}</b></span>` : ""}
        ${dueDate ? `<span><small>Due date</small><b>${htmlEsc(dueDate)}</b></span>` : ""}
        ${item?.priority ? `<span><small>Priority</small><b>${htmlEsc(item.priority)}</b></span>` : ""}
      </div>
      <div class="issue-source-panel">
        <div class="issue-source-title"><span class="source-chip jira-chip">JIRA SOURCE</span><strong>${htmlEsc(jira.system)}</strong></div>
        <div class="issue-source-meta">
          Project: ${htmlEsc(valueOrDash(jira.project_id))}
          · Sprint: ${htmlEsc(valueOrDash(jira.sprint_id))}
          · Tool: ${htmlEsc(valueOrDash(jira.tool_name))}
        </div>
        <div class="issue-source-meta">Issue key: <strong>${htmlEsc(valueOrDash(jira.issue_key))}</strong></div>
        ${sourceLink(jira.url, "Open Jira issue")}
      </div>
      <div class="issue-source-panel">
        <div class="issue-source-title">
          <span class="source-chip rag-chip">RAG CITATIONS</span>
          <strong>${citations.length} linked evidence item${citations.length === 1 ? "" : "s"}</strong>
        </div>
        ${citations.length
          ? citations.map(renderCitation).join("")
          : `<div class="issue-no-citation">No RAG citation is explicitly linked to this issue. Project-level RAG citations are shown separately and are not assumed to support this Jira issue.</div>`}
      </div>
    </article>`;
  }

  function renderIssueList(items, emptyText, report) {
    if (!Array.isArray(items) || !items.length) {
      return `<div class="detail-row">${htmlEsc(emptyText)}</div>`;
    }
    return `<div class="issue-trace-list">${items.map((item) =>
      renderIssueSource(item, report)
    ).join("")}</div>`;
  }

  // Replace report detail renderer so each issue carries its own traceability.
  window.renderDetail = function (r) {
    const d = r.report || {};
    const p = d.progress || {};
    const n = d.narrative || {};

    return `<div class="eyebrow">WEEKLY DELIVERY REPORT</div>
      <h2 id="modalTitle">${htmlEsc(d.title || r.report_id)}</h2>
      <div class="detail-meta">
        <span class="status ${htmlEsc(r.state)}">${htmlEsc(window.statusLabel ? window.statusLabel(r.state) : r.state)}</span>
        <span class="muted">${htmlEsc(r.report_id)} · Reviewer: ${htmlEsc(r.reviewer_id || "—")}</span>
      </div>
      <div class="detail-grid">
        <div class="metric"><small>Total issues</small><b>${htmlEsc(p.total_issues ?? "—")}</b></div>
        <div class="metric"><small>Completed</small><b>${htmlEsc(p.completed ?? "—")}</b></div>
        <div class="metric"><small>Completion rate</small><b>${p.completion_rate == null ? "—" : htmlEsc((p.completion_rate * 100).toFixed(1) + "%")}</b></div>
      </div>
      <div class="detail-section"><h3>Executive summary</h3><p>${htmlEsc(n.executive_summary || "No narrative available.")}</p></div>
      <div class="detail-section"><h3>Progress</h3><p>${htmlEsc(n.progress_summary || "")}</p><div class="detail-row">Status breakdown: ${htmlEsc(JSON.stringify(p.status_breakdown || {}))}</div></div>
      <div class="detail-section"><h3>Completed work · Sources & citations</h3>${renderIssueList(d.completed_work, "No completed work evidenced.", d)}</div>
      <div class="detail-section"><h3>Blockers · Sources & citations</h3>${renderIssueList(d.blockers, "No blockers evidenced.", d)}</div>
      <div class="detail-section"><h3>Risks · Sources & citations</h3><p>${htmlEsc(n.risk_summary || "")}</p>${renderIssueList(d.risks, "No Jira risk fact identified.", d)}</div>
      <div class="detail-section"><h3>Next steps · Sources & citations</h3><p>${htmlEsc(n.next_steps_summary || "")}</p>${renderIssueList(d.next_steps, "No next steps identified.", d)}</div>
      <div class="detail-section"><h3>Project context (RAG)</h3>
        <p>${htmlEsc(d.project_context?.answer || "No project context returned.")}</p>
        ${renderProjectLevelCitations(d)}
      </div>
      <div class="detail-section"><h3>Uncertain facts</h3>
        ${Array.isArray(d.uncertain_facts) && d.uncertain_facts.length
          ? `<div class="detail-list">${d.uncertain_facts.map(x => `<div class="detail-row">${htmlEsc(typeof x === "string" ? x : x?.summary || x?.reason || JSON.stringify(x))}</div>`).join("")}</div>`
          : `<div class="detail-row">No uncertainty recorded.</div>`}
      </div>
      <div id="reportActionError"></div>
      <div class="detail-actions">
        ${r.state === "awaiting_review" ? `<button class="btn approve" data-decision="approved" data-id="${htmlEsc(r.report_id)}">Approve</button><button class="btn reject" data-decision="rejected" data-id="${htmlEsc(r.report_id)}">Reject</button>` : ""}
        ${r.state === "approved" ? `<button class="btn primary" data-action="send" data-id="${htmlEsc(r.report_id)}">Run send demo</button><button class="btn" data-action="update" data-id="${htmlEsc(r.report_id)}">Run update demo</button>` : ""}
        <button class="btn" data-audit="${htmlEsc(r.report_id)}">View audit history</button>
      </div>
      <p class="muted">Note: the current Week 6 API send/update handlers are demo placeholders. They verify approval and write audit events; connect a real delivery or destination-system adapter before production use.</p>
      <div id="auditContent"></div>`;
  };

  function renderProjectLevelCitations(report) {
    const sources = report?.sources || {};
    const citations = Array.isArray(sources.rag) ? sources.rag :
      Array.isArray(sources.rag_citations) ? sources.rag_citations : [];
    if (!citations.length) return `<div class="issue-no-citation">No project-level RAG citations returned.</div>`;

    return `<div class="project-citation-list">
      <div class="issue-source-meta">Project-level citations (not automatically assigned to individual Jira issues)</div>
      ${citations.map(renderCitation).join("")}
    </div>`;
  }

  // Evidence page: issue-by-issue traceability plus project-level sources.
  window.renderEvidence = function (id) {
    // `reports` is declared with top-level `let` in app.js, so it is a
    // global lexical binding rather than a window property.
    const reportRows = typeof reports !== "undefined" ? reports : [];
    const reportRow = Array.isArray(reportRows)
      ? reportRows.find((x) => x.report_id === id)
      : null;

    if (!reportRow) {
      const target = document.getElementById("evidenceContent");
      if (target) target.innerHTML = `<div class="empty">Select a report to inspect its evidence.</div>`;
      return;
    }

    const d = reportRow.report || {};
    const allIssues = [
      ...(Array.isArray(d.completed_work) ? d.completed_work : []),
      ...(Array.isArray(d.blockers) ? d.blockers : []),
      ...(Array.isArray(d.risks) ? d.risks : []),
      ...(Array.isArray(d.next_steps) ? d.next_steps : [])
    ];

    const unique = new Map();
    allIssues.forEach((item) => {
      const key = issueKeyOf(item);
      if (key) unique.set(key, item);
    });

    const issueCards = [...unique.values()];
    const projectJira = d.sources?.jira || {};
    const projectRag = d.sources?.rag || d.sources?.rag_citations || [];

    document.getElementById("evidenceContent").innerHTML = `
      <div class="evidence-block">
        <h3>Jira source</h3>
        <div class="evidence-item">
          System: <b>${htmlEsc(projectJira.system || "Week 5 Mock Jira API")}</b><br>
          Project: ${htmlEsc(projectJira.project_key || reportRow.project_key || "—")}
          · Sprint: ${htmlEsc(projectJira.sprint_id ?? reportRow.sprint_id ?? "—")}<br>
          Tool: ${htmlEsc((projectJira.tools_used || []).join(", ") || "get_sprint_issues")}
        </div>
        ${(projectJira.issue_keys || []).map((key) =>
          `<div class="evidence-item"><b>${htmlEsc(key)}</b></div>`
        ).join("")}
      </div>
      <div class="evidence-block">
        <h3>Issue-level source & citation (${issueCards.length} issues)</h3>
        ${issueCards.length
          ? `<div class="issue-trace-list">${issueCards.map(item => renderIssueSource(item, d)).join("")}</div>`
          : `<div class="empty">No issue-level details are available in this report.</div>`}
      </div>
      <div class="evidence-block">
        <h3>Project-level RAG citations (${Array.isArray(projectRag) ? projectRag.length : 0})</h3>
        ${Array.isArray(projectRag) && projectRag.length
          ? projectRag.map(renderCitation).join("")
          : `<div class="empty">No project-level RAG citations returned.</div>`}
      </div>`;
  };
})();
