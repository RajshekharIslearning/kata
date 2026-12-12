import { render, screen, waitFor, within } from "@testing-library/react";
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
    name: "Tech Conference",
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

describe("Dashboard & Event Filters (TC-FE-012..019)", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("shows loading skeletons while fetching upcoming events (TC-FE-012)", () => {
    vi.mocked(eventsApi.listEventsRequest).mockReturnValue(
      new Promise(() => {}),
    );
    renderDashboard();

    expect(screen.getAllByTestId("event-skeleton").length).toBeGreaterThan(0);
  });

  it("renders event cards with name, venue, category, date, price, and seats (TC-FE-013)", async () => {
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();

    expect(
      await screen.findByRole("heading", { name: /tech conference/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/convention centre/i)).toBeInTheDocument();
    expect(
      within(screen.getByRole("article")).getByText(/^conference$/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/2030/)).toBeInTheDocument();
    expect(screen.getByText(/500\.00/)).toBeInTheDocument();
    expect(screen.getByText(/42/)).toBeInTheDocument();
  });

  it("renders empty state when no upcoming events exist (TC-FE-014)", async () => {
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    renderDashboard();

    expect(await screen.findByText(/no upcoming events/i)).toBeInTheDocument();
  });

  it("renders error state and retries on Retry click (TC-FE-015)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest)
      .mockRejectedValueOnce(
        new ApiError({
          status: 0,
          code: "NETWORK_ERROR",
          message: "Something went wrong. Please try again.",
        }),
      )
      .mockResolvedValueOnce({
        items: [makeEvent({ name: "Recovered Event" })],
        page: 1,
        page_size: 20,
        total: 1,
      });
    renderDashboard();

    expect(
      await screen.findByText(/something went wrong/i),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry/i }));

    expect(
      await screen.findByRole("heading", { name: /recovered event/i }),
    ).toBeInTheDocument();
  });

  it("submits filters to searchEventsRequest and resets back to listEventsRequest (TC-FE-016, TC-FE-018)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(eventsApi.searchEventsRequest).mockResolvedValue({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    renderDashboard();

    await screen.findByRole("heading", { name: /tech conference/i });

    await user.type(screen.getByLabelText(/search by name/i), "PyCon");
    await user.selectOptions(screen.getByLabelText(/category/i), "sports");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    await waitFor(() => {
      expect(eventsApi.searchEventsRequest).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "PyCon",
          category: "sports",
          page: 1,
        }),
      );
    });
    expect(
      await screen.findByText(/no events match your filters/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /reset/i }));
    await waitFor(() => {
      expect(eventsApi.listEventsRequest).toHaveBeenCalledTimes(2);
    });
  });

  it("blocks invalid date or price ranges before sending any request (TC-FE-017)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();
    await screen.findByRole("heading", { name: /tech conference/i });

    await user.type(screen.getByLabelText(/min price/i), "500");
    await user.type(screen.getByLabelText(/max price/i), "100");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(
      screen.getByText(/min price cannot exceed max price/i),
    ).toBeInTheDocument();
    expect(eventsApi.searchEventsRequest).not.toHaveBeenCalled();
  });

  it("changes page using pagination controls (TC-FE-019)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest)
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 1, name: "Page One Event" })],
        page: 1,
        page_size: 20,
        total: 25,
      })
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 2, name: "Page Two Event" })],
        page: 2,
        page_size: 20,
        total: 25,
      });
    renderDashboard();

    await screen.findByRole("heading", { name: /page one event/i });
    await user.click(screen.getByRole("button", { name: /next/i }));

    await waitFor(() => {
      expect(eventsApi.listEventsRequest).toHaveBeenCalledWith(2, 20);
    });
    expect(
      await screen.findByRole("heading", { name: /page two event/i }),
    ).toBeInTheDocument();
  });
});
