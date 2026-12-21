import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { apiClient, setAccessTokenProvider, setSessionRenewer } from "../../../mobile/src/api/client";

describe("API Client Configuration", () => {
  test("uses the configured API base URL", () => {
    expect(apiClient.defaults.baseURL).toBe(process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8000");
  });

  test("sets request timeout to 60 seconds, so a sleeping server can wake up", () => {
    expect(apiClient.defaults.timeout).toBe(60000);
  });
});

describe("Authorization header (WBS-2.3b)", () => {
  const adapter = jest.fn(async (config: InternalAxiosRequestConfig) => ({
    data: {},
    status: 200,
    statusText: "OK",
    headers: {},
    config,
  }));
  const sentHeaders = () => adapter.mock.calls[adapter.mock.calls.length - 1][0].headers;

  afterEach(() => {
    setAccessTokenProvider(null);
    adapter.mockClear();
  });

  test("no header is sent while signed out", async () => {
    await apiClient.get("/health", { adapter });
    expect(sentHeaders().Authorization).toBeUndefined();
  });

  test("the current access token is sent as a bearer token", async () => {
    let token = "access-1";
    setAccessTokenProvider(() => token);

    await apiClient.post("/notifications/device-tokens", { token: "t", platform: "IOS" }, { adapter });
    expect(sentHeaders().Authorization).toBe("Bearer access-1");

    token = "access-2";
    await apiClient.get("/auth/me", { adapter });
    expect(sentHeaders().Authorization).toBe("Bearer access-2");
  });

  test("a header set by the caller is not replaced", async () => {
    setAccessTokenProvider(() => "access-1");

    await apiClient.get("/users/me/profile", { adapter, headers: { Authorization: "Bearer explicit" } });
    expect(sentHeaders().Authorization).toBe("Bearer explicit");
  });
});

describe("a refused access token (WBS-2.3b)", () => {
  function refusal(config: InternalAxiosRequestConfig, code: string) {
    const response = { data: { detail: { code, message: "" } }, status: 401, statusText: "", headers: {}, config };
    return new AxiosError("401", "ERR_BAD_REQUEST", config, undefined, response as AxiosResponse);
  }

  /** Answers 401 with `code` while the request carries `refusedToken`, 200 otherwise. */
  function server(code: string, refusedToken = "old") {
    return jest.fn(async (config: InternalAxiosRequestConfig) => {
      if (config.headers.Authorization === `Bearer ${refusedToken}`) throw refusal(config, code);
      return { data: { ok: true }, status: 200, statusText: "OK", headers: {}, config };
    });
  }

  afterEach(() => {
    setAccessTokenProvider(null);
    setSessionRenewer(null);
  });

  test("renews the session and sends the request again with the new token", async () => {
    setAccessTokenProvider(() => "old");
    const renewer = jest.fn(async () => "new");
    setSessionRenewer(renewer);
    const adapter = server("TOKEN_EXPIRED");

    const response = await apiClient.get("/activities", { adapter });

    expect(response.data).toEqual({ ok: true });
    expect(renewer).toHaveBeenCalledWith("old");
    expect(adapter).toHaveBeenCalledTimes(2);
    expect(adapter.mock.calls[1][0].headers.Authorization).toBe("Bearer new");
  });

  test("a token set by the caller is renewed too", async () => {
    setSessionRenewer(async () => "new");
    const adapter = server("SESSION_REVOKED");

    await apiClient.get("/users/me/profile", { adapter, headers: { Authorization: "Bearer old" } });

    expect(adapter.mock.calls[1][0].headers.Authorization).toBe("Bearer new");
  });

  test("an ended session gives the original error", async () => {
    setAccessTokenProvider(() => "old");
    setSessionRenewer(async () => undefined);

    await expect(apiClient.get("/activities", { adapter: server("SESSION_REVOKED") })).rejects.toMatchObject({
      response: { status: 401 },
    });
  });

  test("tries once: a new token that is refused too gives the error", async () => {
    setAccessTokenProvider(() => "old");
    const renewer = jest.fn(async () => "new");
    setSessionRenewer(renewer);
    const adapter = jest.fn(async (config: InternalAxiosRequestConfig) => {
      throw refusal(config, "ACCOUNT_SUSPENDED");
    });

    await expect(apiClient.get("/activities", { adapter })).rejects.toBeInstanceOf(AxiosError);
    expect(renewer).toHaveBeenCalledTimes(1);
    expect(adapter).toHaveBeenCalledTimes(2);
  });

  test("a wrong password and the /auth/ calls do not renew the session", async () => {
    setAccessTokenProvider(() => "old");
    const renewer = jest.fn(async () => "new");
    setSessionRenewer(renewer);

    await expect(apiClient.delete("/users/me", { adapter: server("INVALID_CREDENTIALS") })).rejects.toBeInstanceOf(AxiosError);
    await expect(apiClient.post("/auth/refresh", {}, { adapter: server("TOKEN_EXPIRED") })).rejects.toBeInstanceOf(AxiosError);
    expect(renewer).not.toHaveBeenCalled();
  });

  test("a request sent without a token is not renewed", async () => {
    const renewer = jest.fn(async () => "new");
    setSessionRenewer(renewer);
    const adapter = jest.fn(async (config: InternalAxiosRequestConfig) => {
      throw refusal(config, "NOT_AUTHENTICATED");
    });

    await expect(apiClient.get("/activities", { adapter })).rejects.toBeInstanceOf(AxiosError);
    expect(renewer).not.toHaveBeenCalled();
  });
});
