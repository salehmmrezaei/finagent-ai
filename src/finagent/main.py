
from fastapi import FastAPI

from finagent.api.v1.users import router as users_router


app = FastAPI(
    title="FinAgent AI",
    description=(
        "Multi-agent AI system for intelligent "
        "loan application processing"
    ),
    version="0.1.0",
)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}


app.include_router(
    users_router,
    prefix="/api/v1",
)
