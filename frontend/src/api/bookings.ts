import { apiRequest } from "./client";
import type { BookingItem, PaginatedResponse } from "./types";

export async function bookTicketsRequest(
  eventId: number,
  tickets: number,
): Promise<BookingItem> {
  return apiRequest<BookingItem>(`/api/events/${eventId}/book`, {
    method: "POST",
    body: JSON.stringify({ tickets }),
  });
}

export async function listMyBookingsRequest(
  page = 1,
  pageSize = 20,
): Promise<PaginatedResponse<BookingItem>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return apiRequest<PaginatedResponse<BookingItem>>(
    `/api/bookings/me?${params.toString()}`,
  );
}

export async function cancelBookingRequest(
  bookingId: number,
): Promise<BookingItem> {
  return apiRequest<BookingItem>(`/api/bookings/${bookingId}/cancel`, {
    method: "POST",
  });
}
