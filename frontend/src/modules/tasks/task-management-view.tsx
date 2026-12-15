"use client";

import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ClipboardList, Plus, TrendingUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/contexts/auth-context";
import { taskPerformanceService } from "@/services/task-performance.service";
import type { TaskAssignee, TaskItem, TaskPriority, TaskStatus } from "@/types/task-performance";

const fieldClass =
  "mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring";

export function TaskManagementView() {
  const { context, hasPermission } = useAuth();
  const organizationId = context?.active_organization.id;
  const canCreate = hasPermission("tasks.items:create");
  const canEdit = hasPermission("tasks.items:edit");
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [assignees, setAssignees] = useState<TaskAssignee[]>([]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [dueDate, setDueDate] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const loadSequence = useRef(0);

  const loadData = useCallback(async () => {
    const requestId = ++loadSequence.current;
    if (!organizationId) {
      setTasks([]);
      setAssignees([]);
      setLoading(false);
      return;
    }
    setTasks([]);
    setAssignees([]);
    setLoading(true);
    setError(null);
    try {
      const taskRows = await taskPerformanceService.listTasks();
      if (requestId !== loadSequence.current) return;
      setTasks(taskRows);
      if (canCreate) {
        const people = await taskPerformanceService.listAssignees();
        if (requestId !== loadSequence.current) return;
        setAssignees(people);
        setAssigneeId((current) => current || people.find((person) => person.is_self)?.id || "");
      }
    } catch (loadError) {
      if (requestId === loadSequence.current) {
        setError(loadError instanceof Error ? loadError.message : "Could not load tasks.");
      }
    } finally {
      if (requestId === loadSequence.current) setLoading(false);
    }
  }, [canCreate, organizationId]);

  useEffect(() => {
    void loadData();
    return () => {
      loadSequence.current += 1;
    };
  }, [loadData]);

  const createTask = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await taskPerformanceService.createTask({
        title,
        description: description || undefined,
        assigned_employee_id: assigneeId || undefined,
        priority,
        due_date: dueDate || undefined,
      });
      setTitle("");
      setDescription("");
      setDueDate("");
      await loadData();
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Could not create task.");
    } finally {
      setSaving(false);
    }
  };

  const updateStatus = async (task: TaskItem, status: TaskStatus) => {
    setError(null);
    try {
      await taskPerformanceService.updateTask(task.id, { status });
      await loadData();
    } catch (updateError) {
      setError(updateError instanceof Error ? updateError.message : "Could not update task.");
    }
  };

  const openCount = tasks.filter((task) => task.status !== "completed").length;
  const overdueCount = tasks.filter(
    (task) => task.status !== "completed" && task.due_date && task.due_date < new Date().toISOString().slice(0, 10)
  ).length;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-primary">
            <ClipboardList className="h-5 w-5" />
            <span className="text-xs font-semibold uppercase tracking-[0.18em]">My workspace</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold tracking-tight">Task management</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Track your work and, if you manage a team, assign tasks to direct reports.
          </p>
        </div>
        <Button asChild variant="outline">
          <Link href="/performance"><TrendingUp className="mr-2 h-4 w-4" /> Performance</Link>
        </Button>
      </header>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card><CardContent className="p-5"><p className="text-xs text-muted-foreground">Tasks in your scope</p><p className="mt-2 text-2xl font-bold">{tasks.length}</p></CardContent></Card>
        <Card><CardContent className="p-5"><p className="text-xs text-muted-foreground">Open</p><p className="mt-2 text-2xl font-bold">{openCount}</p></CardContent></Card>
        <Card><CardContent className="p-5"><p className="text-xs text-muted-foreground">Overdue</p><p className="mt-2 text-2xl font-bold text-destructive">{overdueCount}</p></CardContent></Card>
      </div>

      {canCreate && (
        <Card>
          <CardHeader><CardTitle>Create a task</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={createTask} className="grid gap-4 md:grid-cols-2">
              <label className="text-xs text-muted-foreground">
                Title
                <input className={fieldClass} value={title} onChange={(event) => setTitle(event.target.value)} minLength={2} maxLength={180} required />
              </label>
              <label className="text-xs text-muted-foreground">
                Assign to
                <select className={fieldClass} value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)} disabled={assignees.length === 0}>
                  {assignees.map((person) => (
                    <option key={person.id} value={person.id}>{person.full_name}{person.is_self ? " (me)" : ""}</option>
                  ))}
                </select>
              </label>
              <label className="text-xs text-muted-foreground">
                Description
                <textarea className={`${fieldClass} min-h-20 py-2`} value={description} onChange={(event) => setDescription(event.target.value)} maxLength={4000} />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="text-xs text-muted-foreground">
                  Priority
                  <select className={fieldClass} value={priority} onChange={(event) => setPriority(event.target.value as TaskPriority)}>
                    <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option>
                  </select>
                </label>
                <label className="text-xs text-muted-foreground">
                  Due date
                  <input className={fieldClass} type="date" value={dueDate} onChange={(event) => setDueDate(event.target.value)} />
                </label>
              </div>
              <div className="md:col-span-2">
                <Button type="submit" disabled={saving || !assigneeId}>
                  <Plus className="h-4 w-4" /> {saving ? "Creating…" : "Add task"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {error && <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</p>}

      <Card>
        <CardHeader><CardTitle>Tasks</CardTitle></CardHeader>
        <CardContent>
          {loading ? <p className="text-sm text-muted-foreground">Loading tasks…</p> : tasks.length === 0 ? (
            <p className="text-sm text-muted-foreground">No tasks yet. Create one to start tracking work.</p>
          ) : (
            <div className="divide-y divide-border">
              {tasks.map((task) => (
                <article key={task.id} className="flex flex-wrap items-center justify-between gap-4 py-4 first:pt-0 last:pb-0">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-semibold">{task.title}</h2>
                      <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] uppercase">{task.priority}</span>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {task.is_self ? "Assigned to you" : `Assigned to ${task.employee_name}`}
                      {task.due_date ? ` · Due ${task.due_date}` : ""}
                    </p>
                    {task.description && <p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{task.description}</p>}
                  </div>
                  {canEdit ? (
                    <select aria-label={`Status for ${task.title}`} className="h-9 rounded-md border border-input bg-background px-3 text-xs" value={task.status} onChange={(event) => void updateStatus(task, event.target.value as TaskStatus)}>
                      <option value="todo">To do</option>
                      <option value="in_progress">In progress</option>
                      <option value="completed">Completed</option>
                    </select>
                  ) : <span className="rounded-full border px-3 py-1 text-xs">{task.status.replace("_", " ")}</span>}
                </article>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
