import { useEffect, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import {
  addSeatsRequest,
  deleteEventRequest,
  listEventsRequest,
} from "../api/events";
import type { EventItem } from "../api/types";
import { EventFormDialog } from "../components/EventFormDialog";
import { formatEventDateTime } from "../lib/datetime";
import { formatMoney } from "../lib/money";

const PAGE_SIZE = 20;

function mapAdminError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "EVENT_HAS_BOOKINGS") {
      return "This event has bookings and can't be deleted.";
    }
    if (err.code === "EVENT_ALREADY_STARTED") {
      return "This event has already started.";
    }
    if (err.code === "FORBIDDEN") {
      return "You don't have permission to do that.";
    }
    if (err.code === "NETWORK_ERROR" || err.status >= 500) {
      return "Something went wrong. Please try again.";
    }
    return err.message;
  }
  return "Something went wrong. Please try again.";
}

export function AdminEventsPage() {
  const [items, setItems] = useState<EventItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [reloadTick, setReloadTick] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [formTarget, setFormTarget] = useState<
    { mode: "create" } | { mode: "edit"; event: EventItem } | null
  >(null);
  const [deleteTarget, setDeleteTarget] = useState<EventItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const [addSeatsTarget, setAddSeatsTarget] = useState<EventItem | null>(null);
  const [seatsInput, setSeatsInput] = useState("");
  const [seatsError, setSeatsError] = useState<string | null>(null);
  const [isAddingSeats, setIsAddingSeats] = useState(false);

  useEffect(() => {
    document.title = "Manage Events — Event Booking";
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function fetchEvents() {
      setIsLoading(true);
      setLoadError(null);
      try {
        const data = await listEventsRequest(page, PAGE_SIZE);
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

    void fetchEvents();
    return () => {
      cancelled = true;
    };
  }, [page, reloadTick]);

  async function handleConfirmDelete() {
    if (!deleteTarget || isDeleting) {
      return;
    }
    setIsDeleting(true);
    setActionError(null);
    try {
      await deleteEventRequest(deleteTarget.id);
      setDeleteTarget(null);
      setToastMessage("Event deleted.");
      setReloadTick((t) => t + 1);
    } catch (err) {
      setDeleteTarget(null);
      setActionError(mapAdminError(err));
    } finally {
      setIsDeleting(false);
    }
  }

  async function handleAddSeatsSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!addSeatsTarget || isAddingSeats) {
      return;
    }
    setSeatsError(null);
    const trimmed = seatsInput.trim();
    const num = Number(trimmed);
    if (!/^\d+$/.test(trimmed) || num < 1 || num > 100_000) {
      setSeatsError("Enter a whole number between 1 and 100,000.");
      return;
    }

    setIsAddingSeats(true);
    try {
      await addSeatsRequest(addSeatsTarget.id, num);
      setAddSeatsTarget(null);
      setSeatsInput("");
      setToastMessage("Seats added.");
      setReloadTick((t) => t + 1);
    } catch (err) {
      setSeatsError(mapAdminError(err));
    } finally {
      setIsAddingSeats(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <main className="mx-auto max-w-6xl px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold text-slate-900">Manage events</h1>
        <button
          type="button"
          onClick={() => {
            setActionError(null);
            setFormTarget({ mode: "create" });
          }}
          className="min-h-[44px] rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          New event
        </button>
      </div>

      {toastMessage && (
        <div
          role="status"
          className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
        >
          {toastMessage}
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="mt-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-900"
        >
          {actionError}
        </div>
      )}

      {isLoading ? (
        <div className="mt-6 space-y-3">
          {Array.from({ length: 4 }, (_, index) => (
            <div
              key={index}
              data-testid="admin-event-skeleton"
              aria-hidden="true"
              className="h-16 animate-pulse rounded-lg border border-slate-200 bg-slate-200"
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
            onClick={() => setReloadTick((t) => t + 1)}
            className="mt-3 min-h-[44px] rounded-md bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800"
          >
            Retry
          </button>
        </div>
      ) : items.length === 0 ? (
        <div className="mt-6 rounded-lg border border-slate-200 bg-white p-8 text-center">
          <p className="text-sm text-slate-700">
            No upcoming events. Create one.
          </p>
        </div>
      ) : (
        <>
          <div className="mt-6 overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Event</th>
                  <th className="px-4 py-3">Starts</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Seats</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {items.map((eventItem) => (
                  <tr key={eventItem.id}>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">
                        {eventItem.name}
                      </div>
                      <div className="text-xs text-slate-500">
                        {eventItem.event_code} · {eventItem.venue} ·{" "}
                        {eventItem.category}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {formatEventDateTime(eventItem.starts_at, true)}
                    </td>
                    <td className="px-4 py-3 text-slate-900">
                      {formatMoney(eventItem.ticket_price)}
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {eventItem.seats_available} / {eventItem.capacity}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex flex-wrap justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            setActionError(null);
                            setFormTarget({ mode: "edit", event: eventItem });
                          }}
                          className="min-h-[44px] rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActionError(null);
                            setSeatsInput("");
                            setSeatsError(null);
                            setAddSeatsTarget(eventItem);
                          }}
                          className="min-h-[44px] rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Add seats
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActionError(null);
                            setDeleteTarget(eventItem);
                          }}
                          className="min-h-[44px] rounded-md border border-red-300 bg-white px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <nav
              aria-label="Pagination"
              className="mt-6 flex items-center justify-between border-t border-slate-200 pt-4"
            >
              <p className="text-sm text-slate-600">
                Page {page} of {totalPages} ({total} events)
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </nav>
          )}
        </>
      )}

      {formTarget && (
        <EventFormDialog
          initialEvent={formTarget.mode === "edit" ? formTarget.event : null}
          onClose={() => setFormTarget(null)}
          onSuccess={(message) => {
            setFormTarget(null);
            setToastMessage(message);
            setReloadTick((t) => t + 1);
          }}
        />
      )}

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-dialog-title"
            className="w-full max-w-md rounded-lg bg-white p-6 shadow-xl"
          >
            <h2
              id="delete-dialog-title"
              className="text-lg font-semibold text-slate-900"
            >
              Delete event?
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Delete{" "}
              <span className="font-medium text-slate-900">
                {deleteTarget.name}
              </span>{" "}
              ({deleteTarget.event_code})?
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                disabled={isDeleting}
                className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleConfirmDelete()}
                disabled={isDeleting}
                className="min-h-[44px] rounded-md bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800 disabled:opacity-50"
              >
                {isDeleting ? "Deleting..." : "Confirm delete"}
              </button>
            </div>
          </div>
        </div>
      )}

      {addSeatsTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="add-seats-title"
            className="w-full max-w-md rounded-lg bg-white p-6 shadow-xl"
          >
            <h2
              id="add-seats-title"
              className="text-lg font-semibold text-slate-900"
            >
              Add seats to {addSeatsTarget.name}
            </h2>
            <form onSubmit={handleAddSeatsSubmit} className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="add-seats-input"
                  className="block text-sm font-medium text-slate-700"
                >
                  Seats to add
                </label>
                <input
                  id="add-seats-input"
                  type="number"
                  min={1}
                  max={100000}
                  step={1}
                  value={seatsInput}
                  onChange={(e) => {
                    setSeatsInput(e.target.value);
                    setSeatsError(null);
                  }}
                  className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
                />
                {seatsError && (
                  <p role="alert" className="mt-1 text-sm text-red-700">
                    {seatsError}
                  </p>
                )}
              </div>

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setAddSeatsTarget(null)}
                  disabled={isAddingSeats}
                  className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isAddingSeats}
                  className="min-h-[44px] rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {isAddingSeats ? "Adding..." : "Confirm add seats"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </main>
  );
}
