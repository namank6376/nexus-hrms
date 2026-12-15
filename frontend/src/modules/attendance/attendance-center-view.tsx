"use client";

import { type FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, CalendarDays, Check, Clock3, ReceiptText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { useAuth } from "@/contexts/auth-context";
import { attendanceService } from "@/services/attendance.service";
import type {
  AttendanceCalendar,
  AttendanceCenterRequest,
  AttendanceCenterRequestPayload,
  AttendanceEventCategory,
} from "@/types/attendance";

type RequestForm = {
  leave_type: string;
  start_date: string;
  end_date: string;
  work_date: string;
  check_in: string;
  check_out: string;
  expense_date: string;
  expense_category: string;
  description: string;
  amount: string;
  currency: string;
  reason: string;
};

const initialForm: RequestForm = {
  leave_type: "annual",
  start_date: "",
  end_date: "",
  work_date: "",
  check_in: "",
  check_out: "",
  expense_date: "",
  expense_category: "travel",
  description: "",
  amount: "",
  currency: "USD",
  reason: "",
};

const categoryStyles: Record<AttendanceEventCategory, string> = {
  present: "bg-emerald-500",
  leave: "bg-violet-500",
};

const categoryNames: Record<string, string> = {
  present: "Present",
  leave: "Approved leave",
  absent: "Absent · schedule required",
  late: "Late · schedule required",
  holiday: "Holiday · calendar required",
};

const labelClass = "mb-1.5 block text-xs text-muted-foreground";
const fieldClass = "w-full rounded-md border border-input bg-card px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring";

function localDateKey(value: Date) {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function requestTypeLabel(type: AttendanceCenterRequest["request_type"]) {
  return type === "regularization"
    ? "Attendance regularization"
    : type === "reimbursement"
      ? "Reimbursement"
      : "Leave request";
}

export function AttendanceCenterView() {
  const { hasPermission } = useAuth();
  const now = new Date();
  const [month, setMonth] = useState(new Date(now.getFullYear(), now.getMonth(), 1));
  const [selectedDate, setSelectedDate] = useState(localDateKey(now));
  const [calendar, setCalendar] = useState<AttendanceCalendar | null>(null);
  const [requests, setRequests] = useState<AttendanceCenterRequest[]>([]);
  const [formType, setFormType] = useState<"leave" | "regularization" | "reimbursement">("leave");
  const [form, setForm] = useState<RequestForm>(initialForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canCreateLeave = hasPermission("leave.requests:create");
  const canCreateRegularization = hasPermission("attendance.records:create");
  const canCreateReimbursement = hasPermission("expenses.claims:create");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [nextCalendar, nextRequests] = await Promise.all([
        attendanceService.getCalendar(month.getFullYear(), month.getMonth() + 1),
        attendanceService.listRequests(),
      ]);
      setCalendar(nextCalendar);
      setRequests(nextRequests);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load attendance center.");
    } finally {
      setLoading(false);
    }
  }, [month]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const eventsByDate = useMemo(() => {
    const grouped = new Map<string, NonNullable<AttendanceCalendar["events"]>>();
    for (const event of calendar?.events ?? []) {
      grouped.set(event.date, [...(grouped.get(event.date) ?? []), event]);
    }
    return grouped;
  }, [calendar]);

  const gridDays = useMemo(() => {
    const firstWeekday = month.getDay();
    const dayCount = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
    const count = Math.ceil((firstWeekday + dayCount) / 7) * 7;
    return Array.from(
      { length: count },
      (_, index) => new Date(month.getFullYear(), month.getMonth(), index - firstWeekday + 1)
    );
  }, [month]);

  const selectedEvents = eventsByDate.get(selectedDate) ?? [];
  const visibleFormTypes = [
    ...(canCreateLeave ? (["leave"] as const) : []),
    ...(canCreateRegularization ? (["regularization"] as const) : []),
    ...(canCreateReimbursement ? (["reimbursement"] as const) : []),
  ];

  const updateForm = (key: keyof RequestForm, value: string) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const submitRequest = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    const payload: AttendanceCenterRequestPayload = { reason: form.reason };
    try {
      if (formType === "leave") {
        Object.assign(payload, {
          leave_type: form.leave_type,
          start_date: form.start_date,
          end_date: form.end_date,
        });
        await attendanceService.createLeaveRequest(payload);
      } else if (formType === "regularization") {
        Object.assign(payload, {
          work_date: form.work_date,
          requested_check_in_at: form.check_in
            ? new Date(form.check_in).toISOString()
            : undefined,
          requested_check_out_at: form.check_out
            ? new Date(form.check_out).toISOString()
            : undefined,
        });
        await attendanceService.createRegularizationRequest(payload);
      } else {
        Object.assign(payload, {
          expense_date: form.expense_date,
          expense_category: form.expense_category,
          description: form.description,
          amount: form.amount,
          currency: form.currency,
        });
        await attendanceService.createReimbursementRequest(payload);
      }
      setForm(initialForm);
      setNotice("Request submitted for your reporting manager's review.");
      await loadData();
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Unable to submit request.");
    } finally {
      setSaving(false);
    }
  };

  const decide = async (request: AttendanceCenterRequest, decision: "approved" | "rejected") => {
    setError(null);
    setNotice(null);
    try {
      await attendanceService.decideRequest(request.id, decision);
      setNotice(`Request ${decision}.`);
      await loadData();
    } catch (decisionError) {
      setError(decisionError instanceof Error ? decisionError.message : "Unable to update request.");
    }
  };

  const changeMonth = (amount: number) => {
    const nextMonth = new Date(month.getFullYear(), month.getMonth() + amount, 1);
    setMonth(nextMonth);
    setSelectedDate(localDateKey(nextMonth));
  };

  const renderFormFields = () => {
    if (formType === "leave") {
      return (
        <>
          <label className={labelClass}>Leave category</label>
          <select
            className={fieldClass}
            value={form.leave_type}
            onChange={(event) => updateForm("leave_type", event.target.value)}
          >
            <option value="annual">Annual</option>
            <option value="sick">Sick</option>
            <option value="personal">Personal</option>
            <option value="unpaid">Unpaid</option>
            <option value="other">Other</option>
          </select>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label className={labelClass}>Start date</Label>
              <Input required type="date" value={form.start_date} onChange={(event) => updateForm("start_date", event.target.value)} />
            </div>
            <div>
              <Label className={labelClass}>End date</Label>
              <Input required type="date" value={form.end_date} onChange={(event) => updateForm("end_date", event.target.value)} />
            </div>
          </div>
        </>
      );
    }
    if (formType === "regularization") {
      return (
        <>
          <div>
            <Label className={labelClass}>Work date</Label>
            <Input required type="date" value={form.work_date} onChange={(event) => updateForm("work_date", event.target.value)} />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label className={labelClass}>Correct check-in time</Label>
              <Input type="datetime-local" value={form.check_in} onChange={(event) => updateForm("check_in", event.target.value)} />
            </div>
            <div>
              <Label className={labelClass}>Correct check-out time</Label>
              <Input type="datetime-local" value={form.check_out} onChange={(event) => updateForm("check_out", event.target.value)} />
            </div>
          </div>
          <p className="text-xs text-muted-foreground">
            Provide at least one corrected punch. The manager-approved entry is marked as manual, not geofence-verified.
          </p>
        </>
      );
    }
    return (
      <>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label className={labelClass}>Expense date</Label>
            <Input required type="date" value={form.expense_date} onChange={(event) => updateForm("expense_date", event.target.value)} />
          </div>
          <div>
            <Label className={labelClass}>Category</Label>
            <select
              className={fieldClass}
              value={form.expense_category}
              onChange={(event) => updateForm("expense_category", event.target.value)}
            >
              {["travel", "meals", "supplies", "accommodation", "transport", "other"].map((item) => (
                <option key={item} value={item}>{item[0].toUpperCase() + item.slice(1)}</option>
              ))}
            </select>
          </div>
        </div>
        <div>
          <Label className={labelClass}>Description</Label>
          <Input required maxLength={240} value={form.description} onChange={(event) => updateForm("description", event.target.value)} />
        </div>
        <div className="grid gap-3 sm:grid-cols-[1fr_120px]">
          <div>
            <Label className={labelClass}>Amount</Label>
            <Input required min="0.01" step="0.01" type="number" value={form.amount} onChange={(event) => updateForm("amount", event.target.value)} />
          </div>
          <div>
            <Label className={labelClass}>Currency</Label>
            <Input required minLength={3} maxLength={8} value={form.currency} onChange={(event) => updateForm("currency", event.target.value.toUpperCase())} />
          </div>
        </div>
      </>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-mono uppercase tracking-[0.16em] text-primary">Attendance management</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">Attendance center</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Your attendance calendar, requests, and manager approvals.
          </p>
        </div>
        <div className="flex items-center justify-between gap-2 sm:justify-end">
          <Button variant="outline" size="icon" aria-label="Previous month" onClick={() => changeMonth(-1)}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <span className="min-w-0 flex-1 text-center text-sm font-semibold sm:min-w-36 sm:flex-none">
            {month.toLocaleDateString(undefined, { month: "long", year: "numeric" })}
          </span>
          <Button variant="outline" size="icon" aria-label="Next month" onClick={() => changeMonth(1)}>
            <ArrowRight className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {error && <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
      {notice && <p role="status" className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-600 dark:text-emerald-400">{notice}</p>}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.65fr)]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><CalendarDays className="h-4 w-4 text-primary" />Calendar</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-7 border-l border-t border-border">
              {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((day) => (
                <div key={day} className="border-b border-r border-border p-1 text-center text-[9px] font-medium text-muted-foreground sm:p-2 sm:text-[11px]">{day}</div>
              ))}
              {gridDays.map((day) => {
                const key = localDateKey(day);
                const dayEvents = eventsByDate.get(key) ?? [];
                const inMonth = day.getMonth() === month.getMonth();
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => {
                      setSelectedDate(key);
                      if (!inMonth) {
                        setMonth(new Date(day.getFullYear(), day.getMonth(), 1));
                      }
                    }}
                    aria-label={`${key}, ${dayEvents.length} attendance events`}
                    aria-pressed={selectedDate === key}
                    className={`min-h-[54px] border-b border-r border-border p-1 text-left transition-colors hover:bg-accent/60 sm:min-h-[76px] sm:p-2 ${inMonth ? "" : "text-muted-foreground/50"} ${selectedDate === key ? "bg-primary/10 ring-1 ring-inset ring-primary/60" : ""}`}
                  >
                    <span className="text-[11px] sm:text-xs">{day.getDate()}</span>
                    <span className="mt-1 flex flex-wrap gap-0.5 sm:mt-2 sm:gap-1">
                      {dayEvents.slice(0, 4).map((event, index) => (
                        <span key={`${event.employee_id}-${event.category}-${index}`} className={`h-1.5 w-1.5 rounded-full sm:h-2 sm:w-2 ${categoryStyles[event.category]}`} title={`${event.employee_name}: ${categoryNames[event.category]}`} />
                      ))}
                      {dayEvents.length > 4 && <span className="text-[9px] text-muted-foreground">+{dayEvents.length - 4}</span>}
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2">
              {[
                ["present", "Present"],
                ["leave", "Approved leave"],
                ["absent", "Absent · not inferred"],
                ["late", "Late · not inferred"],
                ["holiday", "Holiday · not configured"],
              ].map(([category, label]) => (
                <span key={category} className="inline-flex items-center gap-2 text-[11px] text-muted-foreground">
                  <span className={`h-2.5 w-2.5 rounded-full ${categoryStyles[category as AttendanceEventCategory] ?? "bg-muted-foreground/40"}`} />
                  {label}
                </span>
              ))}
            </div>
            <p className="mt-3 text-[11px] text-muted-foreground">
              Absent, late, and holiday entries are not inferred until work schedules and holidays are configured.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{new Date(`${selectedDate}T00:00:00`).toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" })}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {loading && <p className="text-sm text-muted-foreground">Loading attendance…</p>}
            {!loading && selectedEvents.length === 0 && (
              <p className="text-sm text-muted-foreground">No attendance or approved leave recorded for this date.</p>
            )}
            {selectedEvents.map((event, index) => (
              <div key={`${event.employee_id}-${event.category}-${index}`} className="rounded-lg border border-border p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold">{categoryNames[event.category]}</span>
                  <span className={`h-2.5 w-2.5 rounded-full ${categoryStyles[event.category]}`} />
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{event.employee_name} · {event.details}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Clock3 className="h-4 w-4 text-primary" />Submit a request</CardTitle>
          </CardHeader>
          <CardContent>
            {visibleFormTypes.length === 0 ? (
              <p className="text-sm text-muted-foreground">Your role does not have permission to submit attendance-center requests.</p>
            ) : (
              <>
                <div className="mb-4 flex flex-wrap gap-2">
                  {visibleFormTypes.map((type) => (
                    <Button key={type} size="sm" variant={formType === type ? "default" : "outline"} onClick={() => setFormType(type)}>
                      {type === "leave" ? "Leave" : type === "regularization" ? "Regularization" : "Reimbursement"}
                    </Button>
                  ))}
                </div>
                <form className="space-y-3" onSubmit={submitRequest}>
                  {renderFormFields()}
                  <div>
                    <Label className={labelClass}>Reason</Label>
                    <textarea
                      required
                      minLength={3}
                      maxLength={2000}
                      rows={3}
                      value={form.reason}
                      onChange={(event) => updateForm("reason", event.target.value)}
                      className={`${fieldClass} resize-y`}
                    />
                  </div>
                  <Button type="submit" disabled={saving}>{saving ? "Submitting…" : "Submit for manager approval"}</Button>
                </form>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><ReceiptText className="h-4 w-4 text-primary" />My requests & approval inbox</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {requests.length === 0 && <p className="text-sm text-muted-foreground">No requests to display.</p>}
            {requests.map((request) => (
              <div key={request.id} className="rounded-lg border border-border p-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold">{requestTypeLabel(request.request_type)}</p>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      {request.employee_name} · {request.start_date && `${request.start_date} – ${request.end_date}`}
                      {request.work_date && ` · ${request.work_date}`}
                      {request.expense_date && ` · ${request.expense_date}`}
                      {request.amount != null && ` · ${request.currency ?? ""} ${request.amount}`}
                    </p>
                  </div>
                  <span className={`rounded-full px-2 py-1 text-[10px] font-semibold uppercase ${request.status === "approved" ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400" : request.status === "rejected" ? "bg-destructive/10 text-destructive" : "bg-amber-500/10 text-amber-600 dark:text-amber-400"}`}>
                    {request.status}
                  </span>
                </div>
                <p className="mt-2 text-xs text-muted-foreground">{request.reason}</p>
                {request.review_note && <p className="mt-2 text-xs">Review note: {request.review_note}</p>}
                {(request.can_approve || request.can_reject) && (
                  <div className="mt-3 flex gap-2">
                    {request.can_approve && (
                      <Button size="sm" onClick={() => void decide(request, "approved")}><Check className="h-3.5 w-3.5" />Approve</Button>
                    )}
                    {request.can_reject && (
                      <Button size="sm" variant="outline" onClick={() => void decide(request, "rejected")}>Reject</Button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
