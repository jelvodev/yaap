"""Presets that follow what is connected (presets/vendor_follow.py): the pure decisions, the service on a real
database and the routes."""

import pytest

from app.credentials.store import save_credential
from app.credentials.types import CredentialTestResult
from app.presets.vendor_follow import (
    follow_connections,
    followed_vendor,
    set_vendor_choice,
    should_follow,
    stored_choice,
)
from app.providers.catalog import OPENAI_MODELS
from app.providers.fake_provider import FakeProvider
from app.providers.registry import ProviderSpec

URL = "/api/v1/environments/1/presets/vendor"
SWITCHABLE = ["anthropic", "openai"]
NO_SIGN_INS: frozenset[tuple[str, str]] = frozenset()


@pytest.mark.parametrize(
    ("choice", "switchable", "connected", "expected"),
    [
        ("auto", SWITCHABLE, {"anthropic"}, "anthropic"),
        ("auto", SWITCHABLE, {"openai"}, "openai"),
        ("auto", SWITCHABLE, {"anthropic", "openai"}, "anthropic"),
        ("auto", SWITCHABLE, set(), None),
        ("auto", [], {"openai"}, None),
        ("openai", SWITCHABLE, {"anthropic"}, "openai"),
        ("openai", SWITCHABLE, set(), "openai"),
        # An unknown choice behaves as automatic.
        ("mistral", SWITCHABLE, {"openai"}, "openai"),
        ("mistral", SWITCHABLE, set(), None),
        # An unconnected vendor is skipped for a connected one that is later in the order.
        ("auto", ["anthropic", "openai", "other"], {"other"}, "other"),
    ],
)
def test_the_followed_vendor_is_the_choice_or_the_first_connected(choice, switchable, connected, expected):
    assert followed_vendor(choice, switchable, connected) == expected


@pytest.mark.parametrize(
    ("choice", "current", "wanted", "expected"),
    [
        ("auto", "anthropic", "openai", True),
        ("auto", "openai", "anthropic", True),
        ("auto", "openai", "openai", False),
        ("auto", None, "openai", False),
        ("auto", "anthropic", None, False),
        ("auto", None, None, False),
        # An explicit choice was applied when it was made.
        ("anthropic", "openai", "anthropic", False),
        ("openai", "anthropic", "openai", False),
    ],
)
def test_presets_are_moved_only_on_automatic_from_one_vendor_to_another(choice, current, wanted, expected):
    assert should_follow(choice, current, wanted) is expected


@pytest.fixture(autouse=True)
def openai_offered(client) -> None:
    """The test installation knows only Anthropic; add OpenAI's models and connection."""

    def create(_api_key: str | None) -> FakeProvider:
        return FakeProvider("gpt-6-astra", [], [])

    client.app.state.providers.add(
        ProviderSpec("openai", "OpenAI", "openai_api_key", create, connection="api_key"), OPENAI_MODELS
    )


def connect(client, *kinds: str) -> None:
    ok = CredentialTestResult(True, "The key works.")
    with client.app.state.session_factory() as session:
        for kind in kinds:
            save_credential(session, client.app.state.cipher, 1, kind, "sk-test-valid-key-1234", ok)


def follow(client) -> int:
    with client.app.state.session_factory() as session:
        return follow_connections(session, client.app.state.providers, 1, NO_SIGN_INS)


def choose(client, choice: str) -> int:
    with client.app.state.session_factory() as session:
        return set_vendor_choice(session, client.app.state.providers, 1, choice, NO_SIGN_INS)


def preset_models(client) -> set[str]:
    return {row["model"] for row in client.get("/api/v1/environments/1/presets").json()}


def current_vendor(client) -> str | None:
    return client.get(URL).json()["current"]


def test_an_openai_only_installation_moves_the_seeded_presets_to_openai(client):
    connect(client, "openai_api_key")
    assert follow(client) == 7
    assert current_vendor(client) == "openai"
    assert follow(client) == 0


def test_both_vendors_connected_keep_the_presets_on_claude(client):
    connect(client, "anthropic_api_key", "openai_api_key")
    assert follow(client) == 0
    assert current_vendor(client) == "anthropic"


def test_nothing_connected_leaves_the_presets_alone(client):
    assert follow(client) == 0
    assert current_vendor(client) == "anthropic"


def test_mixed_presets_are_left_alone(client):
    first = client.get("/api/v1/environments/1/presets").json()[0]
    client.patch(f"/api/v1/presets/{first['id']}", json={"model": "gpt-6-astra", "effort": "medium"})
    connect(client, "openai_api_key")
    assert current_vendor(client) is None
    before = preset_models(client)
    assert follow(client) == 0
    assert preset_models(client) == before


def test_an_explicit_vendor_is_never_changed_by_the_connections(client):
    connect(client, "openai_api_key")
    assert choose(client, "anthropic") == 0
    assert stored_choice_of(client) == "anthropic"
    assert follow(client) == 0
    assert current_vendor(client) == "anthropic"


def test_automatic_after_an_explicit_choice_moves_to_the_connected_vendor(client):
    connect(client, "openai_api_key")
    choose(client, "anthropic")
    assert choose(client, "auto") == 7
    assert stored_choice_of(client) == "auto"
    assert current_vendor(client) == "openai"


def test_an_unknown_vendor_is_refused_and_not_stored(client):
    with pytest.raises(Exception, match="Choose one of the vendors offered."):
        choose(client, "mistral")
    assert stored_choice_of(client) == "auto"


def stored_choice_of(client) -> str:
    with client.app.state.session_factory() as session:
        return stored_choice(session, 1)


def test_reading_the_presets_follows_the_connection(client):
    connect(client, "openai_api_key")
    assert all(model.startswith("gpt") for model in preset_models(client))


def test_the_vendor_route_reports_the_choice_and_what_is_connected(client):
    connect(client, "openai_api_key")
    state = client.get(URL).json()
    assert (state["choice"], state["connected"], state["current"]) == ("auto", ["openai"], "openai")
    switched = client.put(URL, json={"vendor": "anthropic"})
    assert switched.status_code == 200
    body = switched.json()
    assert (body["choice"], body["current"], body["changed"]) == ("anthropic", "anthropic", 7)
    assert client.get(URL).json()["current"] == "anthropic"
    again = client.put(URL, json={"vendor": "auto"}).json()
    assert (again["choice"], again["current"], again["changed"]) == ("auto", "openai", 7)
    assert client.put(URL, json={"vendor": "mistral"}).status_code == 422
