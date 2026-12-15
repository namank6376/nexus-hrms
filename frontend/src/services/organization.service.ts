import { apiRequest } from "@/services/api-client";
import type { MessageResponse, PaginatedResponse } from "@/types/api";
import type {
  BusinessUnit,
  Department,
  LegalEntity,
  Location,
  Organization,
  OrganizationSummary,
  SecurityPolicy,
} from "@/types/organization";
import type { OrganizationHierarchy } from "@/types/employee";

export const organizationService = {
  listOrganizations(page = 1, pageSize = 20, search = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    return apiRequest<PaginatedResponse<Organization>>(`/organizations?${q.toString()}`);
  },
  createOrganization(payload: {
    code: string;
    name: string;
    legal_name: string;
    industry?: string;
    country_code: string;
    default_currency: string;
    default_timezone: string;
  }) {
    return apiRequest<Organization>("/organizations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getOrganization(orgId: string) {
    return apiRequest<Organization>(`/organizations/${orgId}`);
  },
  updateOrganization(
    orgId: string,
    payload: Partial<Pick<Organization, "name" | "legal_name" | "industry" | "default_currency" | "default_timezone" | "status">> & {
      security_policy?: SecurityPolicy;
    }
  ) {
    return apiRequest<Organization>(`/organizations/${orgId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  getSummary(orgId: string) {
    return apiRequest<OrganizationSummary>(`/organizations/${orgId}/summary`);
  },
  getHierarchy(orgId: string) {
    return apiRequest<OrganizationHierarchy>(`/organizations/${orgId}/hierarchy`);
  },
  listLegalEntities(orgId: string, page = 1, pageSize = 50, search = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    return apiRequest<PaginatedResponse<LegalEntity>>(
      `/organizations/${orgId}/legal-entities?${q.toString()}`
    );
  },
  createLegalEntity(orgId: string, payload: Partial<LegalEntity>) {
    return apiRequest<LegalEntity>(`/organizations/${orgId}/legal-entities`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteLegalEntity(orgId: string, entityId: string) {
    return apiRequest<MessageResponse>(`/organizations/${orgId}/legal-entities/${entityId}`, {
      method: "DELETE",
    });
  },
  listBusinessUnits(orgId: string, page = 1, pageSize = 50, search = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    return apiRequest<PaginatedResponse<BusinessUnit>>(
      `/organizations/${orgId}/business-units?${q.toString()}`
    );
  },
  createBusinessUnit(orgId: string, payload: Partial<BusinessUnit>) {
    return apiRequest<BusinessUnit>(`/organizations/${orgId}/business-units`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteBusinessUnit(orgId: string, buId: string) {
    return apiRequest<MessageResponse>(`/organizations/${orgId}/business-units/${buId}`, {
      method: "DELETE",
    });
  },
  listLocations(orgId: string, page = 1, pageSize = 50, search = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    return apiRequest<PaginatedResponse<Location>>(
      `/organizations/${orgId}/locations?${q.toString()}`
    );
  },
  createLocation(orgId: string, payload: Partial<Location>) {
    return apiRequest<Location>(`/organizations/${orgId}/locations`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteLocation(orgId: string, locId: string) {
    return apiRequest<MessageResponse>(`/organizations/${orgId}/locations/${locId}`, {
      method: "DELETE",
    });
  },
  listDepartments(orgId: string, page = 1, pageSize = 50, search = "") {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (search) q.set("search", search);
    return apiRequest<PaginatedResponse<Department>>(
      `/organizations/${orgId}/departments?${q.toString()}`
    );
  },
  createDepartment(orgId: string, payload: Partial<Department>) {
    return apiRequest<Department>(`/organizations/${orgId}/departments`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteDepartment(orgId: string, deptId: string) {
    return apiRequest<MessageResponse>(`/organizations/${orgId}/departments/${deptId}`, {
      method: "DELETE",
    });
  },
};
