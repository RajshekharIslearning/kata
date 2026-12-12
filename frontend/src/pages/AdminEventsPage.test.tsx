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
  createEventRequest: vi.fn(),
  updateEventRequest: vi.fn(),
  deleteEventRequest: vi.fn(),
  addSeatsRequest: vi.fn(),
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

function renderAdminEvents() {
  sessionStorage.setItem(
    "event_booking_session",
    JSON.stringify({
      token: "jwt-admin",
      user: {
        id: 99,
        name: "Admin",
        email: "admin@example.com",
        role: "admin",
      },
    }),
  );
  return render(
    <MemoryRouter initialEntries={["/admin/events"]}>
      <App />
    </MemoryRouter>,
  );
}

describe("Admin Event Management (TC-FE-034..039)", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("renders empty state and admin event rows with Edit, Add seats, and Delete actions (TC-FE-034)", async () => {
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValueOnce({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    const emptyRender = renderAdminEvents();
    expect(
      await screen.findByText(/no upcoming events\. create one\./i),
    ).toBeInTheDocument();
    emptyRender.unmount();

    vi.mocked(eventsApi.listEventsRequest).mockResolvedValueOnce({
      items: [makeEvent()],
      page: 1,
      page_size: 20,
      total: 1,
    });
    renderAdminEvents();

    expect(await screen.findByText(/tech summit/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /new event/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^edit$/i })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /add seats/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /^delete$/i }),
    ).toBeInTheDocument();
  });

  it("validates event form and creates a new event, refreshing the list (TC-FE-035)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest)
      .mockResolvedValueOnce({ items: [], page: 1, page_size: 20, total: 0 })
      .mockResolvedValueOnce({
        items: [makeEvent({ event_code: "PYCON-30", name: "PyCon 2030" })],
        page: 1,
        page_size: 20,
        total: 1,
      });
    vi.mocked(eventsApi.createEventRequest).mockResolvedValueOnce(
      makeEvent({ event_code: "PYCON-30", name: "PyCon 2030" }),
    );
    renderAdminEvents();

    await user.click(await screen.findByRole("button", { name: /new event/i }));
    const dialog = screen.getByRole("dialog");

    await user.click(
      within(dialog).getByRole("button", { name: /create event/i }),
    );
    expect(eventsApi.createEventRequest).not.toHaveBeenCalled();

    await user.type(within(dialog).getByLabelText(/event code/i), "pycon-30");
    await user.type(within(dialog).getByLabelText(/^name$/i), "PyCon 2030");
    await user.type(within(dialog).getByLabelText(/venue/i), "Hall A");
    await user.selectOptions(
      within(dialog).getByLabelText(/category/i),
      "conference",
    );
    await user.type(
      within(dialog).getByLabelText(/starts at/i),
      "2030-07-01T10:00",
    );
    await user.type(within(dialog).getByLabelText(/ticket price/i), "750.00");
    await user.type(within(dialog).getByLabelText(/capacity/i), "150");
    await user.click(
      within(dialog).getByRole("button", { name: /create event/i }),
    );

    await waitFor(() => {
      expect(eventsApi.createEventRequest).toHaveBeenCalledWith(
        expect.objectContaining({
          event_code: "PYCON-30",
          name: "PyCon 2030",
          venue: "Hall A",
          category: "conference",
          ticket_price: "750.00",
          capacity: 150,
        }),
      );
    });
    expect(await screen.findByText(/pycon 2030/i)).toBeInTheDocument();
  });

  it("shows EVENT_CODE_EXISTS error on the event_code field (TC-FE-036)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
    });
    vi.mocked(eventsApi.createEventRequest).mockRejectedValueOnce(
      new ApiError({
        status: 409,
        code: "EVENT_CODE_EXISTS",
        message: "Event code already exists.",
      }),
    );
    renderAdminEvents();

    await user.click(await screen.findByRole("button", { name: /new event/i }));
    const dialog = screen.getByRole("dialog");

    await user.type(within(dialog).getByLabelText(/event code/i), "TECH-101");
    await user.type(within(dialog).getByLabelText(/^name$/i), "Tech Summit");
    await user.type(within(dialog).getByLabelText(/venue/i), "Hall A");
    await user.type(
      within(dialog).getByLabelText(/starts at/i),
      "2030-07-01T10:00",
    );
    await user.type(within(dialog).getByLabelText(/ticket price/i), "500.00");
    await user.type(within(dialog).getByLabelText(/capacity/i), "100");
    await user.click(
      within(dialog).getByRole("button", { name: /create event/i }),
    );

    expect(
      await within(dialog).findByText(
        /an event with this code already exists\./i,
      ),
    ).toBeInTheDocument();
  });

  it("prefills Edit form and submits update payload without inventory fields (TC-FE-037)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ id: 12, name: "Tech Summit" })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(eventsApi.updateEventRequest).mockResolvedValueOnce(
      makeEvent({ id: 12, name: "Tech Summit Updated" }),
    );
    renderAdminEvents();

    await user.click(await screen.findByRole("button", { name: /^edit$/i }));
    const dialog = screen.getByRole("dialog");

    expect(within(dialog).getByLabelText(/event code/i)).toHaveValue(
      "TECH-101",
    );
    expect(
      within(dialog).queryByLabelText(/capacity/i),
    ).not.toBeInTheDocument();

    const nameInput = within(dialog).getByLabelText(/^name$/i);
    await user.clear(nameInput);
    await user.type(nameInput, "Tech Summit Updated");
    await user.click(
      within(dialog).getByRole("button", { name: /save changes/i }),
    );

    await waitFor(() => {
      expect(eventsApi.updateEventRequest).toHaveBeenCalledWith(
        12,
        expect.objectContaining({
          event_code: "TECH-101",
          name: "Tech Summit Updated",
        }),
      );
    });
    const sentPayload = vi.mocked(eventsApi.updateEventRequest).mock
      .calls[0]?.[1];
    expect(sentPayload).not.toHaveProperty("capacity");
    expect(sentPayload).not.toHaveProperty("seats_available");
  });

  it("confirms before deleting and shows EVENT_HAS_BOOKINGS message on 409 (TC-FE-038)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest).mockResolvedValue({
      items: [makeEvent({ id: 12 })],
      page: 1,
      page_size: 20,
      total: 1,
    });
    vi.mocked(eventsApi.deleteEventRequest).mockRejectedValueOnce(
      new ApiError({
        status: 409,
        code: "EVENT_HAS_BOOKINGS",
        message: "Event has bookings.",
      }),
    );
    renderAdminEvents();

    await user.click(await screen.findByRole("button", { name: /^delete$/i }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /cancel/i }));
    expect(eventsApi.deleteEventRequest).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: /^delete$/i }));
    await user.click(
      within(screen.getByRole("dialog")).getByRole("button", {
        name: /confirm delete/i,
      }),
    );

    await waitFor(() => {
      expect(eventsApi.deleteEventRequest).toHaveBeenCalledWith(12);
    });
    expect(
      await screen.findByText(
        /this event has bookings and can't be deleted\./i,
      ),
    ).toBeInTheDocument();
  });

  it("validates and adds seats, refreshing counts (TC-FE-039)", async () => {
    const user = userEvent.setup();
    vi.mocked(eventsApi.listEventsRequest)
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 12, capacity: 100, seats_available: 42 })],
        page: 1,
        page_size: 20,
        total: 1,
      })
      .mockResolvedValueOnce({
        items: [makeEvent({ id: 12, capacity: 150, seats_available: 92 })],
        page: 1,
        page_size: 20,
        total: 1,
      });
    vi.mocked(eventsApi.addSeatsRequest).mockResolvedValueOnce(
      makeEvent({ id: 12, capacity: 150, seats_available: 92 }),
    );
    renderAdminEvents();

    await user.click(await screen.findByRole("button", { name: /add seats/i }));
    const dialog = screen.getByRole("dialog");
    const seatsInput = within(dialog).getByLabelText(/seats to add/i);

    await user.type(seatsInput, "0");
    await user.click(
      within(dialog).getByRole("button", { name: /confirm add seats/i }),
    );
    expect(eventsApi.addSeatsRequest).not.toHaveBeenCalled();

    await user.clear(seatsInput);
    await user.type(seatsInput, "50");
    await user.click(
      within(dialog).getByRole("button", { name: /confirm add seats/i }),
    );

    await waitFor(() => {
      expect(eventsApi.addSeatsRequest).toHaveBeenCalledWith(12, 50);
    });
    expect(await screen.findByText(/92 \/ 150/)).toBeInTheDocument();
  });
});
