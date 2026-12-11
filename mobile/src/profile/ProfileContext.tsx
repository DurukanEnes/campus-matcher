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

type ProfileState = { profile: MyProfile | null; status: ProfileStatus; error: ProfileError | null };
type LoadedProfile = ProfileState & { service: ProfileService };

const EMPTY: ProfileState = { profile: null, status: "loading", error: null };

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
  const [state, setState] = useState<LoadedProfile>({ service: activeService, ...EMPTY });
  // The service changes with the signed-in member. Anything loaded for another
  // member is never shown, not even until the new profile arrives.
  const { profile, status, error } = state.service === activeService ? state : EMPTY;
  const latestLoad = useRef(0);
  const latestService = useRef(activeService);
  latestService.current = activeService;
  const syncPrototype = useRef(updateProfile);
  syncPrototype.current = updateProfile;

  // Screens that still run on sample data (requests, reports) read the name
  // and department from the prototype state, so keep it in step.
  const apply = useCallback(
    (next: MyProfile) => {
      setState({ service: activeService, profile: next, status: "ready", error: null });
      syncPrototype.current({
        name: next.name,
        department: departmentLabel(next),
        interests: next.interests.join(", "),
        activityPreferences: next.activityPreferences,
      });
    },
    [activeService],
  );

  const reload = useCallback(() => {
    const load = ++latestLoad.current;
    setState((current) => ({
      service: activeService,
      profile: current.service === activeService ? current.profile : null,
      status: "loading",
      error: null,
    }));
    activeService.getMyProfile().then(
      (loaded) => {
        if (load !== latestLoad.current) return;
        apply(loaded);
      },
      (reason: unknown) => {
        if (load !== latestLoad.current) return;
        setState((current) => ({ ...current, status: "error", error: toProfileError(reason) }));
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
        // The member may have signed out while saving.
        if (latestService.current === activeService) apply(saved);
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
