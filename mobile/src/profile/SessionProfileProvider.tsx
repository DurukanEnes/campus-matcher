import { useMemo, useRef, type PropsWithChildren } from "react";
import { useAuth } from "../auth/AuthContext";
import { ProfileProvider } from "./ProfileContext";
import { createApiProfileService, createMockProfileService, usesProfileApi } from "./profileService";

/**
 * Picks the profile source from the login session: the profile API for a real
 * token, otherwise the in-memory demo profile. Signing in again loads the
 * profile again.
 */
export function SessionProfileProvider({ children }: PropsWithChildren) {
  const { session } = useAuth();
  const token = session?.accessToken;
  const tokenRef = useRef(token);
  tokenRef.current = token;
  const useApi = usesProfileApi(token);
  const userId = session?.user.id;

  const service = useMemo(
    () => (useApi ? createApiProfileService(() => tokenRef.current) : createMockProfileService()),
    // A new service per signed-in user; a refreshed token for the same user is read through the ref.
    [useApi, userId],
  );
  return <ProfileProvider service={service}>{children}</ProfileProvider>;
}
