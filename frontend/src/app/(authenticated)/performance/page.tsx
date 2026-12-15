"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { PerformanceView } from "@/modules/performance/performance-view";

export default function PerformancePage() {
  return (
    <RouteGuard requiredPermission="performance.reviews:view">
      <PerformanceView />
    </RouteGuard>
  );
}
