"""Model presets per environment."""

import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import EnvironmentDependency, ProviderRegistryDependency, SessionDependency
from app.agent.workers import list_workers
from app.api.schemas import (
    PresetCreate,
    PresetOut,
    PresetRouteOut,
    PresetUpdate,
    PresetVendorOut,
    PresetVendorSwitch,
    PresetVendorSwitched,
    VendorOut,
    WorkerOut,
)
from app.api.first_run import FirstRunDependency
from app.core.first_run import FirstRunService
from app.core.routing import ROUTE_KINDS, preset_routes
from app.presets.delegation import delegation_mode
from app.presets.service import (
    PresetError,
    change_routing,
    create_preset,
    delete_preset,
    list_presets,
    plain_chat_preset,
    update_preset,
)
from app.presets.vendor import VendorState, vendor_state
from app.presets.vendor_follow import AUTO, connected_vendors, follow_connections, set_vendor_choice, stored_choice
from app.providers.registry import ProviderRegistry
from app.storage.models import ModelPreset

router = APIRouter(tags=["presets"])


def preset_out(preset: ModelPreset, plain_chat: ModelPreset | None) -> PresetOut:
    """The preset as the API shows it; plain_chat is the preset conversations outside a project start with."""
    return PresetOut(
        id=preset.id,
        environment_id=preset.environment_id,
        name=preset.name,
        model=preset.model,
        effort=preset.effort,
        is_default=preset.is_default,
        worker_model=preset.worker_model,
        worker_effort=preset.worker_effort,
        utility_model=preset.utility_model,
        utility_effort=preset.utility_effort,
        max_output_tokens=preset.max_output_tokens,
        plain_chats=plain_chat is not None and plain_chat.id == preset.id,
        routing=preset.routing,
        routes=[
            PresetRouteOut(kind=kind, label=ROUTE_KINDS[kind], role=role)
            for kind, role in preset_routes(preset.routes).items()
        ],
        delegation=delegation_mode(preset.delegation),
    )


ROLE_FIELDS = ("worker_model", "worker_effort", "utility_model", "utility_effort")


def get_preset(preset_id: int, session: SessionDependency) -> ModelPreset:
    preset = session.get(ModelPreset, preset_id)
    if preset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Preset not found.")
    return preset


PresetDependency = Annotated[ModelPreset, Depends(get_preset)]


@router.get("/environments/{environment_id}/presets", response_model=list[PresetOut])
async def read_presets(
    environment: EnvironmentDependency,
    session: SessionDependency,
    providers: ProviderRegistryDependency,
    first_run: FirstRunDependency,
) -> list[PresetOut]:
    # A read may move automatic presets: the result is derived from what is connected, so it converges whichever
    # way a connection changed, and no other hook sees a CLI that was signed in from a terminal. Asking for sign-ins
    # starts CLIs, so the chat's reads skip it when the presets keep a vendor of their own.
    if stored_choice(session, environment.id) == AUTO:
        follow_connections(session, providers, environment.id, await current_sign_ins(first_run, providers))
    plain_chat = plain_chat_preset(session, environment.id)
    return [preset_out(preset, plain_chat) for preset in list_presets(session, environment.id)]


@router.post(
    "/environments/{environment_id}/presets", response_model=PresetOut, status_code=status.HTTP_201_CREATED
)
def add_preset(
    payload: PresetCreate,
    environment: EnvironmentDependency,
    session: SessionDependency,
    providers: ProviderRegistryDependency,
) -> PresetOut:
    try:
        roles = {field: getattr(payload, field) for field in ROLE_FIELDS}
        preset = create_preset(
            session,
            providers,
            environment.id,
            payload.name,
            payload.model,
            payload.effort,
            roles,
            payload.max_output_tokens,
            payload.delegation,
        )
    except PresetError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return preset_out(preset, plain_chat_preset(session, environment.id))


@router.patch("/presets/{preset_id}", response_model=PresetOut)
def change_preset(
    payload: PresetUpdate, preset: PresetDependency, session: SessionDependency, providers: ProviderRegistryDependency
) -> PresetOut:
    try:
        roles = {field: getattr(payload, field) for field in ROLE_FIELDS if field in payload.model_fields_set}
        update_preset(
            session,
            providers,
            preset,
            payload.name,
            payload.model,
            payload.effort,
            payload.is_default,
            roles,
            payload.max_output_tokens if "max_output_tokens" in payload.model_fields_set else ...,
            payload.delegation,
        )
        if payload.routing is not None or payload.routes is not None:
            change_routing(session, preset, payload.routing, dict(payload.routes) if payload.routes else None)
    except PresetError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return preset_out(preset, plain_chat_preset(session, preset.environment_id))


async def current_sign_ins(first_run: FirstRunService, providers: ProviderRegistry) -> frozenset[tuple[str, str]]:
    """The subscription connections that report a sign-in, from the cache shared with the first-start wizard."""
    return await first_run.sign_ins.signed_in(providers, time.monotonic())


def vendor_out(state: VendorState, choice: str, connected: set[str]) -> PresetVendorOut:
    return PresetVendorOut(
        vendors=[VendorOut(name=vendor.name, label=vendor.label, models=vendor.models) for vendor in state.vendors],
        current=state.current,
        choice=choice,
        connected=[vendor.name for vendor in state.vendors if vendor.name in connected],
    )


def read_vendor_out(
    session: Session, providers: ProviderRegistry, environment_id: int, signed_in: frozenset[tuple[str, str]]
) -> PresetVendorOut:
    return vendor_out(
        vendor_state(session, providers, environment_id),
        stored_choice(session, environment_id),
        connected_vendors(session, providers, environment_id, signed_in),
    )


@router.get("/environments/{environment_id}/presets/vendor", response_model=PresetVendorOut)
async def read_preset_vendor(
    environment: EnvironmentDependency,
    session: SessionDependency,
    providers: ProviderRegistryDependency,
    first_run: FirstRunDependency,
) -> PresetVendorOut:
    """What the environment's presets follow, which vendor they use, and the vendors that are connected."""
    # Same convergence as reading the presets: a read of the vendor may move automatic presets.
    signed_in = await current_sign_ins(first_run, providers)
    follow_connections(session, providers, environment.id, signed_in)
    return read_vendor_out(session, providers, environment.id, signed_in)


@router.put("/environments/{environment_id}/presets/vendor", response_model=PresetVendorSwitched)
async def change_preset_vendor(
    payload: PresetVendorSwitch,
    environment: EnvironmentDependency,
    session: SessionDependency,
    providers: ProviderRegistryDependency,
    first_run: FirstRunDependency,
) -> PresetVendorSwitched:
    """Choose automatic or a vendor; a vendor moves the presets and the utility model to its models of the same size."""
    signed_in = await current_sign_ins(first_run, providers)
    try:
        changed = set_vendor_choice(session, providers, environment.id, payload.vendor, signed_in)
    except PresetError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    state = read_vendor_out(session, providers, environment.id, signed_in)
    return PresetVendorSwitched(**state.model_dump(), changed=changed)


@router.get("/environments/{environment_id}/workers", response_model=list[WorkerOut])
def read_workers(
    environment: EnvironmentDependency, session: SessionDependency, providers: ProviderRegistryDependency
) -> list[WorkerOut]:
    """Who `delegate` can hand a task to in this environment: each preset's worker model, by the
    preset's name, and the coding agent CLIs claude_code and codex with the model of their setting."""
    return [WorkerOut(**vars(choice)) for choice in list_workers(session, providers, environment.id)]


@router.delete("/presets/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_preset(preset: PresetDependency, session: SessionDependency) -> None:
    try:
        delete_preset(session, preset)
    except PresetError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
