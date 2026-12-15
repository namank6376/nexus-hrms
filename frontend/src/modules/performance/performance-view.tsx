"use client";

import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Plus, TrendingUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/contexts/auth-context";
import { taskPerformanceService } from "@/services/task-performance.service";
import type {
  PerformanceEmployee,
  TaskAssignee,
  PerformanceKPICreatePayload,
} from "@/types/task-performance";

const fieldClass =
  "mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring";
const today = new Date().toISOString().slice(0, 10);

export function PerformanceView() {
  const { context, hasPermission } = useAuth();
  const organizationId = context?.active_organization.id;
  const canManage = hasPermission("performance.reviews:manage");
  const manageScope = context?.permissions["performance.reviews:manage"];
  const canManageSelf = manageScope === "organization" || manageScope === "all";
  const [employees, setEmployees] = useState<PerformanceEmployee[]>([]);
  const [assignees, setAssignees] = useState<TaskAssignee[]>([]);
  const [selectedEmployee, setSelectedEmployee] = useState("");
  const [title, setTitle] = useState("");
  const [periodStart, setPeriodStart] = useState(today);
  const [periodEnd, setPeriodEnd] = useState(today);
  const [rating, setRating] = useState("3");
  const [target, setTarget] = useState("");
  const [actual, setActual] = useState("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const loadSequence = useRef(0);
  const kpiTargets = canManageSelf
    ? assignees
    : assignees.filter((person) => !person.is_self);

  const loadData = useCallback(async () => {
    const requestId = ++loadSequence.current;
    if (!organizationId) {
      setEmployees([]);
      setAssignees([]);
      setLoading(false);
      return;
    }
    setEmployees([]);
    setAssignees([]);
    setLoading(true);
    setError(null);
    try {
      const rows = await taskPerformanceService.getPerformance();
      if (requestId !== loadSequence.current) return;
      setEmployees(rows);
      if (canManage) {
        const people = await taskPerformanceService.listAssignees();
        if (requestId !== loadSequence.current) return;
        setAssignees(people);
        setSelectedEmployee(
          (current) =>
            current ||
            (canManageSelf
              ? people[0]?.id
              : people.find((person) => !person.is_self)?.id) ||
            ""
        );
      }
    } catch (loadError) {
      if (requestId === loadSequence.current) {
        setError(loadError instanceof Error ? loadError.message : "Could not load performance data.");
      }
    } finally {
      if (requestId === loadSequence.current) setLoading(false);
    }
  }, [canManage, canManageSelf, organizationId]);

  useEffect(() => {
    void loadData();
    return () => {
      loadSequence.current += 1;
    };
  }, [loadData]);

  const createKPI = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const payload: PerformanceKPICreatePayload = {
      employee_id: selectedEmployee,
      title,
      period_start: periodStart,
      period_end: periodEnd,
      rating: Number(rating),
      target: target || undefined,
      actual: actual || undefined,
      notes: notes || undefined,
    };
    try {
      await taskPerformanceService.createKPI(payload);
      setTitle("");
      setTarget("");
      setActual("");
      setNotes("");
      await loadData();
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Could not save KPI.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-primary">
            <TrendingUp className="h-5 w-5" />
            <span className="text-xs font-semibold uppercase tracking-[0.18em]">Growth & goals</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold tracking-tight">Performance</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Task completion and manager-entered KPI ratings, scoped to you and authorized reports.
          </p>
        </div>
        <Button asChild variant="outline"><Link href="/tasks"><ArrowLeft className="mr-2 h-4 w-4" /> Tasks</Link></Button>
      </header>

      {canManage && kpiTargets.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Record a KPI review</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={createKPI} className="grid gap-4 md:grid-cols-2">
              <label className="text-xs text-muted-foreground">
                Employee
                <select className={fieldClass} value={selectedEmployee} onChange={(event) => setSelectedEmployee(event.target.value)} required>
                  {kpiTargets.map((person) => <option key={person.id} value={person.id}>{person.full_name}{person.is_self ? " (me)" : ""}</option>)}
                </select>
              </label>
              <label className="text-xs text-muted-foreground">
                KPI / goal
                <input className={fieldClass} value={title} onChange={(event) => setTitle(event.target.value)} minLength={2} maxLength={160} required />
              </label>
              <label className="text-xs text-muted-foreground">
                Period start
                <input className={fieldClass} type="date" value={periodStart} onChange={(event) => setPeriodStart(event.target.value)} required />
              </label>
              <label className="text-xs text-muted-foreground">
                Period end
                <input className={fieldClass} type="date" value={periodEnd} onChange={(event) => setPeriodEnd(event.target.value)} required />
              </label>
              <label className="text-xs text-muted-foreground">
                Rating (1–5)
                <select className={fieldClass} value={rating} onChange={(event) => setRating(event.target.value)}>
                  <option value="1">1 · Needs improvement</option>
                  <option value="2">2 · Developing</option>
                  <option value="3">3 · Meets expectations</option>
                  <option value="4">4 · Exceeds expectations</option>
                  <option value="5">5 · Exceptional</option>
                </select>
              </label>
              <label className="text-xs text-muted-foreground">
                Target
                <input className={fieldClass} value={target} onChange={(event) => setTarget(event.target.value)} maxLength={240} />
              </label>
              <label className="text-xs text-muted-foreground">
                Actual result
                <input className={fieldClass} value={actual} onChange={(event) => setActual(event.target.value)} maxLength={240} />
              </label>
              <label className="text-xs text-muted-foreground">
                Review notes
                <textarea className={`${fieldClass} min-h-20 py-2`} value={notes} onChange={(event) => setNotes(event.target.value)} maxLength={4000} />
              </label>
              <div className="md:col-span-2">
                <Button type="submit" disabled={saving || !selectedEmployee}>
                  <Plus className="h-4 w-4" /> {saving ? "Saving…" : "Save KPI"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {error && <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</p>}

      {loading ? <p className="text-sm text-muted-foreground">Loading performance…</p> : employees.length === 0 ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground">No performance records are available in your scope yet.</CardContent></Card>
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          {employees.map((employee) => (
            <Card key={employee.employee_id}>
              <CardHeader>
                <CardTitle className="flex flex-wrap items-center justify-between gap-2">
                  <span>{employee.employee_name}{employee.is_self ? " · You" : ""}</span>
                  <span className="text-xs font-normal text-muted-foreground">{employee.task_completion_percent}% tasks completed</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-3 gap-3 text-center">
                  <div className="rounded-lg bg-muted/50 p-3"><p className="text-[10px] uppercase text-muted-foreground">Tasks</p><p className="mt-1 text-lg font-bold">{employee.task_total}</p></div>
                  <div className="rounded-lg bg-muted/50 p-3"><p className="text-[10px] uppercase text-muted-foreground">Completed</p><p className="mt-1 text-lg font-bold">{employee.task_completed}</p></div>
                  <div className="rounded-lg bg-muted/50 p-3"><p className="text-[10px] uppercase text-muted-foreground">Overdue</p><p className="mt-1 text-lg font-bold text-destructive">{employee.task_overdue}</p></div>
                </div>
                <div>
                  <h2 className="text-sm font-semibold">KPI reviews</h2>
                  {employee.kpis.length === 0 ? (
                    <p className="mt-2 text-xs text-muted-foreground">No KPI ratings recorded for this employee yet.</p>
                  ) : (
                    <ul className="mt-2 divide-y divide-border">
                      {employee.kpis.map((kpi) => (
                        <li key={kpi.id} className="py-3 first:pt-1">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-sm font-medium">{kpi.title}</span>
                            <span className="rounded-full bg-primary/10 px-2.5 py-1 text-xs font-semibold text-primary">{kpi.rating}/5</span>
                          </div>
                          <p className="mt-1 text-[11px] text-muted-foreground">{kpi.period_start} – {kpi.period_end}</p>
                          {(kpi.target || kpi.actual) && <p className="mt-1 text-xs text-muted-foreground">Target: {kpi.target || "—"} · Actual: {kpi.actual || "—"}</p>}
                          {kpi.notes && <p className="mt-2 whitespace-pre-wrap text-xs text-muted-foreground">{kpi.notes}</p>}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
