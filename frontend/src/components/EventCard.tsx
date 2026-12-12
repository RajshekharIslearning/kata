import type { EventItem } from "../api/types";
import { formatEventDateTime } from "../lib/datetime";
import { formatMoney } from "../lib/money";

interface EventCardProps {
  event: EventItem;
  nowMs: number;
  onBook?: (event: EventItem) => void;
}

export function EventCard({ event, nowMs, onBook }: EventCardProps) {
  const startsAtMs = new Date(event.starts_at).getTime();
  const hasStarted = !Number.isNaN(startsAtMs) && startsAtMs <= nowMs;
  const isSoldOut = event.seats_available <= 0;

  let buttonLabel = "Book";
  let isDisabled = false;
  if (hasStarted) {
    buttonLabel = "Started";
    isDisabled = true;
  } else if (isSoldOut) {
    buttonLabel = "Sold out";
    isDisabled = true;
  }

  return (
    <article className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div>
        <div className="mb-2 flex items-center justify-between gap-2">
          <span className="inline-block rounded bg-slate-100 px-2 py-0.5 text-xs font-medium uppercase tracking-wide text-slate-700">
            {event.category}
          </span>
          <span className="text-xs font-mono text-slate-500">
            {event.event_code}
          </span>
        </div>

        <h3 className="text-lg font-semibold text-slate-900">{event.name}</h3>
        <p className="mt-1 text-sm text-slate-600">{event.venue}</p>
        <p className="mt-1 text-sm text-slate-700">
          {formatEventDateTime(event.starts_at)}
        </p>
      </div>

      <div className="mt-4 border-t border-slate-100 pt-3">
        <div className="flex items-baseline justify-between gap-2">
          <span className="text-base font-semibold text-slate-900">
            {formatMoney(event.ticket_price)}
          </span>
          <span className="text-sm text-slate-600">
            {event.seats_available} / {event.capacity} seats left
          </span>
        </div>

        <button
          type="button"
          disabled={isDisabled}
          onClick={() => onBook?.(event)}
          className="mt-3 min-h-[44px] w-full rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-600"
        >
          {buttonLabel}
        </button>
      </div>
    </article>
  );
}
