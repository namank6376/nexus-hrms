"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, ClipboardList, TrendingUp } from "lucide-react";
import { BentoTile } from "@/modules/dashboard/bento-charts";
import { useAuth } from "@/contexts/auth-context";
import { taskPerformanceService } from "@/services/task-performance.service";
import type { PerformanceEmployee, TaskItem } from "@/types/task-performance";

export function TaskPerformanceOverview({
  canViewTasks,
  canViewPerformance,
}: {
  canViewTasks: boolean;
  canViewPerformance: boolean;
}) {
  const { context } = useAuth();
  const organizationId = context?.active_organization.id;
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [performance, setPerformance] = useState<PerformanceEmployee | null>(null);
  const [taskError, setTaskError] = useState<string | null>(null);
  const [performanceError, setPerformanceError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setTasks([]);
    setPerformance(null);
    setTaskError(null);
    setPerformanceError(null);
    if (canViewTasks) {
      taskPerformanceService.listTasks().then((rows) => {
        if (active) setTasks(rows.filter((task) => task.is_self));
      }).catch((error: unknown) => {
        if (active) setTaskError(error instanceof Error ? error.message : "Could not load tasks.");
      });
    }
    if (canViewPerformance) {
      taskPerformanceService.getPerformance().then((rows) => {
        if (active) setPerformance(rows.find((row) => row.is_self) || null);
      }).catch((error: unknown) => {
        if (active) setPerformanceError(error instanceof Error ? error.message : "Could not load performance.");
      });
    }
    return () => {
      active = false;
    };
  }, [canViewTasks, canViewPerformance, organizationId]);

  if (!canViewTasks && !canViewPerformance) return null;

  const openTasks = tasks.filter((task) => task.status !== "completed");
  const overdueTasks = openTasks.filter(
    (task) => task.due_date && task.due_date < new Date().toISOString().slice(0, 10)
  );

  return (
    <div className="grid grid-cols-1 gap-[18px] md:grid-cols-2">
      {canViewTasks && (
        <BentoTile className="gap-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <ClipboardList className="h-4 w-4 text-primary" />
              <h2 className="text-[15px] font-bold tracking-tight">My tasks</h2>
            </div>
            <Link href="/tasks" className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline">
              Open tasks <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="grid grid-cols-3 gap-3 border-y border-border py-3 text-center">
            <div><p className="text-[10px] uppercase tracking-wider text-muted-foreground">Assigned</p><p className="mt-1 text-xl font-bold">{tasks.length}</p></div>
            <div><p className="text-[10px] uppercase tracking-wider text-muted-foreground">Open</p><p className="mt-1 text-xl font-bold">{openTasks.length}</p></div>
            <div><p className="text-[10px] uppercase tracking-wider text-muted-foreground">Overdue</p><p className="mt-1 text-xl font-bold text-destructive">{overdueTasks.length}</p></div>
          </div>
          {taskError ? <p role="alert" className="text-xs text-destructive">{taskError}</p> : tasks.length ? (
            <ul className="space-y-2">
              {tasks.slice(0, 3).map((task) => (
                <li key={task.id} className="flex items-center justify-between gap-3 text-xs">
                  <span className="truncate font-medium">{task.title}</span>
                  <span className="shrink-0 text-muted-foreground">{task.status.replace("_", " ")}</span>
                </li>
              ))}
            </ul>
          ) : <p className="text-xs text-muted-foreground">No tasks assigned to you yet.</p>}
        </BentoTile>
      )}

      {canViewPerformance && (
        <BentoTile className="gap-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-primary" />
              <h2 className="text-[15px] font-bold tracking-tight">My performance</h2>
            </div>
            <Link href="/performance" className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline">
              View KPIs <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {performanceError ? <p role="alert" className="text-xs text-destructive">{performanceError}</p> : performance ? (
            <>
              <div className="flex flex-wrap items-end justify-between gap-4 border-y border-border py-3">
                <div><p className="text-[10px] uppercase tracking-wider text-muted-foreground">Task completion</p><p className="mt-1 text-2xl font-bold">{performance.task_completion_percent}%</p></div>
                <div><p className="text-[10px] uppercase tracking-wider text-muted-foreground">Latest KPI rating</p><p className="mt-1 text-2xl font-bold">{performance.kpis[0] ? `${performance.kpis[0].rating}/5` : "—"}</p></div>
                <div><p className="text-[10px] uppercase tracking-wider text-muted-foreground">Overdue tasks</p><p className="mt-1 text-2xl font-bold text-destructive">{performance.task_overdue}</p></div>
              </div>
              {performance.kpis[0] ? (
                <p className="text-xs text-muted-foreground">Latest KPI: <span className="font-medium text-foreground">{performance.kpis[0].title}</span></p>
              ) : <p className="text-xs text-muted-foreground">Your manager has not recorded a KPI rating yet.</p>}
            </>
          ) : <p className="text-xs text-muted-foreground">Loading performance summary…</p>}
        </BentoTile>
      )}
    </div>
  );
}
