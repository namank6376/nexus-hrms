from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class AttendancePunchIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_meters: float = Field(ge=0, le=10000)


class AttendanceTodayOut(BaseModel):
    status: Literal[
        "location_unassigned",
        "geofence_unconfigured",
        "not_checked_in",
        "checked_in",
        "checked_out",
    ]
    work_date: Optional[date] = None
    location_name: Optional[str] = None
    geofence_radius_meters: Optional[int] = None
    check_in_at: Optional[datetime] = None
    check_in_distance_meters: Optional[float] = None
    check_out_at: Optional[datetime] = None
    check_out_distance_meters: Optional[float] = None


class LeaveRequestCreate(BaseModel):
    leave_type: Literal["annual", "sick", "personal", "unpaid", "other"]
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=2000)

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after start date.")
        return self


class RegularizationRequestCreate(BaseModel):
    work_date: date
    requested_check_in_at: Optional[datetime] = None
    requested_check_out_at: Optional[datetime] = None
    reason: str = Field(min_length=3, max_length=2000)

    @model_validator(mode="after")
    def validate_punch(self):
        if self.requested_check_in_at is None and self.requested_check_out_at is None:
            raise ValueError("Provide at least one corrected punch time.")
        for punch in (self.requested_check_in_at, self.requested_check_out_at):
            if punch is not None and (punch.tzinfo is None or punch.utcoffset() is None):
                raise ValueError("Punch times must include a time zone.")
        if (
            self.requested_check_in_at
            and self.requested_check_out_at
            and self.requested_check_out_at <= self.requested_check_in_at
        ):
            raise ValueError("Check-out must be later than check-in.")
        return self


class ReimbursementRequestCreate(BaseModel):
    expense_date: date
    expense_category: Literal[
        "travel", "meals", "supplies", "accommodation", "transport", "other"
    ]
    description: str = Field(min_length=2, max_length=240)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=8, pattern="^[A-Za-z]{3,8}$")
    reason: str = Field(min_length=3, max_length=2000)


class AttendanceRequestDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    review_note: Optional[str] = Field(default=None, max_length=500)


class AttendanceCenterRequestOut(BaseModel):
    id: str
    employee_id: str
    employee_name: str
    request_type: Literal["leave", "regularization", "reimbursement"]
    status: Literal["pending", "approved", "rejected"]
    reason: str
    leave_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    work_date: Optional[date] = None
    requested_check_in_at: Optional[datetime] = None
    requested_check_out_at: Optional[datetime] = None
    expense_date: Optional[date] = None
    expense_category: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[Decimal] = None
    currency: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    review_note: Optional[str] = None
    created_at: datetime
    can_approve: bool = False
    can_reject: bool = False


class AttendanceCalendarEvent(BaseModel):
    date: date
    category: Literal["present", "leave"]
    employee_id: str
    employee_name: str
    details: str
    status: str


class AttendanceCalendarOut(BaseModel):
    year: int
    month: int
    events: List[AttendanceCalendarEvent]
    available_categories: List[str]
    unavailable_categories: List[str]

