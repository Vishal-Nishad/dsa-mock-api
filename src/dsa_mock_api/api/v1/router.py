from fastapi import APIRouter

from dsa_mock_api.api.v1.health import router as health_router
from dsa_mock_api.modules.auth.router import router as auth_router
from dsa_mock_api.modules.coach.router import router as coach_router
from dsa_mock_api.modules.collections.router import router as collections_router
from dsa_mock_api.modules.questions.router import router as questions_router
from dsa_mock_api.modules.topics.router import router as topics_router
from dsa_mock_api.modules.attempts.router import router as attempts_router
from dsa_mock_api.modules.mocks.router import router as mocks_router
from dsa_mock_api.modules.progress.router import router as progress_router
from dsa_mock_api.modules.submissions.router import router as submissions_router
from dsa_mock_api.modules.test_cases.router import router as test_cases_router


api_router = APIRouter()

api_router.include_router(health_router, tags=["Health"])
api_router.include_router(auth_router)
api_router.include_router(questions_router)
api_router.include_router(topics_router)
api_router.include_router(collections_router)
api_router.include_router(attempts_router)
api_router.include_router(mocks_router)
api_router.include_router(progress_router)
api_router.include_router(test_cases_router)
api_router.include_router(submissions_router)
api_router.include_router(coach_router)