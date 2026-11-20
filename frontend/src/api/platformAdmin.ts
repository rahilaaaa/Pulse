import api from "./axios";

import type {
  PlatformAdminAccessResponse,
  PlatformAdminOverview,
  PlatformAdminCompany,
  PlatformAdminCompanyDetail,
  PlatformAdminModule,
  PlatformAdminModuleCompany,
  CompanyListParams,
  CompanyUpdatePayload,
  PaginatedResponse,
} from "../types/platformAdmin";

export async function checkPlatformAdminAccess(): Promise<PlatformAdminAccessResponse> {
  const response = await api.get<PlatformAdminAccessResponse>(
    "/platform-admin/access/",
  );

  return response.data;
}

export async function getPlatformAdminOverview(): Promise<PlatformAdminOverview> {
  const response = await api.get<PlatformAdminOverview>(
    "/platform-admin/overview/",
  );

  return response.data;
}

export async function getPlatformAdminCompanies(
  params: CompanyListParams = {},
): Promise<PaginatedResponse<PlatformAdminCompany>> {
  const response = await api.get<PaginatedResponse<PlatformAdminCompany>>(
    "/platform-admin/companies/",
    { params },
  );

  return response.data;
}

export async function getPlatformAdminCompany(
  companyId: number,
): Promise<PlatformAdminCompanyDetail> {
  const response = await api.get<PlatformAdminCompanyDetail>(
    `/platform-admin/companies/${companyId}/`,
  );

  return response.data;
}

export async function updatePlatformAdminCompany(
  companyId: number,
  payload: CompanyUpdatePayload,
): Promise<PlatformAdminCompanyDetail> {
  const response = await api.patch<PlatformAdminCompanyDetail>(
    `/platform-admin/companies/${companyId}/`,
    payload,
  );

  return response.data;
}

export async function suspendPlatformAdminCompany(
  companyId: number,
) {
  const response = await api.post(
    `/platform-admin/companies/${companyId}/suspend/`,
  );

  return response.data;
}

export async function activatePlatformAdminCompany(
  companyId: number,
) {
  const response = await api.post(
    `/platform-admin/companies/${companyId}/activate/`,
  );

  return response.data;
}

export async function getPlatformAdminModules(): Promise<
  PlatformAdminModule[]
> {
  const response = await api.get<PlatformAdminModule[]>(
    "/platform-admin/modules/",
  );

  return response.data;
}

export async function getPlatformAdminModuleCompanies(
  moduleKey: string,
  page = 1,
  pageSize = 20,
): Promise<PaginatedResponse<PlatformAdminModuleCompany>> {
  const response = await api.get<
    PaginatedResponse<PlatformAdminModuleCompany>
  >(`/platform-admin/modules/${encodeURIComponent(moduleKey)}/companies/`, {
    params: {
      page,
      page_size: pageSize,
    },
  });

  return response.data;
}