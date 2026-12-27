# Local Gmail MCP setup

The server uses stdio (no public network port). Google calls use the fixed Gmail
drafts.create endpoint. The only tools are prepare_draft and create_confirmed_draft.
The project Host must hide create_confirmed_draft from the model and call it only
after real user confirmation. A token is not proof of consent. Do not connect this
server to an unrestricted autonomous tool loop. Previews are process-local: keep
one MCP session alive between prepare and confirmation; restart invalidates them.

## Setup

1. Install: `uv sync --extra gmail`.
2. In Google Cloud Console create/select a project and enable Gmail API.
3. Configure Google Auth Platform consent and add your account as a test user.
4. Create an OAuth client of type Desktop app. Download its JSON into
   `.secrets/gmail-client.json` inside this repository. Never paste secrets into chat.
5. Run `uv run --extra gmail python -m project_4.tools.gmail_server --authorize`.
   Complete the Google browser sign-in. This creates no draft.
6. Launch with `uv run --extra gmail python -m project_4.tools.gmail_server`.
   An MCP Host launches it as a subprocess using stdio; no URL is required.

For an MCP host use command `D:/project-4/.venv/Scripts/python.exe` and args
`["-m", "project_4.tools.gmail_server"]`, with working directory D:/project-4.
Credentials are resolved relative to the project, independent of host cwd.

## Permissions and secret storage

Requested scope: https://www.googleapis.com/auth/gmail.compose. Google does not
provide a dedicated standalone draft-create-only scope: compose also permits
sending. This server implements no sending or reading operation. Protect the
local refresh token accordingly. .secrets/ is Git-ignored. On Windows, verify the
folder's NTFS permissions are restricted to your account; chmod is not an ACL
replacement. Do not share token files or include them in logs/backups.

## Test and verification

Run `uv run --extra gmail pytest src/project_4/tests/test_gmail_draft.py`.
Offline tests are not a live Gmail feasibility pass. After authorization, prepare
student@example.com with subject Project 4 Gmail draft connectivity test and a
plain test body. Show the exact preview to the user, obtain explicit confirmation,
then invoke create_confirmed_draft once. Record the real draft ID and scope in
phase-0 evidence and report "draft created, not sent". Do not retry after an
ambiguous write failure. No live Gmail creation has been performed by setup.
