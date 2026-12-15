"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { EnterpriseShell } from "@/components/layout/enterprise-shell";
import { useAuth } from "@/contexts/auth-context";

export default function AuthenticatedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { context, loading } = useAuth();

  useEffect(() => {
    if (!loading && !context) {
      router.replace("/login");
    }
  }, [context, loading, router]);

  if (loading || !context) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <div className="space-y-2 text-center">
          <div className="h-8 w-8 mx-auto animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <div className="text-xs text-muted-foreground">Verifying session & RBAC context...</div>
        </div>
      </div>
    );
  }

  return <EnterpriseShell>{children}</EnterpriseShell>;
}
