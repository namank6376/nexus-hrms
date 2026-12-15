import { apiRequest, tokenStorage } from "@/services/api-client";
import type { MessageResponse, PaginatedResponse } from "@/types/api";
import type {
  Designation,
  EmployeeDetail,
  EmployeeDocument,
  EmployeeSummary,
  ExcelImportResult,
} from "@/types/employee";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const employeeService = {
  listDesignations() {
    return apiRequest<Designation[]>("/employees/designations");
  },
  createDesignation(payload: {
    code: string;
    name: string;
    grade_level?: string;
    band?: string;
    description?: string;
  }) {
    return apiRequest<Designation>("/employees/designations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listEmployees(params: {
    page?: number;
    page_size?: number;
    search?: string;
    department_id?: string;
    location_id?: string;
    employment_status?: string;
    employment_type?: string;
  }) {
    const q = new URLSearchParams();
    if (params.page) q.set("page", String(params.page));
    if (params.page_size) q.set("page_size", String(params.page_size));
    if (params.search) q.set("search", params.search);
    if (params.department_id) q.set("department_id", params.department_id);
    if (params.location_id) q.set("location_id", params.location_id);
    if (params.employment_status) q.set("employment_status", params.employment_status);
    if (params.employment_type) q.set("employment_type", params.employment_type);
    return apiRequest<PaginatedResponse<EmployeeSummary>>(`/employees?${q.toString()}`);
  },
  getEmployee(employeeId: string) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}`);
  },
  createEmployee(payload: Record<string, unknown>) {
    return apiRequest<EmployeeDetail>("/employees", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateEmployee(employeeId: string, payload: Record<string, unknown>) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  transferEmployee(
    employeeId: string,
    payload: {
      legal_entity_id?: string | null;
      business_unit_id?: string | null;
      location_id?: string | null;
      department_id?: string | null;
      effective_date?: string;
      reason: string;
    }
  ) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}/transfer`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  promoteEmployee(
    employeeId: string,
    payload: {
      designation_id?: string | null;
      job_title?: string;
      job_grade?: string;
      effective_date?: string;
      reason: string;
    }
  ) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}/promote`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  changeManager(
    employeeId: string,
    payload: { manager_employee_id?: string | null; effective_date?: string; reason: string }
  ) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}/manager`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  changeStatus(
    employeeId: string,
    payload: { employment_status: string; effective_date?: string; reason: string }
  ) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}/status`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  verifyEmployee(employeeId: string, payload: { is_verified: boolean; notes?: string }) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}/verify`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  offboardEmployee(
    employeeId: string,
    payload: {
      exit_type: string;
      exit_date: string;
      notice_period_days: number;
      suspend_login_immediately: boolean;
      reason: string;
    }
  ) {
    return apiRequest<EmployeeDetail>(`/employees/${employeeId}/offboard`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  bulkAction(payload: {
    employee_ids: string[];
    operation: string;
    department_id?: string;
    location_id?: string;
    employment_status?: string;
    manager_employee_id?: string;
    reason: string;
  }) {
    return apiRequest<MessageResponse>("/employees/bulk", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async downloadImportTemplate() {
    const res = await fetch(`${API_BASE}/employees/import-template`, {
      headers: {
        Authorization: `Bearer ${tokenStorage.getAccess() || ""}`,
        "X-Organization-ID": tokenStorage.getOrgId() || "",
      },
    });
    if (!res.ok) throw new Error("Failed to download template");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "nexus_employee_import_template.xlsx";
    a.click();
    URL.revokeObjectURL(url);
  },
  async importExcel(file: File): Promise<ExcelImportResult> {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${API_BASE}/employees/import`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${tokenStorage.getAccess() || ""}`,
        "X-Organization-ID": tokenStorage.getOrgId() || "",
      },
      body: fd,
    });
    if (!res.ok) throw new Error("Failed to import Excel file");
    return res.json();
  },
  async uploadDocument(
    employeeId: string,
    title: string,
    documentCategory: string,
    file: File
  ): Promise<EmployeeDocument> {
    const fd = new FormData();
    fd.append("title", title);
    fd.append("document_category", documentCategory);
    fd.append("file", file);
    const res = await fetch(`${API_BASE}/employees/${employeeId}/documents`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${tokenStorage.getAccess() || ""}`,
        "X-Organization-ID": tokenStorage.getOrgId() || "",
      },
      body: fd,
    });
    if (!res.ok) throw new Error("Document upload failed");
    return res.json();
  },
  async downloadDocument(employeeId: string, docId: string, fileName: string) {
    const res = await fetch(`${API_BASE}/employees/${employeeId}/documents/${docId}/download`, {
      headers: {
        Authorization: `Bearer ${tokenStorage.getAccess() || ""}`,
        "X-Organization-ID": tokenStorage.getOrgId() || "",
      },
    });
    if (!res.ok) throw new Error("Download failed");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fileName;
    a.click();
    URL.revokeObjectURL(url);
  },
};
