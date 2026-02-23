from fastapi import HTTPException
from pydantic import BaseModel

class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
    request_id: str | None = None

def http_error(status_code: int, error: str, detail: str | None = None) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"error": error, "detail": detail})
