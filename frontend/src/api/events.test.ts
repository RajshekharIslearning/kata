import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "./client";
import { listEventsRequest, searchEventsRequest } from "./events";

describe("events API client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("listEventsRequest calls /api/events with page and page_size", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ items: [], page: 2, page_size: 10, total: 0 }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    const result = await listEventsRequest(2, 10);

    expect(result.page).toBe(2);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/events?page=2&page_size=10",
      expect.any(Object),
    );
  });

  it("searchEventsRequest serializes combined filters, date ranges, and pagination", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ items: [], page: 1, page_size: 20, total: 0 }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    await searchEventsRequest({
      name: "Tech",
      venue: "Ahmedabad",
      category: "conference",
      date_from: "2030-01-01T00:00:00.000Z",
      date_to: "2030-12-31T23:59:59.000Z",
      min_price: "100",
      max_price: "1500",
      page: 3,
      page_size: 20,
    });

    const calledUrl = String(fetchMock.mock.calls[0]?.[0]);
    const url = new URL(calledUrl);
    expect(url.pathname).toBe("/api/events/search");
    expect(url.searchParams.get("name")).toBe("Tech");
    expect(url.searchParams.get("venue")).toBe("Ahmedabad");
    expect(url.searchParams.get("category")).toBe("conference");
    expect(url.searchParams.get("date_from")).toBe("2030-01-01T00:00:00.000Z");
    expect(url.searchParams.get("date_to")).toBe("2030-12-31T23:59:59.000Z");
    expect(url.searchParams.get("min_price")).toBe("100");
    expect(url.searchParams.get("max_price")).toBe("1500");
    expect(url.searchParams.get("page")).toBe("3");
    expect(url.searchParams.get("page_size")).toBe("20");
  });

  it("propagates ApiError on backend 422 validation errors", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({
            error: {
              code: "VALIDATION_ERROR",
              message: "Request validation failed.",
              details: [
                {
                  field: "date_from",
                  message: "date_from must not be after date_to.",
                },
              ],
              request_id: "req-1",
            },
          }),
          { status: 422, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      searchEventsRequest({
        date_from: "2030-05-01T00:00:00Z",
        date_to: "2030-04-01T00:00:00Z",
      }),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      code: "VALIDATION_ERROR",
    });

    try {
      await searchEventsRequest({ name: "x" });
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
    }
  });
});
