"""Validated API request schemas."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Role = Literal["employee", "technician", "admin"]
Priority = Literal["low", "normal", "high", "urgent"]
Status = Literal["open", "in_progress", "waiting", "resolved", "closed"]
Category = Literal["hardware", "software", "network", "access", "other"]
AssetStatus = Literal["available", "deployed", "maintenance", "retired"]
AssetType = Literal["laptop", "desktop", "monitor", "printer", "network", "other"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(StrictModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


class NewUser(Login):
    name: str = Field(min_length=2, max_length=100)
    role: Role
    password: str = Field(min_length=12, max_length=128)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least two characters.")
        return value

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        local, separator, domain = value.rpartition("@")
        if not separator or not local or "." not in domain or any(char.isspace() for char in value):
            raise ValueError("Provide a valid email address.")
        return value


class NewTicket(StrictModel):
    subject: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=8, max_length=5000)
    category: Category = "other"
    priority: Priority = "normal"
    asset_id: int | None = Field(default=None, gt=0)


class TicketUpdate(StrictModel):
    status: Status | None = None
    priority: Priority | None = None
    assignee_id: int | None = Field(default=None, gt=0)


class NewComment(StrictModel):
    body: str = Field(min_length=2, max_length=3000)


class NewAsset(StrictModel):
    tag: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    type: AssetType
    location: str = Field(min_length=2, max_length=120)
    status: AssetStatus = "available"

    @field_validator("tag")
    @classmethod
    def normalize_tag(cls, value):
        return value.upper()


class AssetUpdate(StrictModel):
    location: str | None = Field(default=None, min_length=2, max_length=120)
    status: AssetStatus | None = None


class NewArticle(StrictModel):
    title: str = Field(min_length=4, max_length=160)
    category: Category
    body: str = Field(min_length=10, max_length=6000)
