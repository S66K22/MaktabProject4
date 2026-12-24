from unittest.mock import Mock

import pytest
import requests
from pydantic import ValidationError

from project_4.tools.divar_mcp import (DivarMCPClient, DivarMCPError,
                                       DivarSearchRequest)


def reply(result, request_id=4, sse=False):
    import json

    response = Mock()
    response.is_redirect = False
    response.headers = {
        "Content-Type": "text/event-stream" if sse else "application/json"
    }
    message = {"jsonrpc": "2.0", "id": request_id, "result": result}
    response.json.return_value = message
    response.text = "data: " + json.dumps(message) + "\n\n"
    return response


def setup_client(data, sse=False):
    session = Mock()
    session.post.side_effect = [
        reply({"protocolVersion": "2025-03-26"}, 1),
        reply({}, 2),
        reply({"tools": [{"name": "search_ads"}]}, 3),
        reply(data, sse=sse),
    ]
    return DivarMCPClient(session=session), session


def search_request(**kwargs):
    return DivarSearchRequest(
        query="gold bracelet", city="tehran", category="jewelry", **kwargs
    )


@pytest.mark.parametrize("sse", [False, True])
def test_search_returns_only_listing_fields(sse):
    client, session = setup_client(
        {
            "structuredContent": {
                "items": [
                    {
                        "url": "https://divar.ir/v/example/abc123",
                        "title": "bracelet",
                        "price_toman": None,
                        "phone": "must not escape",
                    }
                ]
            }
        },
        sse,
    )
    result = client.search(search_request())
    assert result["status"] == "success"
    assert result["ads"][0]["price_toman"] is None
    assert "phone" not in result["ads"][0]
    assert result["price_kind"] == "seller_asking_price"
    assert session.post.call_args.kwargs["json"]["params"]["name"] == "search_ads"


def test_empty_and_unapplied_filters_are_distinct():
    for data, status in [
        ({"items": []}, "no_results"),
        ({"items": [], "filters_not_applied": ["category"]}, "filter_not_applied"),
    ]:
        client, _ = setup_client({"structuredContent": data})
        assert client.search(search_request())["status"] == status


@pytest.mark.parametrize(
    "result",
    [
        {"isError": True},
        {"structuredContent": {"unexpected": []}},
        {
            "structuredContent": {
                "items": [
                    {"title": "x", "url": "https://evil.example/v/x", "price_toman": 2}
                ]
            }
        },
    ],
)
def test_upstream_failures_are_not_empty_searches(result):
    client, _ = setup_client(result)
    with pytest.raises(DivarMCPError):
        client.search(search_request())


def test_request_validation():
    for kwargs in (
        {"limit": 31},
        {"min_price_toman": -1},
        {"min_price_toman": 10, "max_price_toman": 2},
        {"limit": True},
        {"phone": "x"},
    ):
        with pytest.raises(ValidationError):
            search_request(**kwargs)


def test_timeout_and_wrong_id():
    session = Mock()
    session.post.side_effect = requests.Timeout()
    with pytest.raises(DivarMCPError):
        DivarMCPClient(session).discover()

    session.post.side_effect = None
    session.post.return_value = reply({}, request_id=999)
    with pytest.raises(DivarMCPError):
        DivarMCPClient(session).discover()


def test_suggest_returns_candidates_without_choosing():
    client, session = setup_client(
        {
            "structuredContent": {
                "category_matches": [{"slug": "jewelry"}],
                "guessed_category": None,
            }
        }
    )
    session.post.side_effect = [
        reply({"protocolVersion": "2025-03-26"}, 1),
        reply({}, 2),
        reply({"tools": [{"name": "divar_suggest"}]}, 3),
        reply(
            {
                "structuredContent": {
                    "category_matches": [{"slug": "jewelry"}],
                    "guessed_category": None,
                }
            }
        ),
    ]
    assert client.suggest("gold", "tehran")["category_matches"] == [{"slug": "jewelry"}]
    with pytest.raises(ValueError):
        client.suggest("gold", " ")
