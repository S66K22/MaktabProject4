"""Draft-only Host workflow; transport is injected, never chosen by model text."""

from collections.abc import Callable
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GmailDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    recipient: str = Field(min_length=3, max_length=254)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)

    @field_validator("recipient")
    @classmethod
    def validate_recipient(cls, value):
        # A single plain address, not a header or recipient list.
        if (
            value.count("@") != 1
            or any(c.isspace() for c in value)
            or any(c in value for c in ",;<>")
        ):
            raise ValueError("Provide one plain email address")
        local, domain = value.split("@")
        if (
            not local
            or "." not in domain
            or domain.startswith(".")
            or domain.endswith(".")
        ):
            raise ValueError("Invalid email address")
        return value

    @field_validator("subject")
    @classmethod
    def reject_header_newlines(cls, value):
        if "\r" in value or "\n" in value:
            raise ValueError("Subject must be one line")
        return value


class GmailDraftReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    draft_id: str = Field(min_length=1)
    mode: Literal["live", "approved_test"]
    status: Literal["draft_created"] = "draft_created"
    message: Literal["draft created, not sent"] = "draft created, not sent"


class GmailDraftHost:
    """The trusted UI calls prepare/confirm; do not expose confirm as an LLM tool.

    The injected operation must create a draft only and return a validated receipt.
    It must not read mail or send messages. This class provides no such methods.
    Confirmation references an immutable prepared request, so edits require a new
    review. Failed/ambiguous external calls cannot be retried with the same token.
    """

    def __init__(self, create_draft: Callable[[GmailDraftRequest], GmailDraftReceipt]):
        self._create_draft = create_draft
        self._pending: dict[str, GmailDraftRequest] = {}

    def prepare(self, request: GmailDraftRequest, *, explicitly_requested: bool):
        if explicitly_requested is not True:
            raise PermissionError("An explicit user request is required")
        if not isinstance(request, GmailDraftRequest):
            raise TypeError("request must be GmailDraftRequest")
        token = uuid4().hex
        self._pending[token] = request
        return {
            "status": "needs_confirmation",
            "confirmation_id": token,
            "preview": request.model_dump(),
        }

    def confirm(self, confirmation_id: str, *, user_confirmed: bool):
        if user_confirmed is not True:
            raise PermissionError("Explicit user confirmation is required")
        request = self._pending.pop(confirmation_id, None)
        if request is None:
            raise ValueError("Unknown, cancelled, or already used confirmation")
        receipt = self._create_draft(request)
        if not isinstance(receipt, GmailDraftReceipt):
            raise TypeError(
                "Draft provider must return GmailDraftReceipt; outcome may be unknown"
            )
        return receipt

    def cancel(self, confirmation_id: str):
        self._pending.pop(confirmation_id, None)
