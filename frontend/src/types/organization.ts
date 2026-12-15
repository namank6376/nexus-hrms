export interface SecurityPolicy {
  max_failed_attempts: number;
  lockout_minutes: number;
  password_expiry_days: number;
  password_history_count: number;
  session_ttl_minutes: number;
  mfa_required_roles: string[];
  allowed_auth_methods: string[];
}

export interface Organization {
  id: string;
  code: string;
  name: string;
  legal_name: string;
  industry: string | null;
  country_code: string;
  default_currency: string;
  default_timezone: string;
  default_language: string;
  logo_url: string | null;
  status: string;
  security_policy: SecurityPolicy;
  sso_config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface LegalEntity {
  id: string;
  organization_id: string;
  parent_entity_id: string | null;
  code: string;
  name: string;
  registration_number: string | null;
  tax_id: string | null;
  country_code: string;
  currency_code: string;
  fiscal_year_start_month: number;
  address: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
}

export interface BusinessUnit {
  id: string;
  organization_id: string;
  legal_entity_id: string | null;
  code: string;
  name: string;
  description: string | null;
  cost_center_code: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Location {
  id: string;
  organization_id: string;
  legal_entity_id: string | null;
  code: string;
  name: string;
  location_type: "hq" | "branch" | "office" | "warehouse" | "remote_hub";
  country_code: string;
  state_province: string | null;
  city: string | null;
  postal_code: string | null;
  address_line1: string | null;
  timezone: string;
  latitude: number | null;
  longitude: number | null;
  geofence_radius_meters: number;
  is_active: boolean;
  created_at: string;
}

export interface Department {
  id: string;
  organization_id: string;
  legal_entity_id: string | null;
  business_unit_id: string | null;
  location_id: string | null;
  parent_department_id: string | null;
  code: string;
  name: string;
  cost_center: string | null;
  head_user_id: string | null;
  is_active: boolean;
  created_at: string;
}

export interface OrganizationSummary {
  organization_id: string;
  organization_name: string;
  legal_entities_count: number;
  business_units_count: number;
  locations_count: number;
  departments_count: number;
  users_count: number;
  active_sessions_count: number;
  suspicious_logins_24h: number;
  roles_count: number;
}
