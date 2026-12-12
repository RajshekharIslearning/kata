import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import * as bookingsApi from "../api/bookings";
import * as eventsApi from "../api/events";
import type { BookingItem, EventItem } from "../api/types";

vi.mock("../api/events", () => ({
  listEventsRequest: vi.fn(),
  searchEventsRequest: vi.fn(),
  createEventRequest: vi.fn(),
  updateEventRequest: vi.fn(),
  deleteEventRequest: vi.fn(),
  addSeatsRequest: vi.fn(),
}));

vi.mock("../api/bookings", () => ({
  bookTicketsRequest: vi.fn(),
  listMyBookingsRequest: vi.fn(),
  cancelBookingRequest: vi.fn(),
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
    seats_available: 42,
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

function renderAs(role: "user" | "admin", initialPath: string) {
  sessionStorage.setItem(
    "event_booking_session",
    JSON.stringify({
      token: role === "admin" ? "jwt-admin" : "jwt-user",
      user: {
        id: role === "admin" ? 99 : 1,
        name: role === "admin" ? "Admin" : "Alice",
        email: role === "admin" ? "admin@example.com" : "alice@example.com",
        role,
      },
    }),
  );
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <App />
    </MemoryRouter>,
  );
}

describe("Step F8 Accessibility & Responsive Polish", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("gives Navbar Log out button a minimum 44px touch target", async () => {
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    renderAs("user", "/");

    const logoutBtn = await screen.findByRole("button", { name: /log out/i });
    expect(logoutBtn.className).toContain("min-h-[44px]");
  });

  it("applies motion-reduce:animate-none to loading skeletons across pages", () => {
    vi.mocked(eventsApi.listEventsRequest).mockReturnValue(
      new Promise(() => {}),
    );
    const dash = renderAs("user", "/");
    for (const el of screen.getAllByTestId("event-skeleton")) {
      expect(el.className).toContain("motion-reduce:animate-none");
    }
    dash.unmount();

    vi.mocked(bookingsApi.listMyBookingsRequest).mockReturnValue(
      new Promise(() => {}),
    );
    const bookings = renderAs("user", "/bookings");
    for (const el of screen.getAllByTestId("booking-skeleton")) {
      expect(el.className).toContain("motion-reduce:animate-none");
    }
    bookings.unmount();

    vi.mocked(eventsApi.listEventsRequest).mockReturnValue(
      new Promise(() => {}),
    );
    renderAs("admin", "/admin/events");
    for (const el of screen.getAllByTestId("admin-event-skeleton")) {
      expect(el.className).toContain("motion-reduce:animate-none");
    }
  });

  it("renders a stacked-card layout on small screens for AdminEventsPage", async () => {
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderAs("admin", "/admin/events");

    const cardsContainer = await screen.findByTestId("admin-events-list");
    const firstCard = within(cardsContainer).getAllByRole("listitem")[0];
    expect(firstCard.className).toContain("flex-col");
    expect(firstCard.className).toMatch(/md:grid|sm:grid/);
    expect(
      within(cardsContainer).getByText(/tech summit/i),
    ).toBeInTheDocument();
    expect(
      within(cardsContainer).getByRole("button", { name: /^edit$/i }),
    ).toBeInTheDocument();
    expect(
      within(cardsContainer).getByRole("button", { name: /add seats/i }),
    ).toBeInTheDocument();
    expect(
      within(cardsContainer).getByRole("button", { name: /^delete$/i }),
    ).toBeInTheDocument();
  });

  it("traps keyboard Tab and Shift+Tab focus inside BookingDialog", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderAs("user", "/");

    await user.click(await screen.findByRole("button", { name: /^book$/i }));
    const dialog = screen.getByRole("dialog");
    const closeBtn = within(dialog).getByRole("button", {
      name: /close dialog/i,
    });
    const confirmBtn = within(dialog).getByRole("button", {
      name: /confirm booking/i,
    });

    confirmBtn.focus();
    expect(confirmBtn).toHaveFocus();
    await user.tab();
    expect(closeBtn).toHaveFocus();

    await user.tab({ shift: true });
    expect(confirmBtn).toHaveFocus();
  });

  it("traps keyboard Tab and Shift+Tab focus inside EventFormDialog", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    renderAs("admin", "/admin/events");

    await user.click(await screen.findByRole("button", { name: /new event/i }));
    const dialog = screen.getByRole("dialog");
    const codeInput = within(dialog).getByLabelText(/event code/i);
    const submitBtn = within(dialog).getByRole("button", {
      name: /create event/i,
    });

    submitBtn.focus();
    expect(submitBtn).toHaveFocus();
    await user.tab();
    expect(codeInput).toHaveFocus();

    await user.tab({ shift: true });
    expect(submitBtn).toHaveFocus();
  });

  it("traps keyboard Tab and Shift+Tab focus inside MyBookingsPage cancel dialog", async () => {
    const user = userEvent.setup();
    vi.mocked(bookingsApi.listMyBookingsRequest).mockResolvedValue({
      items: [makeBooking()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderAs("user", "/bookings");

    await user.click(
      await screen.findByRole("button", { name: /cancel booking/i }),
    );
    const dialog = screen.getByRole("dialog");
    const keepBtn = within(dialog).getByRole("button", {
      name: /keep booking/i,
    });
    const confirmBtn = within(dialog).getByRole("button", {
      name: /confirm cancel/i,
    });

    confirmBtn.focus();
    expect(confirmBtn).toHaveFocus();
    await user.tab();
    expect(keepBtn).toHaveFocus();

    await user.tab({ shift: true });
    expect(confirmBtn).toHaveFocus();
  });
});
