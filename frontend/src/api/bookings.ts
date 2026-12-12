import { apiRequest } from "./client";
import type { BookingItem } from "./types";

export async function bookTicketsRequest(
  eventId: number,
  tickets: number,
): Promise<BookingItem> {
  return apiRequest<BookingItem>(`/api/events/${eventId}/book`, {
    method: "POST",
    body: JSON.stringify({ tickets }),
  });
}
