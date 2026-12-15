"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { WorkspaceView } from "@/modules/workspace/workspace-view";

export default function MyWorkspacePage() {
  return (
    <RouteGuard requiredPermission="workspace.self:view">
      <WorkspaceView />
    </RouteGuard>
  );
}
