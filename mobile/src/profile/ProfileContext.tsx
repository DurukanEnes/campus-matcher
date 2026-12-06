import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type PropsWithChildren } from "react";
import { usePrototypeData } from "../prototype/PrototypeData";
import {
  createMockProfileService,
  departmentLabel,
  toProfileError,
  type MyProfile,
  type ProfileChanges,
  type ProfileError,
  type ProfileService,
} from "./profileService";

type ProfileStatus = "loading" | "ready" | "error";

type ProfileContextValue = {
  profile: MyProfile | null;
  status: ProfileStatus;
  error: ProfileError | null;
  reload: () => void;
  /** Saves the changes and resolves with the saved profile; rejects with a ProfileError. */
  save: (changes: ProfileChanges) => Promise<MyProfile>;
};

const ProfileContext = createContext<ProfileContextValue | null>(null);

export function ProfileProvider({ service, children }: PropsWithChildren<{ service?: ProfileService }>) {
  const [defaultService] = useState(() => service ?? createMockProfileService());
  const activeService = service ?? defaultService;
  const { updateProfile } = usePrototypeData();
  const [profile, setProfile] = useState<MyProfile | null>(null);
  const [status, setStatus] = useState<ProfileStatus>("loading");
  const [error, setError] = useState<ProfileError | null>(null);
  const latestLoad = useRef(0);
  const syncPrototype = useRef(updateProfile);
  syncPrototype.current = updateProfile;

  // Screens that still run on sample data (requests, reports) read the name
  // and department from the prototype state, so keep it in step.
  const apply = useCallback(
    (next: MyProfile) => {
      setProfile(next);
      syncPrototype.current({
        name: next.name,
        department: departmentLabel(next),
        interests: next.interests.join(", "),
        activityPreferences: next.activityPreferences,
      });
    },
    [],
  );

  const reload = useCallback(() => {
    const load = ++latestLoad.current;
    setStatus("loading");
    setError(null);
    activeService.getMyProfile().then(
      (loaded) => {
        if (load !== latestLoad.current) return;
        apply(loaded);
        setStatus("ready");
      },
      (reason: unknown) => {
        if (load !== latestLoad.current) return;
        setError(toProfileError(reason));
        setStatus("error");
      },
    );
  }, [activeService, apply]);

  useEffect(() => {
    reload();
  }, [reload]);

  const save = useCallback(
    async (changes: ProfileChanges) => {
      try {
        const saved = await activeService.updateMyProfile(changes);
        apply(saved);
        setStatus("ready");
        setError(null);
        return saved;
      } catch (reason) {
        throw toProfileError(reason);
      }
    },
    [activeService, apply],
  );

  const value = useMemo(() => ({ profile, status, error, reload, save }), [profile, status, error, reload, save]);
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfile(): ProfileContextValue {
  const value = useContext(ProfileContext);
  if (!value) throw new Error("useProfile must be used inside a ProfileProvider");
  return value;
}
