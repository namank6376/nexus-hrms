export type TaskStatus = "todo" | "in_progress" | "completed";
export type TaskPriority = "low" | "medium" | "high";

export interface TaskItem {
  id: string;
  assigned_employee_id: string;
  is_self: boolean;
  employee_name: string;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface TaskAssignee {
  id: string;
  full_name: string;
  is_self: boolean;
}

export interface TaskCreatePayload {
  title: string;
  description?: string;
  assigned_employee_id?: string;
  priority: TaskPriority;
  due_date?: string;
}

export interface PerformanceKPI {
  id: string;
  title: string;
  period_start: string;
  period_end: string;
  rating: number;
  target: string | null;
  actual: string | null;
  notes: string | null;
  created_at: string;
}

export interface PerformanceEmployee {
  employee_id: string;
  employee_name: string;
  is_self: boolean;
  task_total: number;
  task_completed: number;
  task_overdue: number;
  task_completion_percent: number;
  kpis: PerformanceKPI[];
}

export interface PerformanceKPICreatePayload {
  employee_id: string;
  title: string;
  period_start: string;
  period_end: string;
  rating: number;
  target?: string;
  actual?: string;
  notes?: string;
}
