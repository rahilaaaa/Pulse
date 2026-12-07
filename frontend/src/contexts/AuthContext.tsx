
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  getCurrentUser,
  loginUser,
  logoutUser,
  refreshAccessToken,
} from "../api/auth";

import {
  getMyCompanies,
  selectCompany as selectCompanyApi,
} from "../api/memberships";

import { getOnboardingStatus } from "../api/companies";
import { setAccessToken } from "../api/axios";

import {
  getStoredCompanyId,
  setStoredCompanyId,
} from "../utils/companySession";

import type {
  ActiveCompany,
  CompanyMembership,
  LoginRequest,
  User,
} from "../types/auth";

import type { OnboardingStatusResponse } from "../types/onboarding";

interface AuthContextType {
  user: User | null;
  activeCompany: ActiveCompany | null;
  companies: CompanyMembership[];
  onboardingStatus: OnboardingStatusResponse | null;
  loading: boolean;
  isAuthenticated: boolean;

  login: (data: LoginRequest) => Promise<void>;
  logout: () => Promise<void>;

  loadCompanies: () => Promise<CompanyMembership[]>;
  chooseCompany: (companyId: number) => Promise<void>;

  completeInvitationRegistration: (
    invitedUser: User,
    access: string,
    companyId: number
  ) => Promise<void>;

  refreshOnboardingStatus: () => Promise<OnboardingStatusResponse>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);

  const [activeCompany, setActiveCompany] =
    useState<ActiveCompany | null>(null);

  const [companies, setCompanies] = useState<CompanyMembership[]>([]);

  const [onboardingStatus, setOnboardingStatus] =
    useState<OnboardingStatusResponse | null>(null);

  const [loading, setLoading] = useState(true);

  // Load company memberships.
  const loadCompanies = useCallback(async () => {
    const data = await getMyCompanies();
    setCompanies(data);
    return data;
  }, []);

  // Refresh onboarding status.
  const refreshOnboardingStatus = useCallback(async () => {
    const data = await getOnboardingStatus();
    setOnboardingStatus(data);
    return data;
  }, []);

  // Select an active company.
  const chooseCompany = useCallback(async (companyId: number) => {
    const response = await selectCompanyApi(companyId);

    setAccessToken(response.access);
    setActiveCompany(response.active_company);
    setStoredCompanyId(companyId);
    setOnboardingStatus(null);
  }, []);

  // Complete registration through a company invitation.
  const completeInvitationRegistration = useCallback(
    async (
      invitedUser: User,
      access: string,
      companyId: number
    ) => {
      // Establish the authenticated session first.
      setAccessToken(access);
      setUser(invitedUser);
      setActiveCompany(null);
      setStoredCompanyId(null);
      setOnboardingStatus(null);

      // Load memberships without destroying the authenticated session
      // if this request or company selection fails.
      const memberships = await loadCompanies();

      const invitedMembership = memberships.find(
        (membership) =>
          membership.company === companyId &&
          membership.status === "active" &&
          membership.company_status === "active"
      );

      if (!invitedMembership) {
        throw new Error(
          "Your account was created, but the invited company membership could not be found or is not active. Please select an available company manually."
        );
      }

      // Automatically select the invited company.
      await chooseCompany(companyId);
    },
    [loadCompanies, chooseCompany]
  );

  // Login.
  const login = useCallback(async (data: LoginRequest) => {
    const response = await loginUser(data);

    // Set access token before authenticated API requests.
    setAccessToken(response.access);

    try {
      const memberships = await getMyCompanies();

      setUser(response.user);
      setActiveCompany(null);
      setCompanies(memberships);
      setStoredCompanyId(null);
      setOnboardingStatus(null);
    } catch (error) {
      // Attempt to invalidate the server-side session.
      try {
        await logoutUser();
      } catch {
        // Continue with local cleanup.
      }

      setAccessToken(null);
      setUser(null);
      setActiveCompany(null);
      setCompanies([]);
      setStoredCompanyId(null);
      setOnboardingStatus(null);

      throw error;
    }
  }, []);

  // Logout.
  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } finally {
      setAccessToken(null);
      setUser(null);
      setActiveCompany(null);
      setCompanies([]);
      setOnboardingStatus(null);
      setStoredCompanyId(null);
    }
  }, []);

  // Handle authentication expiration from Axios.
  useEffect(() => {
    const handleAuthExpired = () => {
      setAccessToken(null);
      setUser(null);
      setActiveCompany(null);
      setCompanies([]);
      setOnboardingStatus(null);
      setStoredCompanyId(null);
    };

    window.addEventListener(
      "pulse:auth-expired",
      handleAuthExpired
    );

    return () => {
      window.removeEventListener(
        "pulse:auth-expired",
        handleAuthExpired
      );
    };
  }, []);

  // Restore session when application starts.
  useEffect(() => {
    let mounted = true;

    const restoreSession = async () => {
      try {
        const storedCompanyId = getStoredCompanyId();

        // Refresh the access token using the refresh cookie.
        const response = await refreshAccessToken(storedCompanyId);

        if (!mounted) return;

        setAccessToken(response.access);

        // Restore authenticated user.
        const currentUser = await getCurrentUser();

        if (!mounted) return;

        // Load all company memberships, including suspended ones.
        const memberships = await loadCompanies();

        if (!mounted) return;

        // Find the previously selected membership.
        const storedMembership = memberships.find(
          (membership) =>
            membership.company === storedCompanyId
        );

        // Restore only if both membership and company are active.
        const canRestoreCompany =
          storedMembership !== undefined &&
          storedMembership.status === "active" &&
          storedMembership.company_status === "active";

        if (storedCompanyId !== null && canRestoreCompany) {
          try {
            const selection = await selectCompanyApi(storedCompanyId);

            if (!mounted) return;

            setAccessToken(selection.access);
            setActiveCompany(selection.active_company);
          } catch {
            // The company may have become unavailable after
            // memberships were loaded. Keep the login session.
            if (!mounted) return;

            setStoredCompanyId(null);
            setActiveCompany(null);
          }
        } else {
          // Includes suspended, pending, removed, or unavailable
          // memberships. Keep the user authenticated.
          setStoredCompanyId(null);
          setActiveCompany(null);
        }

        // Publish the authenticated user only after the company context has
        // been restored, so company-scoped pages cannot issue requests with
        // an unscoped access token during page refresh.
        setUser(currentUser);
      } catch {
        // Authentication/session restoration failed.
        if (mounted) {
          setAccessToken(null);
          setUser(null);
          setActiveCompany(null);
          setCompanies([]);
          setOnboardingStatus(null);
          setStoredCompanyId(null);
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    };

    void restoreSession();

    return () => {
      mounted = false;
    };
  }, [loadCompanies]);

  return (
    <AuthContext.Provider
      value={{
        user,
        activeCompany,
        companies,
        onboardingStatus,
        loading,
        isAuthenticated: Boolean(user),
        login,
        logout,
        loadCompanies,
        chooseCompany,
        completeInvitationRegistration,
        refreshOnboardingStatus,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return context;
}
