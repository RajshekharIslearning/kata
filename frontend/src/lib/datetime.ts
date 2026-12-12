function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Convert a local `YYYY-MM-DDTHH:mm` input string to a UTC ISO-8601 string. */
export function toUtcIsoString(localInput: string): string {
  const date = new Date(localInput);
  if (Number.isNaN(date.getTime())) {
    throw new Error("Invalid date/time value.");
  }
  return date.toISOString();
}

/** Convert an ISO-8601 timestamp into local `YYYY-MM-DDTHH:mm` for `<input type="datetime-local">`. */
export function toLocalInputValue(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const year = date.getFullYear();
  const month = pad2(date.getMonth() + 1);
  const day = pad2(date.getDate());
  const hours = pad2(date.getHours());
  const minutes = pad2(date.getMinutes());
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

/** Format an ISO-8601 timestamp in the viewer's locale and timezone. */
export function formatEventDateTime(
  isoString: string,
  includeTimeZone = false,
): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return isoString;
  }
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    ...(includeTimeZone ? { timeZoneName: "short" } : {}),
  }).format(date);
}
