"""Shared pieces for /owner/* routers. Every owner route is guarded by require_role (ADR 0003)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.core.db import get_session
from app.core.deps import require_role
from app.core.errors import COMMON_RESPONSES, error_responses
from app.models import Role
from app.services.storage import StorageService, get_storage_service

SessionDep = Annotated[Session, Depends(get_session)]
StorageDep = Annotated[StorageService, Depends(get_storage_service)]


def owner_router(tag: str) -> APIRouter:
    return APIRouter(
        prefix="/owner",
        tags=[tag],
        dependencies=[Depends(require_role(Role.OWNER))],
        responses={
            **COMMON_RESPONSES,
            **error_responses((401, "UNAUTHENTICATED"), (403, "FORBIDDEN")),
        },
    )
