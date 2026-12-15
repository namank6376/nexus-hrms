import type { ApiErrorEnvelope } from "@/types/api";
import type { AuthResponse } from "@/types/auth";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

const ACCESS_KEY = "nexus_access_token";
const REFRESH_KEY = "nexus_refresh_token";
const ORG_KEY = "nexus_active_org_id";

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const tokenStorage = {
  getAccess(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(ACCESS_KEY);
  },
  getRefresh(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(REFRESH_KEY);
  },
  getOrgId(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(ORG_KEY);
  },
  setTokens(accessToken: string, refreshToken: string, orgId?: string | null) {
    if (typeof window === "undefined") return;
    localStorage.setItem(ACCESS_KEY, accessToken);
    localStorage.setItem(REFRESH_KEY, refreshToken);
    if (orgId) localStorage.setItem(ORG_KEY, orgId);
  },
  setOrgId(orgId: string) {
    if (typeof window === "undefined") return;
    localStorage.setItem(ORG_KEY, orgId);
  },
  clear() {
    if (typeof window === "undefined") return;
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(ORG_KEY);
  },
};

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  const refreshToken = tokenStorage.getRefresh();
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          tokenStorage.clear();
          return null;
        }
        const data: AuthResponse = await res.json();
        if (data.access_token && data.refresh_token) {
          tokenStorage.setTokens(
            data.access_token,
            data.refresh_token,
            data.context?.active_organization?.id
          );
          return data.access_token;
        }
        tokenStorage.clear();
        return null;
      } catch {
        tokenStorage.clear();
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean; retryOn401?: boolean } = {}
): Promise<T> {
  const { skipAuth = false, retryOn401 = true, headers, ...rest } = options;
  const reqHeaders = new Headers(headers);
  if (!reqHeaders.has("Content-Type") && rest.body) {
    reqHeaders.set("Content-Type", "application/json");
  }

  if (!skipAuth) {
    const token = tokenStorage.getAccess();
    if (token) reqHeaders.set("Authorization", `Bearer ${token}`);
    const orgId = tokenStorage.getOrgId();
    if (orgId && !reqHeaders.has("X-Organization-ID")) {
      reqHeaders.set("X-Organization-ID", orgId);
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: reqHeaders,
  });

  if (res.status === 401 && !skipAuth && retryOn401) {
    const newAccess = await attemptTokenRefresh();
    if (newAccess) {
      reqHeaders.set("Authorization", `Bearer ${newAccess}`);
      const retryRes = await fetch(`${API_BASE}${path}`, {
        ...rest,
        headers: reqHeaders,
      });
      if (retryRes.ok) {
        return retryRes.status === 204 ? (undefined as T) : ((await retryRes.json()) as T);
      }
      const errData = (await retryRes.json().catch(() => null)) as ApiErrorEnvelope | null;
      throw new ApiClientError(
        retryRes.status,
        errData?.error?.code || "API_ERROR",
        errData?.error?.message || retryRes.statusText,
        errData?.error?.details
      );
    }
  }

  if (!res.ok) {
    const errData = (await res.json().catch(() => null)) as ApiErrorEnvelope | null;
    throw new ApiClientError(
      res.status,
      errData?.error?.code || "API_ERROR",
      errData?.error?.message || res.statusText || "Unexpected server error",
      errData?.error?.details
    );
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}
