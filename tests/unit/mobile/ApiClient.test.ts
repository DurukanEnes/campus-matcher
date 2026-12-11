import type { InternalAxiosRequestConfig } from "axios";
import { apiClient, setAccessTokenProvider } from "../../../mobile/src/api/client";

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
