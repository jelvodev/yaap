"""Presets that follow what is connected: the environment's vendor choice, "auto" or one vendor.

Automatic moves the presets to the first switchable vendor that is connected (an API key stored, or a subscription CLI
signed in), but only while all their sized models belong to one vendor: a mix was made by hand and stays. An explicit
vendor is applied when it is chosen and never changed afterwards. Conversations that already started keep their model.
"""

import logging
from collections.abc import Collection, Sequence

from sqlalchemy.orm import Session

from app.core.settings import SettingDefinition, resolve_connection, resolve_setting, store_setting
from app.credentials.store import find_credential
from app.presets.service import PresetError
from app.presets.vendor import switch_vendor, switchable_vendors, vendor_state
from app.providers.registry import ProviderRegistry

logger = logging.getLogger(__name__)

AUTO = "auto"

# Not in the settings registry, so Settings neither lists it nor lets it be set by hand; the preset switch writes it.
PRESET_VENDOR_SETTING = SettingDefinition(
    key="preset_vendor",
    label="Preset vendor",
    description="Which vendor the model presets follow: automatic (what is connected) or one vendor.",
    levels=frozenset({"environment"}),
    default=AUTO,
)


def followed_vendor(choice: str, switchable: Sequence[str], connected: Collection[str]) -> str | None:
    """The vendor the presets should use: an explicit choice, else the first switchable vendor that is connected."""
    if choice != AUTO and choice in switchable:
        return choice
    return next((vendor for vendor in switchable if vendor in connected), None)


def should_follow(choice: str, current: str | None, wanted: str | None) -> bool:
    """Whether to move the presets now: only on automatic (an explicit choice was applied when it was made), when
    the presets are all one vendor's, and when that is not already the wanted one."""
    return choice == AUTO and wanted is not None and current is not None and current != wanted


def stored_choice(session: Session, environment_id: int) -> str:
    value = resolve_setting(session, PRESET_VENDOR_SETTING, environment_id).value
    return value if isinstance(value, str) and value else AUTO


def connected_vendors(
    session: Session, providers: ProviderRegistry, environment_id: int, signed_in: Collection[tuple[str, str]]
) -> set[str]:
    """The switchable vendors whose connection chosen for the environment has a key or a sign-in."""
    connected: set[str] = set()
    for vendor in switchable_vendors(providers):
        spec = providers.find_provider(vendor.name, resolve_connection(session, vendor.name, environment_id))
        if spec is None:
            continue
        has_key = (
            spec.credential_kind is not None
            and find_credential(session, environment_id, spec.credential_kind) is not None
        )
        if has_key or (spec.signed_in is not None and (spec.name, spec.connection) in signed_in):
            connected.add(vendor.name)
    return connected


def follow_connections(
    session: Session, providers: ProviderRegistry, environment_id: int, signed_in: Collection[tuple[str, str]]
) -> int:
    """On automatic, move the presets to the connected vendor; returns how many models moved.

    A move the model policy refuses is logged and the presets stay, so reading them never fails.
    """
    choice = stored_choice(session, environment_id)
    if choice != AUTO:
        return 0
    wanted = followed_vendor(
        choice,
        [vendor.name for vendor in switchable_vendors(providers)],
        connected_vendors(session, providers, environment_id, signed_in),
    )
    current = vendor_state(session, providers, environment_id).current
    if not should_follow(choice, current, wanted) or wanted is None:
        return 0
    try:
        return switch_vendor(session, providers, environment_id, wanted)
    except PresetError as error:
        logger.info("The presets of environment %s stay as they are: %s", environment_id, error)
        return 0


def set_vendor_choice(
    session: Session,
    providers: ProviderRegistry,
    environment_id: int,
    choice: str,
    signed_in: Collection[tuple[str, str]],
) -> int:
    """Store the choice and apply it: a vendor moves the presets now, automatic follows the connections."""
    if choice == AUTO:
        store_setting(session, PRESET_VENDOR_SETTING, environment_id, AUTO)
        return follow_connections(session, providers, environment_id, signed_in)
    changed = switch_vendor(session, providers, environment_id, choice)
    store_setting(session, PRESET_VENDOR_SETTING, environment_id, choice)
    return changed
