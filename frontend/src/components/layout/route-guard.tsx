"use client";

import React from "react";
import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function RouteGuard({
  requiredPermission,
  children,
}: {
  requiredPermission: string;
  children: React.ReactNode;
}) {
  const { context, loading, hasPermission } = useAuth();

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-56 animate-pulse rounded bg-muted" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="h-32 animate-pulse rounded-lg bg-muted" />
          <div className="h-32 animate-pulse rounded-lg bg-muted" />
          <div className="h-32 animate-pulse rounded-lg bg-muted" />
        </div>
      </div>
    );
  }

  if (!context || !hasPermission(requiredPermission)) {
    return (
      <Card className="max-w-lg mx-auto mt-12 border-destructive/40">
        <CardHeader>
          <div className="flex items-center gap-2 text-destructive">
            <ShieldAlert className="h-5 w-5" />
            <CardTitle>403 — Access Restricted</CardTitle>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Your current role assignment does not grant{" "}
            <code className="rounded bg-muted px-1.5 py-0.5 text-xs font-mono">
              {requiredPermission}
            </code>{" "}
            within <strong>{context?.active_organization.name || "this organization"}</strong>.
          </p>
          <Button asChild variant="outline" size="sm">
            <Link href="/overview">Return to Overview</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  return <>{children}</>;
}
