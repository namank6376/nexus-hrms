from datetime import date, datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


TaskStatus = Literal["todo", "in_progress", "completed"]
TaskPriority = Literal["low", "medium", "high"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180, str_strip_whitespace=True)
    description: Optional[str] = Field(default=None, max_length=4000)
    assigned_employee_id: Optional[UUID] = None
    priority: TaskPriority = "medium"
    due_date: Optional[date] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(
        default=None, min_length=2, max_length=180, str_strip_whitespace=True
    )
    description: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    due_date: Optional[date] = None

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one task field to update.")
        if any(
            getattr(self, field) is None
            for field in ("title", "status", "priority")
            if field in self.model_fields_set
        ):
            raise ValueError("Task title, status, and priority cannot be cleared.")
        return self


class TaskItemOut(BaseModel):
    id: str
    assigned_employee_id: str
    is_self: bool
    employee_name: str
    title: str
    description: Optional[str]
    status: TaskStatus
    priority: TaskPriority
    due_date: Optional[date]
    completed_at: Optional[datetime]
    created_at: datetime


class TaskAssigneeOut(BaseModel):
    id: str
    full_name: str
    is_self: bool


class PerformanceKPICreate(BaseModel):
    employee_id: UUID
    title: str = Field(min_length=2, max_length=160, str_strip_whitespace=True)
    period_start: date
    period_end: date
    rating: int = Field(ge=1, le=5)
    target: Optional[str] = Field(default=None, max_length=240)
    actual: Optional[str] = Field(default=None, max_length=240)
    notes: Optional[str] = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def validate_period(self):
        if self.period_end < self.period_start:
            raise ValueError("The KPI period end must be on or after its start.")
        return self


class PerformanceKPIOut(BaseModel):
    id: str
    title: str
    period_start: date
    period_end: date
    rating: int
    target: Optional[str]
    actual: Optional[str]
    notes: Optional[str]
    created_at: datetime


class PerformanceEmployeeOut(BaseModel):
    employee_id: str
    employee_name: str
    is_self: bool
    task_total: int
    task_completed: int
    task_overdue: int
    task_completion_percent: float
    kpis: List[PerformanceKPIOut]
