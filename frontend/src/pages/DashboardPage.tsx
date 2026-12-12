import { useEffect, useRef, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import {
  listEventsRequest,
  searchEventsRequest,
  type EventSearchParams,
} from "../api/events";
import type { EventCategory, EventItem } from "../api/types";
import { BookingDialog } from "../components/BookingDialog";
import { EventCard } from "../components/EventCard";
import { toUtcIsoString } from "../lib/datetime";

const PAGE_SIZE = 20;
const CATEGORIES: readonly EventCategory[] = [
  "concert",
  "conference",
  "sports",
  "theatre",
  "other",
];

interface QueryState {
  page: number;
  filters: EventSearchParams | null;
  retryTick: number;
}

export function DashboardPage() {
  const [nameInput, setNameInput] = useState("");
  const [venueInput, setVenueInput] = useState("");
  const [categoryInput, setCategoryInput] = useState<"" | EventCategory>("");
  const [dateFromInput, setDateFromInput] = useState("");
  const [dateToInput, setDateToInput] = useState("");
  const [minPriceInput, setMinPriceInput] = useState("");
  const [maxPriceInput, setMaxPriceInput] = useState("");
  const [filterError, setFilterError] = useState<string | null>(null);

  const [query, setQuery] = useState<QueryState>({
    page: 1,
    filters: null,
    retryTick: 0,
  });

  const [items, setItems] = useState<EventItem[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [bookingTarget, setBookingTarget] = useState<EventItem | null>(null);
  const returnFocusElRef = useRef<HTMLElement | null>(null);

  const selectedEvent = bookingTarget
    ? (items.find((item) => item.id === bookingTarget.id) ?? bookingTarget)
    : null;

  function handleOpenBooking(eventItem: EventItem) {
    returnFocusElRef.current = document.activeElement as HTMLElement | null;
    setBookingTarget(eventItem);
  }

  function handleCloseBooking() {
    setBookingTarget(null);
    const trigger = returnFocusElRef.current;
    returnFocusElRef.current = null;
    window.requestAnimationFrame(() => {
      trigger?.focus();
    });
  }

  function handleRefreshEvents() {
    setQuery((prev) => ({ ...prev, retryTick: prev.retryTick + 1 }));
  }

  useEffect(() => {
    document.title = "Upcoming Events — Event Booking";
    const timerId = window.setInterval(() => {
      setNowMs(Date.now());
    }, 30_000);
    return () => {
      window.clearInterval(timerId);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function fetchEvents() {
      setIsLoading(true);
      setLoadError(null);
      try {
        const data = query.filters
          ? await searchEventsRequest({
              ...query.filters,
              page: query.page,
              page_size: PAGE_SIZE,
            })
          : await listEventsRequest(query.page, PAGE_SIZE);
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
  }, [query]);

  function handleApplyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFilterError(null);

    const trimmedMin = minPriceInput.trim();
    const trimmedMax = maxPriceInput.trim();

    if (trimmedMin !== "" && Number(trimmedMin) < 0) {
      setFilterError("Min price must be 0 or greater.");
      return;
    }
    if (trimmedMax !== "" && Number(trimmedMax) < 0) {
      setFilterError("Max price must be 0 or greater.");
      return;
    }
    if (
      trimmedMin !== "" &&
      trimmedMax !== "" &&
      Number(trimmedMin) > Number(trimmedMax)
    ) {
      setFilterError("Min price cannot exceed max price.");
      return;
    }

    if (
      dateFromInput !== "" &&
      dateToInput !== "" &&
      new Date(dateFromInput).getTime() > new Date(dateToInput).getTime()
    ) {
      setFilterError("Date from must not be after date to.");
      return;
    }

    const nextFilters: EventSearchParams = {};
    const trimmedName = nameInput.trim();
    const trimmedVenue = venueInput.trim();
    if (trimmedName) {
      nextFilters.name = trimmedName;
    }
    if (trimmedVenue) {
      nextFilters.venue = trimmedVenue;
    }
    if (categoryInput) {
      nextFilters.category = categoryInput;
    }
    if (dateFromInput) {
      nextFilters.date_from = toUtcIsoString(dateFromInput);
    }
    if (dateToInput) {
      nextFilters.date_to = toUtcIsoString(dateToInput);
    }
    if (trimmedMin !== "") {
      nextFilters.min_price = trimmedMin;
    }
    if (trimmedMax !== "") {
      nextFilters.max_price = trimmedMax;
    }

    const hasFilters = Object.keys(nextFilters).length > 0;
    setQuery((prev) => ({
      page: 1,
      filters: hasFilters ? nextFilters : null,
      retryTick: prev.retryTick + 1,
    }));
  }

  function handleReset() {
    setNameInput("");
    setVenueInput("");
    setCategoryInput("");
    setDateFromInput("");
    setDateToInput("");
    setMinPriceInput("");
    setMaxPriceInput("");
    setFilterError(null);
    setQuery((prev) => ({
      page: 1,
      filters: null,
      retryTick: prev.retryTick + 1,
    }));
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <main className="mx-auto max-w-6xl px-4 py-6">
      <h1 className="text-2xl font-semibold text-slate-900">Upcoming events</h1>

      <form
        onSubmit={handleApplyFilters}
        className="mt-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label
              htmlFor="filter-name"
              className="block text-xs font-medium text-slate-700"
            >
              Search by name
            </label>
            <input
              id="filter-name"
              type="text"
              value={nameInput}
              onChange={(e) => setNameInput(e.target.value)}
              placeholder="Event name"
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label
              htmlFor="filter-venue"
              className="block text-xs font-medium text-slate-700"
            >
              Venue
            </label>
            <input
              id="filter-venue"
              type="text"
              value={venueInput}
              onChange={(e) => setVenueInput(e.target.value)}
              placeholder="Venue"
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label
              htmlFor="filter-category"
              className="block text-xs font-medium text-slate-700"
            >
              Category
            </label>
            <select
              id="filter-category"
              value={categoryInput}
              onChange={(e) =>
                setCategoryInput(e.target.value as "" | EventCategory)
              }
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            >
              <option value="">All categories</option>
              {CATEGORIES.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label
                htmlFor="filter-min-price"
                className="block text-xs font-medium text-slate-700"
              >
                Min price
              </label>
              <input
                id="filter-min-price"
                type="number"
                min="0"
                step="0.01"
                value={minPriceInput}
                onChange={(e) => setMinPriceInput(e.target.value)}
                className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>

            <div>
              <label
                htmlFor="filter-max-price"
                className="block text-xs font-medium text-slate-700"
              >
                Max price
              </label>
              <input
                id="filter-max-price"
                type="number"
                min="0"
                step="0.01"
                value={maxPriceInput}
                onChange={(e) => setMaxPriceInput(e.target.value)}
                className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="filter-date-from"
              className="block text-xs font-medium text-slate-700"
            >
              Date from
            </label>
            <input
              id="filter-date-from"
              type="datetime-local"
              value={dateFromInput}
              onChange={(e) => setDateFromInput(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label
              htmlFor="filter-date-to"
              className="block text-xs font-medium text-slate-700"
            >
              Date to
            </label>
            <input
              id="filter-date-to"
              type="datetime-local"
              value={dateToInput}
              onChange={(e) => setDateToInput(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>

        {filterError && (
          <p
            role="alert"
            aria-live="polite"
            className="mt-3 text-sm font-medium text-red-700"
          >
            {filterError}
          </p>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="submit"
            className="min-h-[44px] rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2"
          >
            Apply filters
          </button>
          <button
            type="button"
            onClick={handleReset}
            className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2"
          >
            Clear
          </button>
        </div>
      </form>

      {isLoading ? (
        <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }, (_, index) => (
            <div
              key={index}
              data-testid="event-skeleton"
              aria-hidden="true"
              className="h-48 animate-pulse motion-reduce:animate-none rounded-lg border border-slate-200 bg-slate-200"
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
            onClick={() =>
              setQuery((prev) => ({ ...prev, retryTick: prev.retryTick + 1 }))
            }
            className="mt-3 min-h-[44px] rounded-md bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2"
          >
            Retry
          </button>
        </div>
      ) : items.length === 0 ? (
        <div className="mt-6 rounded-lg border border-slate-200 bg-white p-8 text-center">
          <p className="text-sm text-slate-700">
            {query.filters
              ? "No events match your filters."
              : "No upcoming events."}
          </p>
          {query.filters && (
            <button
              type="button"
              onClick={handleReset}
              className="mt-3 min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2"
            >
              Reset
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <EventCard
                key={item.id}
                event={item}
                nowMs={nowMs}
                onBook={handleOpenBooking}
              />
            ))}
          </div>

          <nav
            aria-label="Pagination"
            className="mt-6 flex items-center justify-between border-t border-slate-200 pt-4"
          >
            <p className="text-sm text-slate-600">
              Page {query.page} of {totalPages} ({total} events)
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={query.page <= 1}
                onClick={() =>
                  setQuery((prev) => ({
                    ...prev,
                    page: Math.max(1, prev.page - 1),
                  }))
                }
                className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={query.page >= totalPages}
                onClick={() =>
                  setQuery((prev) => ({
                    ...prev,
                    page: Math.min(totalPages, prev.page + 1),
                  }))
                }
                className="min-h-[44px] rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </nav>
        </>
      )}

      {selectedEvent && (
        <BookingDialog
          event={selectedEvent}
          onClose={handleCloseBooking}
          onBookingSuccess={handleRefreshEvents}
          onRefreshEvents={handleRefreshEvents}
        />
      )}
    </main>
  );
}
