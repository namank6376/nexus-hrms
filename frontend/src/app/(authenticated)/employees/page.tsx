"use client";

import React, { Suspense } from "react";
import { RouteGuard } from "@/components/layout/route-guard";
import { EmployeesListView } from "@/modules/employees/employees-list-view";

export default function EmployeesPage() {
  return (
    <RouteGuard requiredPermission="employees.profile:view">
      <Suspense fallback={<div className="text-xs text-muted-foreground">Loading employee directory...</div>}>
        <EmployeesListView />
      </Suspense>
    </RouteGuard>
  );
}
