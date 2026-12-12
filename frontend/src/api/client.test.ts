import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest, configureApiClient } from "./client";

describe("API client (TC-FE-041)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    configureApiClient({ getToken: () => null, onUnauthorized: undefined });
  });

  it("attaches Authorization Bearer header when a token is present", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    configureApiClient({ getToken: () => "jwt-abc-123" });

    const data = await apiRequest<{ status: string }>("/api/health");
    expect(data).toEqual({ status: "ok" });

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(init.headers);
    expect(headers.get("Authorization")).toBe("Bearer jwt-abc-123");
  });

  it("parses standard error envelope into ApiError and invokes onUnauthorized on 401", async () => {
    const onUnauthorized = vi.fn();
    configureApiClient({ getToken: () => "expired", onUnauthorized });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: "UNAUTHENTICATED",
              message: "Authentication required.",
              details: [{ field: "token", message: "expired" }],
              request_id: "req-1",
            },
          }),
          { status: 401, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    await expect(apiRequest("/api/events")).rejects.toMatchObject({
      name: "ApiError",
      status: 401,
      code: "UNAUTHENTICATED",
      message: "Authentication required.",
      details: [{ field: "token", message: "expired" }],
    });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it("maps network failures to ApiError with code NETWORK_ERROR", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );

    let caught: unknown;
    try {
      await apiRequest("/api/events");
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
    });
  });

  it("returns undefined for 204 No Content responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 204 })),
    );

    const result = await apiRequest<void>("/api/events/1", {
      method: "DELETE",
    });
    expect(result).toBeUndefined();
  });
});
