export interface OrganizationBrief {
  id: string;
  code: string;
  name: string;
  legal_name: string;
  default_currency: string;
  default_timezone: string;
  status: string;
}

export interface ModuleNavItem {
  code: string;
  label: string;
  route: string;
  icon: string;
  order: number;
  phase: number;
  implemented_now: boolean;
  scope: string;
}

export interface AuthContext {
  user_id: string;
  email: string;
  employee_code: string | null;
  first_name: string;
  last_name: string;
  display_name: string;
  phone_number: string | null;
  is_super_admin: boolean;
  mfa_enabled: boolean;
  must_change_password: boolean;
  password_expires_at: string | null;
  employment_status_summary: string;
  active_organization: OrganizationBrief;
  accessible_organizations: OrganizationBrief[];
  default_location_id: string | null;
  default_location_name: string | null;
  default_department_id: string | null;
  default_department_name: string | null;
  roles: string[];
  role_names: string[];
  permissions: Record<string, string>;
  allowed_modules: ModuleNavItem[];
  allowed_widgets: string[];
  session_id: string | null;
}

export interface AuthResponse {
  status: "authenticated" | "mfa_required";
  access_token?: string | null;
  refresh_token?: string | null;
  token_type: string;
  expires_in?: number | null;
  mfa_challenge_token?: string | null;
  suspicious_login: boolean;
  risk_factors: string[];
  context?: AuthContext | null;
}

export interface UserSession {
  id: string;
  organization_id: string;
  device_name: string;
  browser: string;
  os: string;
  ip_address: string | null;
  is_suspicious: boolean;
  last_active_at: string;
  expires_at: string;
  revoked_at: string | null;
  revocation_reason: string | null;
  created_at: string;
  is_current: boolean;
}

export interface LoginEvent {
  id: string;
  user_id: string | null;
  organization_id: string | null;
  identifier_attempted: string;
  auth_method: string;
  outcome: string;
  failure_reason: string | null;
  ip_address: string | null;
  device_summary: string | null;
  risk_score: number;
  is_suspicious: boolean;
  risk_factors: string[];
  created_at: string;
}

export interface DevDemoAccount {
  display_name: string;
  email: string;
  employee_code: string | null;
  phone_number: string | null;
  is_super_admin: boolean;
}

export interface DevAccountsResponse {
  demo_mode: boolean;
  warning: string;
  default_password: string;
  accounts: DevDemoAccount[];
}
