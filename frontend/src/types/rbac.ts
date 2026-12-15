export interface PermissionItem {
  id: string;
  code: string;
  module: string;
  resource: string;
  action: string;
  description: string;
  is_sensitive: boolean;
}

export interface RolePermission {
  permission_code: string;
  module: string;
  action: string;
  effect: "allow" | "deny";
  scope_type: string;
}

export interface Role {
  id: string;
  organization_id: string | null;
  parent_role_id: string | null;
  code: string;
  name: string;
  description: string | null;
  is_system: boolean;
  is_template: boolean;
  priority: number;
  is_active: boolean;
  permissions: RolePermission[];
  created_at: string;
}

export interface UserRoleInfo {
  id: string;
  role_id: string;
  role_code: string;
  role_name: string;
  scope_type: string;
  scope_id: string | null;
  valid_from: string | null;
  valid_until: string | null;
}

export interface OrgUser {
  id: string;
  primary_organization_id: string;
  employee_code: string | null;
  email: string;
  phone_number: string | null;
  first_name: string;
  last_name: string;
  display_name: string;
  status: string;
  failed_login_attempts: number;
  locked_until: string | null;
  mfa_enabled: boolean;
  must_change_password: boolean;
  default_location_id: string | null;
  default_department_id: string | null;
  last_login_at: string | null;
  last_login_ip: string | null;
  is_super_admin: boolean;
  roles: UserRoleInfo[];
  created_at: string;
}

export interface AccountAccessRequest {
  id: string;
  organization_id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone_number: string | null;
  message: string | null;
  status: string;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  review_note: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  organization_id: string | null;
  actor_user_id: string | null;
  actor_email: string | null;
  request_id: string | null;
  event_type: string;
  module: string;
  resource_type: string;
  resource_id: string | null;
  action: string;
  outcome: string;
  ip_address: string | null;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  extra_metadata: Record<string, unknown>;
  created_at: string;
}
