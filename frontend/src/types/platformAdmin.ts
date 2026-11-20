export type CompanyStatus = "pending" | "active" | "suspended";

export type CompanyModuleStatus = "installed" | "uninstalled";

export interface PlatformAdminAccessResponse {
  is_platform_admin: boolean;
}

export interface PlatformAdminOverview {
  companies: {
    total: number;
    active: number;
    pending: number;
    suspended: number;
  };
  users: {
    total: number;
    active: number;
  };
  active_memberships: number;
  installed_modules: number;
}

export interface PlatformAdminCompany {
  id: number;
  name: string;
  industry: string;
  business_email: string;
  phone: string;
  status: CompanyStatus;
  onboarding_completed: boolean;
  active_memberships_count: number;
  installed_modules_count: number;
  created_at: string;
}

export interface PlatformAdminCompanyDetail extends PlatformAdminCompany {
  address_line_1: string;
  address_line_2: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  website: string;
  pending_memberships_count: number;
  updated_at: string;
}

export interface PlatformAdminModule {
  key: string;
  name: string;
  version: string;
  description: string;
  installed_companies: number;
  uninstalled_companies: number;
}

export interface PlatformAdminModuleCompany {
  company_id: number;
  company_name: string;
  industry: string;
  company_status: CompanyStatus;
  business_email: string;
  status: CompanyModuleStatus;
  installed_at: string | null;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface CompanyListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: CompanyStatus | "";
  industry?: string;
  ordering?: "name" | "-name" | "created_at" | "-created_at" | "status" | "-status";
}

export interface CompanyUpdatePayload {
  name?: string;
  industry?: string;
  business_email?: string;
  phone?: string;
  address_line_1?: string;
  address_line_2?: string;
  city?: string;
  state?: string;
  postal_code?: string;
  country?: string;
  website?: string;
}