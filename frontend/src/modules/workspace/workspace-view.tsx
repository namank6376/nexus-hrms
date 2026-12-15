"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  AlertCircle,
  CheckCircle2,
  KeyRound,
  Laptop,
  LogOut,
  Shield,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { formatDateTime } from "@/lib/utils";
import { ApiClientError } from "@/services/api-client";
import { authService } from "@/services/auth.service";
import type { LoginEvent, UserSession } from "@/types/auth";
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

const changePwSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: z.string().min(10, "Minimum 10 characters required"),
    confirm_password: z.string(),
  })
  .refine((d) => d.new_password === d.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match",
  });

export function WorkspaceView() {
  const { context, refreshContext } = useAuth();
  const [sessions, setSessions] = useState<UserSession[]>([]);
  const [loginHistory, setLoginHistory] = useState<LoginEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  // MFA Setup state
  const [mfaModalOpen, setMfaModalOpen] = useState(false);
  const [mfaSetupData, setMfaSetupData] = useState<{ secret: string; provisioning_uri: string } | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [backupCodes, setBackupCodes] = useState<string[] | null>(null);

  // MFA Disable state
  const [disableModalOpen, setDisableModalOpen] = useState(false);
  const [disablePw, setDisablePw] = useState("");
  const [disableCode, setDisableCode] = useState("");

  const pwForm = useForm<z.infer<typeof changePwSchema>>({
    resolver: zodResolver(changePwSchema),
    defaultValues: { current_password: "", new_password: "", confirm_password: "" },
  });

  const loadWorkspaceData = useCallback(async () => {
    setLoading(true);
    try {
      const [sessList, historyList] = await Promise.all([
        authService.listSessions(),
        authService.listMyLoginHistory(),
      ]);
      setSessions(sessList);
      setLoginHistory(historyList);
    } catch {
      // Ignore transient errors
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorkspaceData();
  }, [loadWorkspaceData]);

  const handleRevokeSession = async (sessionId: string) => {
    setFeedback(null);
    try {
      await authService.revokeSession(sessionId);
      setFeedback({ type: "ok", text: "Session revoked successfully." });
      await loadWorkspaceData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to revoke session.",
      });
    }
  };

  const handleRevokeOthers = async () => {
    setFeedback(null);
    try {
      const res = await authService.revokeOtherSessions();
      setFeedback({ type: "ok", text: res.message });
      await loadWorkspaceData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to revoke sessions.",
      });
    }
  };

  const handlePasswordChange = async (values: z.infer<typeof changePwSchema>) => {
    setFeedback(null);
    try {
      const res = await authService.changePassword(values.current_password, values.new_password);
      setFeedback({ type: "ok", text: res.message });
      pwForm.reset();
      await refreshContext();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Password update failed.",
      });
    }
  };

  const startMfaSetup = async () => {
    setFeedback(null);
    setBackupCodes(null);
    setMfaCode("");
    try {
      const setup = await authService.setupMfa();
      setMfaSetupData(setup);
      setMfaModalOpen(true);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Failed to initialize 2FA setup.",
      });
    }
  };

  const confirmMfaEnable = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await authService.enableMfa(mfaCode);
      setBackupCodes(res.backup_codes);
      await refreshContext();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Invalid TOTP verification code.",
      });
    }
  };

  const confirmMfaDisable = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await authService.disableMfa(disablePw, disableCode);
      setDisableModalOpen(false);
      setDisablePw("");
      setDisableCode("");
      setFeedback({ type: "ok", text: res.message });
      await refreshContext();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof ApiClientError ? err.message : "Unable to disable 2FA.",
      });
    }
  };

  if (!context) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">My Workspace & Security</h1>
        <p className="text-sm text-muted-foreground">
          Manage your identity context, active device sessions, TOTP two-factor security, and login history.
        </p>
      </div>

      {feedback && (
        <div
          className={`flex items-center gap-2 rounded-md border p-3 text-xs ${
            feedback.type === "ok"
              ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-300"
              : "border-destructive/40 bg-destructive/10 text-destructive"
          }`}
        >
          {feedback.type === "ok" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      <Tabs defaultValue="sessions">
        <TabsList>
          <TabsTrigger value="sessions">Active Sessions & Devices</TabsTrigger>
          <TabsTrigger value="security">2FA & Password Policy</TabsTrigger>
          <TabsTrigger value="history">Login History</TabsTrigger>
        </TabsList>

        <TabsContent value="sessions">
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle>Active & Recent Device Sessions</CardTitle>
                <CardDescription>
                  Monitor signed-in browsers and remotely terminate suspicious or stale sessions.
                </CardDescription>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={handleRevokeOthers}>
                <LogOut className="h-3.5 w-3.5" />
                Force Logout Other Devices
              </Button>
            </CardHeader>
            <CardContent>
              {loading ? (
                <div className="text-xs text-muted-foreground py-6">Loading sessions...</div>
              ) : (
                <div className="divide-y">
                  {sessions.map((s) => (
                    <div
                      key={s.id}
                      className="py-3.5 flex flex-wrap items-center justify-between gap-4"
                    >
                      <div className="flex items-start gap-3">
                        <Laptop className="h-5 w-5 text-muted-foreground mt-0.5" />
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium">{s.device_name}</span>
                            {s.is_current && <Badge variant="success">Current Session</Badge>}
                            {s.is_suspicious && <Badge variant="warning">New IP / Device</Badge>}
                            {s.revoked_at && <Badge variant="destructive">Revoked</Badge>}
                          </div>
                          <div className="text-xs text-muted-foreground mt-0.5">
                            IP: {s.ip_address || "unknown"} · {s.browser} on {s.os} · Last active{" "}
                            {formatDateTime(s.last_active_at)}
                          </div>
                          {s.revocation_reason && (
                            <div className="text-[11px] text-rose-500 mt-0.5">
                              Reason: {s.revocation_reason}
                            </div>
                          )}
                        </div>
                      </div>

                      {!s.revoked_at && !s.is_current && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => handleRevokeSession(s.id)}
                        >
                          Revoke Session
                        </Button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="security">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="flex items-center gap-2">
                    <Shield className="h-4 w-4 text-primary" />
                    Two-Factor Authentication (TOTP)
                  </CardTitle>
                  <Badge variant={context.mfa_enabled ? "success" : "warning"}>
                    {context.mfa_enabled ? "Enabled" : "Disabled"}
                  </Badge>
                </div>
                <CardDescription>
                  Protect your account with RFC 6238 authenticator codes and single-use backup keys.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                {context.mfa_enabled ? (
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 text-xs">
                      <ShieldCheck className="h-4 w-4" />
                      <span>TOTP hardware/app authenticator is actively protecting sign-ins.</span>
                    </div>
                    <Button
                      type="button"
                      variant="destructive"
                      size="sm"
                      onClick={() => setDisableModalOpen(true)}
                    >
                      Disable 2FA
                    </Button>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400 text-xs">
                      <ShieldAlert className="h-4 w-4" />
                      <span>2FA is currently disabled on your account.</span>
                    </div>
                    <Button type="button" size="sm" onClick={startMfaSetup}>
                      Configure TOTP Authenticator
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <KeyRound className="h-4 w-4 text-primary" />
                  Change Password
                </CardTitle>
                <CardDescription>
                  Enforces complexity rules and prevents reuse of recent passwords.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form
                  onSubmit={pwForm.handleSubmit(handlePasswordChange)}
                  className="space-y-3"
                >
                  <div className="space-y-1">
                    <Label htmlFor="cur-pw">Current Password</Label>
                    <Input id="cur-pw" type="password" {...pwForm.register("current_password")} />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="new-pw">New Password</Label>
                    <Input id="new-pw" type="password" {...pwForm.register("new_password")} />
                    {pwForm.formState.errors.new_password && (
                      <p className="text-xs text-destructive">
                        {pwForm.formState.errors.new_password.message}
                      </p>
                    )}
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="conf-pw">Confirm New Password</Label>
                    <Input id="conf-pw" type="password" {...pwForm.register("confirm_password")} />
                    {pwForm.formState.errors.confirm_password && (
                      <p className="text-xs text-destructive">
                        {pwForm.formState.errors.confirm_password.message}
                      </p>
                    )}
                  </div>
                  <Button type="submit" size="sm" disabled={pwForm.formState.isSubmitting}>
                    {pwForm.formState.isSubmitting ? "Updating..." : "Update Password"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="history">
          <Card>
            <CardHeader>
              <CardTitle>Authentication Event History</CardTitle>
              <CardDescription>
                Every login attempt, method, client IP, and anomaly risk score.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="divide-y text-xs">
                {loginHistory.map((ev) => (
                  <div
                    key={ev.id}
                    className="py-3 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div>
                      <div className="font-medium">
                        {ev.auth_method} · {ev.device_summary || "Client"}
                      </div>
                      <div className="text-muted-foreground mt-0.5">
                        IP: {ev.ip_address || "unknown"} · Identifier: {ev.identifier_attempted}
                        {ev.failure_reason ? ` · ${ev.failure_reason}` : ""}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {ev.is_suspicious && <Badge variant="warning">Suspicious (Risk {ev.risk_score})</Badge>}
                      <Badge variant={ev.outcome === "success" ? "success" : "destructive"}>
                        {ev.outcome}
                      </Badge>
                      <span className="text-muted-foreground">{formatDateTime(ev.created_at)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Enable MFA Dialog */}
      <Dialog open={mfaModalOpen} onOpenChange={setMfaModalOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Configure Two-Factor Authentication</DialogTitle>
            <DialogDescription>
              Add this TOTP secret key into Google Authenticator, Microsoft Authenticator, or 1Password.
            </DialogDescription>
          </DialogHeader>
          {backupCodes ? (
            <div className="space-y-4">
              <div className="text-xs text-emerald-700 dark:text-emerald-300 font-medium">
                2FA Enabled! Save these one-time recovery codes in a secure vault:
              </div>
              <div className="grid grid-cols-2 gap-2 rounded-md border bg-muted p-3 font-mono text-xs">
                {backupCodes.map((c) => (
                  <div key={c}>{c}</div>
                ))}
              </div>
              <Button type="button" className="w-full" onClick={() => setMfaModalOpen(false)}>
                Done
              </Button>
            </div>
          ) : (
            <form onSubmit={confirmMfaEnable} className="space-y-4">
              {mfaSetupData && (
                <div className="space-y-2 rounded-md border bg-muted/50 p-3 text-xs">
                  <div>
                    <span className="text-muted-foreground">Secret Key:</span>{" "}
                    <code className="font-mono font-semibold break-all">{mfaSetupData.secret}</code>
                  </div>
                  <div className="break-all text-[11px] text-muted-foreground">
                    Provisioning URI: {mfaSetupData.provisioning_uri}
                  </div>
                </div>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="totp-verify">Enter 6-Digit Verification Code</Label>
                <Input
                  id="totp-verify"
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="123456"
                  required
                />
              </div>
              <Button type="submit" className="w-full">
                Verify & Activate 2FA
              </Button>
            </form>
          )}
        </DialogContent>
      </Dialog>

      {/* Disable MFA Dialog */}
      <Dialog open={disableModalOpen} onOpenChange={setDisableModalOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Disable Two-Factor Authentication</DialogTitle>
            <DialogDescription>
              Confirm your current password and active authenticator code.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={confirmMfaDisable} className="space-y-3">
            <div className="space-y-1">
              <Label>Current Password</Label>
              <Input
                type="password"
                required
                value={disablePw}
                onChange={(e) => setDisablePw(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label>Current 6-Digit TOTP Code</Label>
              <Input
                required
                value={disableCode}
                onChange={(e) => setDisableCode(e.target.value)}
                placeholder="123456"
              />
            </div>
            <Button type="submit" variant="destructive" className="w-full">
              Confirm Disable 2FA
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
