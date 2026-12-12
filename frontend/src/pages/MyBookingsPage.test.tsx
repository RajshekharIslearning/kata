import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import * as bookingsApi from "../api/bookings";
import { ApiError } from "../api/client";
import type { BookingItem } from "../api/types";

vi.mock("../api/bookings", () => ({
  bookTicketsRequest: vi.fn(),
  listMyBookingsRequest: vi.fn(),
  cancelBookingRequest: vi.fn(),
}));

function makeBooking(overrides: Partial<BookingItem> = {}): BookingItem {
  return {
    id: 41,
    tickets: 2,
    ticket_price_at_booking: "500.00",
    total_price: "1000.00",
    status: "confirmed",
    booked_at: "2029-12-01T08:15:00Z",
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

function renderMyBookings() {
  sessionStorage.setItem(
    "event_booking_session",
    JSON.stringify({
      token: "jwt-user",
      user: { id: 1, name: "Alice", email: "alice@example.com", role: "user" },
    }),
  );
  return render(
    <MemoryRouter initialEntries={["/bookings"]}>
      <App />
    </MemoryRouter>,
  );
}

describe("My Bookings & Cancellation (TC-FE-029..033)", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("shows loading skeletons, empty state with events link, and error + Retry (TC-FE-033)", async () => {
    const user = userEvent.setup();
    vi.mocked(bookingsApi.listMyBookingsRequest).mockReturnValueOnce(
      new Promise(() => {}),
    );
    const { unmount } = renderMyBookings();
    expect(screen.getAllByTestId("booking-skeleton").length).toBeGreaterThan(0);
    unmount();

    vi.mocked(bookingsApi.listMyBookingsRequest).mockResolvedValueOnce({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    const emptyRender = renderMyBookings();
    expect(await screen.findByText(/no bookings yet/i)).toBeInTheDocument();
    expect(
      within(screen.getByRole("main")).getByRole("link", {
        name: /browse events/i,
      }),
    ).toHaveAttribute("href", "/");
    emptyRender.unmount();

    vi.mocked(bookingsApi.listMyBookingsRequest)
      .mockRejectedValueOnce(
        new ApiError({
          status: 0,
          code: "NETWORK_ERROR",
          message: "Something went wrong. Please try again.",
        }),
      )
      .mockResolvedValueOnce({
        items: [makeBooking()],
        page: 1,
        page_size: 20,
        total: 1,
      });
    renderMyBookings();

    expect(
      await screen.findByText(/something went wrong/i),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText(/tech summit/i)).toBeInTheDocument();
  });

  it("renders status badges, snapshot price, totals, and gates Cancel by can_cancel (TC-FE-029, TC-FE-030)", async () => {
    vi.mocked(bookingsApi.listMyBookingsRequest).mockResolvedValue({
      items: [
        makeBooking({
          id: 41,
          status: "confirmed",
          can_cancel: true,
          tickets: 2,
          ticket_price_at_booking: "500.00",
          total_price: "1000.00",
          event: {
            id: 12,
            event_code: "TECH-101",
            name: "Upcoming Summit",
            venue: "Hall A",
            category: "conference",
            starts_at: "2030-06-15T10:00:00Z",
          },
        }),
        makeBooking({
          id: 42,
          status: "cancelled",
          can_cancel: false,
          tickets: 1,
          ticket_price_at_booking: "250.00",
          total_price: "250.00",
          event: {
            id: 13,
            event_code: "MUSIC-1",
            name: "Past Concert",
            venue: "Hall B",
            category: "concert",
            starts_at: "2020-01-01T10:00:00Z",
          },
        }),
      ],
      page: 1,
      page_size: 20,
      total: 2,
    });
    renderMyBookings();

    await screen.findByText(/upcoming summit/i);
    const items = screen.getAllByRole("listitem");
    expect(items).toHaveLength(2);

    expect(items[0]).toHaveTextContent(/confirmed/i);
    expect(items[0]).toHaveTextContent(/500\.00/);
    expect(items[0]).toHaveTextContent(/1,000\.00/);
    expect(
      within(items[0]).getByRole("button", { name: /cancel booking/i }),
    ).toBeInTheDocument();

    expect(items[1]).toHaveTextContent(/cancelled/i);
    expect(items[1]).toHaveTextContent(/250\.00/);
    expect(
      within(items[1]).queryByRole("button", { name: /cancel booking/i }),
    ).not.toBeInTheDocument();
  });

  it("cancels only after confirmation and updates the booking row (TC-FE-031)", async () => {
    const user = userEvent.setup();
    vi.mocked(bookingsApi.listMyBookingsRequest).mockResolvedValue({
      items: [makeBooking({ id: 41, status: "confirmed", can_cancel: true })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(bookingsApi.cancelBookingRequest).mockResolvedValue(
      makeBooking({
        id: 41,
        status: "cancelled",
        cancelled_at: "2029-12-02T09:00:00Z",
        can_cancel: false,
      }),
    );
    renderMyBookings();

    await user.click(
      await screen.findByRole("button", { name: /cancel booking/i }),
    );
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /keep/i }));
    expect(bookingsApi.cancelBookingRequest).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: /cancel booking/i }));
    const confirmDialog = screen.getByRole("dialog");
    await user.click(
      within(confirmDialog).getByRole("button", { name: /confirm cancel/i }),
    );

    await waitFor(() => {
      expect(bookingsApi.cancelBookingRequest).toHaveBeenCalledWith(41);
    });
    expect(await screen.findByText(/booking cancelled/i)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /cancel booking/i }),
    ).not.toBeInTheDocument();
  });

  it("shows mapped 409 error message when cancellation fails (TC-FE-032)", async () => {
    const user = userEvent.setup();
    vi.mocked(bookingsApi.listMyBookingsRequest).mockResolvedValue({
      items: [makeBooking({ id: 41, status: "confirmed", can_cancel: true })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(bookingsApi.cancelBookingRequest).mockRejectedValueOnce(
      new ApiError({
        status: 409,
        code: "CANCELLATION_WINDOW_CLOSED",
        message: "Event has already started.",
      }),
    );
    renderMyBookings();

    await user.click(
      await screen.findByRole("button", { name: /cancel booking/i }),
    );
    await user.click(
      within(screen.getByRole("dialog")).getByRole("button", {
        name: /confirm cancel/i,
      }),
    );

    expect(
      await screen.findByText(
        /this event has started, so the booking can no longer be cancelled\./i,
      ),
    ).toBeInTheDocument();
  });
});
