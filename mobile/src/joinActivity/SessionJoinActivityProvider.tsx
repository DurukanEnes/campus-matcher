import { useMemo, type PropsWithChildren } from "react";
import { useAuth } from "../auth/AuthContext";
import { useProfile } from "../profile/ProfileContext";
import { departmentLabel } from "../profile/profileService";
import { JoinActivityProvider } from "./JoinActivityContext";
import { createJoinActivityService } from "./joinActivityService";

/**
 * In API mode with a signed-in member, the Join Activity screens read the
 * real feed and join requests. In demo mode they keep the prototype data.
 * Signing in as someone else starts with fresh data.
 */
export function SessionJoinActivityProvider({ children }: PropsWithChildren) {
  const { mode, session } = useAuth();
  const { profile } = useProfile();
  const service = useMemo(() => createJoinActivityService(), []);
  const user = session?.user;
  const department = profile ? departmentLabel(profile) : "";
  const me = useMemo(
    () => (user ? { id: user.id, name: profile?.name || user.displayName, department } : null),
    [department, profile?.name, user],
  );

  if (mode !== "api" || !me) return <>{children}</>;
  return (
    <JoinActivityProvider key={me.id} service={service} me={me}>
      {children}
    </JoinActivityProvider>
  );
}
