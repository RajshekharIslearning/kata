import { apiRequest } from "./client";
import type { EventCategory, EventItem, PaginatedResponse } from "./types";

export interface EventSearchParams {
  name?: string;
  venue?: string;
  category?: EventCategory;
  date_from?: string;
  date_to?: string;
  min_price?: string;
  max_price?: string;
  page?: number;
  page_size?: number;
}

export interface UpdateEventPayload {
  event_code: string;
  name: string;
  venue: string;
  category: EventCategory;
  starts_at: string;
  ticket_price: string;
}

export interface CreateEventPayload extends UpdateEventPayload {
  capacity: number;
}

export async function listEventsRequest(
  page = 1,
  pageSize = 20,
): Promise<PaginatedResponse<EventItem>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return apiRequest<PaginatedResponse<EventItem>>(
    `/api/events?${params.toString()}`,
  );
}

export async function searchEventsRequest(
  filters: EventSearchParams,
): Promise<PaginatedResponse<EventItem>> {
  const params = new URLSearchParams();
  if (filters.name) {
    params.set("name", filters.name);
  }
  if (filters.venue) {
    params.set("venue", filters.venue);
  }
  if (filters.category) {
    params.set("category", filters.category);
  }
  if (filters.date_from) {
    params.set("date_from", filters.date_from);
  }
  if (filters.date_to) {
    params.set("date_to", filters.date_to);
  }
  if (filters.min_price !== undefined && filters.min_price !== "") {
    params.set("min_price", filters.min_price);
  }
  if (filters.max_price !== undefined && filters.max_price !== "") {
    params.set("max_price", filters.max_price);
  }
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.page_size ?? 20));

  return apiRequest<PaginatedResponse<EventItem>>(
    `/api/events/search?${params.toString()}`,
  );
}

export async function createEventRequest(
  payload: CreateEventPayload,
): Promise<EventItem> {
  return apiRequest<EventItem>("/api/events", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateEventRequest(
  eventId: number,
  payload: UpdateEventPayload,
): Promise<EventItem> {
  return apiRequest<EventItem>(`/api/events/${eventId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteEventRequest(eventId: number): Promise<void> {
  await apiRequest<void>(`/api/events/${eventId}`, {
    method: "DELETE",
  });
}

export async function addSeatsRequest(
  eventId: number,
  seats: number,
): Promise<EventItem> {
  return apiRequest<EventItem>(`/api/events/${eventId}/add-seats`, {
    method: "POST",
    body: JSON.stringify({ seats }),
  });
}
