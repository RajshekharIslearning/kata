import { useEffect, useRef, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import {
  createEventRequest,
  updateEventRequest,
  type UpdateEventPayload,
} from "../api/events";
import type { EventCategory, EventItem } from "../api/types";
import { toLocalInputValue, toUtcIsoString } from "../lib/datetime";
import { trapDialogTabKey } from "../lib/focusTrap";

const CATEGORIES: readonly EventCategory[] = [
  "concert",
  "conference",
  "sports",
  "theatre",
  "other",
];

const EVENT_CODE_PATTERN = /^[A-Z0-9][A-Z0-9_-]{2,29}$/;
const PRICE_PATTERN = /^\d+(\.\d{1,2})?$/;

interface EventFormDialogProps {
  initialEvent: EventItem | null;
  onClose: () => void;
  onSuccess: (message: string) => void;
}

type FormField =
  | "event_code"
  | "name"
  | "venue"
  | "category"
  | "starts_at"
  | "ticket_price"
  | "capacity";

export function EventFormDialog({
  initialEvent,
  onClose,
  onSuccess,
}: EventFormDialogProps) {
  const isEdit = initialEvent !== null;
  const [eventCode, setEventCode] = useState(initialEvent?.event_code ?? "");
  const [name, setName] = useState(initialEvent?.name ?? "");
  const [venue, setVenue] = useState(initialEvent?.venue ?? "");
  const [category, setCategory] = useState<EventCategory>(
    initialEvent?.category ?? "conference",
  );
  const [startsAt, setStartsAt] = useState(
    initialEvent ? toLocalInputValue(initialEvent.starts_at) : "",
  );
  const [ticketPrice, setTicketPrice] = useState(
    initialEvent?.ticket_price ?? "",
  );
  const [capacity, setCapacity] = useState("");

  const [fieldErrors, setFieldErrors] = useState<
    Partial<Record<FormField, string>>
  >({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const dialogRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && !isSubmitting) {
        e.preventDefault();
        onClose();
        return;
      }
      trapDialogTabKey(e, dialogRef.current);
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isSubmitting, onClose]);

  function validate(): Partial<Record<FormField, string>> {
    const errors: Partial<Record<FormField, string>> = {};
    const normalizedCode = eventCode.trim().toUpperCase();
    const trimmedName = name.trim();
    const trimmedVenue = venue.trim();
    const trimmedPrice = ticketPrice.trim();

    if (!EVENT_CODE_PATTERN.test(normalizedCode)) {
      errors.event_code =
        "Event code must be 3–30 uppercase letters, digits, hyphens, or underscores.";
    }
    if (trimmedName.length < 1 || trimmedName.length > 150) {
      errors.name = "Name must be between 1 and 150 characters.";
    }
    if (trimmedVenue.length < 1 || trimmedVenue.length > 200) {
      errors.venue = "Venue must be between 1 and 200 characters.";
    }
    if (!startsAt) {
      errors.starts_at = "Start date and time is required.";
    } else {
      const parsedStart = new Date(startsAt).getTime();
      if (Number.isNaN(parsedStart) || parsedStart <= Date.now()) {
        errors.starts_at = "Start time must be in the future.";
      }
    }
    if (
      !PRICE_PATTERN.test(trimmedPrice) ||
      Number(trimmedPrice) < 0 ||
      Number(trimmedPrice) > 1_000_000
    ) {
      errors.ticket_price =
        "Ticket price must be between 0.00 and 1000000.00 with at most 2 decimals.";
    }
    if (!isEdit) {
      const trimmedCap = capacity.trim();
      const capNum = Number(trimmedCap);
      if (!/^\d+$/.test(trimmedCap) || capNum < 1 || capNum > 1_000_000) {
        errors.capacity =
          "Capacity must be a whole number between 1 and 1,000,000.";
      }
    }
    return errors;
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setFormError(null);
    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0 || isSubmitting) {
      return;
    }

    const basePayload: UpdateEventPayload = {
      event_code: eventCode.trim().toUpperCase(),
      name: name.trim(),
      venue: venue.trim(),
      category,
      starts_at: toUtcIsoString(startsAt),
      ticket_price: ticketPrice.trim(),
    };

    setIsSubmitting(true);
    try {
      if (isEdit && initialEvent) {
        await updateEventRequest(initialEvent.id, basePayload);
        onSuccess("Event updated.");
      } else {
        await createEventRequest({
          ...basePayload,
          capacity: Number(capacity.trim()),
        });
        onSuccess("Event created.");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "EVENT_CODE_EXISTS") {
          setFieldErrors({
            event_code: "An event with this code already exists.",
          });
        } else if (err.code === "EVENT_ALREADY_STARTED") {
          setFormError("This event has already started.");
        } else if (err.code === "FORBIDDEN") {
          setFormError("You don't have permission to do that.");
        } else if (err.code === "NETWORK_ERROR" || err.status >= 500) {
          setFormError("Something went wrong. Please try again.");
        } else if (err.details.length > 0) {
          const mapped: Partial<Record<FormField, string>> = {};
          for (const detail of err.details) {
            if (
              detail.field === "event_code" ||
              detail.field === "name" ||
              detail.field === "venue" ||
              detail.field === "category" ||
              detail.field === "starts_at" ||
              detail.field === "ticket_price" ||
              detail.field === "capacity"
            ) {
              mapped[detail.field] = detail.message;
            }
          }
          if (Object.keys(mapped).length > 0) {
            setFieldErrors(mapped);
          } else {
            setFormError(err.message);
          }
        } else {
          setFormError(err.message);
        }
      } else {
        setFormError("Something went wrong. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="event-form-title"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg bg-white p-6 shadow-xl"
      >
        <h2
          id="event-form-title"
          className="text-lg font-semibold text-slate-900"
        >
          {isEdit ? "Edit event" : "New event"}
        </h2>

        <form onSubmit={handleSubmit} noValidate className="mt-4 space-y-3">
          <div>
            <label
              htmlFor="event-code"
              className="block text-sm font-medium text-slate-700"
            >
              Event code
            </label>
            <input
              id="event-code"
              type="text"
              value={eventCode}
              onChange={(e) => setEventCode(e.target.value.toUpperCase())}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
            {fieldErrors.event_code && (
              <p role="alert" className="mt-1 text-sm text-red-700">
                {fieldErrors.event_code}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="event-name"
              className="block text-sm font-medium text-slate-700"
            >
              Name
            </label>
            <input
              id="event-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
            {fieldErrors.name && (
              <p role="alert" className="mt-1 text-sm text-red-700">
                {fieldErrors.name}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="event-venue"
              className="block text-sm font-medium text-slate-700"
            >
              Venue
            </label>
            <input
              id="event-venue"
              type="text"
              value={venue}
              onChange={(e) => setVenue(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
            {fieldErrors.venue && (
              <p role="alert" className="mt-1 text-sm text-red-700">
                {fieldErrors.venue}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="event-category"
              className="block text-sm font-medium text-slate-700"
            >
              Category
            </label>
            <select
              id="event-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as EventCategory)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            >
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="event-starts-at"
              className="block text-sm font-medium text-slate-700"
            >
              Starts at (local time)
            </label>
            <input
              id="event-starts-at"
              type="datetime-local"
              value={startsAt}
              onChange={(e) => setStartsAt(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
            {fieldErrors.starts_at && (
              <p role="alert" className="mt-1 text-sm text-red-700">
                {fieldErrors.starts_at}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="event-ticket-price"
              className="block text-sm font-medium text-slate-700"
            >
              Ticket price
            </label>
            <input
              id="event-ticket-price"
              type="text"
              inputMode="decimal"
              value={ticketPrice}
              onChange={(e) => setTicketPrice(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
            {fieldErrors.ticket_price && (
              <p role="alert" className="mt-1 text-sm text-red-700">
                {fieldErrors.ticket_price}
              </p>
            )}
          </div>

          {!isEdit && (
            <div>
              <label
                htmlFor="event-capacity"
                className="block text-sm font-medium text-slate-700"
              >
                Capacity
              </label>
              <input
                id="event-capacity"
                type="number"
                min={1}
                step={1}
                value={capacity}
                onChange={(e) => setCapacity(e.target.value)}
                className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
              {fieldErrors.capacity && (
                <p role="alert" className="mt-1 text-sm text-red-700">
                  {fieldErrors.capacity}
                </p>
              )}
            </div>
          )}

          {formError && (
            <p
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800"
            >
              {formError}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="min-h-[44px] rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {isSubmitting
                ? "Saving..."
                : isEdit
                  ? "Save changes"
                  : "Create event"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
