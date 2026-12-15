export interface AttendanceToday {
  status:
    | "location_unassigned"
    | "geofence_unconfigured"
    | "not_checked_in"
    | "checked_in"
    | "checked_out";
  work_date: string | null;
  location_name: string | null;
  geofence_radius_meters: number | null;
  check_in_at: string | null;
  check_in_distance_meters: number | null;
  check_out_at: string | null;
  check_out_distance_meters: number | null;
}

export interface AttendancePunchLocation {
  latitude: number;
  longitude: number;
  accuracy_meters: number;
}

export type AttendanceRequestType = "leave" | "regularization" | "reimbursement";
export type AttendanceRequestStatus = "pending" | "approved" | "rejected";
export type AttendanceEventCategory = "present" | "leave";

export interface AttendanceCalendarEvent {
  date: string;
  category: AttendanceEventCategory;
  employee_id: string;
  employee_name: string;
  details: string;
  status: string;
}

export interface AttendanceCalendar {
  year: number;
  month: number;
  events: AttendanceCalendarEvent[];
  available_categories: string[];
  unavailable_categories: string[];
}

export interface AttendanceCenterRequest {
  id: string;
  employee_id: string;
  employee_name: string;
  request_type: AttendanceRequestType;
  status: AttendanceRequestStatus;
  reason: string;
  leave_type: string | null;
  start_date: string | null;
  end_date: string | null;
  work_date: string | null;
  requested_check_in_at: string | null;
  requested_check_out_at: string | null;
  expense_date: string | null;
  expense_category: string | null;
  description: string | null;
  amount: string | number | null;
  currency: string | null;
  reviewed_at: string | null;
  review_note: string | null;
  created_at: string;
  can_approve: boolean;
  can_reject: boolean;
}

export interface AttendanceCenterRequestPayload {
  leave_type?: string;
  start_date?: string;
  end_date?: string;
  work_date?: string;
  requested_check_in_at?: string;
  requested_check_out_at?: string;
  expense_date?: string;
  expense_category?: string;
  description?: string;
  amount?: string;
  currency?: string;
  reason: string;
}
