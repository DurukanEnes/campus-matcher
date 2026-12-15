import { isAxiosError, type AxiosInstance } from "axios";
import { apiClient } from "../api/client";
import type { ActivityCategory } from "../prototype/PrototypeData";

// WBS-3.2b: the member's own profile, read from and saved to the profile API
// (GET / PATCH /users/me/profile, WBS-3.1).

export const ACTIVITY_CATEGORIES: ActivityCategory[] = ["Library", "Gym", "Cafeteria"];

export const PROFILE_LIMITS = {
  nameLength: 150,
  departmentLength: 150,
  interestCount: 10,
  interestLength: 30,
} as const;

/** The profile as the screens use it. */
export type MyProfile = {
  name: string;
  faculty: string;
  department: string;
  interests: string[];
  activityPreferences: ActivityCategory[];
};

/** Only the fields that changed; anything left out stays as it is on the server. */
export type ProfileChanges = Partial<MyProfile>;

/** What the edit form holds; its department field shows `departmentLabel`. */
export type ProfileForm = Omit<MyProfile, "faculty">;

export type ProfileErrorCode =
  | "SESSION_EXPIRED"
  | "DISPLAY_NAME_REQUIRED"
  | "UNKNOWN_CATEGORY"
  | "INVALID_PROFILE"
  | "NETWORK"
  | "RATE_LIMITED"
  | "UNKNOWN";

export class ProfileError extends Error {
  constructor(
    readonly code: ProfileErrorCode,
    message: string,
    readonly field?: "name",
  ) {
    super(message);
    this.name = "ProfileError";
  }
}

export type ProfileService = {
  getMyProfile(): Promise<MyProfile>;
  updateMyProfile(changes: ProfileChanges): Promise<MyProfile>;
};

/** Response body of the profile API (`ProfileOut` in app/profiles/schemas.py). */
export type ProfileResponse = {
  user_id: number;
  display_name: string;
  faculty: string | null;
  department: string | null;
  interests: string[];
  activity_preferences: { categories: string[] };
  email: string;
  updated_at: string;
};

export function fromProfileResponse(body: ProfileResponse): MyProfile {
  return {
    name: body.display_name,
    faculty: body.faculty ?? "",
    department: body.department ?? "",
    interests: body.interests ?? [],
    // Categories the app doesn't know yet are not shown.
    activityPreferences: ACTIVITY_CATEGORIES.filter((category) =>
      body.activity_preferences?.categories?.includes(category),
    ),
  };
}

/** Request body for PATCH /users/me/profile (`ProfileUpdate`). */
export function toProfileUpdate(changes: ProfileChanges) {
  const body: Record<string, unknown> = {};
  if (changes.name !== undefined) body.display_name = changes.name.trim();
  // Empty text clears the field on the server.
  if (changes.faculty !== undefined) body.faculty = changes.faculty.trim() || null;
  if (changes.department !== undefined) body.department = changes.department.trim() || null;
  if (changes.interests !== undefined) body.interests = changes.interests;
  if (changes.activityPreferences !== undefined) {
    body.activity_preferences = { categories: changes.activityPreferences };
  }
  return body;
}

/** Turns the comma-separated text of the Interests field into a clean list. */
export function parseInterests(text: string): string[] {
  const seen = new Set<string>();
  const interests: string[] = [];
  for (const part of text.split(",")) {
    const interest = part.trim().replace(/\s+/g, " ");
    const key = interest.toLocaleLowerCase("tr");
    if (interest && !seen.has(key)) {
      seen.add(key);
      interests.push(interest);
    }
  }
  return interests;
}

/** The faculty or department line shown under the name. */
export function departmentLabel(profile: MyProfile): string {
  return profile.department || profile.faculty;
}

export type ProfileFormErrors = Partial<Record<"name" | "department" | "interests", string>>;

/** Checks the edit form against the same limits as the API. */
export function validateProfileForm(form: { name: string; department: string; interests: string[] }): ProfileFormErrors {
  const errors: ProfileFormErrors = {};
  const name = form.name.trim();
  if (!name) errors.name = "Add your name.";
  else if (name.length > PROFILE_LIMITS.nameLength) errors.name = `Keep your name under ${PROFILE_LIMITS.nameLength} characters.`;
  if (form.department.trim().length > PROFILE_LIMITS.departmentLength) {
    errors.department = `Keep this under ${PROFILE_LIMITS.departmentLength} characters.`;
  }
  if (form.interests.length > PROFILE_LIMITS.interestCount) {
    errors.interests = `Add up to ${PROFILE_LIMITS.interestCount} interests.`;
  } else if (form.interests.some((interest) => interest.length > PROFILE_LIMITS.interestLength)) {
    errors.interests = `Keep each interest under ${PROFILE_LIMITS.interestLength} characters.`;
  }
  return errors;
}

/** Compares the form with the saved profile and keeps only what changed. */
export function profileChanges(saved: MyProfile, next: ProfileForm): ProfileChanges {
  const changes: ProfileChanges = {};
  if (next.name.trim() !== saved.name) changes.name = next.name;
  if (next.department.trim() !== departmentLabel(saved)) {
    changes.department = next.department;
    // The faculty is shown when there is no department, so clearing the field clears both.
    if (!next.department.trim() && saved.faculty) changes.faculty = "";
  }
  if (next.interests.join("\n") !== saved.interests.join("\n")) changes.interests = next.interests;
  const ordered = ACTIVITY_CATEGORIES.filter((category) => next.activityPreferences.includes(category));
  if (ordered.join() !== saved.activityPreferences.join()) changes.activityPreferences = ordered;
  return changes;
}

export function toProfileError(error: unknown): ProfileError {
  if (error instanceof ProfileError) return error;
  if (!isAxiosError(error)) return new ProfileError("UNKNOWN", "Something went wrong. Try again.");
  if (!error.response) {
    return new ProfileError("NETWORK", "Can’t reach CampusMatcher. Check your connection and try again.");
  }
  const { status, data } = error.response;
  const code = (data as { detail?: { code?: string } } | undefined)?.detail?.code;
  if (status === 401) return new ProfileError("SESSION_EXPIRED", "Your session has ended. Sign in again.");
  if (status === 429) return new ProfileError("RATE_LIMITED", "Too many requests. Wait a moment and try again.");
  if (code === "DISPLAY_NAME_REQUIRED") return new ProfileError("DISPLAY_NAME_REQUIRED", "Add your name.", "name");
  if (code === "UNKNOWN_CATEGORY") {
    return new ProfileError("UNKNOWN_CATEGORY", "One of the activity preferences isn’t available any more.");
  }
  if (status === 400 || status === 422) {
    return new ProfileError("INVALID_PROFILE", "Some details couldn’t be saved. Check them and try again.");
  }
  return new ProfileError("UNKNOWN", "Something went wrong. Try again.");
}

export function createApiProfileService(
  getAccessToken: () => string | undefined,
  client: Pick<AxiosInstance, "get" | "patch"> = apiClient,
): ProfileService {
  const headers = () => {
    const token = getAccessToken();
    if (!token) throw new ProfileError("SESSION_EXPIRED", "Your session has ended. Sign in again.");
    return { Authorization: `Bearer ${token}` };
  };
  return {
    async getMyProfile() {
      try {
        const response = await client.get<ProfileResponse>("/users/me/profile", { headers: headers() });
        return fromProfileResponse(response.data);
      } catch (error) {
        throw toProfileError(error);
      }
    },
    async updateMyProfile(changes) {
      try {
        const response = await client.patch<ProfileResponse>("/users/me/profile", toProfileUpdate(changes), {
          headers: headers(),
        });
        return fromProfileResponse(response.data);
      } catch (error) {
        throw toProfileError(error);
      }
    },
  };
}

export const DEMO_PROFILE: MyProfile = {
  name: "Erinç Özarı",
  faculty: "",
  department: "Architecture",
  interests: ["Design", "study sessions", "coffee"],
  activityPreferences: ["Library", "Cafeteria"],
};

/** In-memory profile used until the app signs in against the real API. */
export function createMockProfileService(initial: MyProfile = DEMO_PROFILE): ProfileService {
  let profile = initial;
  return {
    async getMyProfile() {
      return profile;
    },
    async updateMyProfile(changes) {
      if (changes.name !== undefined && !changes.name.trim()) {
        throw new ProfileError("DISPLAY_NAME_REQUIRED", "Add your name.", "name");
      }
      profile = {
        ...profile,
        ...changes,
        ...(changes.name !== undefined ? { name: changes.name.trim() } : {}),
        ...(changes.department !== undefined ? { department: changes.department.trim() } : {}),
      };
      return profile;
    },
  };
}

/**
 * The API is used once the member is signed in with a real token. The mock
 * login (WBS-2.3a) gives "mock-token-…" tokens, which the backend refuses, so
 * those sessions keep the in-memory profile until WBS-2.3b connects login.
 */
export function usesProfileApi(accessToken: string | undefined): accessToken is string {
  return Boolean(accessToken) && !accessToken!.startsWith("mock-token-");
}
