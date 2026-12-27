# Gmail draft-only implementation

Requirements: project definition notebook, cells 10, 17, 18 and 20 (zero-based).
Phase 0 requires an actual draft-creation feasibility test, not only tool discovery.
Phase 5 requires an explicit request, a reviewable preview, confirmation, and the
message "draft created, not sent". Do not read mail, send, bulk-email, or use real
recipient addresses in demonstrations. Use a reserved example.com recipient.

## Implemented

src/project_4/tools/gmail_draft.py contains immutable request/receipt contracts
and a Host workflow. prepare() stores the exact preview without external activity;
confirm() consumes its single-use token and invokes only the injected draft
operation. Changed content needs a new request and preview. Cancellation and
repeated confirmation never create drafts. Ambiguous failures are not retried.
The trusted UI must derive intent/confirmation from the real conversation, not
LLM arguments. Boolean fields here are an internal application boundary, not
proof of consent by themselves. Pending previews are process-local and lost on restart.

JSON Schemas are under schemas/mcp/. Offline tests do not establish connectivity
or constitute an instructor-approved fixture.

## Still pending

No Gmail server URL, OAuth setup or test endpoint is specified in the notebook.
A Gmail connector is advertised in the assistant runtime, but this is not a
credential or reusable transport for the local Python application. Do not copy
assistant connector internals into the project or assume OAuth scopes.

Next implement a provider binding to a chosen reachable Gmail MCP deployment.
Discover its draft tool and input schema, inspect the granted permissions, map
GmailDraftRequest to that schema, and map a verified draft ID to GmailDraftReceipt.
Expose only the draft operation to the Host. Do not describe a broad Gmail OAuth
scope as draft-only: record actual granted scopes and Host restrictions separately.
Then present a test draft for explicit confirmation, run one real creation check,
and update reports/phase-0-mcp-checks.csv. The current phase gate remains open.


## Connection audit, 2026-12-24 (Asia/Tehran)

ChatGPT Gmail connector permission metadata was inspected without reading mail.
It records gmail.modify, not a draft-only Gmail grant. Its create_draft tool is
advertised. This is not a successful draft-creation test and does not provide
credentials or an MCP endpoint to the local Python process. No external draft
was created. Connection selection is pending: a local OAuth-backed MCP server
or an existing remote Gmail MCP deployment. Do not copy runtime session credentials.

A reviewable synthetic-recipient preview is in
reports/phase-0-gmail-draft-preview.json. It is not a draft receipt or approved
fixture. After configuring the project transport, obtain explicit confirmation
for that exact content before creating a draft; record the actual provider ID
and permissions only after a successful response.


## Verified live creation, 2026-12-24

After successful local OAuth authorization, the user reviewed and explicitly
confirmed the saved student@example.com preview. A real stdio MCP session
initialized the server, prepared that exact preview, and invoked
create_confirmed_draft once. Google returned a draft ID; the receipt is saved
in reports/phase-0-gmail-live-draft.json and the check is recorded in
reports/phase-0-mcp-checks.csv. Draft created, not sent. No mail was read.
This supersedes earlier pending-connection statements. The requested OAuth
scope is gmail.compose (also permits sending); server operations remain
restricted to preparing and creating drafts. Overall Phase 0 remains open.
