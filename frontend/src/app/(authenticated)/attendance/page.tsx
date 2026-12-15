"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { AttendanceCenterView } from "@/modules/attendance/attendance-center-view";

export default function AttendancePage() {
  return (
    <RouteGuard requiredPermission="attendance.records:view">
      <AttendanceCenterView />
    </RouteGuard>
  );
}
