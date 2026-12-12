import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { cancelBookingRequest, listMyBookingsRequest } from "../api/bookings";
import { ApiError } from "../api/client";
import type { BookingItem } from "../api/types";
import { formatEventDateTime } from "../lib/datetime";
import { trapDialogTabKey } from "../lib/focusTrap";
import { formatMoney } from "../lib/money";

const PAGE_SIZE = 20;

function mapCancelError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "BOOKING_ALREADY_CANCELLED") {
      return "This booking was already cancelled.";
    }
    if (err.code === "CANCELLATION_WINDOW_CLOSED") {
      return "This event has started, so the booking can no longer be cancelled.";
    }
    if (err.code === "NETWORK_ERROR" || err.status >= 500) {
      return "Something went wrong. Please try again.";
    }
    return err.message;
  }
  return "Something went wrong. Please try again.";
}

export function MyBookingsPage() {
  const [items, setItems] = useState<BookingItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [retryTick, setRetryTick] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const [cancelTarget, setCancelTarget] = useState<BookingItem | null>(null);
  const [isCancelling, setIsCancelling] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);
  const returnFocusElRef = useRef<HTMLElement | null>(null);
  const cancelDialogRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    document.title = "My Bookings — Event Booking";
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function fetchBookings() {
      setIsLoading(true);
      setLoadError(null);
      try {
        const data = await listMyBookingsRequest(page, PAGE_SIZE);
        if (!cancelled) {
          setItems(data.items);
          setTotal(data.total);
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(
            err instanceof ApiError
              ? err.message
              : "Something went wrong. Please try again.",
          );
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    void fetchBookings();
    return () => {
      cancelled = true;
    };
  }, [page, retryTick]);

  useEffect(() => {
    if (!cancelTarget) {
      return;
    }
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && !isCancelling) {
        e.preventDefault();
        closeCancelDialog();
        return;
      }
      trapDialogTabKey(e, cancelDialogRef.current);
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [cancelTarget, isCancelling]);

  function openCancelDialog(booking: BookingItem) {
    returnFocusElRef.current = document.activeElement as HTMLElement | null;
    setCancelError(null);
    setCancelTarget(booking);
  }

  function closeCancelDialog() {
    setCancelTarget(null);
    setCancelError(null);
    const trigger = returnFocusElRef.current;
    returnFocusElRef.current = null;
    window.requestAnimationFrame(() => {
      trigger?.focus();
    });
  }

  async function handleConfirmCancel() {
    if (!cancelTarget || isCancelling) {
      return;
    }
    setIsCancelling(true);
    setCancelError(null);
    try {
      const updated = await cancelBookingRequest(cancelTarget.id);
      setItems((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      setToastMessage("Booking cancelled.");
      closeCancelDialog();
    } catch (err) {
      setCancelError(mapCancelError(err));
    } finally {
      setIsCancelling(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <main className="mx-auto max-w-6xl px-4 py-6">
      <h1 className="text-2xl font-semibold text-slate-900">My bookings</h1>

      {toastMessage && (
        <div
          role="status"
          className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
        >
          {toastMessage}
        </div>
      )}

      {isLoading ? (
        <div className="mt-6 space-y-3">
          {Array.from({ length: 4 }, (_, index) => (
            <div
              key={index}
              data-testid="booking-skeleton"
              aria-hidden="true"
              className="h-28 animate-pulse motion-reduce:animate-none rounded-lg border border-slate-200 bg-slate-200"
            />
          ))}
        </div>
      ) : loadError ? (
        <div
          role="alert"
          className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-red-900"
        >
          <p className="text-sm font-medium">{loadError}</p>
          <button
            type="button"
            onClick={() => setRetryTick((tick) => tick + 1)}
            className="mt-3 min-h-[44px] rounded-md bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800"
          >
            Retry
          </button>
        </div>
      ) : items.length === 0 ? (
        <div className="mt-6 rounded-lg border border-slate-200 bg-white p-8 text-center">
          <p className="text-sm text-slate-700">No bookings yet.</p>
          <Link
            to="/"
            className="mt-3 inline-flex min-h-[44px] items-center rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Browse events
          </Link>
        </div>
      ) : (
        <>
          <ul className="mt-6 space-y-4">
            {items.map((booking) => (
              <li
                key={booking.id}
                className="flex flex-col justify-between gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-semibold text-slate-900">
                      {booking.event.name}
                    </h2>
                    <span
                      className={
                        booking.status === "confirmed"
                          ? "rounded bg-emerald-100 px-2 py-0.5 text-xs font-medium uppercase text-emerald-800"
                          : "rounded bg-slate-200 px-2 py-0.5 text-xs font-medium uppercase text-slate-700"
                      }
                    >
                      {booking.status}
                    </span>
                  </div>
                  <p className="text-sm text-slate-600">
                    {booking.event.venue} ·{" "}
                    {formatEventDateTime(booking.event.starts_at)}
                  </p>
                  <p className="text-sm text-slate-700">
                    {booking.tickets} ticket(s) ×{" "}
                    {formatMoney(booking.ticket_price_at_booking)} ={" "}
                    <span className="font-semibold text-slate-900">
                      {formatMoney(booking.total_price)}
                    </span>
                  </p>
                  <p className="text-xs text-slate-500">
                    Booked at {formatEventDateTime(booking.booked_at)}
                    {booking.cancelled_at
                      ? ` · Cancelled at ${formatEventDateTime(booking.cancelled_at)}`
                      : ""}
                  </p>
                </div>

                {booking.can_cancel && (
                  <button
                    type="button"
                    onClick={() => openCancelDialog(booking)}
                    className="min-h-[44px] shrink-0 rounded-md border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50"
                  >
                    Cancel booking
                  </button>
                )}
              </li>
            ))}
          </ul>

          {totalPages > 1 && (
            <nav
              aria-label="Pagination"
              className="mt-6 flex items-center justify-between border-t border-slate-200 pt-4"
            >
              <p className="text-sm text-slate-600">
                Page {page} of {totalPages} ({total} bookings)
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </nav>
          )}
        </>
      )}

      {cancelTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            ref={cancelDialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="cancel-dialog-title"
            className="w-full max-w-md rounded-lg bg-white p-6 shadow-xl"
          >
            <h2
              id="cancel-dialog-title"
              className="text-lg font-semibold text-slate-900"
            >
              Cancel booking?
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Cancel {cancelTarget.tickets} ticket(s) for{" "}
              <span className="font-medium text-slate-900">
                {cancelTarget.event.name}
              </span>
              ?
            </p>

            {cancelError && (
              <p
                role="alert"
                className="mt-3 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800"
              >
                {cancelError}
              </p>
            )}

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={closeCancelDialog}
                disabled={isCancelling}
                className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Keep booking
              </button>
              <button
                type="button"
                onClick={() => void handleConfirmCancel()}
                disabled={isCancelling}
                className="min-h-[44px] rounded-md bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isCancelling ? "Cancelling..." : "Confirm cancel"}
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
