from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from project_4.tools.gmail_draft import (GmailDraftHost, GmailDraftReceipt,
                                         GmailDraftRequest)


def request():
    return GmailDraftRequest(
        recipient="student@example.com", subject="Project demo", body="Test draft only."
    )


def test_prepare_review_confirm_and_no_repeat():
    provider = Mock(
        return_value=GmailDraftReceipt(draft_id="test-1", mode="approved_test")
    )
    host = GmailDraftHost(provider)
    proposal = host.prepare(request(), explicitly_requested=True)
    provider.assert_not_called()
    assert proposal["preview"]["recipient"] == "student@example.com"
    receipt = host.confirm(proposal["confirmation_id"], user_confirmed=True)
    assert receipt.message == "draft created, not sent"
    provider.assert_called_once_with(request())
    with pytest.raises(ValueError):
        host.confirm(proposal["confirmation_id"], user_confirmed=True)


def test_intent_confirmation_and_cancellation():
    provider = Mock()
    host = GmailDraftHost(provider)
    with pytest.raises(PermissionError):
        host.prepare(request(), explicitly_requested=False)
    proposal = host.prepare(request(), explicitly_requested=True)
    with pytest.raises(PermissionError):
        host.confirm(proposal["confirmation_id"], user_confirmed=False)
    host.cancel(proposal["confirmation_id"])
    with pytest.raises(ValueError):
        host.confirm(proposal["confirmation_id"], user_confirmed=True)
    provider.assert_not_called()


def test_ambiguous_provider_failure_is_not_retried():
    provider = Mock(side_effect=TimeoutError())
    host = GmailDraftHost(provider)
    proposal = host.prepare(request(), explicitly_requested=True)
    with pytest.raises(TimeoutError):
        host.confirm(proposal["confirmation_id"], user_confirmed=True)
    with pytest.raises(ValueError):
        host.confirm(proposal["confirmation_id"], user_confirmed=True)
    provider.assert_called_once()


def test_invalid_headers_and_extra_operations():
    for update in (
        {"recipient": "a@example.com,b@example.com"},
        {"subject": "a\nb"},
        {"send": True},
        {"body": " "},
    ):
        with pytest.raises(ValidationError):
            GmailDraftRequest(**{**request().model_dump(), **update})
