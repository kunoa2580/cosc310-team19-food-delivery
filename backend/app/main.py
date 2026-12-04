from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.services.account_service import (
    AccountError, Unauthenticated, Forbidden, AccountConflict, AccountNotFound,
)
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.api.policy import apply_routers

# uvicorn app.main:app --reload
# http://127.0.0.1:8000/docs

async def account_error(request: Request, error: AccountError) -> JSONResponse:
    codes = {Unauthenticated: 401, Forbidden: 403, AccountConflict: 409, AccountNotFound: 404}
    return JSONResponse(status_code=codes.get(type(error), 400),
                        content={"detail": str(error)})


async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    # Pydantic's default error payload includes input values, including passwords.
    details = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]}
               for e in error.errors()]
    return JSONResponse(status_code=422, content={"detail": details})


def root():
    return {"message": "Backend is running"}


def health():
    return {"status": "ok"}


def create_app() -> FastAPI:
    application = FastAPI(title="COSC 310 Team 19 Food Delivery", version="M3")
    application.add_exception_handler(AccountError, account_error)
    application.add_exception_handler(RequestValidationError, validation_error)
    apply_routers(application)

    application.add_api_route("/", root)
    application.add_api_route("/health", health)
    frontend = Path(__file__).resolve().parents[2] / "frontend" / "public"
    if frontend.is_dir():
        application.mount("/ui", StaticFiles(directory=frontend, html=True), name="frontend")
    return application


app = create_app()
