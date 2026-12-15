"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { TaskManagementView } from "@/modules/tasks/task-management-view";

export default function TasksPage() {
  return (
    <RouteGuard requiredPermission="tasks.items:view">
      <TaskManagementView />
    </RouteGuard>
  );
}
