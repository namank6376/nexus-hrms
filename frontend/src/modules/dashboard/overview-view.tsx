"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Clock3,
  Download,
  Filter,
  LocateFixed,
  LogIn,
  LogOut,
  MapPin,
  Plus,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { formatDateTime } from "@/lib/utils";
import { tokenStorage } from "@/services/api-client";
import { authService } from "@/services/auth.service";
import { attendanceService } from "@/services/attendance.service";
import { TaskPerformanceOverview } from "@/modules/dashboard/task-performance-overview";
import { dashboardService, type DashboardFilters } from "@/services/dashboard.service";
import { organizationService } from "@/services/organization.service";
import { rbacService } from "@/services/rbac.service";
import type { LoginEvent } from "@/types/auth";
import type { ExecutiveDashboard } from "@/types/dashboard";
import type { AttendanceToday } from "@/types/attendance";
import type { Department, LegalEntity, Location } from "@/types/organization";
import type { AuditLogItem } from "@/types/rbac";
import {
  AmberMicroBars,
  BentoTile,
  DeltaPill,
  GoalProgressRing,
  InlineTrendLine,
  SmoothHeroLineChart,
  TealLineSparkline,
} from "@/modules/dashboard/bento-charts";
import { Badge } from "@/components/ui/badge";
import { Input, Label } from "@/components/ui/input";

const DONUT_COLORS = ["#2dd4bf", "hsl(var(--primary))", "#f5b544", "#8b7cff"];

const WIDGET_LABELS: Record<string, string> = {
  workforce_kpis: "Workforce KPIs & Line Graphs",
  workforce_distributions: "Department & Location Donut",
  upcoming_events: "Units & Milestones Table",
  security_posture: "Verification & Posture Ring",
  recent_audit_events: "Live Activity Feed",
};

function getBrowserLocation(): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("This browser does not support location access."));
      return;
    }
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: true,
      maximumAge: 0,
      timeout: 15000,
    });
  });
}

export function OverviewView() {
  const router = useRouter();
  const { context, hasPermission } = useAuth();
  const orgId = context?.active_organization.id;

  const canViewWorkforce = hasPermission("employees.profile:view");
  const canCreateEmployee = hasPermission("employees.profile:create");
  const canViewOrgSummary = hasPermission("organization.structure:view");
  const canViewAudit = hasPermission("settings.audit:view");
  const canViewAttendance = hasPermission("attendance.records:view");
  const canPunchAttendance = hasPermission("attendance.records:create");
  const canViewTasks = hasPermission("tasks.items:view");
  const canViewPerformance = hasPermission("performance.reviews:view");
  const canExport =
    hasPermission("overview.analytics:export") || hasPermission("reports.analytics:export");

  const [dashboard, setDashboard] = useState<ExecutiveDashboard | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [myLogins, setMyLogins] = useState<LoginEvent[]>([]);
  const [entities, setEntities] = useState<LegalEntity[]>([]);
  const [locations, setLocations] = useState<Location[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);

  const [heroRange, setHeroRange] = useState<"6M" | "3M" | "1M">("6M");
  const [granularity, setGranularity] = useState<"day" | "week" | "month">("week");
  const [tableTab, setTableTab] = useState<"units" | "birthdays" | "anniversaries">("units");
  const [hoveredDonut, setHoveredDonut] = useState<string | null>(null);

  const [filters, setFilters] = useState<DashboardFilters>({});
  const [showFilters, setShowFilters] = useState(false);
  const [showCustomizer, setShowCustomizer] = useState(false);
  const [hiddenWidgets, setHiddenWidgets] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [attendance, setAttendance] = useState<AttendanceToday | null>(null);
  const [attendanceLoading, setAttendanceLoading] = useState(false);
  const [attendanceBusy, setAttendanceBusy] = useState(false);
  const [attendanceError, setAttendanceError] = useState<string | null>(null);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("nexus_hidden_widgets");
      if (saved) setHiddenWidgets(JSON.parse(saved));
    } catch {
      // Ignore malformed storage
    }
  }, []);

  const toggleWidget = (key: string) => {
    setHiddenWidgets((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      localStorage.setItem("nexus_hidden_widgets", JSON.stringify(next));
      return next;
    });
  };

  const loadDashboard = useCallback(async () => {
    if (!orgId) return;
    setLoading(true);
    try {
      const tasks: Promise<void>[] = [
        dashboardService.getExecutiveDashboard(filters).then(setDashboard).catch(() => undefined),
      ];
      if (canViewOrgSummary) {
        tasks.push(
          organizationService.listLegalEntities(orgId, 1, 100).then((r) => setEntities(r.items)).catch(() => undefined),
          organizationService.listLocations(orgId, 1, 100).then((r) => setLocations(r.items)).catch(() => undefined),
          organizationService.listDepartments(orgId, 1, 100).then((r) => setDepartments(r.items)).catch(() => undefined)
        );
      }
      if (canViewAudit) {
        tasks.push(rbacService.listAuditLogs(1, 8).then((r) => setAuditLogs(r.items)).catch(() => undefined));
      } else {
        tasks.push(authService.listMyLoginHistory().then((r) => setMyLogins(r.slice(0, 8))).catch(() => undefined));
      }
      await Promise.all(tasks);
    } finally {
      setLoading(false);
    }
  }, [orgId, filters, canViewOrgSummary, canViewAudit]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (!canViewAttendance || !orgId) return;
    let active = true;
    setAttendanceLoading(true);
    attendanceService
      .getMyToday()
      .then((result) => {
        if (active) setAttendance(result);
      })
      .catch((error: unknown) => {
        if (active) {
          setAttendanceError(error instanceof Error ? error.message : "Unable to load attendance.");
        }
      })
      .finally(() => {
        if (active) setAttendanceLoading(false);
      });
    return () => {
      active = false;
    };
  }, [canViewAttendance, orgId]);

  const handleAttendancePunch = async () => {
    if (!attendance || !canPunchAttendance) return;
    setAttendanceError(null);
    setAttendanceBusy(true);
    try {
      const position = await getBrowserLocation();
      const location = {
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        accuracy_meters: position.coords.accuracy,
      };
      const result =
        attendance.status === "checked_in"
          ? await attendanceService.checkOut(location)
          : await attendanceService.checkIn(location);
      setAttendance(result);
      await loadDashboard();
    } catch (error) {
      if (
        typeof error === "object" &&
        error !== null &&
        "code" in error &&
        typeof error.code === "number"
      ) {
        const code = Number(error.code);
        const messages: Record<number, string> = {
          1: "Location permission is required for geofenced attendance.",
          2: "Your current location could not be determined. Try again outdoors.",
          3: "Location request timed out. Please try again.",
        };
        setAttendanceError(messages[code] || "Unable to read your location.");
      } else {
        setAttendanceError(error instanceof Error ? error.message : "Attendance action failed.");
      }
    } finally {
      setAttendanceBusy(false);
    }
  };

  // Real-time WebSocket refresh listener
  useEffect(() => {
    const token = tokenStorage.getAccess();
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
    if (!token) return;
    const wsUrl =
      apiBase.replace(/^http/, "ws").replace(/\/api\/v1$/, "") +
      `/ws/events?token=${encodeURIComponent(token)}`;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "dashboard_refresh") loadDashboard();
        } catch {
          // Ignore non-JSON heartbeat
        }
      };
    } catch {
      // Ignore WS errors
    }
    return () => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.close();
    };
  }, [loadDashboard]);

  const isWidgetVisible = useCallback(
    (widgetKey: string) => {
      if (!context) return false;
      if (!context.allowed_widgets.includes(widgetKey)) return false;
      return !hiddenWidgets[widgetKey];
    },
    [context, hiddenWidgets]
  );

  const heroSeriesPoints = useMemo(() => {
    const trend = dashboard?.hiring_trend || [];
    const mapped = trend.map((item) => ({ label: item.label, value: item.count }));
    if (heroRange === "3M") return mapped.slice(-3);
    if (heroRange === "1M") return mapped.slice(-2);
    return mapped;
  }, [dashboard, heroRange]);

  const activeSparkValues = useMemo(() => {
    const vals = (dashboard?.hiring_trend || []).map((t) => t.count);
    return vals.length >= 2 ? vals : [1, 2, 3, 4];
  }, [dashboard]);

  const barValues = useMemo(() => {
    const locs = (dashboard?.location_distribution || []).map((l) => l.count);
    const base = [...locs, dashboard?.kpis?.employees_working_remotely ?? 0, dashboard?.kpis?.active_employees ?? 1];
    return base.slice(0, 7);
  }, [dashboard]);

  const donutSegments = useMemo(() => {
    const depts = (dashboard?.department_distribution || []).slice(0, 4);
    const total = Math.max(1, depts.reduce((acc, d) => acc + d.count, 0));
    const radius = 68;
    const circumference = 2 * Math.PI * radius;
    let cumulativePct = 0;

    return depts.map((d, idx) => {
      const pct = Math.round((d.count / total) * 100);
      const length = (d.count / total) * circumference;
      const offset = -(cumulativePct / 100) * circumference;
      cumulativePct += (d.count / total) * 100;
      return {
        name: d.label,
        key: d.key,
        count: d.count,
        percent: pct,
        color: DONUT_COLORS[idx % DONUT_COLORS.length],
        length,
        offset,
        radius,
        circumference,
      };
    });
  }, [dashboard]);

  const liveActivityRows = useMemo(() => {
    if (canViewAudit && auditLogs.length > 0) {
      return auditLogs.map((ev) => {
        const email = ev.actor_email || "system";
        const initials = email.slice(0, 2).toUpperCase();
        const dotColor =
          ev.outcome === "denied"
            ? "bg-rose-400"
            : ev.event_type.includes("CREATED") || ev.event_type.includes("LOGIN")
            ? "bg-emerald-400"
            : ev.event_type.includes("ROLE") || ev.event_type.includes("PROMOTED")
            ? "bg-primary"
            : "bg-teal-400";
        return {
          id: ev.id,
          initials,
          title: `${email.split("@")[0]} · ${ev.event_type.toLowerCase().replace(/_/g, " ")}`,
          timestamp: formatDateTime(ev.created_at),
          dotColor,
        };
      });
    }
    return myLogins.map((ev) => ({
      id: ev.id,
      initials: context?.first_name?.[0]?.toUpperCase() || "ME",
      title: `${ev.auth_method} · ${ev.outcome}`,
      timestamp: formatDateTime(ev.created_at),
      dotColor: ev.outcome === "success" ? "bg-emerald-400" : "bg-rose-400",
    }));
  }, [canViewAudit, auditLogs, myLogins, context]);

  if (!context) return null;

  const k = dashboard?.kpis;
  const totalCount = k?.total_workforce ?? 0;
  const verifiedCount = k?.verified_employees ?? 0;
  const verifiedPct = totalCount > 0 ? Math.round((verifiedCount / totalCount) * 100) : 0;
  const activePct = totalCount > 0 ? Math.round(((k?.active_employees ?? 0) / totalCount) * 100) : 0;

  return (
    <div className="space-y-6">
      {/* Page Header Row */}
      <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[28px] sm:text-[32px] font-extrabold tracking-tight leading-tight">
            Overview
          </h1>
          <p className="mt-1 font-mono-tabular text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
            WORKFORCE INTELLIGENCE · {context.active_organization.code} · {context.role_names[0]}
          </p>
        </div>

        <div className="relative flex w-full flex-wrap items-center gap-2 sm:w-auto sm:gap-2.5">
          {/* Segmented Day / Week / Month control */}
          <div className="inline-flex items-center rounded-xl border border-border bg-card p-1">
            {(["day", "week", "month"] as const).map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => {
                  setGranularity(g);
                  const days = g === "day" ? 7 : g === "week" ? 30 : 90;
                  const from = new Date(Date.now() - days * 86400000).toISOString().slice(0, 10);
                  setFilters((f) => ({ ...f, date_from: from }));
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize transition-colors ${
                  granularity === g
                    ? "bg-[#222633] text-white border border-white/5 shadow-inner"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {g}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setShowFilters((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border px-3 py-2 text-xs font-semibold text-muted-foreground hover:text-foreground transition-colors"
          >
            <Filter className="h-3.5 w-3.5" />
            Filters
          </button>

          <button
            type="button"
            onClick={() => setShowCustomizer((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-border px-3 py-2 text-xs font-semibold text-muted-foreground hover:text-foreground transition-colors"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            onClick={loadDashboard}
            aria-label="Refresh dashboard"
            className="inline-flex items-center justify-center rounded-xl border border-border p-2 text-muted-foreground hover:text-foreground transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          </button>

          {canExport && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setExportMenuOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-border px-3.5 py-2 text-xs font-semibold text-muted-foreground hover:text-foreground transition-colors"
              >
                <Download className="h-3.5 w-3.5" />
                Export
              </button>
              {exportMenuOpen && (
                <div className="absolute right-0 top-10 z-40 w-36 rounded-xl border border-border bg-card p-1 shadow-xl">
                  {(["xlsx", "csv", "pdf"] as const).map((fmt) => (
                    <button
                      key={fmt}
                      type="button"
                      onClick={() => {
                        setExportMenuOpen(false);
                        dashboardService.exportReport(fmt, filters);
                      }}
                      className="flex w-full items-center rounded-lg px-3 py-1.5 text-xs uppercase font-mono-tabular hover:bg-accent"
                    >
                      Export .{fmt}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {canCreateEmployee && (
            <Link
              href="/employees"
              className="inline-flex items-center gap-1.5 rounded-xl bg-primary hover:opacity-90 px-4 py-2 text-xs font-semibold text-primary-foreground shadow-[0_0_20px_hsl(var(--primary)/0.30)] transition-colors"
            >
              <Plus className="h-3.5 w-3.5" />
              Add employee
            </Link>
          )}

          {showCustomizer && (
            <div className="absolute right-0 top-11 z-40 w-64 rounded-2xl border border-border bg-card p-3.5 shadow-2xl space-y-2">
              <div className="font-mono-tabular text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                AUTHORIZED WIDGETS
              </div>
              {context.allowed_widgets
                .filter((w) => WIDGET_LABELS[w])
                .map((w) => (
                  <label key={w} className="flex items-center gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={!hiddenWidgets[w]}
                      onChange={() => toggleWidget(w)}
                    />
                    <span>{WIDGET_LABELS[w]}</span>
                  </label>
                ))}
            </div>
          )}
        </div>
      </div>

      {/* Filters Drawer */}
      {showFilters && (
        <BentoTile className="!p-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <div>
              <Label>Date From</Label>
              <Input
                type="date"
                value={filters.date_from || ""}
                onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value || undefined }))}
                className="mt-1 h-8 text-xs"
              />
            </div>
            <div>
              <Label>Date To</Label>
              <Input
                type="date"
                value={filters.date_to || ""}
                onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value || undefined }))}
                className="mt-1 h-8 text-xs"
              />
            </div>
            <div>
              <Label>Legal Entity</Label>
              <select
                value={filters.legal_entity_id || ""}
                onChange={(e) => setFilters((f) => ({ ...f, legal_entity_id: e.target.value || undefined }))}
                className="mt-1 flex h-8 w-full rounded-md border bg-background px-2 text-xs"
              >
                <option value="">All Entities</option>
                {entities.map((le) => <option key={le.id} value={le.id}>{le.name}</option>)}
              </select>
            </div>
            <div>
              <Label>Location / Branch</Label>
              <select
                value={filters.location_id || ""}
                onChange={(e) => setFilters((f) => ({ ...f, location_id: e.target.value || undefined }))}
                className="mt-1 flex h-8 w-full rounded-md border bg-background px-2 text-xs"
              >
                <option value="">All Locations</option>
                {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
            </div>
            <div>
              <Label>Department</Label>
              <select
                value={filters.department_id || ""}
                onChange={(e) => setFilters((f) => ({ ...f, department_id: e.target.value || undefined }))}
                className="mt-1 flex h-8 w-full rounded-md border bg-background px-2 text-xs"
              >
                <option value="">All Departments</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div>
              <Label>Employee Type</Label>
              <select
                value={filters.employment_type || ""}
                onChange={(e) => setFilters((f) => ({ ...f, employment_type: e.target.value || undefined }))}
                className="mt-1 flex h-8 w-full rounded-md border bg-background px-2 text-xs"
              >
                <option value="">All Types</option>
                <option value="full_time">Full Time</option>
                <option value="part_time">Part Time</option>
                <option value="contract">Contract</option>
                <option value="intern">Intern</option>
              </select>
            </div>
          </div>
        </BentoTile>
      )}

      {canViewAttendance && (
        <BentoTile className="gap-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <Clock3 className="h-4 w-4 text-primary" />
                <h2 className="text-[15px] font-bold tracking-tight">My attendance</h2>
                {attendance && (
                  <Badge
                    variant={
                      attendance.status === "checked_in" || attendance.status === "checked_out"
                        ? "success"
                        : attendance.status === "geofence_unconfigured" ||
                          attendance.status === "location_unassigned"
                        ? "warning"
                        : "secondary"
                    }
                  >
                    {attendance.status.replace(/_/g, " ")}
                  </Badge>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5" />
                  {attendance?.location_name || "No assigned work location"}
                </span>
                {attendance?.geofence_radius_meters && (
                  <span className="inline-flex items-center gap-1.5">
                    <LocateFixed className="h-3.5 w-3.5" />
                    Geofence radius {attendance.geofence_radius_meters} m
                  </span>
                )}
              </div>
              {attendance?.check_in_at && (
                <p className="text-xs text-muted-foreground">
                  Checked in {formatDateTime(attendance.check_in_at)}
                  {attendance.check_in_distance_meters !== null &&
                    ` · ${Math.round(attendance.check_in_distance_meters)} m from site`}
                  {attendance?.check_out_at &&
                    ` · Checked out ${formatDateTime(attendance.check_out_at)}`}
                </p>
              )}
            </div>
            {canPunchAttendance && attendance && (
              <button
                type="button"
                onClick={handleAttendancePunch}
                disabled={
                  attendanceBusy ||
                  attendanceLoading ||
                  attendance.status === "geofence_unconfigured" ||
                  attendance.status === "location_unassigned" ||
                  attendance.status === "checked_out"
                }
                className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-xs font-semibold text-primary-foreground shadow-[0_0_20px_hsl(var(--primary)/0.25)] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {attendance.status === "checked_in" ? (
                  <LogOut className="h-4 w-4" />
                ) : (
                  <LogIn className="h-4 w-4" />
                )}
                {attendanceBusy
                  ? "Verifying location..."
                  : attendance.status === "checked_in"
                  ? "Check out"
                  : attendance.status === "checked_out"
                  ? "Shift complete"
                  : "Check in"}
              </button>
            )}
          </div>

          {canViewWorkforce && dashboard?.kpis && (
            <div className="grid grid-cols-2 gap-3 border-t border-border pt-4 sm:grid-cols-4">
              <div>
                <div className="font-mono-tabular text-[10px] uppercase tracking-wider text-muted-foreground">
                  Present today
                </div>
                <div className="mt-1 text-xl font-bold">{k?.employees_present_today ?? 0}</div>
              </div>
              <div>
                <div className="font-mono-tabular text-[10px] uppercase tracking-wider text-muted-foreground">
                  Not checked in
                </div>
                <div className="mt-1 text-xl font-bold">
                  {k?.employees_not_checked_in_today ?? 0}
                </div>
              </div>
              <div>
                <div className="font-mono-tabular text-[10px] uppercase tracking-wider text-muted-foreground">
                  Late arrivals
                </div>
                <div className="mt-1 text-xl font-bold">—</div>
                <div className="text-[10px] text-muted-foreground">
                  Requires configured shift schedules
                </div>
              </div>
              <div>
                <div className="font-mono-tabular text-[10px] uppercase tracking-wider text-muted-foreground">
                  Pending approvals
                </div>
                <div className="mt-1 text-xl font-bold">—</div>
                <div className="text-[10px] text-muted-foreground">
                  Approval workflow not configured
                </div>
              </div>
            </div>
          )}
          {attendanceError && (
            <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
              {attendanceError}
            </p>
          )}
          {attendanceLoading && (
            <p className="text-xs text-muted-foreground">Loading your attendance status…</p>
          )}
          <Link
            href="/attendance"
            className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
          >
            Open attendance calendar and requests →
          </Link>
        </BentoTile>
      )}

      <TaskPerformanceOverview
        canViewTasks={canViewTasks}
        canViewPerformance={canViewPerformance}
      />

      {/* 4-Column Dark Bento Mosaic */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 lg:grid-flow-dense gap-[18px]">
        {/* 1. Workforce Hero Tile (2x2) with Smooth Fuchsia Cubic-Bezier Line Graph */}
        {canViewWorkforce && isWidgetVisible("workforce_kpis") ? (
          <BentoTile variant="hero" className="md:col-span-2 lg:col-span-2 lg:row-span-2 gap-4 overflow-hidden">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="font-mono-tabular text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                  TOTAL WORKFORCE
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-3">
                  <span className="text-3xl sm:text-[34px] font-extrabold tracking-tight leading-none">
                    {totalCount}
                  </span>
                  <DeltaPill value={`+${k?.new_joiners ?? 0} joined`} positive />
                </div>
              </div>

              <div className="inline-flex items-center rounded-xl bg-background border border-border p-1">
                {(["6M", "3M", "1M"] as const).map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setHeroRange(opt)}
                    className={`rounded-lg px-2.5 py-1 font-mono-tabular text-[11px] font-medium transition-colors ${
                      heroRange === opt
                        ? "bg-[#222633] text-white border border-white/5"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {opt}
                  </button>
                ))}
              </div>
            </div>

            <SmoothHeroLineChart
              points={heroSeriesPoints}
              unitLabel="employees"
              loading={loading}
            />
          </BentoTile>
        ) : (
          <BentoTile variant="hero" className="md:col-span-2 lg:col-span-2 lg:row-span-2 gap-4">
            <div className="flex items-center justify-between">
              <div className="font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-muted-foreground">
                IDENTITY & ACCESS CONTEXT
              </div>
              <Badge variant={context.mfa_enabled ? "success" : "warning"}>
                {context.mfa_enabled ? "2FA Active" : "2FA Off"}
              </Badge>
            </div>
            <div className="space-y-2">
              <div className="text-2xl font-extrabold">{context.display_name}</div>
              <div className="font-mono-tabular text-xs text-muted-foreground">
                {context.employee_code || context.email} · {context.default_location_name || "Global"}
              </div>
            </div>
            <div className="pt-2">
              <Link href="/my-workspace" className="text-xs font-semibold text-primary hover:underline">
                Manage 2FA & Active Sessions →
              </Link>
            </div>
          </BentoTile>
        )}

        {/* 2. Active Employees Stat Tile (1x1) with Teal Line Graph */}
        {canViewWorkforce && isWidgetVisible("workforce_kpis") && (
          <BentoTile className="lg:col-span-1 gap-4">
            <div>
              <div className="font-mono-tabular text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                ACTIVE EMPLOYEES
              </div>
              <div className="mt-2.5 flex flex-wrap items-center gap-2.5">
                <span className="font-mono-tabular text-2xl sm:text-[26px] font-semibold tracking-tight leading-none">
                  {k?.active_employees ?? 0}
                </span>
                <DeltaPill value={`${activePct}%`} positive />
              </div>
            </div>
            <div className="w-full pt-2">
              <TealLineSparkline values={activeSparkValues} loading={loading} />
            </div>
          </BentoTile>
        )}

        {/* 3. Remote & Probation Stat Tile (1x1) with 7-Bar Amber Micro Bars */}
        {canViewWorkforce && isWidgetVisible("workforce_kpis") && (
          <BentoTile className="lg:col-span-1 gap-4">
            <div>
              <div className="font-mono-tabular text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                REMOTE WORKFORCE
              </div>
              <div className="mt-2.5 flex flex-wrap items-center gap-2.5">
                <span className="font-mono-tabular text-2xl sm:text-[26px] font-semibold tracking-tight leading-none">
                  {k?.employees_working_remotely ?? 0}
                </span>
                <DeltaPill value={`${k?.probation_employees ?? 0} prob.`} positive />
              </div>
            </div>
            <div className="w-full pt-2">
              <AmberMicroBars values={barValues} loading={loading} />
            </div>
          </BentoTile>
        )}

        {/* 4. Live Activity Feed Tile (1x2 tall) */}
        <BentoTile className="lg:col-span-1 lg:row-span-2 justify-start gap-4">
          <div className="flex items-center justify-between">
            <h2 className="text-[15px] font-bold tracking-tight">Live activity</h2>
            <span
              className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]"
              title="Real-time WebSocket connected"
            />
          </div>
          <div className="pulse-scroll flex-1 max-h-[380px] overflow-y-auto pr-1 divide-y divide-border/60">
            {liveActivityRows.length === 0 ? (
              <div className="py-8 text-center font-mono-tabular text-xs text-muted-foreground">
                No recent activity events
              </div>
            ) : (
              liveActivityRows.map((ev) => (
                <div key={ev.id} className="flex items-center justify-between gap-3 py-3 first:pt-1 last:pb-1">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted border border-border font-mono-tabular text-[10px] font-medium text-muted-foreground">
                      {ev.initials}
                    </div>
                    <div className="min-w-0">
                      <div className="text-[12.5px] font-medium truncate">{ev.title}</div>
                      <div className="font-mono-tabular text-[10.5px] text-muted-foreground mt-0.5">
                        {ev.timestamp}
                      </div>
                    </div>
                  </div>
                  <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${ev.dotColor}`} />
                </div>
              ))
            )}
          </div>
        </BentoTile>

        {/* 5. Workforce Distribution Donut Tile (1x2 tall) */}
        {canViewWorkforce && isWidgetVisible("workforce_distributions") && (
          <BentoTile className="lg:col-span-1 lg:row-span-2 gap-5">
            <div className="flex items-center justify-between">
              <h2 className="text-[15px] font-bold tracking-tight">Departments</h2>
              {dashboard?.diversity_analytics && dashboard.diversity_analytics.length > 0 && (
                <span className="font-mono-tabular text-[10px] text-muted-foreground uppercase">
                  {dashboard.diversity_analytics.map((d) => `${d.label[0]}:${d.count}`).join(" ")}
                </span>
              )}
            </div>

            {loading ? (
              <div className="space-y-4">
                <div
                  role="status"
                  aria-label="Loading department chart"
                  className="mx-auto h-[184px] w-[184px] animate-pulse rounded-full bg-muted/40"
                />
                <div className="space-y-2.5">
                  {[0, 1, 2, 3].map((item) => (
                    <div key={item} className="h-4 animate-pulse rounded bg-muted/40" />
                  ))}
                </div>
              </div>
            ) : (
              <>
            <div className="relative mx-auto flex items-center justify-center w-[184px] h-[184px]">
              <svg viewBox="0 0 200 200" className="w-full h-full -rotate-90">
                <circle cx="100" cy="100" r={68} fill="none" stroke="#262a35" strokeWidth="24" />
                {donutSegments.map((seg) => {
                  const dimmed = hoveredDonut !== null && hoveredDonut !== seg.name;
                  return (
                    <circle
                      key={seg.name}
                      cx="100"
                      cy="100"
                      r={seg.radius}
                      fill="none"
                      stroke={seg.color}
                      strokeWidth={hoveredDonut === seg.name ? "27" : "24"}
                      strokeDasharray={`${seg.length} ${seg.circumference}`}
                      strokeDashoffset={seg.offset}
                      opacity={dimmed ? 0.35 : 1}
                      className="cursor-pointer transition-all duration-200"
                      onMouseEnter={() => setHoveredDonut(seg.name)}
                      onMouseLeave={() => setHoveredDonut(null)}
                      onClick={() => {
                        if (seg.key) router.push(`/employees?department_id=${seg.key}`);
                      }}
                    />
                  );
                })}
              </svg>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
                <div className="font-mono-tabular text-[22px] font-semibold tracking-tight">
                  {hoveredDonut
                    ? donutSegments.find((s) => s.name === hoveredDonut)?.count ?? totalCount
                    : totalCount}
                </div>
                <div className="font-mono-tabular text-[10px] font-medium uppercase tracking-[0.16em] text-muted-foreground mt-0.5">
                  {hoveredDonut || "WORKFORCE"}
                </div>
              </div>
            </div>

            <div className="space-y-2.5">
              {donutSegments.map((seg) => (
                <button
                  key={seg.name}
                  type="button"
                  onMouseEnter={() => setHoveredDonut(seg.name)}
                  onMouseLeave={() => setHoveredDonut(null)}
                  onClick={() => {
                    if (seg.key) router.push(`/employees?department_id=${seg.key}`);
                  }}
                  className="flex w-full items-center justify-between text-[13px] rounded-md px-1 py-0.5 hover:bg-white/[0.03] text-left"
                >
                  <span className="flex items-center gap-2.5 text-muted-foreground truncate">
                    <span className="h-2 w-2 rounded-full shrink-0" style={{ backgroundColor: seg.color }} />
                    <span className="truncate">{seg.name}</span>
                  </span>
                  <span className="font-mono-tabular text-xs font-medium">{seg.percent}%</span>
                </button>
              ))}
            </div>
              </>
            )}
          </BentoTile>
        )}

        {/* 6. Profile Verification / Security Goal Ring (1x1) */}
        <BentoTile className="lg:col-span-1">
          {canViewWorkforce ? (
            <GoalProgressRing
              percent={verifiedPct}
              label={`PROFILES VERIFIED · ${totalCount} EMP`}
              subValue={`${verifiedCount} verified`}
              loading={loading}
            />
          ) : (
            <div className="flex flex-col items-center justify-center text-center gap-2 py-4">
              <ShieldCheck className="h-8 w-8 text-primary" />
              <div className="font-mono-tabular text-xs uppercase text-muted-foreground">
                PERMISSIONS
              </div>
              <div className="font-mono-tabular text-xl font-bold">
                {Object.keys(context.permissions).length} grants
              </div>
            </div>
          )}
        </BentoTile>

        {/* 7. Wide Units & Milestones Table Tile (3x1) */}
        {canViewWorkforce && (
          <BentoTile className="md:col-span-2 lg:col-span-3 gap-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <h2 className="text-[15px] font-bold tracking-tight">Workforce & milestones</h2>
                <div className="inline-flex rounded-lg border border-border bg-background p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setTableTab("units")}
                    className={`rounded-md px-2 py-1 font-medium ${
                      tableTab === "units" ? "bg-[#222633] text-white" : "text-muted-foreground"
                    }`}
                  >
                    Locations
                  </button>
                  <button
                    type="button"
                    onClick={() => setTableTab("birthdays")}
                    className={`rounded-md px-2 py-1 font-medium ${
                      tableTab === "birthdays" ? "bg-[#222633] text-white" : "text-muted-foreground"
                    }`}
                  >
                    Birthdays ({dashboard?.upcoming_birthdays.length ?? 0})
                  </button>
                  <button
                    type="button"
                    onClick={() => setTableTab("anniversaries")}
                    className={`rounded-md px-2 py-1 font-medium ${
                      tableTab === "anniversaries" ? "bg-[#222633] text-white" : "text-muted-foreground"
                    }`}
                  >
                    Anniversaries ({dashboard?.upcoming_anniversaries.length ?? 0})
                  </button>
                </div>
              </div>
              <Link
                href="/employees"
                className="text-xs font-semibold text-primary hover:opacity-80"
              >
                View all
              </Link>
            </div>

            <div className="pulse-scroll overflow-x-auto -mx-1 px-1">
              {tableTab === "units" ? (
                <table className="w-full min-w-[520px] text-left border-collapse">
                  <thead>
                    <tr className="border-b border-border">
                      <th className="pb-2.5 font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        LOCATION / BRANCH
                      </th>
                      <th className="pb-2.5 text-right font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        HEADCOUNT
                      </th>
                      <th className="pb-2.5 text-right font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        SHARE
                      </th>
                      <th className="pb-2.5 text-right font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        TREND
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60">
                    {(dashboard?.location_distribution || []).map((loc, idx) => {
                      const share = totalCount > 0 ? ((loc.count / totalCount) * 100).toFixed(1) : "0.0";
                      const positive = loc.count >= 2 || idx === 0;
                      const spark = positive ? [1, 2, 2, 3, 4, loc.count + 2] : [4, 3, 3, 2, 2, 1];
                      return (
                        <tr
                          key={loc.label}
                          onClick={() => loc.key && router.push(`/employees?location_id=${loc.key}`)}
                          className="cursor-pointer hover:bg-white/[0.02] transition-colors"
                        >
                          <td className="py-3 font-mono-tabular text-[13px] font-medium">{loc.label}</td>
                          <td className="py-3 text-right font-mono-tabular text-[13px] text-muted-foreground">
                            {loc.count}
                          </td>
                          <td className="py-3 text-right font-mono-tabular text-[13px]">{share}%</td>
                          <td className="py-3 text-right">
                            <InlineTrendLine points={spark} positive={positive} loading={loading} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              ) : (
                <table className="w-full min-w-[520px] text-left border-collapse">
                  <thead>
                    <tr className="border-b border-border">
                      <th className="pb-2.5 font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        EMPLOYEE
                      </th>
                      <th className="pb-2.5 font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        DEPARTMENT
                      </th>
                      <th className="pb-2.5 text-right font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        DATE
                      </th>
                      <th className="pb-2.5 text-right font-mono-tabular text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
                        COUNTDOWN
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60">
                    {(tableTab === "birthdays"
                      ? dashboard?.upcoming_birthdays || []
                      : dashboard?.upcoming_anniversaries || []
                    ).map((ev) => (
                      <tr
                        key={ev.employee_id}
                        onClick={() => router.push(`/employees/${ev.employee_id}`)}
                        className="cursor-pointer hover:bg-white/[0.02]"
                      >
                        <td className="py-3 text-[13px] font-medium">
                          {ev.full_name}{" "}
                          <span className="font-mono-tabular text-xs text-muted-foreground">
                            ({ev.employee_id_number})
                          </span>
                        </td>
                        <td className="py-3 text-xs text-muted-foreground">{ev.department_name || "—"}</td>
                        <td className="py-3 text-right font-mono-tabular text-xs">{ev.event_date}</td>
                        <td className="py-3 text-right font-mono-tabular text-xs text-primary">
                          {ev.days_until === 0 ? "Today" : `In ${ev.days_until}d`}
                          {ev.years_completed ? ` · ${ev.years_completed}y` : ""}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </BentoTile>
        )}
      </div>
    </div>
  );
}
