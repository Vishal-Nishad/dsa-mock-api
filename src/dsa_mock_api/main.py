from fastapi import FastAPI

from dsa_mock_api.api.v1.router import api_router

app = FastAPI(
    title="DSA Mock API",
    description="Personal DSA Mock Interview Platform",
    version="1.0.0",
)

app.include_router(
    api_router,
    prefix="/api/v1",
)


@app.get("/", tags=["Root"])
def root():
    return {"message": "DSA Mock API is running"}
