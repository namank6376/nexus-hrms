import { apiRequest } from "@/services/api-client";
import type { MessageResponse, PaginatedResponse } from "@/types/api";
import type { LoginEvent } from "@/types/auth";
import type {
  AccountAccessRequest,
  AuditLogItem,
  OrgUser,
  PermissionItem,
  Role,
} from "@/types/rbac";

export const rbacService = {
  listPermissions() {
    return apiRequest<PermissionItem[]>("/rbac/permissions");
  },
  listRoles() {
    return apiRequest<Role[]>("/rbac/roles");
  },
  createRole(payload: {
    code: string;
    name: string;
    description?: string;
    parent_role_id?: string | null;
    clone_from_role_id?: string | null;
    permissions?: { permission_code: string; effect: "allow" | "deny"; scope_type: string }[];
  }) {
    return apiRequest<Role>("/rbac/roles", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateRole(
    roleId: string,
    payload: {
      name?: string;
      description?: string;
      permissions?: { permission_code: string; effect: "allow" | "deny"; scope_type: string }[];
    }
  ) {
    return apiRequest<Role>(`/rbac/roles/${roleId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  deleteRole(roleId: string) {
    return apiRequest<MessageResponse>(`/rbac/roles/${roleId}`, { method: "DELETE" });
  },
  listUsers(page = 1, pageSize = 20, search = "", status = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    if (status) q.set("status", status);
    return apiRequest<PaginatedResponse<OrgUser>>(`/users?${q.toString()}`);
  },
  listAccountAccessRequests(status = "pending") {
    const q = new URLSearchParams({ status });
    return apiRequest<AccountAccessRequest[]>(`/users/account-requests?${q.toString()}`);
  },
  provisionAccountAccessRequest(
    requestId: string,
    payload: { initial_password: string; employee_code?: string }
  ) {
    return apiRequest<OrgUser>(`/users/account-requests/${requestId}/provision`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  rejectAccountAccessRequest(requestId: string, review_note?: string) {
    return apiRequest<AccountAccessRequest>(`/users/account-requests/${requestId}/reject`, {
      method: "POST",
      body: JSON.stringify({ review_note }),
    });
  },
  createUser(payload: {
    email: string;
    employee_code?: string;
    phone_number?: string;
    first_name: string;
    last_name: string;
    password: string;
    must_change_password?: boolean;
    roles?: { role_id: string; scope_type: string; scope_id?: string | null }[];
  }) {
    return apiRequest<OrgUser>("/users", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  assignUserRoles(
    userId: string,
    assignments: { role_id: string; scope_type: string; scope_id?: string | null }[]
  ) {
    return apiRequest<OrgUser>(`/users/${userId}/roles`, {
      method: "POST",
      body: JSON.stringify({ assignments }),
    });
  },
  unlockUser(userId: string) {
    return apiRequest<OrgUser>(`/users/${userId}/unlock`, { method: "POST" });
  },
  forceLogoutUser(userId: string) {
    return apiRequest<MessageResponse>(`/users/${userId}/force-logout`, { method: "POST" });
  },
  adminResetPassword(userId: string) {
    return apiRequest<{ user_id: string; recovery_token: string; expires_at: string; message: string }>(
      `/users/${userId}/admin-reset-password`,
      { method: "POST" }
    );
  },
  listAuditLogs(page = 1, pageSize = 25, search = "", outcome = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    if (outcome) q.set("outcome", outcome);
    return apiRequest<PaginatedResponse<AuditLogItem>>(`/audit-logs?${q.toString()}`);
  },
  listOrgLoginEvents(page = 1, pageSize = 25, suspiciousOnly = false) {
    const q = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
      suspicious_only: String(suspiciousOnly),
    });
    return apiRequest<PaginatedResponse<LoginEvent>>(`/audit-logs/login-events?${q.toString()}`);
  },
};
