"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRightLeft,
  Award,
  CheckCircle2,
  Download,
  FileText,
  Lock,
  ShieldCheck,
  TrendingUp,
  Upload,
  UserCog,
  UserMinus,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { formatDateTime } from "@/lib/utils";
import { ApiClientError } from "@/services/api-client";
import { employeeService } from "@/services/employee.service";
import { organizationService } from "@/services/organization.service";
import type { Designation, EmployeeDetail, EmployeeSummary } from "@/types/employee";
import type { Department, Location } from "@/types/organization";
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

export function EmployeeProfileView({ employeeId }: { employeeId: string }) {
  const { context, hasPermission } = useAuth();
  const orgId = context?.active_organization.id;

  const canEdit = hasPermission("employees.profile:edit");
  const canOffboard = hasPermission("employees.profile:delete");

  const [emp, setEmp] = useState<EmployeeDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const [locations, setLocations] = useState<Location[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [designations, setDesignations] = useState<Designation[]>([]);
  const [allEmployees, setAllEmployees] = useState<EmployeeSummary[]>([]);

  // Lifecycle modals
  const [modal, setModal] = useState<"edit" | "transfer" | "promote" | "manager" | "offboard" | null>(null);
  const [reason, setReason] = useState("");
  const [targetLocId, setTargetLocId] = useState("");
  const [targetDeptId, setTargetDeptId] = useState("");
  const [targetDesigId, setTargetDesigId] = useState("");
  const [targetMgrId, setTargetMgrId] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [jobGrade, setJobGrade] = useState("");
  const [exitType, setExitType] = useState("resigned");
  const [exitDate, setExitDate] = useState(new Date().toISOString().slice(0, 10));

  // Edit Personal & Contact state
  const [editFirst, setEditFirst] = useState("");
  const [editLast, setEditLast] = useState("");
  const [editPhone, setEditPhone] = useState("");
  const [editPersonalEmail, setEditPersonalEmail] = useState("");
  const [editMarital, setEditMarital] = useState("");

  // Document upload state
  const [docTitle, setDocTitle] = useState("");
  const [docCategory, setDocCategory] = useState("certificate");
  const [docFile, setDocFile] = useState<File | null>(null);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const detail = await employeeService.getEmployee(employeeId);
      setEmp(detail);
      setEditFirst(detail.first_name);
      setEditLast(detail.last_name);
      setEditPhone(detail.phone_primary || "");
      setEditPersonalEmail(detail.personal_email || "");
      setEditMarital(detail.marital_status || "");
      setTargetLocId(detail.location_id || "");
      setTargetDeptId(detail.department_id || "");
      setTargetDesigId(detail.designation_id || "");
      setTargetMgrId(detail.manager_employee_id || "");
      setJobTitle(detail.job_title || "");
      setJobGrade(detail.job_grade || "");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Unable to load employee profile.");
    } finally {
      setLoading(false);
    }
  }, [employeeId]);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  useEffect(() => {
    if (!orgId || !canEdit) return;
    Promise.all([
      employeeService.listDesignations().then(setDesignations).catch(() => undefined),
      employeeService.listEmployees({ page: 1, page_size: 100 }).then((r) => setAllEmployees(r.items)).catch(() => undefined),
      hasPermission("organization.structure:view")
        ? organizationService.listLocations(orgId, 1, 100).then((r) => setLocations(r.items)).catch(() => undefined)
        : Promise.resolve(),
      hasPermission("organization.structure:view")
        ? organizationService.listDepartments(orgId, 1, 100).then((r) => setDepartments(r.items)).catch(() => undefined)
        : Promise.resolve(),
    ]);
  }, [orgId, canEdit, hasPermission]);

  const handleSaveBasicEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emp) return;
    try {
      const updated = await employeeService.updateEmployee(emp.id, {
        profile: {
          first_name: editFirst,
          last_name: editLast,
          phone_primary: editPhone || null,
          personal_email: editPersonalEmail || null,
          marital_status: editMarital || null,
        },
      });
      setEmp(updated);
      setModal(null);
      setFeedback({ type: "ok", text: "Profile updated." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Update failed." });
    }
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emp) return;
    try {
      const updated = await employeeService.transferEmployee(emp.id, {
        location_id: targetLocId || null,
        department_id: targetDeptId || null,
        reason: reason || "Organizational transfer",
      });
      setEmp(updated);
      setModal(null);
      setReason("");
      setFeedback({ type: "ok", text: "Employee transferred and lifecycle record added." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Transfer failed." });
    }
  };

  const handlePromote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emp) return;
    try {
      const updated = await employeeService.promoteEmployee(emp.id, {
        designation_id: targetDesigId || null,
        job_title: jobTitle || undefined,
        job_grade: jobGrade || undefined,
        reason: reason || "Merit promotion",
      });
      setEmp(updated);
      setModal(null);
      setReason("");
      setFeedback({ type: "ok", text: "Promotion recorded." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Promotion failed." });
    }
  };

  const handleManagerChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emp) return;
    try {
      const updated = await employeeService.changeManager(emp.id, {
        manager_employee_id: targetMgrId || null,
        reason: reason || "Reporting line realignment",
      });
      setEmp(updated);
      setModal(null);
      setReason("");
      setFeedback({ type: "ok", text: "Reporting manager updated." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Manager update failed." });
    }
  };

  const handleOffboard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emp) return;
    try {
      const updated = await employeeService.offboardEmployee(emp.id, {
        exit_type: exitType,
        exit_date: exitDate,
        notice_period_days: emp.notice_period_days,
        suspend_login_immediately: false,
        reason: reason || "Employee exit",
      });
      setEmp(updated);
      setModal(null);
      setReason("");
      setFeedback({ type: "ok", text: "Offboarding workflow initiated." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Offboarding failed." });
    }
  };

  const handleVerify = async () => {
    if (!emp) return;
    try {
      const updated = await employeeService.verifyEmployee(emp.id, {
        is_verified: !emp.is_verified,
        notes: !emp.is_verified ? "Verified by HR" : "Verification revoked",
      });
      setEmp(updated);
      setFeedback({ type: "ok", text: updated.is_verified ? "Profile verified." : "Verification cleared." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Action failed." });
    }
  };

  const handleUploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emp || !docFile || !docTitle) return;
    try {
      await employeeService.uploadDocument(emp.id, docTitle, docCategory, docFile);
      setDocTitle("");
      setDocFile(null);
      setFeedback({ type: "ok", text: "Document uploaded & checksummed." });
      await loadProfile();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiClientError ? err.message : "Upload failed." });
    }
  };

  if (loading) {
    return <div className="text-sm text-muted-foreground py-8">Loading 27-section employee profile...</div>;
  }

  if (errorMsg || !emp) {
    return (
      <Card className="max-w-lg mx-auto mt-8 border-destructive/40">
        <CardHeader>
          <CardTitle className="text-destructive">Access / Load Error</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <p>{errorMsg || "Employee record not found."}</p>
          <Button asChild variant="outline" size="sm">
            <Link href="/employees">Back to Directory</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            href="/employees"
            className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Employee Directory
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">{emp.full_name}</h1>
            <Badge variant="secondary" className="font-mono">{emp.employee_id_number}</Badge>
            <Badge variant={emp.employment_status === "active" ? "success" : "warning"}>
              {emp.employment_status}
            </Badge>
            {emp.is_verified && (
              <Badge variant="success">
                <ShieldCheck className="h-3 w-3 mr-1" /> Verified
              </Badge>
            )}
          </div>
          <p className="text-sm text-muted-foreground">
            {emp.job_title || emp.designation_name || "Staff"} · {emp.department_name || "Unassigned"} ·{" "}
            {emp.location_name || "Remote"} ({emp.work_mode})
          </p>
        </div>

        {(canEdit || canOffboard) && (
          <div className="flex flex-wrap gap-2">
            {canEdit && (
              <>
                <Button type="button" variant="outline" size="sm" onClick={() => setModal("edit")}>
                  Edit Profile
                </Button>
                <Button type="button" variant="outline" size="sm" onClick={() => setModal("transfer")}>
                  <ArrowRightLeft className="h-3.5 w-3.5" /> Transfer
                </Button>
                <Button type="button" variant="outline" size="sm" onClick={() => setModal("promote")}>
                  <TrendingUp className="h-3.5 w-3.5" /> Promote
                </Button>
                <Button type="button" variant="outline" size="sm" onClick={() => setModal("manager")}>
                  <UserCog className="h-3.5 w-3.5" /> Manager
                </Button>
                <Button type="button" variant="outline" size="sm" onClick={handleVerify}>
                  <ShieldCheck className="h-3.5 w-3.5" /> {emp.is_verified ? "Unverify" : "Verify"}
                </Button>
              </>
            )}
            {canOffboard && (
              <Button type="button" variant="destructive" size="sm" onClick={() => setModal("offboard")}>
                <UserMinus className="h-3.5 w-3.5" /> Offboard
              </Button>
            )}
          </div>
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

      <Tabs defaultValue="personal">
        <TabsList className="flex-wrap h-auto">
          <TabsTrigger value="personal">1–4. Personal & Contacts</TabsTrigger>
          <TabsTrigger value="employment">5–12. Job, Hierarchy & Dates</TabsTrigger>
          <TabsTrigger value="compensation">13–16. Salary, Bank & Tax</TabsTrigger>
          <TabsTrigger value="credentials">17–20. Docs, Education & Skills</TabsTrigger>
          <TabsTrigger value="records">21–26. Performance, Assets & Records</TabsTrigger>
          <TabsTrigger value="lifecycle">27. Lifecycle History ({emp.lifecycle_history.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="personal">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader><CardTitle>1. Personal Information</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-2 gap-3 text-xs">
                <div><span className="text-muted-foreground">Full Name:</span><div className="font-medium mt-0.5">{emp.first_name} {emp.middle_name || ""} {emp.last_name}</div></div>
                <div><span className="text-muted-foreground">Gender:</span><div className="font-medium mt-0.5">{emp.gender || "—"}</div></div>
                <div><span className="text-muted-foreground">Date of Birth:</span><div className="font-medium mt-0.5">{emp.date_of_birth || "—"}</div></div>
                <div><span className="text-muted-foreground">Marital Status:</span><div className="font-medium mt-0.5">{emp.marital_status || "—"}</div></div>
                <div><span className="text-muted-foreground">Nationality:</span><div className="font-medium mt-0.5">{emp.nationality || "—"}</div></div>
                <div><span className="text-muted-foreground">Blood Group:</span><div className="font-medium mt-0.5">{emp.blood_group || "—"}</div></div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>3. Contact & 4. Emergency Contacts</CardTitle></CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div className="grid grid-cols-2 gap-3">
                  <div><span className="text-muted-foreground">Work Email:</span><div className="font-medium mt-0.5">{emp.work_email}</div></div>
                  <div><span className="text-muted-foreground">Personal Email:</span><div className="font-medium mt-0.5">{emp.personal_email || "—"}</div></div>
                  <div><span className="text-muted-foreground">Primary Phone:</span><div className="font-medium mt-0.5">{emp.phone_primary || "—"}</div></div>
                  <div><span className="text-muted-foreground">Location Address:</span><div className="font-medium mt-0.5">{JSON.stringify(emp.current_address)}</div></div>
                </div>
                <div className="border-t pt-3">
                  <div className="font-semibold mb-1.5">Emergency Contacts</div>
                  {emp.emergency_contacts.length === 0 ? (
                    <div className="text-muted-foreground">No emergency contacts recorded.</div>
                  ) : (
                    emp.emergency_contacts.map((ec, idx) => (
                      <div key={idx} className="rounded bg-muted/40 p-2 mb-1">
                        {String(ec.name || "")} ({String(ec.relationship || "")}) · {String(ec.phone || "")}
                      </div>
                    ))
                  )}
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="employment">
          <Card>
            <CardHeader>
              <CardTitle>2 & 5–12. Employment, Hierarchy, Location & Tenure Dates</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4 text-xs">
              <div><span className="text-muted-foreground">2. Employee ID:</span><div className="font-mono font-semibold mt-0.5">{emp.employee_id_number}</div></div>
              <div><span className="text-muted-foreground">5. Job Title / Grade:</span><div className="font-medium mt-0.5">{emp.job_title || "—"} ({emp.job_grade || "—"})</div></div>
              <div><span className="text-muted-foreground">6. Department:</span><div className="font-medium mt-0.5">{emp.department_name || "—"}</div></div>
              <div><span className="text-muted-foreground">6. Designation:</span><div className="font-medium mt-0.5">{emp.designation_name || "—"}</div></div>
              <div>
                <span className="text-muted-foreground">7. Reporting Manager:</span>
                <div className="font-medium mt-0.5">
                  {emp.manager_employee_id ? (
                    <Link href={`/employees/${emp.manager_employee_id}`} className="text-primary hover:underline">
                      {emp.manager_name}
                    </Link>
                  ) : (
                    "Root / Executive"
                  )}
                </div>
              </div>
              <div><span className="text-muted-foreground">Direct Reports:</span><div className="font-medium mt-0.5">{emp.direct_reports_count}</div></div>
              <div><span className="text-muted-foreground">8. Work Location:</span><div className="font-medium mt-0.5">{emp.location_name || "—"} ({emp.work_mode})</div></div>
              <div><span className="text-muted-foreground">Legal Entity:</span><div className="font-medium mt-0.5">{emp.legal_entity_name || "—"}</div></div>
              <div><span className="text-muted-foreground">9. Employment Type:</span><div className="font-medium mt-0.5 capitalize">{emp.employment_type.replace("_", " ")}</div></div>
              <div><span className="text-muted-foreground">10. Joining Date:</span><div className="font-medium mt-0.5">{emp.joining_date}</div></div>
              <div><span className="text-muted-foreground">11. Probation Period:</span><div className="font-medium mt-0.5">{emp.probation_period_days} days (ends {emp.probation_end_date || "—"})</div></div>
              <div><span className="text-muted-foreground">12. Confirmation Date:</span><div className="font-medium mt-0.5">{emp.confirmation_date || "Pending"}</div></div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="compensation">
          {!emp.compensation_authorized ? (
            <Card className="border-amber-300/60">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-amber-700 dark:text-amber-400">
                  <Lock className="h-4 w-4" />
                  13–16. Restricted Compensation, Bank, Tax & Statutory Information
                </CardTitle>
                <CardDescription>
                  Redacted by backend field-level RBAC. Requires `employees.compensation:view` authorization.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card>
                <CardHeader><CardTitle>13. Salary Structure</CardTitle></CardHeader>
                <CardContent className="text-xs font-mono bg-muted/30 p-4 rounded-b-lg">
                  <pre className="whitespace-pre-wrap">{JSON.stringify(emp.salary_structure || {}, null, 2)}</pre>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>14. Bank Details</CardTitle></CardHeader>
                <CardContent className="text-xs font-mono bg-muted/30 p-4 rounded-b-lg">
                  <pre className="whitespace-pre-wrap">{JSON.stringify(emp.bank_details || {}, null, 2)}</pre>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>15. Tax Information</CardTitle></CardHeader>
                <CardContent className="text-xs font-mono bg-muted/30 p-4 rounded-b-lg">
                  <pre className="whitespace-pre-wrap">{JSON.stringify(emp.tax_info || {}, null, 2)}</pre>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>16. Statutory Information</CardTitle></CardHeader>
                <CardContent className="text-xs font-mono bg-muted/30 p-4 rounded-b-lg">
                  <pre className="whitespace-pre-wrap">{JSON.stringify(emp.statutory_info || {}, null, 2)}</pre>
                </CardContent>
              </Card>
            </div>
          )}
        </TabsContent>

        <TabsContent value="credentials">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-primary" />
                  17. Documents & Certificates ({emp.documents.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {canEdit && (
                  <form onSubmit={handleUploadDoc} className="space-y-2 border-b pb-4">
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        placeholder="Document title"
                        value={docTitle}
                        onChange={(e) => setDocTitle(e.target.value)}
                        required
                      />
                      <select
                        value={docCategory}
                        onChange={(e) => setDocCategory(e.target.value)}
                        className="flex h-9 rounded-md border bg-card px-2 text-xs"
                      >
                        <option value="certificate">Certificate</option>
                        <option value="offer_letter">Offer Letter</option>
                        <option value="contract">Contract</option>
                        <option value="kyc">KYC / ID</option>
                      </select>
                    </div>
                    <div className="flex gap-2">
                      <Input type="file" onChange={(e) => setDocFile(e.target.files?.[0] || null)} />
                      <Button type="submit" size="sm" disabled={!docFile || !docTitle}>
                        <Upload className="h-3.5 w-3.5" /> Upload
                      </Button>
                    </div>
                  </form>
                )}

                {emp.documents.length === 0 ? (
                  <div className="text-xs text-muted-foreground">No documents uploaded yet.</div>
                ) : (
                  <div className="divide-y text-xs">
                    {emp.documents.map((d) => (
                      <div key={d.id} className="py-2 flex items-center justify-between gap-2">
                        <div>
                          <div className="font-medium">{d.title}</div>
                          <div className="text-muted-foreground">
                            {d.document_category} · {d.file_name} ({Math.round(d.file_size_bytes / 1024)} KB)
                          </div>
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => employeeService.downloadDocument(emp.id, d.id, d.file_name)}
                        >
                          <Download className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Award className="h-4 w-4 text-primary" />
                  18–20. Education, Experience & Skills
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <div className="font-semibold mb-1">18. Education Details</div>
                  <pre className="rounded bg-muted/40 p-2 overflow-x-auto">{JSON.stringify(emp.education_details, null, 2)}</pre>
                </div>
                <div>
                  <div className="font-semibold mb-1">19. Experience History</div>
                  <pre className="rounded bg-muted/40 p-2 overflow-x-auto">{JSON.stringify(emp.experience_history, null, 2)}</pre>
                </div>
                <div>
                  <div className="font-semibold mb-1">20. Skills & Certifications</div>
                  <div className="flex flex-wrap gap-1.5 mt-1">
                    {emp.skills_certifications.map((s, i) => (
                      <Badge key={i} variant="secondary">
                        {String(s.name || "")} · {String(s.level || "")}
                      </Badge>
                    ))}
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="records">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <Card>
              <CardHeader><CardTitle>21. Performance & 26. Assets Assigned</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div>
                  <div className="font-semibold mb-1">Performance History</div>
                  <pre className="rounded bg-muted/40 p-2">{JSON.stringify(emp.performance_history, null, 2)}</pre>
                </div>
                <div>
                  <div className="font-semibold mb-1">Assets Assigned</div>
                  <pre className="rounded bg-muted/40 p-2">{JSON.stringify(emp.assets_assigned, null, 2)}</pre>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>22–25. Operational Summaries & Disciplinary</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="rounded border p-2.5">
                  <div className="font-semibold">22–24. Attendance / Leave / Payroll Modules</div>
                  <div className="text-muted-foreground mt-0.5">
                    Linked operational ledgers activate incrementally in Phases 3–5.
                  </div>
                </div>
                <div>
                  <div className="font-semibold mb-1">25. Disciplinary Records</div>
                  {emp.disciplinary_records === null ? (
                    <div className="text-amber-600 dark:text-amber-400">Redacted — HR / Admin / Self only.</div>
                  ) : (
                    <pre className="rounded bg-muted/40 p-2">{JSON.stringify(emp.disciplinary_records, null, 2)}</pre>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="lifecycle">
          <Card>
            <CardHeader>
              <CardTitle>27. Employee Lifecycle History</CardTitle>
              <CardDescription>Immutable timeline of hires, transfers, promotions, manager changes, and exits.</CardDescription>
            </CardHeader>
            <CardContent className="divide-y text-xs">
              {emp.lifecycle_history.map((rec) => (
                <div key={rec.id} className="py-3 flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge>{rec.event_type.toUpperCase()}</Badge>
                      <span className="font-medium">Effective {rec.effective_date}</span>
                    </div>
                    <div className="text-muted-foreground mt-1">{rec.reason || "—"}</div>
                    <div className="font-mono text-[11px] text-muted-foreground mt-1">
                      Changes: {JSON.stringify(rec.new_values)}
                    </div>
                  </div>
                  <span className="text-muted-foreground">{formatDateTime(rec.created_at)}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Edit Modal */}
      <Dialog open={modal === "edit"} onOpenChange={(o) => !o && setModal(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Edit Personal & Contact Info</DialogTitle></DialogHeader>
          <form onSubmit={handleSaveBasicEdit} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div><Label>First Name</Label><Input value={editFirst} onChange={(e) => setEditFirst(e.target.value)} required /></div>
              <div><Label>Last Name</Label><Input value={editLast} onChange={(e) => setEditLast(e.target.value)} required /></div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Primary Phone</Label><Input value={editPhone} onChange={(e) => setEditPhone(e.target.value)} /></div>
              <div><Label>Marital Status</Label><Input value={editMarital} onChange={(e) => setEditMarital(e.target.value)} /></div>
            </div>
            <div><Label>Personal Email</Label><Input value={editPersonalEmail} onChange={(e) => setEditPersonalEmail(e.target.value)} /></div>
            <Button type="submit" className="w-full">Save Profile Changes</Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Transfer Modal */}
      <Dialog open={modal === "transfer"} onOpenChange={(o) => !o && setModal(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Transfer Employee</DialogTitle></DialogHeader>
          <form onSubmit={handleTransfer} className="space-y-3">
            <div>
              <Label>Target Location</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" value={targetLocId} onChange={(e) => setTargetLocId(e.target.value)}>
                <option value="">Unchanged</option>
                {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
            </div>
            <div>
              <Label>Target Department</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" value={targetDeptId} onChange={(e) => setTargetDeptId(e.target.value)}>
                <option value="">Unchanged</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div><Label>Reason</Label><Input value={reason} onChange={(e) => setReason(e.target.value)} required /></div>
            <Button type="submit" className="w-full">Confirm Transfer</Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Promote Modal */}
      <Dialog open={modal === "promote"} onOpenChange={(o) => !o && setModal(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Promote Employee</DialogTitle></DialogHeader>
          <form onSubmit={handlePromote} className="space-y-3">
            <div>
              <Label>New Designation</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" value={targetDesigId} onChange={(e) => setTargetDesigId(e.target.value)}>
                <option value="">Keep current</option>
                {designations.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label>New Job Title</Label><Input value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} /></div>
              <div><Label>New Grade</Label><Input value={jobGrade} onChange={(e) => setJobGrade(e.target.value)} /></div>
            </div>
            <div><Label>Reason</Label><Input value={reason} onChange={(e) => setReason(e.target.value)} required /></div>
            <Button type="submit" className="w-full">Confirm Promotion</Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Change Manager Modal */}
      <Dialog open={modal === "manager"} onOpenChange={(o) => !o && setModal(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Change Reporting Manager</DialogTitle></DialogHeader>
          <form onSubmit={handleManagerChange} className="space-y-3">
            <div>
              <Label>New Reporting Manager</Label>
              <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" value={targetMgrId} onChange={(e) => setTargetMgrId(e.target.value)}>
                <option value="">None (Root)</option>
                {allEmployees.filter((e) => e.id !== emp.id).map((e) => (
                  <option key={e.id} value={e.id}>{e.full_name} ({e.employee_id_number})</option>
                ))}
              </select>
            </div>
            <div><Label>Reason</Label><Input value={reason} onChange={(e) => setReason(e.target.value)} required /></div>
            <Button type="submit" className="w-full">Update Reporting Line</Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Offboard Modal */}
      <Dialog open={modal === "offboard"} onOpenChange={(o) => !o && setModal(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Employee Exit & Offboarding</DialogTitle>
            <DialogDescription>Marks exit date and updates employment status.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleOffboard} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Exit Type</Label>
                <select className="flex h-9 w-full rounded-md border bg-card px-3 text-xs" value={exitType} onChange={(e) => setExitType(e.target.value)}>
                  <option value="resigned">Resigned</option>
                  <option value="terminated">Terminated</option>
                  <option value="retired">Retired</option>
                </select>
              </div>
              <div><Label>Last Working / Exit Date</Label><Input type="date" value={exitDate} onChange={(e) => setExitDate(e.target.value)} required /></div>
            </div>
            <div><Label>Exit Reason</Label><Input value={reason} onChange={(e) => setReason(e.target.value)} required /></div>
            <Button type="submit" variant="destructive" className="w-full">Confirm Offboarding</Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
