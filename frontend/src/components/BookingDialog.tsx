import { useEffect, useRef, useState, type FormEvent } from "react";

import { bookTicketsRequest } from "../api/bookings";
import { ApiError } from "../api/client";
import type { BookingItem, EventItem } from "../api/types";
import { formatEventDateTime } from "../lib/datetime";
import { trapDialogTabKey } from "../lib/focusTrap";
import { formatMoney, multiplyPrice } from "../lib/money";

interface BookingDialogProps {
  event: EventItem;
  onClose: () => void;
  onBookingSuccess: () => void;
  onRefreshEvents: () => void;
}

function mapBookingError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "INSUFFICIENT_SEATS") {
      return "Not enough seats left. Availability has been refreshed.";
    }
    if (err.code === "EVENT_ALREADY_STARTED") {
      return "This event has already started.";
    }
    if (err.code === "NETWORK_ERROR" || err.status >= 500) {
      return "Something went wrong. Please try again.";
    }
    return err.message;
  }
  return "Something went wrong. Please try again.";
}

export function BookingDialog({
  event,
  onClose,
  onBookingSuccess,
  onRefreshEvents,
}: BookingDialogProps) {
  const [rawQuantity, setRawQuantity] = useState("1");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [confirmedBooking, setConfirmedBooking] = useState<BookingItem | null>(
    null,
  );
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

  const trimmed = rawQuantity.trim();
  const isWholeNumber = /^\d+$/.test(trimmed);
  const parsedQuantity = isWholeNumber ? Number(trimmed) : Number.NaN;
  const maxSeats = event.seats_available;
  const isValidQuantity =
    isWholeNumber && parsedQuantity >= 1 && parsedQuantity <= maxSeats;

  const quantityError = isValidQuantity
    ? null
    : `Enter a whole number between 1 and ${maxSeats}.`;

  const displayTotal = isValidQuantity
    ? formatMoney(multiplyPrice(event.ticket_price, parsedQuantity))
    : "—";

  function handleStep(delta: number) {
    const base = Number.isInteger(parsedQuantity) ? parsedQuantity : 1;
    const next = Math.min(maxSeats, Math.max(1, base + delta));
    setRawQuantity(String(next));
    setSubmitError(null);
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!isValidQuantity || isSubmitting) {
      return;
    }
    setIsSubmitting(true);
    setSubmitError(null);
    try {
      const booking = await bookTicketsRequest(event.id, parsedQuantity);
      setConfirmedBooking(booking);
      onBookingSuccess();
    } catch (err) {
      setSubmitError(mapBookingError(err));
      if (err instanceof ApiError && err.code === "INSUFFICIENT_SEATS") {
        onRefreshEvents();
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
        aria-labelledby="booking-dialog-title"
        className="w-full max-w-md rounded-lg bg-white p-6 shadow-xl"
      >
        <div className="flex items-start justify-between gap-4">
          <h2
            id="booking-dialog-title"
            className="text-lg font-semibold text-slate-900"
          >
            {confirmedBooking
              ? "Booking confirmed"
              : `Reserve seats: ${event.name}`}
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close dialog"
            className="rounded-md px-2 py-1 text-sm text-slate-500 hover:bg-slate-100 hover:text-slate-700"
          >
            Close
          </button>
        </div>

        <div className="mt-3 rounded-md bg-slate-50 p-3 text-sm text-slate-700">
          <p className="font-medium text-slate-900">{event.name}</p>
          <p>{event.venue}</p>
          <p>{formatEventDateTime(event.starts_at)}</p>
          <p className="mt-1">
            Unit price: {formatMoney(event.ticket_price)} ·{" "}
            {event.seats_available} seats available
          </p>
        </div>

        {confirmedBooking ? (
          <div className="mt-4 space-y-3">
            <div
              role="status"
              className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
            >
              <p className="font-medium">
                Booking #{confirmedBooking.id} confirmed for{" "}
                {confirmedBooking.tickets} ticket(s).
              </p>
              <p className="mt-1">
                Total paid: {formatMoney(confirmedBooking.total_price)}
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="min-h-[44px] w-full rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Done
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            <div>
              <label
                htmlFor="booking-tickets"
                className="block text-sm font-medium text-slate-700"
              >
                Tickets
              </label>
              <div className="mt-1 flex items-center gap-2">
                <button
                  type="button"
                  aria-label="Decrease quantity"
                  disabled={
                    isSubmitting || !isValidQuantity || parsedQuantity <= 1
                  }
                  onClick={() => handleStep(-1)}
                  className="min-h-[44px] min-w-[44px] rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  -
                </button>
                <input
                  id="booking-tickets"
                  type="number"
                  min={1}
                  max={maxSeats}
                  step={1}
                  value={rawQuantity}
                  onChange={(e) => {
                    setRawQuantity(e.target.value);
                    setSubmitError(null);
                  }}
                  aria-describedby={
                    quantityError ? "booking-quantity-error" : undefined
                  }
                  className="min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-center text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                />
                <button
                  type="button"
                  aria-label="Increase quantity"
                  disabled={
                    isSubmitting ||
                    !isValidQuantity ||
                    parsedQuantity >= maxSeats
                  }
                  onClick={() => handleStep(1)}
                  className="min-h-[44px] min-w-[44px] rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  +
                </button>
              </div>
              {quantityError && (
                <p
                  id="booking-quantity-error"
                  role="alert"
                  className="mt-1 text-sm text-red-700"
                >
                  {quantityError}
                </p>
              )}
            </div>

            <div className="flex items-center justify-between border-t border-slate-200 pt-3 text-sm">
              <span className="font-medium text-slate-700">Total</span>
              <span className="text-base font-semibold text-slate-900">
                {displayTotal}
              </span>
            </div>

            {submitError && (
              <p
                role="alert"
                className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800"
              >
                {submitError}
              </p>
            )}

            <div className="flex justify-end gap-2">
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
                disabled={!isValidQuantity || isSubmitting}
                className="min-h-[44px] rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSubmitting ? "Booking..." : "Confirm booking"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
