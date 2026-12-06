from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType
from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.progress import service
from dsa_mock_api.modules.progress.schemas import (
    CollectionProgressResponse,
    ProgressOverviewResponse,
    TopicProgressResponse,
)


router = APIRouter(prefix="/progress", tags=["Progress"])


@router.get("/overview", response_model=ProgressOverviewResponse)
def get_progress_overview(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("progress", "read")),
    ],
    recent_limit: int = Query(default=10, ge=1, le=50),
):
    return service.get_overview(
        db,
        current_user.id,
        recent_limit=recent_limit,
    )


@router.get(
    "/collections",
    response_model=list[CollectionProgressResponse],
)
def get_collection_progress(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("progress", "read")),
    ],
):
    return service.get_collection_progress(db, current_user.id)


@router.get(
    "/topics",
    response_model=list[TopicProgressResponse],
)
def get_topic_progress(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("progress", "read")),
    ],
    collection: CollectionType = Query(default=CollectionType.ALL),
):
    return service.get_topic_progress(
        db,
        current_user.id,
        collection=collection,
    )
