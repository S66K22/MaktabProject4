"""Local stdio MCP server. Run --authorize separately before serving."""

import argparse
import base64
import os
from email.message import EmailMessage
from pathlib import Path

from project_4.tools.gmail_draft import (GmailDraftHost, GmailDraftReceipt,
                                         GmailDraftRequest)

SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]
SECRET_DIR = Path(__file__).resolve().parents[3] / ".secrets"


def create_google_draft(request: GmailDraftRequest) -> GmailDraftReceipt:
    from google.auth.transport.requests import AuthorizedSession, Request
    from google.oauth2.credentials import Credentials

    token = SECRET_DIR / "gmail-token.json"
    if not token.is_file():
        raise RuntimeError(
            "Authorize first with python -m project_4.tools.gmail_server --authorize"
        )
    credentials = Credentials.from_authorized_user_file(str(token), SCOPES)
    if not credentials.valid:
        if not credentials.refresh_token:
            raise RuntimeError("Google authorization must be renewed")
        credentials.refresh(Request())
        save_token(credentials.to_json())
    message = EmailMessage()
    message["To"] = request.recipient
    message["Subject"] = request.subject
    message.set_content(request.body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    # One fixed draft endpoint; no retries on ambiguous write failures.
    with AuthorizedSession(credentials) as session:
        response = session.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/drafts",
            json={"message": {"raw": raw}},
            timeout=20,
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Gmail draft creation failed (HTTP {response.status_code}); do not retry automatically"
            )
        result = response.json()
    return GmailDraftReceipt(draft_id=result["id"], mode="live")


def save_token(text):
    SECRET_DIR.mkdir(parents=True, exist_ok=True)
    temporary = SECRET_DIR / "gmail-token.tmp"
    with temporary.open("w", encoding="utf-8") as fp:
        fp.write(text)
    os.chmod(temporary, 0o600)
    temporary.replace(SECRET_DIR / "gmail-token.json")


def authorize():
    from google_auth_oauthlib.flow import InstalledAppFlow

    path = SECRET_DIR / "gmail-client.json"
    if not path.is_file():
        raise RuntimeError(
            "Place Google Desktop OAuth client JSON at .secrets/gmail-client.json"
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(path), SCOPES)
    credentials = flow.run_local_server(host="localhost", port=0, open_browser=True)
    save_token(credentials.to_json())
    print("Authorization saved locally. No draft created.")


def build_server(provider=create_google_draft):
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("project4-gmail-drafts")
    host = GmailDraftHost(provider)

    @server.tool()
    def prepare_draft(recipient: str, subject: str, body: str) -> dict:
        """Prepare a preview only, after the user explicitly requests a draft."""
        return host.prepare(
            GmailDraftRequest(recipient=recipient, subject=subject, body=body),
            explicitly_requested=True,
        )

    @server.tool()
    def create_confirmed_draft(confirmation_id: str) -> dict:
        """TRUSTED HOST ONLY: call after the user confirms the exact prepared preview.

        Do not expose this operation to the LLM's tool-selection loop.
        """
        return host.confirm(confirmation_id, user_confirmed=True).model_dump()

    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorize", action="store_true")
    args = parser.parse_args()
    if args.authorize:
        authorize()
    else:
        build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
