import { apiRequest } from "@/services/api-client";
import type { MessageResponse } from "@/types/api";
import type {
  AuthContext,
  AuthResponse,
  LoginEvent,
  UserSession,
} from "@/types/auth";

export const authService = {
  login(payload: {
    identifier: string;
    password: string;
    auth_mode?: string;
    organization_code?: string;
  }) {
    return apiRequest<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuth: true,
    });
  },
  requestAccountAccess(payload: {
    organization_code: string;
    email: string;
    first_name: string;
    last_name: string;
    phone_number?: string;
    message?: string;
  }) {
    return apiRequest<MessageResponse>("/auth/account-requests", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuth: true,
    });
  },
  requestOtp(phone_number: string) {
    return apiRequest<{ message: string; expires_in_seconds: number; dev_otp_preview?: string }>(
      "/auth/otp/request",
      {
        method: "POST",
        body: JSON.stringify({ phone_number, purpose: "login" }),
        skipAuth: true,
      }
    );
  },
  verifyOtp(phone_number: string, otp_code: string) {
    return apiRequest<AuthResponse>("/auth/otp/verify", {
      method: "POST",
      body: JSON.stringify({ phone_number, otp_code }),
      skipAuth: true,
    });
  },
  verifyMfa(mfa_challenge_token: string, code: string) {
    return apiRequest<AuthResponse>("/auth/mfa/verify", {
      method: "POST",
      body: JSON.stringify({ mfa_challenge_token, code }),
      skipAuth: true,
    });
  },
  logout() {
    return apiRequest<MessageResponse>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({}),
      retryOn401: false,
    });
  },
  getContext() {
    return apiRequest<AuthContext>("/auth/context");
  },
  changePassword(current_password: string, new_password: string) {
    return apiRequest<MessageResponse>("/auth/password/change", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    });
  },
  requestPasswordReset(email: string) {
    return apiRequest<{ message: string; dev_reset_token_preview?: string }>(
      "/auth/password/reset-request",
      {
        method: "POST",
        body: JSON.stringify({ email }),
        skipAuth: true,
      }
    );
  },
  confirmPasswordReset(token: string, new_password: string) {
    return apiRequest<MessageResponse>("/auth/password/reset-confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
      skipAuth: true,
    });
  },
  setupMfa() {
    return apiRequest<{ secret: string; provisioning_uri: string; issuer: string }>(
      "/auth/mfa/setup",
      { method: "POST" }
    );
  },
  enableMfa(totp_code: string) {
    return apiRequest<{ enabled: boolean; backup_codes: string[] }>("/auth/mfa/enable", {
      method: "POST",
      body: JSON.stringify({ totp_code }),
    });
  },
  disableMfa(password: string, totp_code: string) {
    return apiRequest<MessageResponse>("/auth/mfa/disable", {
      method: "POST",
      body: JSON.stringify({ password, totp_code }),
    });
  },
  getSsoProviders(orgCode = "NEXUS_GLOBAL") {
    return apiRequest<{
      organization_code: string;
      organization_name: string;
      oidc: { enabled: boolean; provider_name: string };
      saml: { enabled: boolean; provider_name: string };
    }>(`/auth/sso/providers?organization_code=${encodeURIComponent(orgCode)}`, {
      skipAuth: true,
    });
  },
  listSessions() {
    return apiRequest<UserSession[]>("/sessions");
  },
  revokeSession(sessionId: string) {
    return apiRequest<UserSession>(`/sessions/${sessionId}`, { method: "DELETE" });
  },
  revokeOtherSessions() {
    return apiRequest<MessageResponse>("/sessions/revoke-others", { method: "POST" });
  },
  listMyLoginHistory() {
    return apiRequest<LoginEvent[]>("/sessions/login-history");
  },
};
