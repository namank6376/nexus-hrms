import { apiRequest } from "@/services/api-client";
import type {
  AttendanceCalendar,
  AttendanceCenterRequest,
  AttendanceCenterRequestPayload,
  AttendancePunchLocation,
  AttendanceToday,
} from "@/types/attendance";

export const attendanceService = {
  getCalendar(year: number, month: number) {
    return apiRequest<AttendanceCalendar>(`/attendance/calendar?year=${year}&month=${month}`);
  },
  listRequests(status?: string) {
    const query = status ? `?status=${encodeURIComponent(status)}` : "";
    return apiRequest<AttendanceCenterRequest[]>(`/attendance/requests${query}`);
  },
  createLeaveRequest(payload: AttendanceCenterRequestPayload) {
    return apiRequest<AttendanceCenterRequest>("/attendance/requests/leave", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  createRegularizationRequest(payload: AttendanceCenterRequestPayload) {
    return apiRequest<AttendanceCenterRequest>("/attendance/requests/regularization", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  createReimbursementRequest(payload: AttendanceCenterRequestPayload) {
    return apiRequest<AttendanceCenterRequest>("/attendance/requests/reimbursement", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  decideRequest(id: string, decision: "approved" | "rejected", review_note?: string) {
    return apiRequest<AttendanceCenterRequest>(`/attendance/requests/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, review_note }),
    });
  },
  getMyToday() {
    return apiRequest<AttendanceToday>("/attendance/me/today");
  },
  checkIn(location: AttendancePunchLocation) {
    return apiRequest<AttendanceToday>("/attendance/me/check-in", {
      method: "POST",
      body: JSON.stringify(location),
    });
  },
  checkOut(location: AttendancePunchLocation) {
    return apiRequest<AttendanceToday>("/attendance/me/check-out", {
      method: "POST",
      body: JSON.stringify(location),
    });
  },
};
