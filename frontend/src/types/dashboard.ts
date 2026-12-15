export interface DistributionItem {
  label: string;
  key: string | null;
  count: number;
}

export interface UpcomingEventItem {
  employee_id: string;
  employee_id_number: string;
  full_name: string;
  department_name: string | null;
  location_name: string | null;
  event_date: string;
  days_until: number;
  years_completed: number | null;
}

export interface WorkforceKPIs {
  total_workforce: number;
  active_employees: number;
  inactive_employees: number;
  new_joiners: number;
  probation_employees: number;
  notice_period_employees: number;
  employees_working_remotely: number;
  verified_employees: number;
  attrition_rate_percent: number;
  employees_on_leave: number;
  employees_present_today: number;
  employees_absent_today: number;
  employees_not_checked_in_today: number;
  late_arrivals: number;
  early_departures: number;
  employees_on_overtime: number;
  pending_attendance_approvals: number;
  pending_leave_approvals: number;
  pending_expense_claims: number;
}

export interface ExecutiveDashboard {
  organization_id: string;
  organization_name: string;
  authorized_widgets: string[];
  filters_applied: Record<string, string | null>;
  kpis: WorkforceKPIs | null;
  department_distribution: DistributionItem[];
  location_distribution: DistributionItem[];
  employment_type_distribution: DistributionItem[];
  diversity_analytics: DistributionItem[];
  diversity_suppressed_reason: string | null;
  upcoming_birthdays: UpcomingEventItem[];
  upcoming_anniversaries: UpcomingEventItem[];
  hiring_trend: DistributionItem[];
  operational_modules_status: Record<string, string>;
}
