import re
from math import ceil
from typing import Annotated, Generic, List, TypeVar
from pydantic import AfterValidator, BaseModel

T = TypeVar("T")

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _validate_enterprise_email(v: str) -> str:
    cleaned = v.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address format.")
    return cleaned


EnterpriseEmail = Annotated[str, AfterValidator(_validate_enterprise_email)]


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def build(cls, items: List[T], total: int, page: int, page_size: int) -> "PaginatedResponse[T]":
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, ceil(total / page_size)) if page_size > 0 else 1,
        )


class MessageResponse(BaseModel):
    message: str
