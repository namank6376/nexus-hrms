export interface Designation {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  grade_level: string | null;
  band: string | null;
  description: string | null;
  is_active: boolean;
}

export interface EmployeeSummary {
  id: string;
  organization_id: string;
  user_id: string | null;
  employee_id_number: string;
  full_name: string;
  work_email: string;
  phone_primary: string | null;
  legal_entity_id: string | null;
  legal_entity_name: string | null;
  business_unit_id: string | null;
  business_unit_name: string | null;
  location_id: string | null;
  location_name: string | null;
  department_id: string | null;
  department_name: string | null;
  designation_id: string | null;
  designation_name: string | null;
  manager_employee_id: string | null;
  manager_name: string | null;
  employment_type: string;
  employment_status: string;
  work_mode: string;
  joining_date: string;
  is_verified: boolean;
}

export interface EmployeeDocument {
  id: string;
  employee_id: string;
  document_category: string;
  title: string;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  checksum_sha256: string;
  issued_on: string | null;
  expires_on: string | null;
  is_verified: boolean;
  created_at: string;
}

export interface EmploymentRecord {
  id: string;
  event_type: string;
  effective_date: string;
  previous_values: Record<string, unknown>;
  new_values: Record<string, unknown>;
  reason: string | null;
  notes: string | null;
  actor_user_id: string | null;
  created_at: string;
}

export interface EmployeeDetail {
  id: string;
  organization_id: string;
  user_id: string | null;
  employee_id_number: string;
  full_name: string;

  legal_entity_id: string | null;
  legal_entity_name: string | null;
  business_unit_id: string | null;
  business_unit_name: string | null;
  location_id: string | null;
  location_name: string | null;
  department_id: string | null;
  department_name: string | null;
  designation_id: string | null;
  designation_name: string | null;
  manager_employee_id: string | null;
  manager_name: string | null;
  direct_reports_count: number;

  employment_type: string;
  employment_status: string;
  work_mode: string;
  joining_date: string;
  probation_period_days: number;
  probation_end_date: string | null;
  confirmation_date: string | null;
  exit_date: string | null;
  notice_period_days: number;
  is_verified: boolean;
  verified_at: string | null;
  verification_notes: string | null;

  first_name: string;
  middle_name: string | null;
  last_name: string;
  preferred_name: string | null;
  gender: string | null;
  date_of_birth: string | null;
  marital_status: string | null;
  nationality: string | null;
  blood_group: string | null;

  work_email: string;
  personal_email: string | null;
  phone_primary: string | null;
  phone_secondary: string | null;
  current_address: Record<string, unknown>;
  permanent_address: Record<string, unknown>;
  emergency_contacts: Record<string, unknown>[];

  job_title: string | null;
  job_grade: string | null;
  cost_center: string | null;
  work_phone: string | null;

  compensation_authorized: boolean;
  salary_structure: Record<string, unknown> | null;
  bank_details: Record<string, unknown> | null;
  tax_info: Record<string, unknown> | null;
  statutory_info: Record<string, unknown> | null;

  documents: EmployeeDocument[];
  education_details: Record<string, unknown>[];
  experience_history: Record<string, unknown>[];
  skills_certifications: Record<string, unknown>[];
  performance_history: Record<string, unknown>[];
  attendance_summary: Record<string, unknown>;
  leave_summary: Record<string, unknown>;
  payroll_summary: Record<string, unknown>[];
  disciplinary_records: Record<string, unknown>[] | null;
  assets_assigned: Record<string, unknown>[];
  lifecycle_history: EmploymentRecord[];
}

export interface ExcelImportResult {
  imported_count: number;
  created_employee_ids: string[];
  errors: { row_number: number; work_email: string | null; message: string }[];
}

export interface DepartmentTreeNode {
  id: string;
  code: string;
  name: string;
  headcount: number;
  children: DepartmentTreeNode[];
}

export interface ReportingTreeNode {
  id: string;
  employee_id_number: string;
  full_name: string;
  designation: string | null;
  department: string | null;
  location: string | null;
  employment_status: string;
  children: ReportingTreeNode[];
}

export interface OrganizationHierarchy {
  organization_id: string;
  legal_entities: { id: string; code: string; name: string; country_code: string; currency_code: string }[];
  locations: { id: string; code: string; name: string; city: string | null; country_code: string; headcount: number }[];
  department_tree: DepartmentTreeNode[];
  reporting_tree: ReportingTreeNode[];
}
