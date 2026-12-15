import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import EnterpriseEmail


class DesignationCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=160)
    grade_level: Optional[str] = None
    band: Optional[str] = None
    description: Optional[str] = None


class DesignationOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    name: str
    grade_level: Optional[str]
    band: Optional[str]
    description: Optional[str]
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class EmployeeProfileDataIn(BaseModel):
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    preferred_name: Optional[str] = None
    gender: Optional[str] = None
    date_of_birth: Optional[date] = None
    marital_status: Optional[str] = None
    nationality: Optional[str] = None
    blood_group: Optional[str] = None
    diversity_disclosed: Optional[bool] = None

    personal_email: Optional[str] = None
    phone_primary: Optional[str] = None
    phone_secondary: Optional[str] = None
    current_address: Optional[Dict[str, Any]] = None
    permanent_address: Optional[Dict[str, Any]] = None
    emergency_contacts: Optional[List[Dict[str, Any]]] = None

    job_title: Optional[str] = None
    job_grade: Optional[str] = None
    cost_center: Optional[str] = None
    work_phone: Optional[str] = None

    # Sensitive fields (encrypted at rest; requires compensation/HR authorization)
    salary_structure: Optional[Dict[str, Any]] = None
    bank_details: Optional[Dict[str, Any]] = None
    tax_info: Optional[Dict[str, Any]] = None
    statutory_info: Optional[Dict[str, Any]] = None

    education_details: Optional[List[Dict[str, Any]]] = None
    experience_history: Optional[List[Dict[str, Any]]] = None
    skills_certifications: Optional[List[Dict[str, Any]]] = None
    performance_history: Optional[List[Dict[str, Any]]] = None
    attendance_summary: Optional[Dict[str, Any]] = None
    leave_summary: Optional[Dict[str, Any]] = None
    payroll_summary: Optional[List[Dict[str, Any]]] = None
    disciplinary_records: Optional[List[Dict[str, Any]]] = None
    assets_assigned: Optional[List[Dict[str, Any]]] = None


class EmployeeCreate(BaseModel):
    employee_id_number: Optional[str] = Field(default=None, max_length=64, description="Auto-generated if omitted")
    work_email: EnterpriseEmail
    first_name: str = Field(..., min_length=1, max_length=100)
    middle_name: Optional[str] = None
    last_name: str = Field(..., min_length=1, max_length=100)
    phone_primary: Optional[str] = None
    gender: Optional[str] = None
    date_of_birth: Optional[date] = None
    nationality: Optional[str] = None

    legal_entity_id: Optional[uuid.UUID] = None
    business_unit_id: Optional[uuid.UUID] = None
    location_id: Optional[uuid.UUID] = None
    department_id: Optional[uuid.UUID] = None
    designation_id: Optional[uuid.UUID] = None
    manager_employee_id: Optional[uuid.UUID] = None

    employment_type: str = Field(
        default="full_time", pattern="^(full_time|part_time|contract|intern|consultant)$"
    )
    employment_status: str = Field(
        default="active",
        pattern="^(onboarding|probation|active|notice_period|suspended|resigned|terminated|retired)$",
    )
    work_mode: str = Field(default="onsite", pattern="^(onsite|hybrid|remote)$")
    joining_date: date = Field(default_factory=date.today)
    probation_period_days: int = Field(default=90, ge=0, le=365)
    confirmation_date: Optional[date] = None
    notice_period_days: int = Field(default=30, ge=0, le=180)

    job_title: Optional[str] = None
    job_grade: Optional[str] = None
    cost_center: Optional[str] = None
    salary_structure: Optional[Dict[str, Any]] = None
    bank_details: Optional[Dict[str, Any]] = None
    tax_info: Optional[Dict[str, Any]] = None
    statutory_info: Optional[Dict[str, Any]] = None

    create_user_account: bool = True
    initial_password: Optional[str] = Field(default=None, min_length=10)


class EmployeeUpdate(BaseModel):
    legal_entity_id: Optional[uuid.UUID] = None
    business_unit_id: Optional[uuid.UUID] = None
    location_id: Optional[uuid.UUID] = None
    department_id: Optional[uuid.UUID] = None
    designation_id: Optional[uuid.UUID] = None
    employment_type: Optional[str] = Field(
        default=None, pattern="^(full_time|part_time|contract|intern|consultant)$"
    )
    work_mode: Optional[str] = Field(default=None, pattern="^(onsite|hybrid|remote)$")
    probation_period_days: Optional[int] = Field(default=None, ge=0, le=365)
    confirmation_date: Optional[date] = None
    notice_period_days: Optional[int] = Field(default=None, ge=0, le=180)
    profile: Optional[EmployeeProfileDataIn] = None


class EmployeeTransferRequest(BaseModel):
    legal_entity_id: Optional[uuid.UUID] = None
    business_unit_id: Optional[uuid.UUID] = None
    location_id: Optional[uuid.UUID] = None
    department_id: Optional[uuid.UUID] = None
    effective_date: date = Field(default_factory=date.today)
    reason: str = Field(..., min_length=2, max_length=255)


class EmployeePromoteRequest(BaseModel):
    designation_id: Optional[uuid.UUID] = None
    job_title: Optional[str] = None
    job_grade: Optional[str] = None
    new_salary_structure: Optional[Dict[str, Any]] = None
    effective_date: date = Field(default_factory=date.today)
    reason: str = Field(..., min_length=2, max_length=255)


class EmployeeChangeManagerRequest(BaseModel):
    manager_employee_id: Optional[uuid.UUID] = None
    effective_date: date = Field(default_factory=date.today)
    reason: str = Field(default="Reporting line update", min_length=2, max_length=255)


class EmployeeStatusChangeRequest(BaseModel):
    employment_status: str = Field(
        ..., pattern="^(onboarding|probation|active|notice_period|suspended|resigned|terminated|retired)$"
    )
    effective_date: date = Field(default_factory=date.today)
    reason: str = Field(..., min_length=2, max_length=255)


class EmployeeOffboardRequest(BaseModel):
    exit_type: str = Field(default="resigned", pattern="^(resigned|terminated|retired)$")
    exit_date: date
    notice_period_days: int = Field(default=30, ge=0, le=180)
    suspend_login_immediately: bool = False
    reason: str = Field(..., min_length=2, max_length=255)


class EmployeeVerifyRequest(BaseModel):
    is_verified: bool = True
    notes: Optional[str] = None


class BulkEmployeeActionRequest(BaseModel):
    employee_ids: List[uuid.UUID] = Field(..., min_length=1, max_length=500)
    operation: str = Field(
        ..., pattern="^(transfer_department|transfer_location|change_status|change_manager)$"
    )
    department_id: Optional[uuid.UUID] = None
    location_id: Optional[uuid.UUID] = None
    employment_status: Optional[str] = None
    manager_employee_id: Optional[uuid.UUID] = None
    effective_date: date = Field(default_factory=date.today)
    reason: str = Field(default="Bulk HR operation", min_length=2, max_length=255)


class EmployeeDocumentOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    document_category: str
    title: str
    file_name: str
    mime_type: str
    file_size_bytes: int
    checksum_sha256: str
    issued_on: Optional[date]
    expires_on: Optional[date]
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EmploymentRecordOut(BaseModel):
    id: uuid.UUID
    event_type: str
    effective_date: date
    previous_values: Dict[str, Any]
    new_values: Dict[str, Any]
    reason: Optional[str]
    notes: Optional[str]
    actor_user_id: Optional[uuid.UUID]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EmployeeSummaryOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: Optional[uuid.UUID]
    employee_id_number: str
    full_name: str
    work_email: str
    phone_primary: Optional[str]
    legal_entity_id: Optional[uuid.UUID]
    legal_entity_name: Optional[str]
    business_unit_id: Optional[uuid.UUID]
    business_unit_name: Optional[str]
    location_id: Optional[uuid.UUID]
    location_name: Optional[str]
    department_id: Optional[uuid.UUID]
    department_name: Optional[str]
    designation_id: Optional[uuid.UUID]
    designation_name: Optional[str]
    manager_employee_id: Optional[uuid.UUID]
    manager_name: Optional[str]
    employment_type: str
    employment_status: str
    work_mode: str
    joining_date: date
    is_verified: bool


class EmployeeDetailOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: Optional[uuid.UUID]
    employee_id_number: str
    full_name: str

    legal_entity_id: Optional[uuid.UUID]
    legal_entity_name: Optional[str]
    business_unit_id: Optional[uuid.UUID]
    business_unit_name: Optional[str]
    location_id: Optional[uuid.UUID]
    location_name: Optional[str]
    department_id: Optional[uuid.UUID]
    department_name: Optional[str]
    designation_id: Optional[uuid.UUID]
    designation_name: Optional[str]
    manager_employee_id: Optional[uuid.UUID]
    manager_name: Optional[str]
    direct_reports_count: int

    employment_type: str
    employment_status: str
    work_mode: str
    joining_date: date
    probation_period_days: int
    probation_end_date: Optional[date]
    confirmation_date: Optional[date]
    exit_date: Optional[date]
    notice_period_days: int
    is_verified: bool
    verified_at: Optional[datetime]
    verification_notes: Optional[str]

    # 1. Personal
    first_name: str
    middle_name: Optional[str]
    last_name: str
    preferred_name: Optional[str]
    gender: Optional[str]
    date_of_birth: Optional[date]
    marital_status: Optional[str]
    nationality: Optional[str]
    blood_group: Optional[str]

    # 3-4. Contact & Emergency
    work_email: str
    personal_email: Optional[str]
    phone_primary: Optional[str]
    phone_secondary: Optional[str]
    current_address: Dict[str, Any]
    permanent_address: Dict[str, Any]
    emergency_contacts: List[Dict[str, Any]]

    # 5. Job
    job_title: Optional[str]
    job_grade: Optional[str]
    cost_center: Optional[str]
    work_phone: Optional[str]

    # 13-16. Protected Compensation, Bank, Tax, Statutory (Redacted if unauthorized)
    compensation_authorized: bool
    salary_structure: Optional[Dict[str, Any]]
    bank_details: Optional[Dict[str, Any]]
    tax_info: Optional[Dict[str, Any]]
    statutory_info: Optional[Dict[str, Any]]

    # 17-27. Documents, Education, Experience, Skills, History, Assets, Lifecycle
    documents: List[EmployeeDocumentOut]
    education_details: List[Dict[str, Any]]
    experience_history: List[Dict[str, Any]]
    skills_certifications: List[Dict[str, Any]]
    performance_history: List[Dict[str, Any]]
    attendance_summary: Dict[str, Any]
    leave_summary: Dict[str, Any]
    payroll_summary: List[Dict[str, Any]]
    disciplinary_records: Optional[List[Dict[str, Any]]]
    assets_assigned: List[Dict[str, Any]]
    lifecycle_history: List[EmploymentRecordOut]


class ExcelImportRowError(BaseModel):
    row_number: int
    work_email: Optional[str]
    message: str


class ExcelImportResult(BaseModel):
    imported_count: int
    created_employee_ids: List[str]
    errors: List[ExcelImportRowError]
