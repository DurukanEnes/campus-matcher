import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios";
import { createApiAuthService, type AuthHttpClient } from "../../../mobile/src/auth/apiAuthService";
import { AuthError } from "../../../mobile/src/auth/types";

const NOW = 1_000_000;

const tokenResponse = {
  access_token: "access-1",
  refresh_token: "refresh-1",
  token_type: "bearer",
  expires_in: 900,
  user: { id: 7, email: "zeynep@itu.edu.tr", display_name: "Zeynep", role: "USER", account_type: "STUDENT" },
};

function ok(data: unknown, status = 200): AxiosResponse {
  return { data, status, statusText: "OK", headers: {}, config: { headers: new AxiosHeaders() } };
}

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

function networkError(): AxiosError {
  return new AxiosError("Network Error", "ERR_NETWORK");
}

function setup() {
  const post = jest.fn();
  const client: AuthHttpClient = { post };
  const service = createApiAuthService(client, () => NOW);
  return { post, service };
}

async function caught(promise: Promise<unknown>): Promise<AuthError> {
  try {
    await promise;
  } catch (error) {
    if (error instanceof AuthError) return error;
    throw error;
  }
  throw new Error("expected the call to fail");
}

describe("register", () => {
  test("sends the API field names and returns the normalized e-mail", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok({ email: "zeynep@itu.edu.tr" }, 201));

    const result = await service.register({ displayName: "Zeynep", email: "zeynep@itu.edu.tr", password: "campus123" });

    expect(post).toHaveBeenCalledWith("/auth/register", {
      email: "zeynep@itu.edu.tr",
      password: "campus123",
      display_name: "Zeynep",
    });
    expect(result).toEqual({ email: "zeynep@itu.edu.tr" });
  });

  test.each([
    [409, "EMAIL_TAKEN"],
    [400, "INVALID_EMAIL_DOMAIN"],
    [400, "WEAK_PASSWORD"],
    [503, "EMAIL_UNAVAILABLE"],
  ])("a %i %s answer becomes an AuthError with that code", async (status, code) => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(status, code));

    const error = await caught(service.register({ displayName: "Z", email: "z@itu.edu.tr", password: "campus123" }));
    expect(error.code).toBe(code);
  });
});

describe("verifyEmail and login", () => {
  test("verification returns a session with both tokens and the expiry time", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok(tokenResponse));

    const session = await service.verifyEmail("zeynep@itu.edu.tr", "123456", "campus123");

    expect(post).toHaveBeenCalledWith("/auth/verify-email", {
      email: "zeynep@itu.edu.tr",
      code: "123456",
      password: "campus123",
    });
    expect(session).toEqual({
      accessToken: "access-1",
      refreshToken: "refresh-1",
      expiresAt: NOW + 900 * 1000,
      user: { id: 7, email: "zeynep@itu.edu.tr", displayName: "Zeynep", role: "USER" },
    });
  });

  test("login sends the credentials and returns a session", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok(tokenResponse));

    const session = await service.login("zeynep@itu.edu.tr", "campus123");

    expect(post).toHaveBeenCalledWith("/auth/login", { email: "zeynep@itu.edu.tr", password: "campus123" });
    expect(session.accessToken).toBe("access-1");
  });

  test("a member without a display name is shown with the e-mail address", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok({ ...tokenResponse, user: { ...tokenResponse.user, display_name: null } }));

    const session = await service.login("zeynep@itu.edu.tr", "campus123");
    expect(session.user.displayName).toBe("zeynep@itu.edu.tr");
  });

  test.each([
    [401, "INVALID_CREDENTIALS"],
    [403, "EMAIL_NOT_VERIFIED"],
    [403, "ACCOUNT_SUSPENDED"],
  ])("a %i %s login answer keeps its code", async (status, code) => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(status, code));

    expect((await caught(service.login("z@itu.edu.tr", "x"))).code).toBe(code);
  });

  test.each([
    ["2026-12-18T11:00:00Z", "2026-12-18T11:00:00Z"],
    [null, null],
    [undefined, undefined],
  ])("a suspended login keeps the end of the suspension (%s)", async (suspended_until, expected) => {
    const { post, service } = setup();
    const error = apiError(403, "ACCOUNT_SUSPENDED");
    (error.response!.data as { detail: object }).detail = { code: "ACCOUNT_SUSPENDED", message: "x", suspended_until };
    post.mockRejectedValue(error);

    expect((await caught(service.login("z@itu.edu.tr", "x"))).suspendedUntil).toBe(expected);
  });

  test.each(["INVALID_CODE", "CODE_EXPIRED", "TOO_MANY_ATTEMPTS"])("a %s verification answer keeps its code", async (code) => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(400, code));

    expect((await caught(service.verifyEmail("z@itu.edu.tr", "000000", "campus123"))).code).toBe(code);
  });
});

describe("resendCode", () => {
  test("posts the address", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok(undefined, 204));

    await service.resendCode("zeynep@itu.edu.tr");
    expect(post).toHaveBeenCalledWith("/auth/resend-code", { email: "zeynep@itu.edu.tr" });
  });

  test("a rate limit keeps the waiting time from Retry-After", async () => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(429, "CODE_RATE_LIMITED", { "retry-after": "42" }));

    const error = await caught(service.resendCode("zeynep@itu.edu.tr"));
    expect(error.code).toBe("CODE_RATE_LIMITED");
    expect(error.retryAfterSeconds).toBe(42);
  });
});

describe("refresh and logout", () => {
  test("refresh sends the refresh token and returns the new pair", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok({ ...tokenResponse, access_token: "access-2", refresh_token: "refresh-2" }));

    const session = await service.refresh("refresh-1");

    expect(post).toHaveBeenCalledWith("/auth/refresh", { refresh_token: "refresh-1" });
    expect(session).toMatchObject({ accessToken: "access-2", refreshToken: "refresh-2" });
  });

  test("any 401 on refresh means the session has ended", async () => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(401, "INVALID_REFRESH_TOKEN"));

    expect((await caught(service.refresh("old"))).code).toBe("SESSION_EXPIRED");
  });

  test("a suspended account cannot refresh", async () => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(403, "ACCOUNT_SUSPENDED"));

    expect((await caught(service.refresh("old"))).code).toBe("ACCOUNT_SUSPENDED");
  });

  test("logout posts the refresh token", async () => {
    const { post, service } = setup();
    post.mockResolvedValue(ok(undefined, 204));

    await service.logout("refresh-1");
    expect(post).toHaveBeenCalledWith("/auth/logout", { refresh_token: "refresh-1" });
  });

  test("logout never fails, even without a connection", async () => {
    const { post, service } = setup();
    post.mockRejectedValue(networkError());

    await expect(service.logout("refresh-1")).resolves.toBeUndefined();
  });
});

describe("other failures", () => {
  test("no answer from the server is a network error", async () => {
    const { post, service } = setup();
    post.mockRejectedValue(networkError());

    expect((await caught(service.login("z@itu.edu.tr", "campus123"))).code).toBe("NETWORK_ERROR");
  });

  test("an unknown error code becomes UNKNOWN", async () => {
    const { post, service } = setup();
    post.mockRejectedValue(apiError(500, "SOMETHING_NEW"));

    expect((await caught(service.login("z@itu.edu.tr", "campus123"))).code).toBe("UNKNOWN");
  });

  test("a validation answer (422) without a code becomes UNKNOWN", async () => {
    const { post, service } = setup();
    const response: AxiosResponse = {
      data: { detail: [{ loc: ["body", "display_name"], msg: "too long" }] },
      status: 422,
      statusText: "Unprocessable",
      headers: {},
      config: { headers: new AxiosHeaders() },
    };
    post.mockRejectedValue(new AxiosError("422", "ERR_BAD_REQUEST", undefined, undefined, response));

    expect(
      (await caught(service.register({ displayName: "x".repeat(200), email: "z@itu.edu.tr", password: "campus123" })))
        .code,
    ).toBe("UNKNOWN");
  });
});
