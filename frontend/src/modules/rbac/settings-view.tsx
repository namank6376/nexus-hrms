"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ColumnDef } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  AlertCircle,
  CheckCircle2,
  KeyRound,
  LockOpen,
  LogOut,
  Plus,
  Shield,
  Trash2,
  UserPlus,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { useDebouncedValue } from "@/hooks/use-permission";
import { formatDateTime } from "@/lib/utils";
import { ApiClientError } from "@/services/api-client";
import { organizationService } from "@/services/organization.service";
import { rbacService } from "@/services/rbac.service";
import type { LoginEvent } from "@/types/auth";
import type {
  AccountAccessRequest,
  AuditLogItem,
  OrgUser,
  PermissionItem,
  Role,
} from "@/types/rbac";
import { DataTable } from "@/components/shared/data-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, Label } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const createUserSchema = z.object({
  email: z.string().email(),
  employee_code: z.string().optional(),
  first_name: z.string().min(1),
  last_name: z.string().min(1),
  password: z.string().min(10, "Minimum 10 chars with upper, lower, digit, symbol"),
  role_id: z.string().min(1),
  scope_type: z.enum(["all", "organization", "legal_entity", "location", "department", "direct_reports", "self"]),
});

const createRoleSchema = z.object({
  code: z.string().min(2).regex(/^[a-z0-9_]+$/, "Lowercase snake_case only"),
  name: z.string().min(2),
  description: z.string().optional(),
  clone_from_role_id: z.string().optional(),
});

export function SettingsView() {
  const { context, hasPermission, refreshContext } = useAuth();
  const orgId = context?.active_organization.id;

  const canManageRbac = hasPermission("settings.rbac:edit") || hasPermission("settings.rbac:create");
  const canAssignRoles = hasPermission("settings.rbac:assign");
  const canViewUsers = hasPermission("settings.users:view");
  const canCreateUsers = hasPermission("settings.users:create");
  const canReviewAccountRequests = canViewUsers && canCreateUsers;
  const canManageUsers = hasPermission("settings.users:manage");
  const canViewAudit = hasPermission("settings.audit:view");
  const canEditOrgPolicy = hasPermission("organization.orgs:edit");

  const [roles, setRoles] = useState<Role[]>([]);
  const [permissions, setPermissions] = useState<PermissionItem[]>([]);
  const [users, setUsers] = useState<OrgUser[]>([]);
  const [accountRequests, setAccountRequests] = useState<AccountAccessRequest[]>([]);
  const [accountRequestsError, setAccountRequestsError] = useState<string | null>(null);
  const [accountRequestsLoading, setAccountRequestsLoading] = useState(false);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loginEvents, setLoginEvents] = useState<LoginEvent[]>([]);
  const [selectedRole, setSelectedRole] = useState<Role | null>(null);
  const [userSearch, setUserSearch] = useState("");
  const debouncedUserSearch = useDebouncedValue(userSearch, 250);
  const [auditSearch, setAuditSearch] = useState("");
  const debouncedAuditSearch = useDebouncedValue(auditSearch, 250);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const [newRoleOpen, setNewRoleOpen] = useState(false);
  const [newUserOpen, setNewUserOpen] = useState(false);
  const [assignModalUser, setAssignModalUser] = useState<OrgUser | null>(null);
  const [assignRoleId, setAssignRoleId] = useState("");
  const [assignScope, setAssignScope] = useState("organization");
  const [recoveryPreview, setRecoveryPreview] = useState<{ email: string; token: string } | null>(null);
  const [provisionRequest, setProvisionRequest] = useState<AccountAccessRequest | null>(null);
  const [provisionPassword, setProvisionPassword] = useState("");
  const [provisionEmployeeCode, setProvisionEmployeeCode] = useState("");
  const [requestActionLoading, setRequestActionLoading] = useState<string | null>(null);

  // Org security policy form state
  const [maxAttempts, setMaxAttempts] = useState(5);
  const [lockoutMinutes, setLockoutMinutes] = useState(15);
  const [expiryDays, setExpiryDays] = useState(90);
  const [historyCount, setHistoryCount] = useState(5);

  const userForm = useForm<z.infer<typeof createUserSchema>>({
    resolver: zodResolver(createUserSchema),
    defaultValues: { scope_type: "self" },
  });

  const roleForm = useForm<z.infer<typeof createRoleSchema>>({
    resolver: zodResolver(createRoleSchema),
  });

  const loadData = useCallback(async () => {
    try {
      const [rolesList, permList] = await Promise.all([
        rbacService.listRoles(),
        rbacService.listPermissions(),
      ]);
      setRoles(rolesList);
      setPermissions(permList);
      setSelectedRole((prev) => rolesList.find((r) => r.id === prev?.id) || rolesList[0] || null);

      if (canViewUsers) {
        const uRes = await rbacService.listUsers(1, 50, debouncedUserSearch);
        setUsers(uRes.items);
      }
      if (canReviewAccountRequests) {
        setAccountRequestsLoading(true);
        setAccountRequestsError(null);
        try {
          setAccountRequests(await rbacService.listAccountAccessRequests());
        } catch (err) {
          setAccountRequestsError(
            err instanceof ApiClientError ? err.message : "Could not load account requests."
          );
        } finally {
          setAccountRequestsLoading(false);
        }
      }
      if (canViewAudit) {
        const [aRes, lRes] = await Promise.all([
          rbacService.listAuditLogs(1, 30, debouncedAuditSearch),
          rbacService.listOrgLoginEvents(1, 25, false),
        ]);
        setAuditLogs(aRes.items);
        setLoginEvents(lRes.items);
      }
      if (orgId && hasPermission("organization.structure:view")) {
        const org = await organizationService.getOrganization(orgId);
        const sp = org.security_policy;
        setMaxAttempts(sp.max_failed_attempts ?? 5);
        setLockoutMinutes(sp.lockout_minutes ?? 15);
        setExpiryDays(sp.password_expiry_days ?? 90);
        setHistoryCount(sp.password_history_count ?? 5);
      }
    } catch {
      // Errors surfaced per action
    }
  }, [
    canViewUsers,
    canReviewAccountRequests,
    canViewAudit,
    debouncedUserSearch,
    debouncedAuditSearch,
    orgId,
    hasPermission,
  ]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleTogglePermissionOnRole = async (permCode: string, nextMode: "allow" | "deny" | "off") => {
    if (!selectedRole) return;
    setFeedback(null);
    const filtered = selectedRole.permissions.filter((p) => p.permission_code !== permCode);
    const updatedGrants = [
      ...filtered.map((p) => ({
        permission_code: p.permission_code,
        effect: p.effect,
        scope_type: p.scope_type,
      })),
      ...(nextMode === "off"
        ? []
        : [{ permission_code: permCode, effect: nextMode, scope_type: "organization" }]),
    ];

    try {
      const updated = await rbacService.updateRole(selectedRole.id, { permissions: updatedGrants });
      setSelectedRole(updated);
      setRoles((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setFeedback({ type: "ok", text: `Updated ${permCode} -> ${nextMode.toUpperCase()} on ${updated.name}.` });
      await refreshContext();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Permission update denied." });
    }
  };

  const handleProvisionAccountRequest = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!provisionRequest) return;
    setFeedback(null);
    setRequestActionLoading(provisionRequest.id);
    try {
      await rbacService.provisionAccountAccessRequest(provisionRequest.id, {
        initial_password: provisionPassword,
        employee_code: provisionEmployeeCode.trim() || undefined,
      });
      setProvisionRequest(null);
      setProvisionPassword("");
      setProvisionEmployeeCode("");
      setFeedback({
        type: "ok",
        text: `Provisioned ${provisionRequest.email}. Share the temporary password with them securely.`,
      });
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to provision this request.",
      });
    } finally {
      setRequestActionLoading(null);
    }
  };

  const handleRejectAccountRequest = async (accountRequest: AccountAccessRequest) => {
    if (!window.confirm(`Decline the access request for ${accountRequest.email}?`)) return;
    setFeedback(null);
    setRequestActionLoading(accountRequest.id);
    try {
      await rbacService.rejectAccountAccessRequest(accountRequest.id, "Declined by HR.");
      setFeedback({ type: "ok", text: `Declined the request for ${accountRequest.email}.` });
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to decline this request.",
      });
    } finally {
      setRequestActionLoading(null);
    }
  };

  const handleCreateRole = async (v: z.infer<typeof createRoleSchema>) => {
    setFeedback(null);
    try {
      const created = await rbacService.createRole({
        code: v.code,
        name: v.name,
        description: v.description,
        clone_from_role_id: v.clone_from_role_id || null,
      });
      setNewRoleOpen(false);
      roleForm.reset();
      setSelectedRole(created);
      setFeedback({ type: "ok", text: `Custom role ${created.name} created.` });
      await loadData();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Failed to create role." });
    }
  };

  const handleDeleteRole = async (role: Role) => {
    try {
      await rbacService.deleteRole(role.id);
      setFeedback({ type: "ok", text: `Custom role ${role.name} archived.` });
      await loadData();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Cannot delete role." });
    }
  };

  const handleCreateUser = async (v: z.infer<typeof createUserSchema>) => {
    setFeedback(null);
    try {
      await rbacService.createUser({
        email: v.email,
        employee_code: v.employee_code || undefined,
        first_name: v.first_name,
        last_name: v.last_name,
        password: v.password,
        must_change_password: false,
        roles: [{ role_id: v.role_id, scope_type: v.scope_type }],
      });
      setNewUserOpen(false);
      userForm.reset();
      setFeedback({ type: "ok", text: `Provisioned account for ${v.email}.` });
      await loadData();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Failed to create user." });
    }
  };

  const handleAssignUserRole = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignModalUser || !assignRoleId) return;
    try {
      await rbacService.assignUserRoles(assignModalUser.id, [
        { role_id: assignRoleId, scope_type: assignScope },
      ]);
      setAssignModalUser(null);
      setFeedback({ type: "ok", text: `Role assignment updated for ${assignModalUser.display_name}.` });
      await loadData();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Role assignment failed." });
    }
  };

  const handleSavePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!orgId) return;
    try {
      await organizationService.updateOrganization(orgId, {
        security_policy: {
          max_failed_attempts: maxAttempts,
          lockout_minutes: lockoutMinutes,
          password_expiry_days: expiryDays,
          password_history_count: historyCount,
          session_ttl_minutes: 480,
          mfa_required_roles: ["super_admin", "organization_admin", "payroll_admin"],
          allowed_auth_methods: ["password_email", "password_employee_id", "phone_otp"],
        },
      });
      setFeedback({ type: "ok", text: "Organization security policy updated and audited." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Policy update failed." });
    }
  };

  const permissionsByModule = useMemo(() => {
    const groups: Record<string, PermissionItem[]> = {};
    for (const p of permissions) {
      if (!groups[p.module]) groups[p.module] = [];
      groups[p.module].push(p);
    }
    return groups;
  }, [permissions]);

  const userColumns = useMemo<ColumnDef<OrgUser, unknown>[]>(
    () => [
      {
        accessorKey: "display_name",
        header: "User",
        cell: ({ row }) => (
          <div>
            <div className="font-medium text-sm">{row.original.display_name}</div>
            <div className="text-xs text-muted-foreground">
              {row.original.email} · {row.original.employee_code || "No Emp ID"}
            </div>
          </div>
        ),
      },
      {
        id: "roles",
        header: "Assigned Roles",
        cell: ({ row }) => (
          <div className="flex flex-wrap gap-1">
            {row.original.roles.map((r) => (
              <Badge key={r.id} variant="secondary">
                {r.role_name} ({r.scope_type})
              </Badge>
            ))}
          </div>
        ),
      },
      {
        accessorKey: "mfa_enabled",
        header: "2FA",
        cell: ({ row }) => (
          <Badge variant={row.original.mfa_enabled ? "success" : "outline"}>
            {row.original.mfa_enabled ? "Enabled" : "Off"}
          </Badge>
        ),
      },
      {
        accessorKey: "status",
        header: "Status",
        cell: ({ row }) => (
          <Badge variant={row.original.status === "active" && !row.original.locked_until ? "success" : "destructive"}>
            {row.original.locked_until ? "Locked" : row.original.status}
          </Badge>
        ),
      },
      {
        id: "actions",
        header: "Controls",
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            {canAssignRoles && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  setAssignModalUser(row.original);
                  setAssignRoleId(row.original.roles[0]?.role_id || roles[0]?.id || "");
                  setAssignScope(row.original.roles[0]?.scope_type || "organization");
                }}
              >
                <Shield className="h-3.5 w-3.5" />
                Role
              </Button>
            )}
            {canManageUsers && (
              <>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  title="Unlock account"
                  onClick={async () => {
                    await rbacService.unlockUser(row.original.id);
                    setFeedback({ type: "ok", text: `Unlocked ${row.original.email}.` });
                    loadData();
                  }}
                >
                  <LockOpen className="h-3.5 w-3.5" />
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  title="Force logout all active sessions"
                  onClick={async () => {
                    const res = await rbacService.forceLogoutUser(row.original.id);
                    setFeedback({ type: "ok", text: res.message });
                  }}
                >
                  <LogOut className="h-3.5 w-3.5" />
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  title="Issue Admin Recovery Token"
                  onClick={async () => {
                    const res = await rbacService.adminResetPassword(row.original.id);
                    setRecoveryPreview({ email: row.original.email, token: res.recovery_token });
                  }}
                >
                  <KeyRound className="h-3.5 w-3.5" />
                </Button>
              </>
            )}
          </div>
        ),
      },
    ],
    [canAssignRoles, canManageUsers, roles, loadData]
  );

  const auditColumns = useMemo<ColumnDef<AuditLogItem, unknown>[]>(
    () => [
      { accessorKey: "event_type", header: "Event", cell: ({ row }) => <span className="font-mono text-xs font-semibold">{row.original.event_type}</span> },
      { accessorKey: "actor_email", header: "Actor", cell: ({ row }) => row.original.actor_email || "system" },
      { accessorKey: "module", header: "Module" },
      { accessorKey: "resource_type", header: "Resource" },
      {
        accessorKey: "outcome",
        header: "Outcome",
        cell: ({ row }) => (
          <Badge variant={row.original.outcome === "denied" ? "destructive" : "success"}>
            {row.original.outcome}
          </Badge>
        ),
      },
      { accessorKey: "ip_address", header: "IP", cell: ({ row }) => row.original.ip_address || "—" },
      { accessorKey: "created_at", header: "Timestamp", cell: ({ row }) => formatDateTime(row.original.created_at) },
    ],
    []
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Security, RBAC & Administration</h1>
        <p className="text-sm text-muted-foreground">
          Granular roles, explicit-deny permissions, user lifecycle security, and immutable audit trails.
        </p>
      </div>

      {feedback && (
        <div
          className={`flex items-center gap-2 rounded-md border p-3 text-xs ${
            feedback.type === "ok"
              ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-300"
              : "border-destructive/40 bg-destructive/10 text-destructive"
          }`}
        >
          {feedback.type === "ok" ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
          <span>{feedback.text}</span>
        </div>
      )}

      {recoveryPreview && (
        <div className="rounded-md border border-amber-300 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs space-y-1">
          <div className="font-semibold">Admin Recovery Token for {recoveryPreview.email}</div>
          <div className="font-mono break-all">{recoveryPreview.token}</div>
        </div>
      )}

      <Tabs defaultValue="roles">
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger value="roles">Roles & Permission Matrix ({roles.length})</TabsTrigger>
          {canViewUsers && <TabsTrigger value="users">Users & Access ({users.length})</TabsTrigger>}
          {canReviewAccountRequests && (
            <TabsTrigger value="account-requests">
              Access Requests ({accountRequests.length})
            </TabsTrigger>
          )}
          {canEditOrgPolicy && <TabsTrigger value="policies">Security Policies</TabsTrigger>}
          {canViewAudit && <TabsTrigger value="audit">Audit & Login Events</TabsTrigger>}
        </TabsList>

        <TabsContent value="roles">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <Card className="lg:col-span-4">
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle>Enterprise Roles</CardTitle>
                  <CardDescription>15 built-in roles + custom templates</CardDescription>
                </div>
                {hasPermission("settings.rbac:create") && (
                  <Button type="button" size="sm" onClick={() => setNewRoleOpen(true)}>
                    <Plus className="h-3.5 w-3.5" /> New
                  </Button>
                )}
              </CardHeader>
              <CardContent className="space-y-1.5 max-h-[540px] overflow-y-auto">
                {roles.map((r) => (
                  <div
                    key={r.id}
                    onClick={() => setSelectedRole(r)}
                    className={`cursor-pointer rounded-md border p-3 transition-colors ${
                      selectedRole?.id === r.id ? "border-primary bg-primary/5" : "hover:bg-muted/50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-sm">{r.name}</span>
                      <div className="flex items-center gap-1">
                        <Badge variant={r.is_system ? "secondary" : "default"}>
                          {r.is_system ? "System" : "Custom"}
                        </Badge>
                        {!r.is_system && hasPermission("settings.rbac:delete") && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleDeleteRole(r);
                            }}
                            className="text-destructive hover:opacity-80 p-1"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="text-[11px] text-muted-foreground mt-1">
                      {r.code} · {r.permissions.length} direct grants
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card className="lg:col-span-8">
              <CardHeader>
                <CardTitle>{selectedRole?.name || "Select a role"}</CardTitle>
                <CardDescription>
                  {selectedRole?.description || "Inspect and configure Allow / Explicit Deny rules."}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 max-h-[540px] overflow-y-auto">
                {selectedRole &&
                  Object.entries(permissionsByModule).map(([mod, perms]) => (
                    <div key={mod} className="rounded-md border p-3 space-y-2">
                      <div className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Module: {mod}
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {perms.map((p) => {
                          const existing = selectedRole.permissions.find(
                            (rp) => rp.permission_code === p.code
                          );
                          const currentState = existing ? existing.effect : "off";
                          return (
                            <div
                              key={p.code}
                              className="flex items-center justify-between gap-2 rounded bg-muted/40 px-2.5 py-2 text-xs"
                            >
                              <div className="min-w-0">
                                <div className="font-mono font-medium truncate">{p.code}</div>
                                <div className="text-[11px] text-muted-foreground truncate">
                                  {p.description}
                                </div>
                              </div>
                              {canManageRbac && (!selectedRole.is_system || context?.is_super_admin) ? (
                                <select
                                  value={currentState}
                                  onChange={(e) =>
                                    handleTogglePermissionOnRole(
                                      p.code,
                                      e.target.value as "allow" | "deny" | "off"
                                    )
                                  }
                                  className="rounded border bg-card px-1.5 py-1 text-[11px]"
                                >
                                  <option value="off">Unset</option>
                                  <option value="allow">Allow</option>
                                  <option value="deny">Deny</option>
                                </select>
                              ) : (
                                <Badge
                                  variant={
                                    currentState === "allow"
                                      ? "success"
                                      : currentState === "deny"
                                      ? "destructive"
                                      : "outline"
                                  }
                                >
                                  {currentState}
                                </Badge>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ))}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {canViewUsers && (
          <TabsContent value="users">
            <Card>
              <CardHeader>
                <CardTitle>Organization Users & Access Controls</CardTitle>
                <CardDescription>
                  Provision accounts, assign scoped roles, unlock lockouts, and trigger force-logout.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <DataTable
                  data={users}
                  columns={userColumns}
                  searchValue={userSearch}
                  onSearchChange={setUserSearch}
                  toolbarExtra={
                    canCreateUsers && (
                      <Button type="button" size="sm" onClick={() => setNewUserOpen(true)}>
                        <UserPlus className="h-4 w-4" /> Provision User
                      </Button>
                    )
                  }
                />
              </CardContent>
            </Card>
          </TabsContent>
        )}

        {canReviewAccountRequests && (
          <TabsContent value="account-requests">
            <Card>
              <CardHeader>
                <CardTitle>Employee account access requests</CardTitle>
                <CardDescription>
                  Review pending requests, create an employee login, and give the temporary password
                  directly to the employee. Temporary passwords must be changed at first sign-in.
                  Add the person to the employee directory using the same email to enable workforce
                  records such as attendance and tasks.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {accountRequestsError && (
                  <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                    {accountRequestsError}
                  </p>
                )}
                {accountRequestsLoading ? (
                  <div
                    className="h-20 animate-pulse rounded-lg bg-muted/50"
                    aria-label="Loading account requests"
                  />
                ) : accountRequests.length === 0 ? (
                  <p className="rounded-lg border border-dashed p-6 text-center text-sm text-muted-foreground">
                    No pending account requests.
                  </p>
                ) : (
                  accountRequests.map((accountRequest) => (
                    <div
                      key={accountRequest.id}
                      className="flex flex-col gap-4 rounded-lg border p-4 sm:flex-row sm:items-start sm:justify-between"
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="font-medium">
                          {accountRequest.first_name} {accountRequest.last_name}
                        </div>
                        <div className="break-all text-xs text-muted-foreground">
                          {accountRequest.email}
                          {accountRequest.phone_number && ` · ${accountRequest.phone_number}`}
                        </div>
                        <div className="text-[11px] text-muted-foreground">
                          Submitted {formatDateTime(accountRequest.created_at)}
                        </div>
                        {accountRequest.message && (
                          <p className="pt-1 text-xs">{accountRequest.message}</p>
                        )}
                      </div>
                      <div className="flex shrink-0 gap-2">
                        <Button
                          type="button"
                          size="sm"
                          disabled={requestActionLoading === accountRequest.id}
                          onClick={() => {
                            setProvisionRequest(accountRequest);
                            setProvisionPassword("");
                            setProvisionEmployeeCode("");
                          }}
                        >
                          <UserPlus className="h-3.5 w-3.5" /> Provision
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={requestActionLoading === accountRequest.id}
                          onClick={() => handleRejectAccountRequest(accountRequest)}
                        >
                          Decline
                        </Button>
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </TabsContent>
        )}

        {canEditOrgPolicy && (
          <TabsContent value="policies">
            <Card className="max-w-xl">
              <CardHeader>
                <CardTitle>Organization Security Policy</CardTitle>
                <CardDescription>
                  Enforced dynamically during authentication and password rotation for{" "}
                  {context?.active_organization.name}.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleSavePolicy} className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-1">
                      <Label>Max Failed Logins Before Lockout</Label>
                      <Input
                        type="number"
                        min={3}
                        max={20}
                        value={maxAttempts}
                        onChange={(e) => setMaxAttempts(Number(e.target.value))}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label>Lockout Duration (Minutes)</Label>
                      <Input
                        type="number"
                        min={1}
                        max={1440}
                        value={lockoutMinutes}
                        onChange={(e) => setLockoutMinutes(Number(e.target.value))}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label>Password Expiration (Days)</Label>
                      <Input
                        type="number"
                        min={15}
                        max={365}
                        value={expiryDays}
                        onChange={(e) => setExpiryDays(Number(e.target.value))}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label>Password History Count</Label>
                      <Input
                        type="number"
                        min={1}
                        max={24}
                        value={historyCount}
                        onChange={(e) => setHistoryCount(Number(e.target.value))}
                      />
                    </div>
                  </div>
                  <Button type="submit">Save Security Policy</Button>
                </form>
              </CardContent>
            </Card>
          </TabsContent>
        )}

        {canViewAudit && (
          <TabsContent value="audit" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Immutable Security Audit Logs</CardTitle>
                <CardDescription>
                  Tracks authentication events, role/permission mutations, access denials, and org changes.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <DataTable
                  data={auditLogs}
                  columns={auditColumns}
                  searchValue={auditSearch}
                  onSearchChange={setAuditSearch}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Organization Login Events</CardTitle>
                <CardDescription>Recent login attempts and anomaly flags across the tenant.</CardDescription>
              </CardHeader>
              <CardContent className="divide-y text-xs">
                {loginEvents.map((ev) => (
                  <div key={ev.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-medium">{ev.identifier_attempted}</span>{" "}
                      <span className="text-muted-foreground">
                        via {ev.auth_method} · IP {ev.ip_address || "unknown"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      {ev.is_suspicious && <Badge variant="warning">Suspicious</Badge>}
                      <Badge variant={ev.outcome === "success" ? "success" : "destructive"}>
                        {ev.outcome}
                      </Badge>
                      <span className="text-muted-foreground">{formatDateTime(ev.created_at)}</span>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>

      {/* Create Role Dialog */}
      <Dialog open={newRoleOpen} onOpenChange={setNewRoleOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create Custom Role</DialogTitle>
            <DialogDescription>Optionally clone permissions from an enterprise template.</DialogDescription>
          </DialogHeader>
          <form onSubmit={roleForm.handleSubmit(handleCreateRole)} className="space-y-3">
            <div><Label>Role Code (snake_case)</Label><Input placeholder="regional_payroll_auditor" {...roleForm.register("code")} /></div>
            <div><Label>Role Name</Label><Input placeholder="Regional Payroll Auditor" {...roleForm.register("name")} /></div>
            <div><Label>Description</Label><Input {...roleForm.register("description")} /></div>
            <div>
              <Label>Clone From Template</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" {...roleForm.register("clone_from_role_id")}>
                <option value="">Start empty</option>
                {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
            </div>
            <Button type="submit" className="w-full">Create Custom Role</Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={Boolean(provisionRequest)}
        onOpenChange={(open) => {
          if (!open) {
            setProvisionRequest(null);
            setProvisionPassword("");
            setProvisionEmployeeCode("");
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Provision account</DialogTitle>
            <DialogDescription>
              {provisionRequest?.email} will receive the employee role and must change this
              temporary password at first sign-in.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleProvisionAccountRequest} className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="request-employee-code">Employee code (optional)</Label>
              <Input
                id="request-employee-code"
                value={provisionEmployeeCode}
                onChange={(event) => setProvisionEmployeeCode(event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="request-initial-password">Temporary password</Label>
              <Input
                id="request-initial-password"
                type="password"
                minLength={10}
                autoComplete="new-password"
                value={provisionPassword}
                onChange={(event) => setProvisionPassword(event.target.value)}
                required
              />
            </div>
            <Button
              type="submit"
              className="w-full"
              disabled={
                !provisionRequest ||
                provisionPassword.length < 10 ||
                requestActionLoading === provisionRequest?.id
              }
            >
              {requestActionLoading === provisionRequest?.id
                ? "Provisioning account..."
                : "Create employee account"}
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Create User Dialog */}
      <Dialog open={newUserOpen} onOpenChange={setNewUserOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Provision User Account</DialogTitle>
          </DialogHeader>
          <form onSubmit={userForm.handleSubmit(handleCreateUser)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>First Name</Label><Input {...userForm.register("first_name")} /></div>
              <div><Label>Last Name</Label><Input {...userForm.register("last_name")} /></div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Corporate Email</Label><Input type="email" {...userForm.register("email")} /></div>
              <div><Label>Employee Code</Label><Input placeholder="NX-0500" {...userForm.register("employee_code")} /></div>
            </div>
            <div><Label>Initial Password</Label><Input type="password" {...userForm.register("password")} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Initial Role</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" {...userForm.register("role_id")}>
                  <option value="">Select role...</option>
                  {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                </select>
              </div>
              <div>
                <Label>Scope</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" {...userForm.register("scope_type")}>
                  <option value="organization">Organization</option>
                  <option value="location">Location</option>
                  <option value="department">Department</option>
                  <option value="direct_reports">Direct Reports</option>
                  <option value="self">Self Only</option>
                </select>
              </div>
            </div>
            <Button type="submit" className="w-full">Create User</Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Assign Role Dialog */}
      <Dialog open={Boolean(assignModalUser)} onOpenChange={(o) => !o && setAssignModalUser(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Assign Role & ABAC Scope</DialogTitle>
            <DialogDescription>{assignModalUser?.display_name} ({assignModalUser?.email})</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleAssignUserRole} className="space-y-3">
            <div>
              <Label>Role</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" value={assignRoleId} onChange={(e) => setAssignRoleId(e.target.value)}>
                {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
            </div>
            <div>
              <Label>ABAC Scope</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" value={assignScope} onChange={(e) => setAssignScope(e.target.value)}>
                <option value="organization">Organization</option>
                <option value="legal_entity">Legal Entity</option>
                <option value="location">Location</option>
                <option value="department">Department</option>
                <option value="direct_reports">Direct Reports</option>
                <option value="self">Self</option>
              </select>
            </div>
            <Button type="submit" className="w-full">Save Role Assignment</Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
