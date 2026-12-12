import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import { ApiError } from "../api/client";
import * as eventsApi from "../api/events";
import type { EventItem } from "../api/types";

vi.mock("../api/events", () => ({
  listEventsRequest: vi.fn(),
  searchEventsRequest: vi.fn(),
}));

function makeEvent(overrides: Partial<EventItem> = {}): EventItem {
  return {
    id: 1,
    event_code: "TECH-101",
    name: "Tech Summit",
    venue: "Convention Centre",
    category: "conference",
    starts_at: "2030-06-15T10:00:00Z",
    ticket_price: "500.00",
    capacity: 100,
    seats_available: 42,
    ...overrides,
  };
}

function renderDashboard() {
  sessionStorage.setItem(
    "event_booking_session",
    JSON.stringify({
      token: "jwt-user",
      user: { id: 1, name: "Alice", email: "alice@example.com", role: "user" },
    }),
  );
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <App />
    </MemoryRouter>,
  );
}

describe("Dashboard combined filters, date ranges, and button states", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("submits combined name, venue, category, date range, and price range filters", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(eventsApi.searchEventsRequest).mockResolvedValue({
      items: [makeEvent({ id: 2, name: "PyCon India", venue: "Bengaluru" })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();

    await screen.findByRole("heading", { name: /tech summit/i });

    await user.type(screen.getByLabelText(/search by name/i), "PyCon");
    await user.type(screen.getByLabelText(/venue/i), "Bengaluru");
    await user.selectOptions(screen.getByLabelText(/category/i), "conference");
    await user.type(screen.getByLabelText(/date from/i), "2030-01-01T09:00");
    await user.type(screen.getByLabelText(/date to/i), "2030-12-31T18:00");
    await user.type(screen.getByLabelText(/min price/i), "100");
    await user.type(screen.getByLabelText(/max price/i), "1000");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    await waitFor(() => {
      expect(eventsApi.searchEventsRequest).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "PyCon",
          venue: "Bengaluru",
          category: "conference",
          date_from: expect.stringMatching(/^\d{4}-\d{2}-\d{2}T.*Z$/),
          date_to: expect.stringMatching(/^\d{4}-\d{2}-\d{2}T.*Z$/),
          min_price: "100",
          max_price: "1000",
          page: 1,
          page_size: 20,
        }),
      );
    });
    expect(
      await screen.findByRole("heading", { name: /pycon india/i }),
    ).toBeInTheDocument();
  });

  it("blocks invalid date range (date_from > date_to) before sending a request", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();
    await screen.findByRole("heading", { name: /tech summit/i });

    await user.type(screen.getByLabelText(/date from/i), "2030-06-10T10:00");
    await user.type(screen.getByLabelText(/date to/i), "2030-06-01T10:00");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(
      screen.getByText(/date from must not be after date to/i),
    ).toBeInTheDocument();
    expect(eventsApi.searchEventsRequest).not.toHaveBeenCalled();
  });

  it("shows API error message when search fails and retries cleanly", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(eventsApi.searchEventsRequest)
      .mockRejectedValueOnce(
        new ApiError({
          status: 500,
          code: "INTERNAL_ERROR",
          message: "Something went wrong. Please try again.",
        }),
      )
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 3, name: "Recovered Search" })],
        page: 1,
        page_size: 20,
        total: 1,
      });
    renderDashboard();
    await screen.findByRole("heading", { name: /tech summit/i });

    await user.type(screen.getByLabelText(/search by name/i), "Summit");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(
      await screen.findByText(/something went wrong/i),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry/i }));

    expect(
      await screen.findByRole("heading", { name: /recovered search/i }),
    ).toBeInTheDocument();
  });

  it("renders Started, Sold out, and Book button states per FR-UI-007", async () => {
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [
        makeEvent({
          id: 1,
          name: "Past Event",
          starts_at: "2020-01-01T00:00:00Z",
          seats_available: 10,
        }),
        makeEvent({
          id: 2,
          name: "Full Event",
          starts_at: "2030-01-01T00:00:00Z",
          seats_available: 0,
        }),
        makeEvent({
          id: 3,
          name: "Open Event",
          starts_at: "2030-01-01T00:00:00Z",
          seats_available: 5,
        }),
      ],
      page: 1,
      page_size: 20,
      total: 3,
    });
    renderDashboard();

    await screen.findByRole("heading", { name: /open event/i });

    expect(screen.getByRole("button", { name: /^started$/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /^sold out$/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /^book$/i })).toBeEnabled();
  });
});
