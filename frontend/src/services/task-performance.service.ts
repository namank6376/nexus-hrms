import { apiRequest } from "@/services/api-client";
import type {
  PerformanceEmployee,
  PerformanceKPICreatePayload,
  TaskAssignee,
  TaskCreatePayload,
  TaskItem,
  TaskStatus,
} from "@/types/task-performance";

export const taskPerformanceService = {
  listTasks(employeeId?: string) {
    const query = employeeId ? `?employee_id=${encodeURIComponent(employeeId)}` : "";
    return apiRequest<TaskItem[]>(`/tasks${query}`);
  },
  listAssignees() {
    return apiRequest<TaskAssignee[]>("/tasks/assignees");
  },
  createTask(payload: TaskCreatePayload) {
    return apiRequest<TaskItem>("/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateTask(id: string, payload: { status: TaskStatus }) {
    return apiRequest<TaskItem>(`/tasks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  getPerformance(employeeId?: string) {
    const query = employeeId ? `?employee_id=${encodeURIComponent(employeeId)}` : "";
    return apiRequest<PerformanceEmployee[]>(`/performance${query}`);
  },
  createKPI(payload: PerformanceKPICreatePayload) {
    return apiRequest("/performance/kpis", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
