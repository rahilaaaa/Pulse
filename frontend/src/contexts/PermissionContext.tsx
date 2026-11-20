
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { getCompanyContext } from "../api/memberships";
import { useAuth } from "./AuthContext";

interface PermissionContextType {
  permissions: string[];
  loading: boolean;
  error: string | null;
  hasPermission: (permission: string) => boolean;
  hasAnyPermission: (permissions: string[]) => boolean;
  hasAllPermissions: (permissions: string[]) => boolean;
  refreshPermissions: () => Promise<void>;
}

interface PermissionState {
  companyId: number | null;
  permissions: string[];
  loading: boolean;
  error: string | null;
}

const PermissionContext =
  createContext<PermissionContextType | undefined>(undefined);

const initialState: PermissionState = {
  companyId: null,
  permissions: [],
  loading: false,
  error: null,
};

export function PermissionProvider({
  children,
}: {
  children: ReactNode;
}) {
  const { user, activeCompany } = useAuth();

  const [state, setState] =
    useState<PermissionState>(initialState);

  const activeCompanyId = activeCompany?.id ?? null;
  const isAuthenticated = Boolean(user);

  const refreshPermissions = useCallback(async () => {
    if (!isAuthenticated || activeCompanyId === null) {
      setState(initialState);
      return;
    }

    const requestedCompanyId = activeCompanyId;

    setState((previous) => ({
      companyId: requestedCompanyId,
      permissions:
        previous.companyId === requestedCompanyId
          ? previous.permissions
          : [],
      loading: true,
      error: null,
    }));

    try {
      const response = await getCompanyContext();

      if (response.company.id !== requestedCompanyId) {
        throw new Error(
          "The returned company context does not match the active company.",
        );
      }

      setState((previous) => {
        // Ignore results if the active company changed during the request.
        if (previous.companyId !== requestedCompanyId) {
          return previous;
        }

        return {
          companyId: requestedCompanyId,
          permissions: response.permissions,
          loading: false,
          error: null,
        };
      });
    } catch (error) {
      setState((previous) => {
        if (previous.companyId !== requestedCompanyId) {
          return previous;
        }

        return {
          companyId: requestedCompanyId,
          permissions: [],
          loading: false,
          error: "Unable to load company permissions.",
        };
      });

      throw error;
    }
  }, [isAuthenticated, activeCompanyId]);

  // Automatically load permissions when the user or company changes.
  useEffect(() => {
    let cancelled = false;

    if (!isAuthenticated || activeCompanyId === null) {
      setState(initialState);
      return;
    }

    setState({
      companyId: activeCompanyId,
      permissions: [],
      loading: true,
      error: null,
    });

    const loadPermissions = async () => {
      try {
        const response = await getCompanyContext();

        if (cancelled) return;

        if (response.company.id !== activeCompanyId) {
          throw new Error(
            "The returned company context does not match the active company.",
          );
        }

        setState({
          companyId: activeCompanyId,
          permissions: response.permissions,
          loading: false,
          error: null,
        });
      } catch {
        if (cancelled) return;

        setState({
          companyId: activeCompanyId,
          permissions: [],
          loading: false,
          error: "Unable to load company permissions.",
        });
      }
    };

    void loadPermissions();

    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, activeCompanyId]);

  // Never expose permissions belonging to a previous company.
  const permissions =
    state.companyId === activeCompanyId && isAuthenticated
      ? state.permissions
      : [];

  const permissionSet = useMemo(
    () => new Set(permissions),
    [permissions],
  );

  const hasPermission = useCallback(
    (permission: string) => permissionSet.has(permission),
    [permissionSet],
  );

  const hasAnyPermission = useCallback(
    (requiredPermissions: string[]) =>
      requiredPermissions.some((permission) =>
        permissionSet.has(permission),
      ),
    [permissionSet],
  );

  const hasAllPermissions = useCallback(
    (requiredPermissions: string[]) =>
      requiredPermissions.every((permission) =>
        permissionSet.has(permission),
      ),
    [permissionSet],
  );

  const loading =
    isAuthenticated &&
    activeCompanyId !== null &&
    (state.companyId !== activeCompanyId || state.loading);

  const error =
    state.companyId === activeCompanyId
      ? state.error
      : null;

  const value = useMemo(
    () => ({
      permissions,
      loading,
      error,
      hasPermission,
      hasAnyPermission,
      hasAllPermissions,
      refreshPermissions,
    }),
    [
      permissions,
      loading,
      error,
      hasPermission,
      hasAnyPermission,
      hasAllPermissions,
      refreshPermissions,
    ],
  );

  return (
    <PermissionContext.Provider value={value}>
      {children}
    </PermissionContext.Provider>
  );
}

export function usePermissions() {
  const context = useContext(PermissionContext);

  if (!context) {
    throw new Error(
      "usePermissions must be used inside PermissionProvider",
    );
  }

  return context;
}
