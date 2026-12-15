"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { OrganizationView } from "@/modules/organization/organization-view";

export default function OrganizationPage() {
  return (
    <RouteGuard requiredPermission="organization.structure:view">
      <OrganizationView />
    </RouteGuard>
  );
}
