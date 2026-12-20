"""Endpoint tests using Flask's test client."""
import pytest

from app import app


@pytest.fixture
def client():
    return app.test_client()


def test_index_page(client):
    assert client.get("/").status_code == 200


def test_check_returns_issues(client):
    response = client.post("/api/check", json={"text": "Please send the documnt."})
    assert response.status_code == 200
    assert response.get_json()["issues"][0]["original"] == "documnt"


def test_apply_replaces_selected_issue(client):
    text = "Please send the documnt."
    issue = client.post("/api/check", json={"text": text}).get_json()["issues"][0]
    response = client.post("/api/apply", json={"text": text, "selections": {str(issue["start"]): "document"}})
    assert response.get_json()["corrected"] == "Please send the document."


def test_apply_rejects_unknown_choice(client):
    response = client.post("/api/apply", json={"text": "Please send the documnt.", "selections": {"16": "banana"}})
    assert response.status_code == 400


def test_empty_text_is_rejected(client):
    assert client.post("/api/check", json={"text": "  "}).status_code == 400


def test_compare_returns_both_orders(client):
    response = client.post("/api/compare", json={"text": "She hvae a desk."})
    strategies = response.get_json()["strategies"]
    assert set(strategies) >= {"spell_then_grammar", "grammar_then_spell"}
