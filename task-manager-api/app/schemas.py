import enum
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import TaskPriority, TaskStatus


class SortOption(str, enum.Enum):
    """Supported sort keys for listing tasks."""

    DUE_DATE_ASC = "due_date"
    DUE_DATE_DESC = "-due_date"
    PRIORITY_ASC = "priority"
    PRIORITY_DESC = "-priority"
    CREATED_AT_ASC = "created_at"
    CREATED_AT_DESC = "-created_at"


class TaskCreate(BaseModel):
    """Payload for creating a new task."""

    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def validate_title_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be empty or whitespace")
        return stripped


class TaskUpdate(BaseModel):
    """Payload for updating an existing task (supports full or partial fields)."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("title cannot be null")
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be empty or whitespace")
        return stripped

    @field_validator("status", "priority")
    @classmethod
    def validate_non_null_enum(
        cls, value: TaskStatus | TaskPriority | None
    ) -> TaskStatus | TaskPriority:
        if value is None:
            raise ValueError("field cannot be null")
        return value


class TaskResponse(BaseModel):
    """Serialized task returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    created_at: datetime
    updated_at: datetime
