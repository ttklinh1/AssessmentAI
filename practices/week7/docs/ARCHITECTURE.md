# Integrated architecture

Client → Week 7 Bearer authentication → server-side project ACL → preserved Week 6 WeeklyReportWorkflow → private Week 4 RAG and Week 5 read-only Jira adapters → evidence validation → narrative generation → PostgreSQL ApprovalStore → assigned PM review → approval-gated demo send/update.

Observability wraps API requests and retains Week 6 workflow traces, tool traces and token/cost ledgers. CI executes Week 6 functional tests and ten Week 7 payload-based security tests before image build and staging deployment.
