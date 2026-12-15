"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  ClipboardList,
  Bell,
  Building2,
  Calendar,
  ChevronDown,
  Clock3,
  Grid2X2,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Search,
  Sun,
  TrendingUp,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { useTheme } from "@/contexts/theme-context";
import { cn } from "@/lib/utils";
import { PageLoader } from "@/components/shared/page-loader";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export function EnterpriseShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { context, switchOrganization, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const searchInputRef = useRef<HTMLInputElement>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState("");
  const [helpOpen, setHelpOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [isNavigating, setIsNavigating] = useState(false);
  const navigationTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const navItems = useMemo(() => {
    if (!context) return [];
    return context.allowed_modules.filter((m) => m.implemented_now);
  }, [context]);
  const mobileNavItems = useMemo(() => {
    const preferred = ["overview", "attendance", "tasks", "performance"]
      .map((code) => navItems.find((item) => item.code === code))
      .filter((item): item is (typeof navItems)[number] => Boolean(item));
    const remaining = navItems.filter(
      (item) => !preferred.some((preferredItem) => preferredItem.code === item.code)
    );
    return [...preferred, ...remaining].slice(0, 4);
  }, [navItems]);

  const filteredQuickResults = useMemo(() => {
    if (!globalQuery.trim()) return [];
    const q = globalQuery.toLowerCase();
    return navItems.filter(
      (item) => item.label.toLowerCase().includes(q) || item.code.toLowerCase().includes(q)
    );
  }, [globalQuery, navItems]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (
        e.key === "/" &&
        document.activeElement?.tagName !== "INPUT" &&
        document.activeElement?.tagName !== "TEXTAREA"
      ) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    setIsNavigating(false);
    if (navigationTimer.current) {
      clearTimeout(navigationTimer.current);
      navigationTimer.current = null;
    }
    return () => {
      if (navigationTimer.current) clearTimeout(navigationTimer.current);
    };
  }, [pathname]);

  const handleNavigationClick = (event: React.MouseEvent<HTMLDivElement>) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      !(event.target instanceof Element)
    ) {
      return;
    }
    const anchor = event.target.closest("a[href]");
    if (
      !(anchor instanceof HTMLAnchorElement) ||
      anchor.target === "_blank" ||
      anchor.hasAttribute("download")
    ) {
      return;
    }
    const targetUrl = new URL(anchor.href);
    if (targetUrl.origin !== window.location.origin || targetUrl.pathname === pathname) return;

    setIsNavigating(true);
    if (navigationTimer.current) clearTimeout(navigationTimer.current);
    navigationTimer.current = setTimeout(() => setIsNavigating(false), 15000);
  };

  const initials = useMemo(() => {
    if (!context) return "NX";
    return `${context.first_name?.[0] || ""}${context.last_name?.[0] || ""}`.toUpperCase() || "NX";
  }, [context]);

  const todayFormatted = useMemo(
    () =>
      new Intl.DateTimeFormat("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      }).format(new Date()),
    []
  );

  if (!context) return null;

  return (
    <div
      className="min-h-screen bg-background text-foreground flex flex-col"
      onClick={handleNavigationClick}
    >
      {/* Sticky Top App Bar (Pulse Dark Bento Console Shell) */}
      <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-[1320px] items-center justify-between gap-3 px-3 sm:h-16 sm:gap-4 sm:px-6">
          {/* Left: Fuchsia Logo Tile + Brand + Horizontal Authorized Module Pills */}
          <div className="flex items-center gap-5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="md:hidden flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-muted-foreground hover:bg-accent hover:text-foreground"
              aria-label="Open navigation"
              aria-expanded={mobileOpen}
            >
              <Menu className="h-5 w-5" />
            </button>

            <Link href="/overview" className="flex items-center gap-2.5 shrink-0">
              <span className="flex h-8 w-8 items-center justify-center rounded-[10px] bg-primary text-primary-foreground shadow-[0_0_20px_hsl(var(--primary)/0.35)]">
                <Activity className="h-4 w-4" strokeWidth={2.4} />
              </span>
              <span className="text-[15px] font-extrabold tracking-tight sm:text-[16px]">NEXUS</span>
            </Link>

            <nav className="hidden md:flex items-center gap-1" aria-label="Authorized HRMS modules">
              {navItems.map((item) => {
                const isActive =
                  pathname === item.route || pathname.startsWith(`${item.route}/`);
                return (
                  <Link
                    key={item.code}
                    href={item.route}
                    className={cn(
                      "rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap",
                      isActive
                        ? "bg-primary/10 text-primary border border-primary/30 shadow-inner"
                        : "text-muted-foreground hover:text-foreground border border-transparent"
                    )}
                  >
                    {item.label === "Employee Management"
                      ? "Employees"
                      : item.label === "My Workspace"
                      ? "Workspace"
                      : item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          {/* Right: Sunken Search + Org Pill + Date + Bell + Theme + Avatar */}
          <div className="flex items-center gap-1.5 sm:gap-2.5">
            {/* Sunken Search */}
            <div className="relative hidden lg:flex items-center">
              <Search className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-muted-foreground" />
              <input
                ref={searchInputRef}
                type="search"
                value={globalQuery}
                onChange={(e) => setGlobalQuery(e.target.value)}
                placeholder="Search..."
                className="h-9 w-44 xl:w-52 rounded-xl border border-border bg-card pl-8 pr-8 text-xs placeholder:text-muted-foreground focus:border-primary/50 focus:outline-none"
              />
              <span className="pointer-events-none absolute right-2.5 rounded border border-border bg-card px-1.5 py-0.5 font-mono-tabular text-[10px] text-muted-foreground">
                /
              </span>
              {filteredQuickResults.length > 0 && (
                <div className="absolute left-0 top-10 z-50 w-full rounded-xl border border-border bg-card p-1 shadow-xl">
                  {filteredQuickResults.map((item) => (
                    <button
                      key={item.code}
                      type="button"
                      onClick={() => {
                        setGlobalQuery("");
                        router.push(item.route);
                      }}
                      className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs hover:bg-accent text-left"
                    >
                      <span>{item.label}</span>
                      <span className="font-mono-tabular text-[10px] text-muted-foreground">
                        {item.scope}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Organization Selector Pill */}
            <div className="relative hidden sm:block">
              <Building2 className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
              <select
                aria-label="Organization selector"
                value={context.active_organization.id}
                onChange={(e) => switchOrganization(e.target.value)}
                disabled={context.accessible_organizations.length <= 1}
                className="h-9 appearance-none rounded-full border border-border bg-card pl-8 pr-7 text-xs font-medium focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-85"
              >
                {context.accessible_organizations.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.code}
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
            </div>

            {/* Date Pill */}
            <div className="hidden xl:inline-flex h-9 items-center gap-2 rounded-full border border-border bg-card px-3.5 text-xs font-medium text-muted-foreground">
              <Calendar className="h-3.5 w-3.5" />
              <span className="font-mono-tabular">{todayFormatted}</span>
            </div>

            {/* Bell with Fuchsia Dot */}
            <button
              type="button"
              onClick={() => setNotifOpen(true)}
              aria-label="Notifications"
              className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-card text-muted-foreground transition-colors hover:text-foreground sm:h-9 sm:w-9 sm:rounded-full"
            >
              <Bell className="h-4 w-4" />
              <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-primary ring-2 ring-card" />
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="hidden sm:flex h-9 w-9 items-center justify-center rounded-full border border-border bg-card text-muted-foreground hover:text-foreground transition-colors"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* User Avatar + Menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setProfileMenuOpen((v) => !v)}
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-primary font-mono-tabular text-xs font-semibold text-primary-foreground transition-colors hover:opacity-90 sm:h-9 sm:w-9 sm:rounded-full"
                title={context.display_name}
              >
                {initials}
              </button>

              {profileMenuOpen && (
                <div className="absolute right-0 top-11 z-50 w-60 rounded-2xl border border-border bg-card p-3 shadow-2xl space-y-2.5">
                  <div className="border-b border-border pb-2.5">
                    <div className="text-xs font-semibold">{context.display_name}</div>
                    <div className="font-mono-tabular text-[11px] text-muted-foreground truncate">
                      {context.employee_code || context.email}
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      <Badge variant="default">{context.role_names[0] || "Member"}</Badge>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setProfileMenuOpen(false);
                      setHelpOpen(true);
                    }}
                    className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
                  >
                    <HelpCircle className="h-3.5 w-3.5" /> Platform Info
                  </button>
                  <button
                    type="button"
                    onClick={logout}
                    className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-xs text-rose-400 hover:bg-rose-500/10"
                  >
                    <LogOut className="h-3.5 w-3.5" /> Sign out
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <button
            type="button"
            className="fixed inset-0 bg-black/65 backdrop-blur-[2px]"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          />
          <aside
            role="dialog"
            aria-modal="true"
            aria-label="App navigation"
            className="relative z-10 flex h-[100dvh] w-[min(20rem,88vw)] flex-col border-r border-border bg-card p-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <span className="font-extrabold text-sm">NEXUS HRMS</span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
                className="flex h-10 w-10 items-center justify-center rounded-xl hover:bg-accent"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-5 min-h-0 flex-1 space-y-1 overflow-y-auto">
              {navItems.map((item) => {
                const isActive =
                  pathname === item.route || pathname.startsWith(`${item.route}/`);
                return (
                  <Link
                    key={item.code}
                    href={item.route}
                    onClick={() => setMobileOpen(false)}
                    className={cn(
                      "flex min-h-11 items-center rounded-xl px-3 py-2 text-sm font-semibold",
                      isActive
                        ? "bg-primary/10 text-primary"
                        : "text-muted-foreground hover:bg-accent"
                    )}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </div>
            <div className="mt-4 space-y-3 border-t border-border pt-4">
              <div className="flex items-center gap-2">
                <Building2 className="h-4 w-4 shrink-0 text-muted-foreground" />
                <select
                  aria-label="Organization selector"
                  value={context.active_organization.id}
                  onChange={(event) => switchOrganization(event.target.value)}
                  disabled={context.accessible_organizations.length <= 1}
                  className="h-10 min-w-0 flex-1 rounded-xl border border-border bg-background px-3 text-sm disabled:opacity-85"
                >
                  {context.accessible_organizations.map((org) => (
                    <option key={org.id} value={org.id}>{org.code}</option>
                  ))}
                </select>
              </div>
              <button
                type="button"
                onClick={toggleTheme}
                className="flex min-h-11 w-full items-center gap-3 rounded-xl px-3 text-sm text-muted-foreground hover:bg-accent hover:text-foreground"
              >
                {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                {theme === "dark" ? "Light appearance" : "Dark appearance"}
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <main className="mx-auto w-full max-w-[1320px] flex-1 px-3 pb-[calc(5.5rem+env(safe-area-inset-bottom))] pt-5 sm:px-6 sm:pt-7 md:py-7">
        {children}
      </main>

      <nav
        aria-label="Mobile primary navigation"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-background/90 shadow-[0_-8px_24px_rgba(0,0,0,0.12)] backdrop-blur-xl md:hidden"
        style={{ paddingBottom: "env(safe-area-inset-bottom)" }}
      >
        <div className="mx-auto flex h-16 max-w-lg items-stretch justify-around px-1">
          {mobileNavItems.map((item) => {
            const isActive = pathname === item.route || pathname.startsWith(`${item.route}/`);
            const iconClass = "h-[18px] w-[18px]";
            const icon = item.code === "overview"
              ? <LayoutDashboard className={iconClass} />
              : item.code === "attendance"
                ? <Clock3 className={iconClass} />
                : item.code === "tasks"
                  ? <ClipboardList className={iconClass} />
                  : item.code === "performance"
                    ? <TrendingUp className={iconClass} />
                    : <Grid2X2 className={iconClass} />;
            const label = item.code === "overview"
              ? "Home"
              : item.code === "attendance"
                ? "Attendance"
                : item.code === "tasks"
                  ? "Tasks"
                  : item.code === "performance"
                    ? "Performance"
                    : item.code === "workspace"
                      ? "Workspace"
                      : item.label;
            return (
              <Link
                key={item.code}
                href={item.route}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl px-0.5 text-[9px] font-semibold transition-colors",
                  isActive ? "text-primary" : "text-muted-foreground"
                )}
              >
                {icon}
                <span className="max-w-full truncate">{label}</span>
              </Link>
            );
          })}
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open all modules"
            className={cn(
              "flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl px-0.5 text-[9px] font-semibold text-muted-foreground transition-colors hover:text-foreground",
              mobileOpen && "text-primary"
            )}
          >
            <Grid2X2 className="h-[18px] w-[18px]" />
            <span>More</span>
          </button>
        </div>
      </nav>

      {/* Notifications Dialog */}
      <Dialog open={notifOpen} onOpenChange={setNotifOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Security & Session Notifications</DialogTitle>
            <DialogDescription>
              Real-time account context and RBAC posture.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 text-sm">
            <div className="rounded-xl border border-border bg-muted/40 p-3">
              <div className="font-semibold text-xs">Active Session Verified</div>
              <div className="text-xs text-muted-foreground mt-1">
                Signed in to <strong>{context.active_organization.name}</strong> ·{" "}
                {context.role_names.join(", ")}.
              </div>
            </div>
            {!context.mfa_enabled && (
              <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3">
                <div className="font-semibold text-xs text-amber-400">
                  Two-Factor Authentication Recommended
                </div>
                <div className="text-xs text-muted-foreground mt-1">
                  Enable TOTP protection under Workspace → 2FA & Password Policy.
                </div>
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>

      {/* Help Dialog */}
      <Dialog open={helpOpen} onOpenChange={setHelpOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>NEXUS HRMS — Enterprise Platform</DialogTitle>
            <DialogDescription>
              Multi-tenant IAM, RBAC/ABAC, Employee Lifecycle & Workforce Intelligence
            </DialogDescription>
          </DialogHeader>
          <div className="text-xs text-muted-foreground space-y-2">
            <p>
              All visible modules, widgets, and employee records are authorized dynamically by{" "}
              <code className="font-mono-tabular text-foreground">/api/v1/auth/context</code> and
              enforced on every backend route.
            </p>
          </div>
        </DialogContent>
      </Dialog>

      {isNavigating && <PageLoader label="Loading page..." overlay />}
    </div>
  );
}
