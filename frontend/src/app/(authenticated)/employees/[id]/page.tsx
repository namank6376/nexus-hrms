"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { EmployeeProfileView } from "@/modules/employees/employee-profile-view";

export default function EmployeeDetailPage({ params }: { params: { id: string } }) {
  return (
    <RouteGuard requiredPermission="employees.profile:view">
      <EmployeeProfileView employeeId={params.id} />
    </RouteGuard>
  );
}
