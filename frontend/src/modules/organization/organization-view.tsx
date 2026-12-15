"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ColumnDef } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, Building2, CheckCircle2, Plus, Trash2 } from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { useDebouncedValue } from "@/hooks/use-permission";
import { formatDateTime } from "@/lib/utils";
import { ApiClientError } from "@/services/api-client";
import { organizationService } from "@/services/organization.service";
import type { BusinessUnit, Department, LegalEntity, Location, Organization } from "@/types/organization";
import { DataTable } from "@/components/shared/data-table";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { HierarchyPanel } from "@/modules/organization/hierarchy-panel";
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

const orgSchema = z.object({
  code: z.string().min(2).max(40).regex(/^[A-Z0-9_-]+$/, "Uppercase letters, digits, _ or -"),
  name: z.string().min(2),
  legal_name: z.string().min(2),
  industry: z.string().optional(),
  country_code: z.string().min(2).max(8),
  default_currency: z.string().min(3).max(8),
  default_timezone: z.string().min(2),
});

const entitySchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  country_code: z.string().min(2).max(8),
  currency_code: z.string().min(3).max(8),
  registration_number: z.string().optional(),
  tax_id: z.string().optional(),
});

const locationSchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  location_type: z.enum(["hq", "branch", "office", "warehouse", "remote_hub"]),
  country_code: z.string().min(2).max(8),
  city: z.string().optional(),
  timezone: z.string().min(2),
  latitude: z.string().optional(),
  longitude: z.string().optional(),
  geofence_radius_meters: z.coerce.number().min(25).max(10000),
});

const deptSchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  cost_center: z.string().optional(),
  parent_department_id: z.string().optional(),
  location_id: z.string().optional(),
});

const buSchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  cost_center_code: z.string().optional(),
  description: z.string().optional(),
});

export function OrganizationView() {
  const { context, hasPermission, refreshContext } = useAuth();
  const orgId = context?.active_organization.id;

  const canCreateStructure = hasPermission("organization.structure:create");
  const canDeleteStructure = hasPermission("organization.structure:delete");
  const canCreateOrg = hasPermission("organization.orgs:create");

  const [entities, setEntities] = useState<LegalEntity[]>([]);
  const [locations, setLocations] = useState<Location[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [businessUnits, setBusinessUnits] = useState<BusinessUnit[]>([]);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);

  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [modalKind, setModalKind] = useState<"org" | "entity" | "location" | "bu" | "dept" | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<{ kind: "entity" | "location" | "bu" | "dept"; id: string; name: string } | null>(null);

  const orgForm = useForm<z.infer<typeof orgSchema>>({
    resolver: zodResolver(orgSchema),
    defaultValues: { country_code: "US", default_currency: "USD", default_timezone: "UTC" },
  });
  const entityForm = useForm<z.infer<typeof entitySchema>>({
    resolver: zodResolver(entitySchema),
    defaultValues: { country_code: "US", currency_code: "USD" },
  });
  const locForm = useForm<z.infer<typeof locationSchema>>({
    resolver: zodResolver(locationSchema),
    defaultValues: { location_type: "office", country_code: "US", timezone: "UTC", geofence_radius_meters: 200 },
  });
  const buForm = useForm<z.infer<typeof buSchema>>({ resolver: zodResolver(buSchema) });
  const deptForm = useForm<z.infer<typeof deptSchema>>({ resolver: zodResolver(deptSchema) });

  const loadAll = useCallback(async () => {
    if (!orgId) return;
    setLoading(true);
    try {
      const [leRes, locRes, buRes, deptRes] = await Promise.all([
        organizationService.listLegalEntities(orgId, 1, 50, debouncedSearch),
        organizationService.listLocations(orgId, 1, 50, debouncedSearch),
        organizationService.listBusinessUnits(orgId, 1, 50, debouncedSearch),
        organizationService.listDepartments(orgId, 1, 50, debouncedSearch),
      ]);
      setEntities(leRes.items);
      setLocations(locRes.items);
      setBusinessUnits(buRes.items);
      setDepartments(deptRes.items);
      if (hasPermission("organization.orgs:view")) {
        const orgRes = await organizationService.listOrganizations(1, 50, debouncedSearch);
        setOrgs(orgRes.items);
      }
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Failed to load data." });
    } finally {
      setLoading(false);
    }
  }, [orgId, debouncedSearch, hasPermission]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateOrg = async (v: z.infer<typeof orgSchema>) => {
    try {
      await organizationService.createOrganization(v);
      setModalKind(null);
      orgForm.reset();
      setFeedback({ type: "ok", text: `Organization ${v.name} created.` });
      await refreshContext();
      await loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Error creating organization." });
    }
  };

  const handleCreateEntity = async (v: z.infer<typeof entitySchema>) => {
    if (!orgId) return;
    try {
      await organizationService.createLegalEntity(orgId, v);
      setModalKind(null);
      entityForm.reset();
      setFeedback({ type: "ok", text: `Legal entity ${v.name} added.` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Error creating entity." });
    }
  };

  const handleCreateLocation = async (v: z.infer<typeof locationSchema>) => {
    if (!orgId) return;
    try {
      await organizationService.createLocation(orgId, {
        ...v,
        latitude: v.latitude ? Number(v.latitude) : null,
        longitude: v.longitude ? Number(v.longitude) : null,
      });
      setModalKind(null);
      locForm.reset();
      setFeedback({ type: "ok", text: `Location ${v.name} added.` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Error creating location." });
    }
  };

  const handleCreateBU = async (v: z.infer<typeof buSchema>) => {
    if (!orgId) return;
    try {
      await organizationService.createBusinessUnit(orgId, v);
      setModalKind(null);
      buForm.reset();
      setFeedback({ type: "ok", text: `Business unit ${v.name} added.` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Error creating business unit." });
    }
  };

  const handleCreateDept = async (v: z.infer<typeof deptSchema>) => {
    if (!orgId) return;
    try {
      await organizationService.createDepartment(orgId, {
        ...v,
        parent_department_id: v.parent_department_id || null,
        location_id: v.location_id || null,
      });
      setModalKind(null);
      deptForm.reset();
      setFeedback({ type: "ok", text: `Department ${v.name} added.` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Error creating department." });
    }
  };

  const handleArchiveConfirm = async () => {
    if (!orgId || !archiveTarget) return;
    try {
      if (archiveTarget.kind === "entity") await organizationService.deleteLegalEntity(orgId, archiveTarget.id);
      if (archiveTarget.kind === "location") await organizationService.deleteLocation(orgId, archiveTarget.id);
      if (archiveTarget.kind === "bu") await organizationService.deleteBusinessUnit(orgId, archiveTarget.id);
      if (archiveTarget.kind === "dept") await organizationService.deleteDepartment(orgId, archiveTarget.id);
      setFeedback({ type: "ok", text: `${archiveTarget.name} archived.` });
      setArchiveTarget(null);
      await loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Archive failed." });
    }
  };

  const entityColumns = useMemo<ColumnDef<LegalEntity, unknown>[]>(
    () => [
      { accessorKey: "code", header: "Code", cell: ({ row }) => <span className="font-mono text-xs font-semibold">{row.original.code}</span> },
      { accessorKey: "name", header: "Legal Entity Name" },
      { accessorKey: "country_code", header: "Country" },
      { accessorKey: "currency_code", header: "Currency" },
      { accessorKey: "tax_id", header: "Tax ID", cell: ({ row }) => row.original.tax_id || "—" },
      {
        accessorKey: "is_active",
        header: "Status",
        cell: ({ row }) => <Badge variant={row.original.is_active ? "success" : "secondary"}>{row.original.is_active ? "Active" : "Inactive"}</Badge>,
      },
      ...(canDeleteStructure
        ? [
            {
              id: "actions",
              header: "Actions",
              cell: ({ row }: { row: { original: LegalEntity } }) => (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setArchiveTarget({ kind: "entity", id: row.original.id, name: row.original.name })}
                >
                  <Trash2 className="h-3.5 w-3.5 text-destructive" />
                </Button>
              ),
            } as ColumnDef<LegalEntity, unknown>,
          ]
        : []),
    ],
    [canDeleteStructure]
  );

  const locationColumns = useMemo<ColumnDef<Location, unknown>[]>(
    () => [
      { accessorKey: "code", header: "Code", cell: ({ row }) => <span className="font-mono text-xs font-semibold">{row.original.code}</span> },
      { accessorKey: "name", header: "Branch / Office Name" },
      { accessorKey: "location_type", header: "Type", cell: ({ row }) => <Badge variant="secondary">{row.original.location_type.toUpperCase()}</Badge> },
      { accessorKey: "city", header: "City / Country", cell: ({ row }) => `${row.original.city || "—"}, ${row.original.country_code}` },
      { accessorKey: "timezone", header: "Timezone" },
      { accessorKey: "geofence_radius_meters", header: "Geofence", cell: ({ row }) => `${row.original.geofence_radius_meters} m` },
      ...(canDeleteStructure
        ? [
            {
              id: "actions",
              header: "Actions",
              cell: ({ row }: { row: { original: Location } }) => (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setArchiveTarget({ kind: "location", id: row.original.id, name: row.original.name })}
                >
                  <Trash2 className="h-3.5 w-3.5 text-destructive" />
                </Button>
              ),
            } as ColumnDef<Location, unknown>,
          ]
        : []),
    ],
    [canDeleteStructure]
  );

  const buColumns = useMemo<ColumnDef<BusinessUnit, unknown>[]>(
    () => [
      { accessorKey: "code", header: "Code", cell: ({ row }) => <span className="font-mono text-xs font-semibold">{row.original.code}</span> },
      { accessorKey: "name", header: "Business Unit" },
      { accessorKey: "cost_center_code", header: "Cost Center", cell: ({ row }) => row.original.cost_center_code || "—" },
      { accessorKey: "created_at", header: "Created", cell: ({ row }) => formatDateTime(row.original.created_at) },
      ...(canDeleteStructure
        ? [
            {
              id: "actions",
              header: "Actions",
              cell: ({ row }: { row: { original: BusinessUnit } }) => (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setArchiveTarget({ kind: "bu", id: row.original.id, name: row.original.name })}
                >
                  <Trash2 className="h-3.5 w-3.5 text-destructive" />
                </Button>
              ),
            } as ColumnDef<BusinessUnit, unknown>,
          ]
        : []),
    ],
    [canDeleteStructure]
  );

  const deptColumns = useMemo<ColumnDef<Department, unknown>[]>(
    () => [
      { accessorKey: "code", header: "Code", cell: ({ row }) => <span className="font-mono text-xs font-semibold">{row.original.code}</span> },
      { accessorKey: "name", header: "Department Name" },
      { accessorKey: "cost_center", header: "Cost Center", cell: ({ row }) => row.original.cost_center || "—" },
      {
        accessorKey: "parent_department_id",
        header: "Parent Dept",
        cell: ({ row }) =>
          departments.find((d) => d.id === row.original.parent_department_id)?.name || "Root",
      },
      {
        accessorKey: "location_id",
        header: "Primary Location",
        cell: ({ row }) => locations.find((l) => l.id === row.original.location_id)?.name || "—",
      },
      ...(canDeleteStructure
        ? [
            {
              id: "actions",
              header: "Actions",
              cell: ({ row }: { row: { original: Department } }) => (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setArchiveTarget({ kind: "dept", id: row.original.id, name: row.original.name })}
                >
                  <Trash2 className="h-3.5 w-3.5 text-destructive" />
                </Button>
              ),
            } as ColumnDef<Department, unknown>,
          ]
        : []),
    ],
    [canDeleteStructure, departments, locations]
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Organization & Locations</h1>
          <p className="text-sm text-muted-foreground">
            Multi-company structure for <strong>{context?.active_organization.name}</strong>.
          </p>
        </div>
        {canCreateOrg && (
          <Button type="button" size="sm" onClick={() => setModalKind("org")}>
            <Building2 className="h-4 w-4" />
            New Organization Tenant
          </Button>
        )}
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

      <Tabs defaultValue="entities">
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger value="entities">Legal Entities ({entities.length})</TabsTrigger>
          <TabsTrigger value="locations">Branches & Locations ({locations.length})</TabsTrigger>
          <TabsTrigger value="units">Business Units ({businessUnits.length})</TabsTrigger>
          <TabsTrigger value="departments">Departments ({departments.length})</TabsTrigger>
          <TabsTrigger value="hierarchy">Org Chart & Hierarchy</TabsTrigger>
          {orgs.length > 0 && <TabsTrigger value="tenants">Organizations ({orgs.length})</TabsTrigger>}
        </TabsList>

        <TabsContent value="entities">
          <Card>
            <CardHeader>
              <CardTitle>Legal Entities & Subsidiaries</CardTitle>
              <CardDescription>Jurisdictional corporate entities under {context?.active_organization.code}.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                data={entities}
                columns={entityColumns}
                loading={loading}
                searchValue={search}
                onSearchChange={setSearch}
                toolbarExtra={
                  canCreateStructure && (
                    <Button type="button" size="sm" onClick={() => setModalKind("entity")}>
                      <Plus className="h-4 w-4" /> Add Legal Entity
                    </Button>
                  )
                }
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="locations">
          <Card>
            <CardHeader>
              <CardTitle>Branches, Offices & Geofence Coordinates</CardTitle>
              <CardDescription>Physical hubs with timezone and geofence radius configuration.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                data={locations}
                columns={locationColumns}
                loading={loading}
                searchValue={search}
                onSearchChange={setSearch}
                toolbarExtra={
                  canCreateStructure && (
                    <Button type="button" size="sm" onClick={() => setModalKind("location")}>
                      <Plus className="h-4 w-4" /> Add Location
                    </Button>
                  )
                }
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="units">
          <Card>
            <CardHeader>
              <CardTitle>Business Units</CardTitle>
              <CardDescription>Operational divisions and cost centers.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                data={businessUnits}
                columns={buColumns}
                loading={loading}
                searchValue={search}
                onSearchChange={setSearch}
                toolbarExtra={
                  canCreateStructure && (
                    <Button type="button" size="sm" onClick={() => setModalKind("bu")}>
                      <Plus className="h-4 w-4" /> Add Business Unit
                    </Button>
                  )
                }
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="departments">
          <Card>
            <CardHeader>
              <CardTitle>Hierarchical Departments</CardTitle>
              <CardDescription>Department tree with cycle protection and location mapping.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                data={departments}
                columns={deptColumns}
                loading={loading}
                searchValue={search}
                onSearchChange={setSearch}
                toolbarExtra={
                  canCreateStructure && (
                    <Button type="button" size="sm" onClick={() => setModalKind("dept")}>
                      <Plus className="h-4 w-4" /> Add Department
                    </Button>
                  )
                }
              />
            </CardContent>
          </Card>
        </TabsContent>

        {orgId && (
          <TabsContent value="hierarchy">
            <HierarchyPanel orgId={orgId} />
          </TabsContent>
        )}

        {orgs.length > 0 && (
          <TabsContent value="tenants">
            <Card>
              <CardHeader>
                <CardTitle>Authorized Tenant Organizations</CardTitle>
                <CardDescription>Use the Organization selector in the top bar to switch context.</CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {orgs.map((o) => (
                  <div key={o.id} className="rounded-lg border p-4 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <div className="font-semibold text-sm">{o.name}</div>
                      <Badge>{o.code}</Badge>
                    </div>
                    <div className="text-xs text-muted-foreground">{o.legal_name}</div>
                    <div className="text-xs text-muted-foreground">
                      Country: {o.country_code} · Currency: {o.default_currency} · TZ: {o.default_timezone}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>

      {/* Modals */}
      <Dialog open={modalKind === "org"} onOpenChange={(o) => !o && setModalKind(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create Tenant Organization</DialogTitle>
            <DialogDescription>Provision an isolated MNC organization tenant.</DialogDescription>
          </DialogHeader>
          <form onSubmit={orgForm.handleSubmit(handleCreateOrg)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Code</Label><Input placeholder="ACME_EU" {...orgForm.register("code")} /></div>
              <div><Label>Country</Label><Input {...orgForm.register("country_code")} /></div>
            </div>
            <div><Label>Display Name</Label><Input {...orgForm.register("name")} /></div>
            <div><Label>Registered Legal Name</Label><Input {...orgForm.register("legal_name")} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Currency</Label><Input {...orgForm.register("default_currency")} /></div>
              <div><Label>Timezone</Label><Input {...orgForm.register("default_timezone")} /></div>
            </div>
            <Button type="submit" className="w-full">Create Organization</Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={modalKind === "entity"} onOpenChange={(o) => !o && setModalKind(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Legal Entity</DialogTitle>
            <DialogDescription>Register a subsidiary under {context?.active_organization.name}.</DialogDescription>
          </DialogHeader>
          <form onSubmit={entityForm.handleSubmit(handleCreateEntity)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Code</Label><Input placeholder="LE-DE" {...entityForm.register("code")} /></div>
              <div><Label>Country</Label><Input {...entityForm.register("country_code")} /></div>
            </div>
            <div><Label>Entity Name</Label><Input {...entityForm.register("name")} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Currency</Label><Input {...entityForm.register("currency_code")} /></div>
              <div><Label>Tax ID</Label><Input {...entityForm.register("tax_id")} /></div>
            </div>
            <Button type="submit" className="w-full">Save Legal Entity</Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={modalKind === "location"} onOpenChange={(o) => !o && setModalKind(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Office / Branch Location</DialogTitle>
            <DialogDescription>Includes timezone and geofence radius defaults.</DialogDescription>
          </DialogHeader>
          <form onSubmit={locForm.handleSubmit(handleCreateLocation)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Code</Label><Input placeholder="LOC-SFO" {...locForm.register("code")} /></div>
              <div>
                <Label>Type</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" {...locForm.register("location_type")}>
                  <option value="hq">HQ</option>
                  <option value="branch">Branch</option>
                  <option value="office">Office</option>
                  <option value="warehouse">Warehouse</option>
                  <option value="remote_hub">Remote Hub</option>
                </select>
              </div>
            </div>
            <div><Label>Location Name</Label><Input {...locForm.register("name")} /></div>
            <div className="grid grid-cols-3 gap-3">
              <div><Label>Country</Label><Input {...locForm.register("country_code")} /></div>
              <div><Label>City</Label><Input {...locForm.register("city")} /></div>
              <div><Label>Timezone</Label><Input {...locForm.register("timezone")} /></div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div><Label>Latitude</Label><Input placeholder="37.7749" {...locForm.register("latitude")} /></div>
              <div><Label>Longitude</Label><Input placeholder="-122.4194" {...locForm.register("longitude")} /></div>
              <div><Label>Radius (m)</Label><Input type="number" {...locForm.register("geofence_radius_meters")} /></div>
            </div>
            <Button type="submit" className="w-full">Save Location</Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={modalKind === "bu"} onOpenChange={(o) => !o && setModalKind(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Business Unit</DialogTitle>
          </DialogHeader>
          <form onSubmit={buForm.handleSubmit(handleCreateBU)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Code</Label><Input placeholder="BU-DATA" {...buForm.register("code")} /></div>
              <div><Label>Cost Center</Label><Input placeholder="CC-300" {...buForm.register("cost_center_code")} /></div>
            </div>
            <div><Label>Name</Label><Input {...buForm.register("name")} /></div>
            <div><Label>Description</Label><Input {...buForm.register("description")} /></div>
            <Button type="submit" className="w-full">Save Business Unit</Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={modalKind === "dept"} onOpenChange={(o) => !o && setModalKind(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Department</DialogTitle>
          </DialogHeader>
          <form onSubmit={deptForm.handleSubmit(handleCreateDept)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Code</Label><Input placeholder="DEPT-AI" {...deptForm.register("code")} /></div>
              <div><Label>Cost Center</Label><Input placeholder="CC-AI-01" {...deptForm.register("cost_center")} /></div>
            </div>
            <div><Label>Department Name</Label><Input {...deptForm.register("name")} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Parent Department</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" {...deptForm.register("parent_department_id")}>
                  <option value="">None (Root)</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <Label>Primary Location</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-sm" {...deptForm.register("location_id")}>
                  <option value="">Unspecified</option>
                  {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                </select>
              </div>
            </div>
            <Button type="submit" className="w-full">Save Department</Button>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={Boolean(archiveTarget)}
        onOpenChange={(o) => !o && setArchiveTarget(null)}
        title="Archive Organization Record"
        description={`Are you sure you want to archive "${archiveTarget?.name}"? Audit history will be preserved.`}
        confirmLabel="Archive"
        destructive
        onConfirm={handleArchiveConfirm}
      />
    </div>
  );
}
