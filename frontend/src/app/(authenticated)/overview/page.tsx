"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { OverviewView } from "@/modules/dashboard/overview-view";

export default function OverviewPage() {
  return (
    <RouteGuard requiredPermission="overview.dashboard:view">
      <OverviewView />
    </RouteGuard>
  );
}
