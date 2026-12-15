import { apiRequest, tokenStorage } from "@/services/api-client";
import type { ExecutiveDashboard } from "@/types/dashboard";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface DashboardFilters {
  date_from?: string;
  date_to?: string;
  legal_entity_id?: string;
  location_id?: string;
  department_id?: string;
  employment_type?: string;
}

function buildFilterQuery(filters: DashboardFilters): string {
  const q = new URLSearchParams();
  if (filters.date_from) q.set("date_from", filters.date_from);
  if (filters.date_to) q.set("date_to", filters.date_to);
  if (filters.legal_entity_id) q.set("legal_entity_id", filters.legal_entity_id);
  if (filters.location_id) q.set("location_id", filters.location_id);
  if (filters.department_id) q.set("department_id", filters.department_id);
  if (filters.employment_type) q.set("employment_type", filters.employment_type);
  return q.toString();
}

export const dashboardService = {
  getExecutiveDashboard(filters: DashboardFilters = {}) {
    const qs = buildFilterQuery(filters);
    return apiRequest<ExecutiveDashboard>(`/dashboard/executive${qs ? `?${qs}` : ""}`);
  },
  async exportReport(fmt: "csv" | "xlsx" | "pdf", filters: DashboardFilters = {}) {
    const q = new URLSearchParams(buildFilterQuery(filters));
    q.set("fmt", fmt);
    const res = await fetch(`${API_BASE}/dashboard/export?${q.toString()}`, {
      headers: {
        Authorization: `Bearer ${tokenStorage.getAccess() || ""}`,
        "X-Organization-ID": tokenStorage.getOrgId() || "",
      },
    });
    if (!res.ok) throw new Error("Failed to export report");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nexus_executive_dashboard.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  },
};
