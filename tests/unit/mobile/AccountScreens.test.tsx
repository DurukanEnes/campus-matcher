import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios";
import { Text } from "react-native";
import { createApiAuthService } from "../../../mobile/src/auth/apiAuthService";
import { AuthProvider, useAuth } from "../../../mobile/src/auth/AuthContext";
import { createMockAuthService, DEMO_ACCOUNT, LOGIN_LOCK_MS, MAX_FAILED_LOGINS } from "../../../mobile/src/auth/mockAuthService";
import { createMemorySessionStore } from "../../../mobile/src/auth/sessionStore";
import { AuthError, type AuthService, type AuthUser } from "../../../mobile/src/auth/types";
import { DeleteAccountScreen } from "../../../mobile/src/screens/AccountScreens";
import {
  ForgotPasswordScreen,
  LoginScreen,
  RegisterScreen,
  ResetPasswordScreen,
} from "../../../mobile/src/screens/AuthScreens";

// WBS-2.5: password reset (FR-24), the password rule and code limits (FR-01, FR-02),
// the login lock (NFR-15), and account deletion (FR-25), against the API of WBS-2.4.

const mockNavigate = jest.fn();
const mockReset = jest.fn();
let mockRouteParams: Record<string, unknown> | undefined;

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, reset: mockReset, goBack: jest.fn() }),
  useRoute: () => ({ params: mockRouteParams }),
}));

beforeEach(() => {
  mockNavigate.mockClear();
  mockReset.mockClear();
  mockRouteParams = undefined;
});

const DEMO_USER: AuthUser = { id: 1, email: DEMO_ACCOUNT.email, displayName: "Demo Member", role: "USER" };

function apiError(status: number, code: string, headers: Record<string, string> = {}): AxiosError {
  const response: AxiosResponse = {
    data: { detail: { code, message: `server says ${code}` } },
    status,
    statusText: "Error",
    headers,
    config: { headers: new AxiosHeaders() },
  };
  return new AxiosError(`Request failed with status code ${status}`, "ERR_BAD_RESPONSE", undefined, undefined, response);
}

async function caught(promise: Promise<unknown>): Promise<AuthError> {
  try {
    await promise;
  } catch (error) {
    if (error instanceof AuthError) return error;
    throw error;
  }
  throw new Error("expected an AuthError");
}

// ---- API service ------------------------------------------------------------------

describe("API auth service", () => {
  function setup() {
    const post = jest.fn(async () => ({ data: undefined }));
    const del = jest.fn(async () => ({ data: undefined }));
    return { post, del, service: createApiAuthService({ post, delete: del } as never, () => 0) };
  }

  test("requests a reset code and sets the new password", async () => {
    const { post, service } = setup();

    await service.requestPasswordReset("zeynep@itu.edu.tr");
    await service.confirmPasswordReset("zeynep@itu.edu.tr", "123456", "newpass42");

    expect(post).toHaveBeenCalledWith("/auth/password-reset/request", { email: "zeynep@itu.edu.tr" });
    expect(post).toHaveBeenCalledWith("/auth/password-reset/confirm", {
      email: "zeynep@itu.edu.tr",
      code: "123456",
      new_password: "newpass42",
    });
  });

  test("deletes the account with the password as confirmation", async () => {
    const { del, service } = setup();

    await service.deleteAccount(DEMO_USER, "campus123");

    expect(del).toHaveBeenCalledWith("/users/me", { data: { password: "campus123" } });
  });

  test("maps the login lock, the rate limit, and the deletion errors", async () => {
    const { post, del, service } = setup();

    post.mockRejectedValueOnce(apiError(429, "LOGIN_LOCKED", { "retry-after": "840" }));
    const locked = await caught(service.login("zeynep@itu.edu.tr", "wrong"));
    expect(locked.code).toBe("LOGIN_LOCKED");
    expect(locked.retryAfterSeconds).toBe(840);

    post.mockRejectedValueOnce(apiError(429, "RATE_LIMITED", { "retry-after": "20" }));
    expect((await caught(service.requestPasswordReset("zeynep@itu.edu.tr"))).code).toBe("RATE_LIMITED");

    del.mockRejectedValueOnce(apiError(401, "INVALID_CREDENTIALS"));
    expect((await caught(service.deleteAccount(DEMO_USER, "wrong"))).code).toBe("INVALID_CREDENTIALS");
  });
});

// ---- Demo service -----------------------------------------------------------------

describe("demo auth service", () => {
  test("a reset code sets a new password; the old one stops working", async () => {
    const service = createMockAuthService();

    await service.requestPasswordReset(DEMO_ACCOUNT.email);
    await service.confirmPasswordReset(DEMO_ACCOUNT.email, "123456", "newpass42");

    expect((await service.login(DEMO_ACCOUNT.email, "newpass42")).user.email).toBe(DEMO_ACCOUNT.email);
    expect((await caught(service.login(DEMO_ACCOUNT.email, DEMO_ACCOUNT.password))).code).toBe("INVALID_CREDENTIALS");
  });

  test("the reset follows the password rule and the code limits", async () => {
    const service = createMockAuthService();
    await service.requestPasswordReset(DEMO_ACCOUNT.email);

    expect((await caught(service.confirmPasswordReset(DEMO_ACCOUNT.email, "123456", "short"))).code).toBe("WEAK_PASSWORD");
    for (let attempt = 0; attempt < 5; attempt++) {
      expect((await caught(service.confirmPasswordReset(DEMO_ACCOUNT.email, "000000", "newpass42"))).code).toBe("INVALID_CODE");
    }
    expect((await caught(service.confirmPasswordReset(DEMO_ACCOUNT.email, "123456", "newpass42"))).code).toBe("TOO_MANY_ATTEMPTS");
  });

  test("an unknown address gets the same answer, so accounts are not revealed", async () => {
    const service = createMockAuthService();

    await expect(service.requestPasswordReset("nobody@itu.edu.tr")).resolves.toBeUndefined();
    expect((await caught(service.confirmPasswordReset("nobody@itu.edu.tr", "123456", "newpass42"))).code).toBe("INVALID_CODE");
  });

  test("five failed logins lock the login for 15 minutes", async () => {
    let now = 0;
    const service = createMockAuthService({ now: () => now });

    for (let attempt = 0; attempt < MAX_FAILED_LOGINS; attempt++) {
      await caught(service.login(DEMO_ACCOUNT.email, "wrong"));
    }
    const locked = await caught(service.login(DEMO_ACCOUNT.email, DEMO_ACCOUNT.password));
    expect(locked.code).toBe("LOGIN_LOCKED");
    expect(locked.retryAfterSeconds).toBe(LOGIN_LOCK_MS / 1000);

    now += LOGIN_LOCK_MS;
    expect((await service.login(DEMO_ACCOUNT.email, DEMO_ACCOUNT.password)).user.email).toBe(DEMO_ACCOUNT.email);
  });

  test("a password reset lifts the login lock", async () => {
    const service = createMockAuthService();
    for (let attempt = 0; attempt < MAX_FAILED_LOGINS; attempt++) {
      await caught(service.login(DEMO_ACCOUNT.email, "wrong"));
    }

    await service.requestPasswordReset(DEMO_ACCOUNT.email);
    await service.confirmPasswordReset(DEMO_ACCOUNT.email, "123456", "newpass42");

    expect((await service.login(DEMO_ACCOUNT.email, "newpass42")).user.email).toBe(DEMO_ACCOUNT.email);
  });

  test("an account is deleted only with its password", async () => {
    const service = createMockAuthService();

    expect((await caught(service.deleteAccount(DEMO_USER, "wrong"))).code).toBe("INVALID_CREDENTIALS");
    await service.deleteAccount(DEMO_USER, DEMO_ACCOUNT.password);

    expect((await caught(service.login(DEMO_ACCOUNT.email, DEMO_ACCOUNT.password))).code).toBe("INVALID_CREDENTIALS");
  });
});

// ---- Screens ----------------------------------------------------------------------

function SignedInAs() {
  const { session } = useAuth();
  return <Text>{session ? `Signed in as ${session.user.email}` : "Signed out"}</Text>;
}

async function renderWithAuth(ui: React.ReactElement, service: AuthService = createMockAuthService()) {
  await render(
    <AuthProvider service={service}>
      {ui}
      <SignedInAs />
    </AuthProvider>,
  );
  return service;
}

describe("login screen", () => {
  test("links to the password reset with the typed address", async () => {
    await renderWithAuth(<LoginScreen />);
    await fireEvent.changeText(screen.getByLabelText("İTÜ e-mail"), " Demo@itu.edu.tr ");

    await fireEvent.press(screen.getByRole("link", { name: "Forgot your password?" }));

    expect(mockNavigate).toHaveBeenCalledWith("ForgotPassword", { email: "demo@itu.edu.tr" });
  });

  test("explains the login lock and offers a password reset", async () => {
    const service = createMockAuthService();
    service.login = jest.fn(async () => {
      throw new AuthError("LOGIN_LOCKED", { retryAfterSeconds: 840 });
    });
    await renderWithAuth(<LoginScreen />, service);
    await fireEvent.changeText(screen.getByLabelText("İTÜ e-mail"), "demo@itu.edu.tr");
    await fireEvent.changeText(screen.getByLabelText("Password"), "wrong");

    await fireEvent.press(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByText("Too many failed logins. Try again in 14 minutes, or reset your password.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Reset password" }));
    expect(mockNavigate).toHaveBeenCalledWith("ForgotPassword", { email: "demo@itu.edu.tr" });
  });

  test("after a reset it says so and fills in the address", async () => {
    mockRouteParams = { email: "demo@itu.edu.tr", passwordReset: true };
    await renderWithAuth(<LoginScreen />);

    expect(screen.getByText("Your password was changed. Log in with your new password.")).toBeTruthy();
    expect(screen.getByLabelText("İTÜ e-mail").props.value).toBe("demo@itu.edu.tr");
  });

  test("too many requests get a clear message", async () => {
    const service = createMockAuthService();
    service.login = jest.fn(async () => {
      throw new AuthError("RATE_LIMITED", { retryAfterSeconds: 20 });
    });
    await renderWithAuth(<LoginScreen />, service);
    await fireEvent.changeText(screen.getByLabelText("İTÜ e-mail"), "demo@itu.edu.tr");
    await fireEvent.changeText(screen.getByLabelText("Password"), "campus123");

    await fireEvent.press(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByText("Too many requests. Wait 20 seconds and try again.")).toBeTruthy();
  });
});

test("the registration form shows the password rule before it is broken", async () => {
  await renderWithAuth(<RegisterScreen />);

  expect(screen.getByText("Use at least 8 characters with a letter and a digit.")).toBeTruthy();
});

describe("forgot password screen", () => {
  test("asks for an İTÜ address", async () => {
    await renderWithAuth(<ForgotPasswordScreen />);

    await fireEvent.press(screen.getByRole("button", { name: "Send reset code" }));

    expect(screen.getByText("Enter your @itu.edu.tr address.")).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  test("sends a code and opens the reset screen", async () => {
    mockRouteParams = { email: "demo@itu.edu.tr" };
    const service = await renderWithAuth(<ForgotPasswordScreen />);
    const request = jest.spyOn(service, "requestPasswordReset");

    expect(screen.getByLabelText("İTÜ e-mail").props.value).toBe("demo@itu.edu.tr");
    await fireEvent.press(screen.getByRole("button", { name: "Send reset code" }));

    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith("ResetPassword", { email: "demo@itu.edu.tr" }));
    expect(request).toHaveBeenCalledWith("demo@itu.edu.tr");
  });

  test("says how long to wait when codes are limited", async () => {
    const service = createMockAuthService();
    service.requestPasswordReset = jest.fn(async () => {
      throw new AuthError("CODE_RATE_LIMITED", { retryAfterSeconds: 45 });
    });
    await renderWithAuth(<ForgotPasswordScreen />, service);
    await fireEvent.changeText(screen.getByLabelText("İTÜ e-mail"), "demo@itu.edu.tr");

    await fireEvent.press(screen.getByRole("button", { name: "Send reset code" }));

    expect(await screen.findByText("Wait 45 seconds before requesting another code.")).toBeTruthy();
  });
});

describe("reset password screen", () => {
  async function renderReset(service = createMockAuthService()) {
    mockRouteParams = { email: DEMO_ACCOUNT.email };
    await service.requestPasswordReset(DEMO_ACCOUNT.email);
    await renderWithAuth(<ResetPasswordScreen />, service);
    return service;
  }

  async function submit(code: string, password: string) {
    await fireEvent.changeText(screen.getByLabelText("Reset code"), code);
    await fireEvent.changeText(screen.getByLabelText("New password"), password);
    await fireEvent.press(screen.getByRole("button", { name: "Set new password" }));
  }

  test("shows where the code went and the password rule", async () => {
    await renderReset();

    expect(screen.getByText(`If ${DEMO_ACCOUNT.email} has an account, we sent a six-digit code to it.`)).toBeTruthy();
    expect(screen.getByText("Use at least 8 characters with a letter and a digit.")).toBeTruthy();
  });

  test("checks the code and the password before sending", async () => {
    await renderReset();
    await submit("12", "short");

    expect(screen.getByText("Enter the 6-digit code.")).toBeTruthy();
    expect(screen.getByText("Use at least 8 characters with a letter and a digit.")).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  test("a wrong code is explained", async () => {
    await renderReset();
    await submit("000000", "newpass42");

    expect(await screen.findByText("The code is wrong or expired. Use the latest code or request a new one.")).toBeTruthy();
  });

  test("UC-15: a new password signs the member in and opens Home", async () => {
    const service = await renderReset();
    await submit("123456", "newpass42");

    await waitFor(() => expect(mockReset).toHaveBeenCalledWith({ index: 0, routes: [{ name: "Home" }] }));
    expect(screen.getByText(`Signed in as ${DEMO_ACCOUNT.email}`)).toBeTruthy();
    expect(mockNavigate).not.toHaveBeenCalled();
    expect((await service.login(DEMO_ACCOUNT.email, "newpass42")).user.email).toBe(DEMO_ACCOUNT.email);
  });

  test("when the login after the reset fails, the member logs in with the new password", async () => {
    const service = createMockAuthService();
    service.login = jest.fn(async () => {
      throw new AuthError("NETWORK_ERROR");
    });
    await renderReset(service);
    await submit("123456", "newpass42");

    await waitFor(() =>
      expect(mockNavigate).toHaveBeenCalledWith("Login", { email: DEMO_ACCOUNT.email, passwordReset: true }),
    );
    expect(mockReset).not.toHaveBeenCalled();
  });

  test("a new code can be requested", async () => {
    await renderReset();

    await fireEvent.press(screen.getByRole("button", { name: "Send a new code" }));

    expect(await screen.findByText("A new code is on its way. The previous code no longer works.")).toBeTruthy();
  });
});

describe("delete account screen", () => {
  async function renderSignedIn(service: AuthService = createMockAuthService()) {
    const store = createMemorySessionStore({ refreshToken: "mock-refresh-0", user: DEMO_USER });
    const session = await service.login(DEMO_ACCOUNT.email, DEMO_ACCOUNT.password);
    service.refresh = jest.fn(async () => session);
    await render(
      <AuthProvider service={service} store={store}>
        <DeleteAccountScreen />
        <SignedInAs />
      </AuthProvider>,
    );
    await screen.findByText(`Signed in as ${DEMO_ACCOUNT.email}`);
    return { service, store };
  }

  async function confirm(password: string) {
    await fireEvent.changeText(screen.getByLabelText("Password"), password);
    await fireEvent.press(screen.getByRole("button", { name: "Delete my account" }));
  }

  test("says what is deleted and that it cannot be undone", async () => {
    await renderSignedIn();

    expect(screen.getByText(/Your profile, posts, join requests, matches, and chats are deleted/)).toBeTruthy();
    expect(screen.getByText(/This cannot be undone\./)).toBeTruthy();
  });

  test("asks for the password", async () => {
    await renderSignedIn();
    await fireEvent.press(screen.getByRole("button", { name: "Delete my account" }));

    expect(screen.getByText("Enter your password to confirm.")).toBeTruthy();
  });

  test("a wrong password keeps the account", async () => {
    await renderSignedIn();
    await confirm("wrong");

    expect(await screen.findByText("Password is incorrect.")).toBeTruthy();
    expect(screen.getByText(`Signed in as ${DEMO_ACCOUNT.email}`)).toBeTruthy();
  });

  test("a deleted account is signed out", async () => {
    const { service, store } = await renderSignedIn();
    await confirm(DEMO_ACCOUNT.password);

    expect(await screen.findByText("Signed out")).toBeTruthy();
    expect(await store.load()).toBeNull();
    expect((await caught(service.login(DEMO_ACCOUNT.email, DEMO_ACCOUNT.password))).code).toBe("INVALID_CREDENTIALS");
  });

  test("a deletion that fails keeps the member signed in and explains why", async () => {
    const service = createMockAuthService();
    service.deleteAccount = jest.fn(async () => {
      throw new AuthError("NETWORK_ERROR");
    });
    await renderSignedIn(service);
    await confirm(DEMO_ACCOUNT.password);

    expect(await screen.findByText("Can't reach CampusMatcher. Check your connection and try again.")).toBeTruthy();
    expect(screen.getByText(`Signed in as ${DEMO_ACCOUNT.email}`)).toBeTruthy();
  });
});
