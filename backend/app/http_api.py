from typing import Annotated, TypeAlias

from fastapi import Depends, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session


def problem(status, code, message, details=None):
    return JSONResponse(
        {"error": {"code": code, "message": message, "details": details}}, status_code=status
    )


def not_found(entity):
    return HTTPException(404, f"{entity} not found")


def session(request: Request):
    with request.app.state.db.session() as db:
        yield db


DB: TypeAlias = Annotated[Session, Depends(session)]
Limit: TypeAlias = Annotated[int, Query(ge=1, le=100)]
Offset: TypeAlias = Annotated[int, Query(ge=0, le=1_000_000)]
ResourceID: TypeAlias = Annotated[int, Path(gt=0, le=2**63 - 1)]


def page(items, total, limit, offset):
    return {"items": items, "total": total, "limit": limit, "offset": offset}
