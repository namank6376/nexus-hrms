"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { authService } from "@/services/auth.service";
import { tokenStorage } from "@/services/api-client";
import { clearUserAccent, setUserAccent } from "@/contexts/theme-context";
import type { AuthContext as AuthContextPayload, AuthResponse } from "@/types/auth";

interface AuthState {
  context: AuthContextPayload | null;
  loading: boolean;
  error: string | null;
  refreshContext: () => Promise<void>;
  applyAuthResponse: (res: AuthResponse) => void;
  switchOrganization: (orgId: string) => Promise<void>;
  logout: () => Promise<void>;
  hasPermission: (code: string) => boolean;
  hasModule: (moduleCode: string) => boolean;
}

const AuthReactContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [context, setContext] = useState<AuthContextPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refreshContext = useCallback(async () => {
    const token = tokenStorage.getAccess();
    if (!token) {
      setContext(null);
      setLoading(false);
      return;
    }
    try {
      const ctx = await authService.getContext();
      setContext(ctx);
      tokenStorage.setOrgId(ctx.active_organization.id);
      setError(null);
    } catch {
      tokenStorage.clear();
      setContext(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshContext();
  }, [refreshContext]);

  useEffect(() => {
    setUserAccent(context?.roles || context?.role_names || []);
  }, [context]);

  const applyAuthResponse = useCallback((res: AuthResponse) => {
    if (res.status === "authenticated" && res.access_token && res.refresh_token && res.context) {
      tokenStorage.setTokens(
        res.access_token,
        res.refresh_token,
        res.context.active_organization.id
      );
      setContext(res.context);
      setError(null);
    }
  }, []);

  const switchOrganization = useCallback(
    async (orgId: string) => {
      tokenStorage.setOrgId(orgId);
      setLoading(true);
      await refreshContext();
    },
    [refreshContext]
  );

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } catch {
      // Clear local session regardless
    } finally {
      tokenStorage.clear();
      setContext(null);
      clearUserAccent();
      router.replace("/login");
    }
  }, [router]);

  const hasPermission = useCallback(
    (code: string) => {
      if (!context) return false;
      return Boolean(context.permissions[code]);
    },
    [context]
  );

  const hasModule = useCallback(
    (moduleCode: string) => {
      if (!context) return false;
      return context.allowed_modules.some((m) => m.code === moduleCode);
    },
    [context]
  );

  return (
    <AuthReactContext.Provider
      value={{
        context,
        loading,
        error,
        refreshContext,
        applyAuthResponse,
        switchOrganization,
        logout,
        hasPermission,
        hasModule,
      }}
    >
      {children}
    </AuthReactContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthReactContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
