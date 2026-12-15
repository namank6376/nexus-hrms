"use client";

import { RouteGuard } from "@/components/layout/route-guard";
import { SettingsView } from "@/modules/rbac/settings-view";

export default function SettingsPage() {
  return (
    <RouteGuard requiredPermission="settings.rbac:view">
      <SettingsView />
    </RouteGuard>
  );
}
