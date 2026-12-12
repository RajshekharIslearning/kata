export type UserRole = "user" | "admin";

export interface User {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  created_at?: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export type EventCategory =
  "concert" | "conference" | "sports" | "theatre" | "other";

export interface EventItem {
  id: number;
  event_code: string;
  name: string;
  venue: string;
  category: EventCategory;
  starts_at: string;
  ticket_price: string;
  capacity: number;
  seats_available: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export interface BookingEventSummary {
  id: number;
  event_code: string;
  name: string;
  venue: string;
  category: EventCategory;
  starts_at: string;
}

export type BookingStatus = "confirmed" | "cancelled";

export interface BookingItem {
  id: number;
  tickets: number;
  ticket_price_at_booking: string;
  total_price: string;
  status: BookingStatus;
  booked_at: string;
  cancelled_at: string | null;
  can_cancel: boolean;
  event: BookingEventSummary;
}

export interface ApiErrorDetail {
  field: string;
  message: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: ApiErrorDetail[];
    request_id: string;
  };
}
