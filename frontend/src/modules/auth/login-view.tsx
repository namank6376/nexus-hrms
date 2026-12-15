"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  KeyRound,
  Lock,
  Phone,
  ShieldCheck,
  UserPlus,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { ApiClientError } from "@/services/api-client";
import { authService } from "@/services/auth.service";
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

const passwordSchema = z.object({
  identifier: z.string().min(2, "Enter your corporate email or Employee ID"),
  password: z.string().min(1, "Password is required"),
  organization_code: z.string().optional(),
});

const otpRequestSchema = z.object({
  phone_number: z.string().min(6, "Enter a valid phone number"),
});

const accountRequestSchema = z.object({
  organization_code: z.string().trim().min(2, "Enter your organization code"),
  email: z.string().trim().email("Enter a valid work email"),
  first_name: z.string().trim().min(1, "Enter your first name"),
  last_name: z.string().trim().min(1, "Enter your last name"),
  phone_number: z.string().optional(),
  message: z.string().max(500, "Keep your message under 500 characters").optional(),
});

export function LoginView() {
  const router = useRouter();
  const { context, applyAuthResponse } = useAuth();

  const [authTab, setAuthTab] = useState<"credentials" | "otp">("credentials");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [mfaSubmitting, setMfaSubmitting] = useState(false);

  const [otpRequested, setOtpRequested] = useState(false);
  const [otpPhone, setOtpPhone] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [devOtpPreview, setDevOtpPreview] = useState<string | null>(null);
  const [accountRequestOpen, setAccountRequestOpen] = useState(false);
  const [accountRequestError, setAccountRequestError] = useState<string | null>(null);

  const [ssoInfo, setSsoInfo] = useState<{
    oidc: { enabled: boolean; provider_name: string };
    saml: { enabled: boolean; provider_name: string };
  } | null>(null);
  const form = useForm<z.infer<typeof passwordSchema>>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { identifier: "", password: "", organization_code: "" },
  });

  const otpForm = useForm<z.infer<typeof otpRequestSchema>>({
    resolver: zodResolver(otpRequestSchema),
    defaultValues: { phone_number: "" },
  });

  const accountRequestForm = useForm<z.infer<typeof accountRequestSchema>>({
    resolver: zodResolver(accountRequestSchema),
    defaultValues: { organization_code: "NEXUS_GLOBAL" },
  });

  useEffect(() => {
    if (context) {
      router.replace("/overview");
    }
  }, [context, router]);

  useEffect(() => {
    authService.getSsoProviders("NEXUS_GLOBAL").then(setSsoInfo).catch(() => null);
  }, []);

  const onAccountRequestSubmit = async (
    values: z.infer<typeof accountRequestSchema>
  ) => {
    setAccountRequestError(null);
    try {
      const result = await authService.requestAccountAccess(values);
      setInfoMsg(result.message);
      setAccountRequestOpen(false);
      accountRequestForm.reset({ organization_code: values.organization_code });
    } catch (err) {
      setAccountRequestError(
        err instanceof ApiClientError ? err.message : "Unable to submit your account request."
      );
    }
  };

  const onPasswordSubmit = async (values: z.infer<typeof passwordSchema>) => {
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const res = await authService.login({
        identifier: values.identifier,
        password: values.password,
        organization_code: values.organization_code?.trim() || undefined,
      });
      if (res.status === "mfa_required" && res.mfa_challenge_token) {
        setMfaToken(res.mfa_challenge_token);
        setInfoMsg("Two-factor verification required. Enter the 6-digit code from your authenticator app or a backup code.");
        return;
      }
      applyAuthResponse(res);
      router.replace("/overview");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Authentication failed.");
    }
  };

  const onMfaSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mfaToken) return;
    setErrorMsg(null);
    setMfaSubmitting(true);
    try {
      const res = await authService.verifyMfa(mfaToken, mfaCode);
      applyAuthResponse(res);
      router.replace("/overview");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Invalid 2FA code.");
    } finally {
      setMfaSubmitting(false);
    }
  };

  const onRequestOtp = async (values: z.infer<typeof otpRequestSchema>) => {
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const res = await authService.requestOtp(values.phone_number);
      setOtpPhone(values.phone_number);
      setOtpRequested(true);
      setDevOtpPreview(res.dev_otp_preview || null);
      setInfoMsg(res.message);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Unable to request OTP.");
    }
  };

  const onVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const res = await authService.verifyOtp(otpPhone, otpCode);
      if (res.status === "mfa_required" && res.mfa_challenge_token) {
        setMfaToken(res.mfa_challenge_token);
        setInfoMsg("OTP verified. Complete 2FA challenge to proceed.");
        return;
      }
      applyAuthResponse(res);
      router.replace("/overview");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Invalid OTP.");
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-background">
      {/* Left Enterprise Brand Panel */}
      <div className="hidden lg:flex lg:col-span-5 flex-col justify-between bg-[#0e0f14] border-r border-[#262a35] p-10 text-slate-100">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary font-bold text-lg text-primary-foreground shadow-[0_0_20px_hsl(var(--primary)/0.35)]">
              N
            </div>
            <div>
              <div className="text-lg font-extrabold tracking-tight text-bone">NEXUS HRMS</div>
              <div className="font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-muted-slate">
                Workforce Intelligence
              </div>
            </div>
          </div>

          <div className="mt-16 space-y-6">
            <h1 className="text-3xl font-extrabold tracking-tight leading-tight text-bone">
              Unified Multi-Entity People Operations & Zero-Trust Access Control.
            </h1>
            <p className="text-sm leading-relaxed text-cool-grey">
              Engineered for multinational corporations managing multiple legal entities, global
              branches, granular RBAC/ABAC governance, and auditable workforce workflows.
            </p>
            <div className="grid grid-cols-1 gap-3 pt-4">
              <div className="flex items-start gap-3 rounded-2xl border border-[#262a35] bg-[#16181f] p-4">
                <ShieldCheck className="h-5 w-5 text-primary shrink-0 mt-0.5" />
                <div>
                  <div className="text-xs font-semibold text-bone">Context-Aware Identity</div>
                  <div className="text-xs text-cool-grey mt-0.5">
                    Argon2id hashing, rotating refresh families, TOTP MFA, and dynamic permission scoping.
                  </div>
                </div>
              </div>
              <div className="flex items-start gap-3 rounded-2xl border border-[#262a35] bg-[#16181f] p-4">
                <Building2 className="h-5 w-5 text-primary shrink-0 mt-0.5" />
                <div>
                  <div className="text-xs font-semibold text-bone">Multi-Company Isolation</div>
                  <div className="text-xs text-cool-grey mt-0.5">
                    Strict tenant boundary enforcement across legal entities, business units, and locations.
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="font-mono-tabular text-[11px] text-muted-slate flex items-center justify-between border-t border-[#262a35] pt-5">
          <span>NEXUS SECURITY CONSOLE</span>
          <span>PHASE 2 ACTIVE</span>
        </div>
      </div>

      {/* Right Sign-In Panel */}
      <div className="lg:col-span-7 flex flex-col items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-2.5 mb-4">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary font-bold text-primary-foreground shadow-[0_0_16px_hsl(var(--primary)/0.35)]">
              N
            </div>
            <div>
              <div className="font-extrabold text-base">NEXUS HRMS</div>
              <div className="text-xs text-muted-foreground">Workforce Intelligence</div>
            </div>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-xl">
                {mfaToken ? "Two-Factor Verification" : "Sign in to your workspace"}
              </CardTitle>
              <CardDescription>
                {mfaToken
                  ? "Verify your identity using your authenticator app or recovery code."
                  : "Authenticate using corporate email, Employee ID, or verified mobile OTP."}
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-4">
              {errorMsg && (
                <div className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{errorMsg}</span>
                </div>
              )}

              {infoMsg && (
                <div className="flex items-start gap-2 rounded-md border border-blue-300 bg-blue-50 dark:bg-blue-950/30 p-3 text-xs text-blue-800 dark:text-blue-200">
                  <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{infoMsg}</span>
                </div>
              )}

              {mfaToken ? (
                <form onSubmit={onMfaSubmit} className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="mfa-code">6-Digit TOTP or Backup Code</Label>
                    <Input
                      id="mfa-code"
                      value={mfaCode}
                      onChange={(e) => setMfaCode(e.target.value)}
                      placeholder="123456 or ABCD-1234"
                      autoFocus
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        setMfaToken(null);
                        setMfaCode("");
                        setInfoMsg(null);
                      }}
                    >
                      Back
                    </Button>
                    <Button type="submit" className="flex-1" disabled={mfaSubmitting}>
                      {mfaSubmitting ? "Verifying..." : "Verify & Continue"}
                    </Button>
                  </div>
                </form>
              ) : (
                <Tabs
                  value={authTab}
                  onValueChange={(v) => {
                    setAuthTab(v as "credentials" | "otp");
                    setErrorMsg(null);
                    setInfoMsg(null);
                  }}
                >
                  <TabsList className="grid w-full grid-cols-2">
                    <TabsTrigger value="credentials">Email / Employee ID</TabsTrigger>
                    <TabsTrigger value="otp">Phone + OTP</TabsTrigger>
                  </TabsList>

                  <TabsContent value="credentials">
                    <form onSubmit={form.handleSubmit(onPasswordSubmit)} className="space-y-4">
                      <div className="space-y-1.5">
                        <Label htmlFor="identifier">Corporate Email or Employee ID</Label>
                        <Input
                          id="identifier"
                          placeholder="name@company.com or NX-0001"
                          {...form.register("identifier")}
                        />
                        {form.formState.errors.identifier && (
                          <p className="text-xs text-destructive">
                            {form.formState.errors.identifier.message}
                          </p>
                        )}
                      </div>

                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between">
                          <Label htmlFor="password">Password</Label>
                          <Link
                            href="/reset-password"
                            className="text-xs text-primary hover:underline"
                          >
                            Forgot password?
                          </Link>
                        </div>
                        <Input
                          id="password"
                          type="password"
                          placeholder="Enter your password"
                          {...form.register("password")}
                        />
                        {form.formState.errors.password && (
                          <p className="text-xs text-destructive">
                            {form.formState.errors.password.message}
                          </p>
                        )}
                      </div>

                      <div className="space-y-1.5">
                        <Label htmlFor="org_code">Organization Code (Optional)</Label>
                        <Input
                          id="org_code"
                          placeholder="Auto-detect primary organization (e.g. NEXUS_GLOBAL)"
                          {...form.register("organization_code")}
                        />
                      </div>

                      <Button
                        type="submit"
                        className="w-full"
                        disabled={form.formState.isSubmitting}
                      >
                        <Lock className="h-4 w-4" />
                        {form.formState.isSubmitting ? "Authenticating..." : "Sign In"}
                      </Button>
                    </form>
                  </TabsContent>

                  <TabsContent value="otp">
                    {!otpRequested ? (
                      <form onSubmit={otpForm.handleSubmit(onRequestOtp)} className="space-y-4">
                        <div className="space-y-1.5">
                          <Label htmlFor="phone">Registered Mobile Number</Label>
                          <Input
                            id="phone"
                            placeholder="+12125550101"
                            {...otpForm.register("phone_number")}
                          />
                          {otpForm.formState.errors.phone_number && (
                            <p className="text-xs text-destructive">
                              {otpForm.formState.errors.phone_number.message}
                            </p>
                          )}
                        </div>
                        <Button
                          type="submit"
                          className="w-full"
                          disabled={otpForm.formState.isSubmitting}
                        >
                          <Phone className="h-4 w-4" />
                          {otpForm.formState.isSubmitting ? "Sending OTP..." : "Send Verification OTP"}
                        </Button>
                      </form>
                    ) : (
                      <form onSubmit={onVerifyOtp} className="space-y-4">
                        {devOtpPreview && (
                          <div className="rounded border border-amber-300 bg-amber-50 dark:bg-amber-950/30 px-3 py-2 text-xs text-amber-800 dark:text-amber-300">
                            Development OTP Preview: <strong className="font-mono">{devOtpPreview}</strong>
                          </div>
                        )}
                        <div className="space-y-1.5">
                          <Label htmlFor="otp-code">Enter 6-Digit OTP sent to {otpPhone}</Label>
                          <Input
                            id="otp-code"
                            value={otpCode}
                            onChange={(e) => setOtpCode(e.target.value)}
                            placeholder="123456"
                          />
                        </div>
                        <div className="flex gap-2">
                          <Button
                            type="button"
                            variant="outline"
                            onClick={() => {
                              setOtpRequested(false);
                              setOtpCode("");
                              setDevOtpPreview(null);
                            }}
                          >
                            Change Phone
                          </Button>
                          <Button type="submit" className="flex-1">
                            Verify OTP
                          </Button>
                        </div>
                      </form>
                    )}
                  </TabsContent>
                </Tabs>
              )}

              {/* Enterprise SSO Readiness */}
              <div className="pt-3 border-t space-y-2">
                <div className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                  Enterprise Single Sign-On
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!ssoInfo?.oidc.enabled}
                    title={ssoInfo?.oidc.enabled ? "Continue with OIDC" : "Configure OIDC IdP in Organization Settings"}
                  >
                    <KeyRound className="h-3.5 w-3.5" />
                    {ssoInfo?.oidc.provider_name || "OIDC SSO"}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!ssoInfo?.saml.enabled}
                    title={ssoInfo?.saml.enabled ? "Continue with SAML 2.0" : "Configure SAML IdP in Organization Settings"}
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {ssoInfo?.saml.provider_name || "SAML 2.0"}
                  </Button>
                </div>
              </div>

              <div className="border-t pt-3 text-center">
                <Button
                  type="button"
                  variant="outline"
                  className="w-full"
                  onClick={() => {
                    setAccountRequestError(null);
                    setErrorMsg(null);
                    setAccountRequestOpen(true);
                  }}
                >
                  <UserPlus className="h-4 w-4" />
                  Need access? Request an account
                </Button>
              </div>
            </CardContent>
          </Card>

        </div>
      </div>

      <Dialog
        open={accountRequestOpen}
        onOpenChange={(open) => {
          setAccountRequestOpen(open);
          if (!open) setAccountRequestError(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Request account access</DialogTitle>
            <DialogDescription>
              HR reviews requests in the authenticated access queue and provides a temporary
              password after approval. Requests are not emailed.
            </DialogDescription>
          </DialogHeader>
          <form
            onSubmit={accountRequestForm.handleSubmit(onAccountRequestSubmit)}
            className="space-y-3"
          >
            {accountRequestError && (
              <div role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                {accountRequestError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="request-first-name">First name</Label>
                <Input id="request-first-name" autoComplete="given-name" {...accountRequestForm.register("first_name")} />
                {accountRequestForm.formState.errors.first_name && (
                  <p className="text-xs text-destructive">{accountRequestForm.formState.errors.first_name.message}</p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="request-last-name">Last name</Label>
                <Input id="request-last-name" autoComplete="family-name" {...accountRequestForm.register("last_name")} />
                {accountRequestForm.formState.errors.last_name && (
                  <p className="text-xs text-destructive">{accountRequestForm.formState.errors.last_name.message}</p>
                )}
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="request-email">Work email</Label>
              <Input id="request-email" type="email" autoComplete="email" {...accountRequestForm.register("email")} />
              {accountRequestForm.formState.errors.email && (
                <p className="text-xs text-destructive">{accountRequestForm.formState.errors.email.message}</p>
              )}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="request-phone">Phone (optional)</Label>
                <Input id="request-phone" type="tel" autoComplete="tel" {...accountRequestForm.register("phone_number")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="request-organization">Organization code</Label>
                <Input id="request-organization" {...accountRequestForm.register("organization_code")} />
                {accountRequestForm.formState.errors.organization_code && (
                  <p className="text-xs text-destructive">{accountRequestForm.formState.errors.organization_code.message}</p>
                )}
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="request-message">Message (optional)</Label>
              <Input id="request-message" maxLength={500} {...accountRequestForm.register("message")} />
            </div>
            <Button type="submit" className="w-full" disabled={accountRequestForm.formState.isSubmitting}>
              {accountRequestForm.formState.isSubmitting ? "Submitting request..." : "Submit request"}
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
