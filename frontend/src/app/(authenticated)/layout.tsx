"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { EnterpriseShell } from "@/components/layout/enterprise-shell";
import { PageLoader } from "@/components/shared/page-loader";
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
    return <PageLoader label="Verifying session and access..." fullScreen />;
  }

  return <EnterpriseShell>{children}</EnterpriseShell>;
}
