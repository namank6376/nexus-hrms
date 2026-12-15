"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ColumnDef } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  AlertCircle,
  Award,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Plus,
  Upload,
  Users,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { useDebouncedValue } from "@/hooks/use-permission";
import { ApiClientError } from "@/services/api-client";
import { employeeService } from "@/services/employee.service";
import { organizationService } from "@/services/organization.service";
import type { Designation, EmployeeSummary, ExcelImportResult } from "@/types/employee";
import type { BusinessUnit, Department, LegalEntity, Location } from "@/types/organization";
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

const addEmployeeSchema = z.object({
  employee_id_number: z.string().optional(),
  work_email: z.string().email(),
  first_name: z.string().min(1),
  last_name: z.string().min(1),
  phone_primary: z.string().optional(),
  gender: z.string().optional(),
  legal_entity_id: z.string().optional(),
  business_unit_id: z.string().optional(),
  location_id: z.string().optional(),
  department_id: z.string().optional(),
  designation_id: z.string().optional(),
  manager_employee_id: z.string().optional(),
  employment_type: z.enum(["full_time", "part_time", "contract", "intern", "consultant"]),
  employment_status: z.enum([
    "onboarding",
    "probation",
    "active",
    "notice_period",
    "suspended",
    "resigned",
    "terminated",
    "retired",
  ]),
  work_mode: z.enum(["onsite", "hybrid", "remote"]),
  joining_date: z.string().min(10),
  job_title: z.string().optional(),
  annual_ctc: z.string().optional(),
  currency: z.string().optional(),
  create_user_account: z.boolean().default(true),
});

const designationSchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  grade_level: z.string().optional(),
  band: z.string().optional(),
});

export function EmployeesListView() {
  const searchParams = useSearchParams();
  const { context, hasPermission } = useAuth();
  const orgId = context?.active_organization.id;

  const canCreate = hasPermission("employees.profile:create");
  const canEdit = hasPermission("employees.profile:edit");
  const canImport = hasPermission("employees.profile:import");

  const [employees, setEmployees] = useState<EmployeeSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);
  const [deptFilter, setDeptFilter] = useState(searchParams.get("department_id") || "");
  const [locFilter, setLocFilter] = useState(searchParams.get("location_id") || "");
  const [statusFilter, setStatusFilter] = useState(searchParams.get("employment_status") || "");
  const [typeFilter, setTypeFilter] = useState(searchParams.get("employment_type") || "");

  const [entities, setEntities] = useState<LegalEntity[]>([]);
  const [units, setUnits] = useState<BusinessUnit[]>([]);
  const [locations, setLocations] = useState<Location[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [designations, setDesignations] = useState<Designation[]>([]);

  const [selectedIds, setSelectedIds] = useState<Record<string, boolean>>({});
  const [bulkOp, setBulkOp] = useState("transfer_department");
  const [bulkTargetId, setBulkTargetId] = useState("");
  const [bulkStatus, setBulkStatus] = useState("active");
  const [bulkReason, setBulkReason] = useState("Bulk organization update");

  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [desigOpen, setDesigOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ExcelImportResult | null>(null);

  const empForm = useForm<z.infer<typeof addEmployeeSchema>>({
    resolver: zodResolver(addEmployeeSchema),
    defaultValues: {
      employment_type: "full_time",
      employment_status: "active",
      work_mode: "onsite",
      joining_date: new Date().toISOString().slice(0, 10),
      currency: "USD",
      create_user_account: true,
    },
  });

  const desigForm = useForm<z.infer<typeof designationSchema>>({
    resolver: zodResolver(designationSchema),
  });

  const loadMetadata = useCallback(async () => {
    if (!orgId) return;
    try {
      const [desList] = await Promise.all([employeeService.listDesignations()]);
      setDesignations(desList);
      if (hasPermission("organization.structure:view")) {
        const [leRes, buRes, locRes, deptRes] = await Promise.all([
          organizationService.listLegalEntities(orgId, 1, 100),
          organizationService.listBusinessUnits(orgId, 1, 100),
          organizationService.listLocations(orgId, 1, 100),
          organizationService.listDepartments(orgId, 1, 100),
        ]);
        setEntities(leRes.items);
        setUnits(buRes.items);
        setLocations(locRes.items);
        setDepartments(deptRes.items);
      }
    } catch {
      // Non-privileged roles gracefully skip org structure lists
    }
  }, [orgId, hasPermission]);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    try {
      const res = await employeeService.listEmployees({
        page,
        page_size: 20,
        search: debouncedSearch || undefined,
        department_id: deptFilter || undefined,
        location_id: locFilter || undefined,
        employment_status: statusFilter || undefined,
        employment_type: typeFilter || undefined,
      });
      setEmployees(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Unable to load employee directory.",
      });
    } finally {
      setLoading(false);
    }
  }, [page, debouncedSearch, deptFilter, locFilter, statusFilter, typeFilter]);

  useEffect(() => {
    loadMetadata();
  }, [loadMetadata]);

  useEffect(() => {
    loadEmployees();
  }, [loadEmployees]);

  const activeSelectedIds = useMemo(
    () => Object.keys(selectedIds).filter((id) => selectedIds[id]),
    [selectedIds]
  );

  const handleAddEmployee = async (v: z.infer<typeof addEmployeeSchema>) => {
    setFeedback(null);
    try {
      const created = await employeeService.createEmployee({
        employee_id_number: v.employee_id_number?.trim() || undefined,
        work_email: v.work_email,
        first_name: v.first_name,
        last_name: v.last_name,
        phone_primary: v.phone_primary || undefined,
        gender: v.gender || undefined,
        legal_entity_id: v.legal_entity_id || undefined,
        business_unit_id: v.business_unit_id || undefined,
        location_id: v.location_id || undefined,
        department_id: v.department_id || undefined,
        designation_id: v.designation_id || undefined,
        manager_employee_id: v.manager_employee_id || undefined,
        employment_type: v.employment_type,
        employment_status: v.employment_status,
        work_mode: v.work_mode,
        joining_date: v.joining_date,
        job_title: v.job_title || undefined,
        salary_structure: v.annual_ctc
          ? { currency: v.currency || "USD", annual_ctc: Number(v.annual_ctc) }
          : undefined,
        create_user_account: v.create_user_account,
      });
      setAddOpen(false);
      empForm.reset();
      setFeedback({
        type: "ok",
        text: `Employee ${created.full_name} (${created.employee_id_number}) created.`,
      });
      await loadEmployees();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to add employee.",
      });
    }
  };

  const handleCreateDesignation = async (v: z.infer<typeof designationSchema>) => {
    try {
      await employeeService.createDesignation(v);
      desigForm.reset();
      setFeedback({ type: "ok", text: `Designation ${v.name} added.` });
      await loadMetadata();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to create designation.",
      });
    }
  };

  const handleBulkSubmit = async () => {
    if (activeSelectedIds.length === 0) return;
    setFeedback(null);
    try {
      const res = await employeeService.bulkAction({
        employee_ids: activeSelectedIds,
        operation: bulkOp,
        department_id: bulkOp === "transfer_department" ? bulkTargetId : undefined,
        location_id: bulkOp === "transfer_location" ? bulkTargetId : undefined,
        manager_employee_id: bulkOp === "change_manager" ? bulkTargetId : undefined,
        employment_status: bulkOp === "change_status" ? bulkStatus : undefined,
        reason: bulkReason,
      });
      setSelectedIds({});
      setFeedback({ type: "ok", text: res.message });
      await loadEmployees();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Bulk operation failed.",
      });
    }
  };

  const handleImportSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) return;
    setFeedback(null);
    try {
      const res = await employeeService.importExcel(importFile);
      setImportResult(res);
      if (res.imported_count > 0) {
        await loadEmployees();
      }
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Import failed.",
      });
    }
  };

  const columns = useMemo<ColumnDef<EmployeeSummary, unknown>[]>(
    () => [
      ...(canEdit
        ? [
            {
              id: "select",
              header: "Sel",
              cell: ({ row }: { row: { original: EmployeeSummary } }) => (
                <input
                  type="checkbox"
                  checked={Boolean(selectedIds[row.original.id])}
                  onChange={(e) =>
                    setSelectedIds((prev) => ({ ...prev, [row.original.id]: e.target.checked }))
                  }
                />
              ),
            } as ColumnDef<EmployeeSummary, unknown>,
          ]
        : []),
      {
        accessorKey: "employee_id_number",
        header: "Emp ID",
        cell: ({ row }) => (
          <Link
            href={`/employees/${row.original.id}`}
            className="font-mono text-xs font-semibold text-primary hover:underline"
          >
            {row.original.employee_id_number}
          </Link>
        ),
      },
      {
        accessorKey: "full_name",
        header: "Employee",
        cell: ({ row }) => (
          <div>
            <Link
              href={`/employees/${row.original.id}`}
              className="font-medium text-sm hover:underline"
            >
              {row.original.full_name}
            </Link>
            <div className="text-xs text-muted-foreground">{row.original.work_email}</div>
          </div>
        ),
      },
      {
        accessorKey: "designation_name",
        header: "Designation & Dept",
        cell: ({ row }) => (
          <div className="text-xs">
            <div className="font-medium">{row.original.designation_name || "—"}</div>
            <div className="text-muted-foreground">{row.original.department_name || "Unassigned"}</div>
          </div>
        ),
      },
      {
        accessorKey: "location_name",
        header: "Location / Mode",
        cell: ({ row }) => (
          <div className="text-xs">
            <div>{row.original.location_name || "—"}</div>
            <div className="text-muted-foreground capitalize">{row.original.work_mode}</div>
          </div>
        ),
      },
      {
        accessorKey: "manager_name",
        header: "Reporting Manager",
        cell: ({ row }) => <span className="text-xs">{row.original.manager_name || "—"}</span>,
      },
      {
        accessorKey: "employment_status",
        header: "Status",
        cell: ({ row }) => {
          const st = row.original.employment_status;
          const variant =
            st === "active"
              ? "success"
              : st === "probation" || st === "notice_period"
              ? "warning"
              : "destructive";
          return (
            <div className="flex items-center gap-1.5">
              <Badge variant={variant}>{st.replace("_", " ")}</Badge>
              {row.original.is_verified && <Badge variant="outline">Verified</Badge>}
            </div>
          );
        },
      },
      {
        id: "actions",
        header: "Profile",
        cell: ({ row }) => (
          <Button asChild size="sm" variant="outline">
            <Link href={`/employees/${row.original.id}`}>Open 27-Section Profile</Link>
          </Button>
        ),
      },
    ],
    [canEdit, selectedIds]
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-2">
            <Users className="h-6 w-6 text-primary" />
            Employee Management
          </h1>
          <p className="text-sm text-muted-foreground">
            Enterprise directory, 27-section employee profiles, lifecycle operations, and bulk Excel onboarding.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canCreate && (
            <>
              <Button type="button" variant="outline" size="sm" onClick={() => setDesigOpen(true)}>
                <Award className="h-4 w-4" /> Designations
              </Button>
              <Button type="button" size="sm" onClick={() => setAddOpen(true)}>
                <Plus className="h-4 w-4" /> Add Employee
              </Button>
            </>
          )}
          {canImport && (
            <Button type="button" variant="outline" size="sm" onClick={() => setImportOpen(true)}>
              <FileSpreadsheet className="h-4 w-4" /> Import Excel
            </Button>
          )}
        </div>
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

      {/* Dynamic Filters */}
      <Card>
        <CardContent className="pt-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <Label>Department</Label>
              <select
                value={deptFilter}
                onChange={(e) => {
                  setDeptFilter(e.target.value);
                  setPage(1);
                }}
                className="mt-1 flex h-9 w-full rounded-md border bg-card px-3 text-xs"
              >
                <option value="">All Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <Label>Location / Branch</Label>
              <select
                value={locFilter}
                onChange={(e) => {
                  setLocFilter(e.target.value);
                  setPage(1);
                }}
                className="mt-1 flex h-9 w-full rounded-md border bg-card px-3 text-xs"
              >
                <option value="">All Locations</option>
                {locations.map((l) => (
                  <option key={l.id} value={l.id}>{l.name}</option>
                ))}
              </select>
            </div>
            <div>
              <Label>Employment Status</Label>
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="mt-1 flex h-9 w-full rounded-md border bg-card px-3 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="active">Active</option>
                <option value="probation">Probation</option>
                <option value="onboarding">Onboarding</option>
                <option value="notice_period">Notice Period</option>
                <option value="resigned">Resigned</option>
                <option value="terminated">Terminated</option>
              </select>
            </div>
            <div>
              <Label>Employment Type</Label>
              <select
                value={typeFilter}
                onChange={(e) => {
                  setTypeFilter(e.target.value);
                  setPage(1);
                }}
                className="mt-1 flex h-9 w-full rounded-md border bg-card px-3 text-xs"
              >
                <option value="">All Types</option>
                <option value="full_time">Full Time</option>
                <option value="part_time">Part Time</option>
                <option value="contract">Contract</option>
                <option value="intern">Intern</option>
                <option value="consultant">Consultant</option>
              </select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Bulk Operations Bar */}
      {canEdit && activeSelectedIds.length > 0 && (
        <Card className="border-primary/40 bg-primary/5">
          <CardContent className="pt-4 flex flex-wrap items-end gap-3">
            <div className="text-xs font-semibold">
              {activeSelectedIds.length} employee(s) selected
            </div>
            <div>
              <Label>Operation</Label>
              <select
                value={bulkOp}
                onChange={(e) => {
                  setBulkOp(e.target.value);
                  setBulkTargetId("");
                }}
                className="mt-1 flex h-8 rounded-md border bg-card px-2.5 text-xs"
              >
                <option value="transfer_department">Transfer Department</option>
                <option value="transfer_location">Transfer Location</option>
                <option value="change_manager">Change Reporting Manager</option>
                <option value="change_status">Change Employment Status</option>
              </select>
            </div>

            {bulkOp === "transfer_department" && (
              <select
                value={bulkTargetId}
                onChange={(e) => setBulkTargetId(e.target.value)}
                className="flex h-8 rounded-md border bg-card px-2.5 text-xs"
              >
                <option value="">Select department...</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            )}
            {bulkOp === "transfer_location" && (
              <select
                value={bulkTargetId}
                onChange={(e) => setBulkTargetId(e.target.value)}
                className="flex h-8 rounded-md border bg-card px-2.5 text-xs"
              >
                <option value="">Select location...</option>
                {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
            )}
            {bulkOp === "change_manager" && (
              <select
                value={bulkTargetId}
                onChange={(e) => setBulkTargetId(e.target.value)}
                className="flex h-8 rounded-md border bg-card px-2.5 text-xs"
              >
                <option value="">Select manager...</option>
                {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_id_number})</option>)}
              </select>
            )}
            {bulkOp === "change_status" && (
              <select
                value={bulkStatus}
                onChange={(e) => setBulkStatus(e.target.value)}
                className="flex h-8 rounded-md border bg-card px-2.5 text-xs"
              >
                <option value="active">Active</option>
                <option value="probation">Probation</option>
                <option value="notice_period">Notice Period</option>
                <option value="suspended">Suspended</option>
              </select>
            )}
            <Input
              value={bulkReason}
              onChange={(e) => setBulkReason(e.target.value)}
              placeholder="Audit reason"
              className="h-8 w-48 text-xs"
            />
            <Button type="button" size="sm" onClick={handleBulkSubmit}>
              Apply Bulk Action
            </Button>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Authorized Employee Directory</CardTitle>
          <CardDescription>
            Records strictly filtered by your RBAC/ABAC scope ({context?.role_names.join(", ")}).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            data={employees}
            columns={columns}
            loading={loading}
            searchPlaceholder="Search by name, ID, email, or job title..."
            searchValue={search}
            onSearchChange={(val) => {
              setSearch(val);
              setPage(1);
            }}
            page={page}
            totalPages={totalPages}
            totalItems={total}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {/* Add Employee Modal */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Onboard New Employee</DialogTitle>
            <DialogDescription>
              Employee ID is automatically generated if omitted. Optionally creates an active login account.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={empForm.handleSubmit(handleAddEmployee)} className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div><Label>First Name *</Label><Input {...empForm.register("first_name")} /></div>
              <div><Label>Last Name *</Label><Input {...empForm.register("last_name")} /></div>
              <div><Label>Employee ID (Auto)</Label><Input placeholder="Auto-generated" {...empForm.register("employee_id_number")} /></div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div><Label>Work Email *</Label><Input type="email" {...empForm.register("work_email")} /></div>
              <div><Label>Phone</Label><Input placeholder="+12125550100" {...empForm.register("phone_primary")} /></div>
              <div><Label>Gender</Label><Input placeholder="Female / Male / Non-binary" {...empForm.register("gender")} /></div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <Label>Legal Entity</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("legal_entity_id")}>
                  <option value="">Select...</option>
                  {entities.map((le) => <option key={le.id} value={le.id}>{le.name}</option>)}
                </select>
              </div>
              <div>
                <Label>Location</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("location_id")}>
                  <option value="">Select...</option>
                  {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                </select>
              </div>
              <div>
                <Label>Department</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("department_id")}>
                  <option value="">Select...</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <Label>Business Unit</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("business_unit_id")}>
                  <option value="">Select...</option>
                  {units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
                </select>
              </div>
              <div>
                <Label>Designation</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("designation_id")}>
                  <option value="">Select...</option>
                  {designations.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <Label>Reporting Manager</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("manager_employee_id")}>
                  <option value="">None (Root)</option>
                  {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_id_number})</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <div>
                <Label>Employment Type</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("employment_type")}>
                  <option value="full_time">Full Time</option>
                  <option value="part_time">Part Time</option>
                  <option value="contract">Contract</option>
                  <option value="intern">Intern</option>
                  <option value="consultant">Consultant</option>
                </select>
              </div>
              <div>
                <Label>Status</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("employment_status")}>
                  <option value="active">Active</option>
                  <option value="probation">Probation</option>
                  <option value="onboarding">Onboarding</option>
                </select>
              </div>
              <div>
                <Label>Work Mode</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" {...empForm.register("work_mode")}>
                  <option value="onsite">Onsite</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="remote">Remote</option>
                </select>
              </div>
              <div><Label>Joining Date</Label><Input type="date" {...empForm.register("joining_date")} /></div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div><Label>Job Title</Label><Input placeholder="Senior Engineer" {...empForm.register("job_title")} /></div>
              <div><Label>Annual CTC</Label><Input type="number" placeholder="120000" {...empForm.register("annual_ctc")} /></div>
              <div><Label>Currency</Label><Input {...empForm.register("currency")} /></div>
            </div>
            <label className="flex items-center gap-2 text-xs pt-1">
              <input type="checkbox" {...empForm.register("create_user_account")} />
              <span>Automatically provision NEXUS login credentials</span>
            </label>
            <Button type="submit" className="w-full">Create Employee Record</Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Designations Modal */}
      <Dialog open={desigOpen} onOpenChange={setDesigOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Designations & Grades</DialogTitle>
          </DialogHeader>
          <form onSubmit={desigForm.handleSubmit(handleCreateDesignation)} className="space-y-3 border-b pb-4">
            <div className="grid grid-cols-2 gap-2">
              <div><Label>Code</Label><Input placeholder="DES-PM" {...desigForm.register("code")} /></div>
              <div><Label>Grade</Label><Input placeholder="L6" {...desigForm.register("grade_level")} /></div>
            </div>
            <div><Label>Title</Label><Input placeholder="Product Manager" {...desigForm.register("name")} /></div>
            <Button type="submit" size="sm" className="w-full">Add Designation</Button>
          </form>
          <div className="max-h-56 overflow-y-auto divide-y text-xs">
            {designations.map((d) => (
              <div key={d.id} className="py-2 flex justify-between">
                <span className="font-medium">{d.name}</span>
                <span className="text-muted-foreground font-mono">{d.code} · {d.grade_level || "—"}</span>
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>

      {/* Excel Import Modal */}
      <Dialog open={importOpen} onOpenChange={setImportOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Bulk Import Employees via Excel</DialogTitle>
            <DialogDescription>
              Download the standard .xlsx template, populate employee rows, and upload for atomic validation.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="w-full"
              onClick={() => employeeService.downloadImportTemplate()}
            >
              <Download className="h-4 w-4" /> Download .xlsx Template
            </Button>
            <form onSubmit={handleImportSubmit} className="space-y-3">
              <Input
                type="file"
                accept=".xlsx"
                onChange={(e) => setImportFile(e.target.files?.[0] || null)}
              />
              <Button type="submit" className="w-full" disabled={!importFile}>
                <Upload className="h-4 w-4" /> Validate & Import Excel
              </Button>
            </form>
            {importResult && (
              <div className="rounded-md border p-3 text-xs space-y-2">
                <div className="font-semibold">
                  Imported {importResult.imported_count} employee(s).
                </div>
                {importResult.errors.length > 0 && (
                  <div className="space-y-1 text-destructive">
                    {importResult.errors.map((er, i) => (
                      <div key={i}>
                        Row {er.row_number} ({er.work_email || "N/A"}): {er.message}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
