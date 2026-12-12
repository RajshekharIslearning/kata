import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import * as bookingsApi from "../api/bookings";
import { ApiError } from "../api/client";
import * as eventsApi from "../api/events";
import type { BookingItem, EventItem } from "../api/types";

vi.mock("../api/events", () => ({
  listEventsRequest: vi.fn(),
  searchEventsRequest: vi.fn(),
}));

vi.mock("../api/bookings", () => ({
  bookTicketsRequest: vi.fn(),
}));

function makeEvent(overrides: Partial<EventItem> = {}): EventItem {
  return {
    id: 12,
    event_code: "TECH-101",
    name: "Tech Summit",
    venue: "Convention Centre",
    category: "conference",
    starts_at: "2030-06-15T10:00:00Z",
    ticket_price: "500.00",
    capacity: 100,
    seats_available: 3,
    ...overrides,
  };
}

function makeBooking(overrides: Partial<BookingItem> = {}): BookingItem {
  return {
    id: 41,
    tickets: 2,
    ticket_price_at_booking: "500.00",
    total_price: "1000.00",
    status: "confirmed",
    booked_at: "2026-12-12T08:15:00Z",
    cancelled_at: null,
    can_cancel: true,
    event: {
      id: 12,
      event_code: "TECH-101",
      name: "Tech Summit",
      venue: "Convention Centre",
      category: "conference",
      starts_at: "2030-06-15T10:00:00Z",
    },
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

describe("Booking Dialog & Button States (TC-FE-020..028, TC-FE-040)", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
    sessionStorage.clear();
  });

  it("transitions Book button to Started when fake timer crosses starts_at (TC-FE-020, TC-FE-022)", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2030-06-15T09:59:45Z"));
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ starts_at: "2030-06-15T10:00:00Z" })],
      page: 1,
      page_size: 20,
      total: 1,
    });

    renderDashboard();
    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.getByRole("button", { name: /^book$/i })).toBeEnabled();

    await act(async () => {
      vi.advanceTimersByTime(30_000);
    });

    expect(screen.getByRole("button", { name: /^started$/i })).toBeDisabled();
  });

  it("updates live total with quantity stepper bounded by available seats (TC-FE-023)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ seats_available: 2, ticket_price: "500.00" })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();

    await user.click(await screen.findByRole("button", { name: /^book$/i }));

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveTextContent(/500\.00/);

    const decrease = screen.getByRole("button", { name: /decrease/i });
    const increase = screen.getByRole("button", { name: /increase/i });
    expect(decrease).toBeDisabled();

    await user.click(increase);
    expect(screen.getByLabelText(/tickets/i)).toHaveValue(2);
    expect(dialog).toHaveTextContent(/1,000\.00/);
    expect(increase).toBeDisabled();
  });

  it("blocks invalid manual quantities (0, 1.5, > seats) and disables Confirm (TC-FE-024)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ seats_available: 3 })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();

    await user.click(await screen.findByRole("button", { name: /^book$/i }));
    const input = screen.getByLabelText(/tickets/i);
    const confirmBtn = screen.getByRole("button", {
      name: /confirm booking/i,
    });

    await user.clear(input);
    await user.type(input, "0");
    expect(confirmBtn).toBeDisabled();
    expect(screen.getByRole("dialog")).toHaveTextContent(
      /enter a whole number between 1 and 3/i,
    );

    await user.clear(input);
    await user.type(input, "1.5");
    expect(confirmBtn).toBeDisabled();

    await user.clear(input);
    await user.type(input, "5");
    expect(confirmBtn).toBeDisabled();
  });

  it("submits booking, shows confirmation summary, and refetches events (TC-FE-025)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest)
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 12, seats_available: 5 })],
        page: 1,
        page_size: 20,
        total: 1,
      })
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 12, seats_available: 3 })],
        page: 1,
        page_size: 20,
        total: 1,
      });
    vi.mocked(bookingsApi.bookTicketsRequest).mockResolvedValue(
      makeBooking({ id: 41, tickets: 2, total_price: "1000.00" }),
    );
    renderDashboard();

    await user.click(await screen.findByRole("button", { name: /^book$/i }));
    await user.click(screen.getByRole("button", { name: /increase/i }));
    await user.click(screen.getByRole("button", { name: /confirm booking/i }));

    await waitFor(() => {
      expect(bookingsApi.bookTicketsRequest).toHaveBeenCalledWith(12, 2);
    });
    expect(
      await screen.findByText(/booking confirmed/i),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(eventsApi.listEventsRequest).toHaveBeenCalledTimes(2);
    });
  });

  it("handles 409 INSUFFICIENT_SEATS by showing message, refreshing seats, and keeping dialog open (TC-FE-026)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest)
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 12, seats_available: 5 })],
        page: 1,
        page_size: 20,
        total: 1,
      })
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 12, seats_available: 1 })],
        page: 1,
        page_size: 20,
        total: 1,
      });
    vi.mocked(bookingsApi.bookTicketsRequest).mockRejectedValueOnce(
      new ApiError({
        status: 409,
        code: "INSUFFICIENT_SEATS",
        message: "Not enough seats available.",
      }),
    );
    renderDashboard();

    await user.click(await screen.findByRole("button", { name: /^book$/i }));
    await user.click(screen.getByRole("button", { name: /confirm booking/i }));

    expect(
      await screen.findByText(
        /not enough seats left\. availability has been refreshed\./i,
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await waitFor(() => {
      expect(eventsApi.listEventsRequest).toHaveBeenCalledTimes(2);
    });
  });

  it("handles 409 EVENT_ALREADY_STARTED and network errors inside the open dialog (TC-FE-027, TC-FE-028)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ id: 12, seats_available: 5 })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(bookingsApi.bookTicketsRequest)
      .mockRejectedValueOnce(
        new ApiError({
          status: 409,
          code: "EVENT_ALREADY_STARTED",
          message: "Event already started.",
        }),
      )
      .mockRejectedValueOnce(
        new ApiError({
          status: 0,
          code: "NETWORK_ERROR",
          message: "Something went wrong. Please try again.",
        }),
      );
    renderDashboard();

    await user.click(await screen.findByRole("button", { name: /^book$/i }));
    await user.click(screen.getByRole("button", { name: /confirm booking/i }));
    expect(
      await screen.findByText(/this event has already started\./i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /confirm booking/i }));
    expect(
      await screen.findByText(/something went wrong\. please try again\./i),
    ).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("closes on Escape and returns focus to the triggering Book button (TC-FE-040)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ id: 12, seats_available: 5 })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderDashboard();

    const bookButton = await screen.findByRole("button", { name: /^book$/i });
    await user.click(bookButton);
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    expect(bookButton).toHaveFocus();
  });
});
