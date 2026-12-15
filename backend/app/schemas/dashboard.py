from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class DistributionItem(BaseModel):
    label: str
    key: Optional[str] = None
    count: int


class UpcomingEventItem(BaseModel):
    employee_id: str
    employee_id_number: str
    full_name: str
    department_name: Optional[str]
    location_name: Optional[str]
    event_date: date
    days_until: int
    years_completed: Optional[int] = None


class WorkforceKPIs(BaseModel):
    total_workforce: int
    active_employees: int
    inactive_employees: int
    new_joiners: int
    probation_employees: int
    notice_period_employees: int
    employees_working_remotely: int
    verified_employees: int = 0
    attrition_rate_percent: float

    # Operational modules wired in Phases 3-7 (reported honestly as 0 until activated)
    employees_on_leave: int = 0
    employees_present_today: int = 0
    employees_absent_today: int = 0
    employees_not_checked_in_today: int = 0
    late_arrivals: int = 0
    early_departures: int = 0
    employees_on_overtime: int = 0
    pending_attendance_approvals: int = 0
    pending_leave_approvals: int = 0
    pending_expense_claims: int = 0


class ExecutiveDashboardOut(BaseModel):
    organization_id: str
    organization_name: str
    authorized_widgets: List[str]
    filters_applied: Dict[str, Any]
    kpis: Optional[WorkforceKPIs] = None
    department_distribution: List[DistributionItem] = []
    location_distribution: List[DistributionItem] = []
    employment_type_distribution: List[DistributionItem] = []
    diversity_analytics: List[DistributionItem] = []
    diversity_suppressed_reason: Optional[str] = None
    upcoming_birthdays: List[UpcomingEventItem] = []
    upcoming_anniversaries: List[UpcomingEventItem] = []
    hiring_trend: List[DistributionItem] = []
    operational_modules_status: Dict[str, str] = {}
