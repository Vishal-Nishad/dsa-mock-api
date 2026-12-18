
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from dsa_mock_api.api.v1.router import api_router
from dsa_mock_api.core.config import settings

app = FastAPI(
    title="Tech Arena API",
    description=(
        "Revise, practise and stay updated: "
        "DSA practice, mock contests and AI coaching"
    ),
    version="1.0.0",
)

# Allow requests from the React frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    api_router,
    prefix="/api/v1",
)


@app.get("/", tags=["Root"])
def root():
    return {"message": "Tech Arena API is running"}
