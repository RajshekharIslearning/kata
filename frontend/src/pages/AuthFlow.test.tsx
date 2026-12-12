import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import * as authApi from "../api/auth";
import { ApiError, apiRequest } from "../api/client";

vi.mock("../api/auth", () => ({
  loginRequest: vi.fn(),
  registerRequest: vi.fn(),
}));

function renderApp(initialEntries: string[] = ["/"]) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <App />
    </MemoryRouter>,
  );
}

describe("Auth flows, session, and route guards (TC-FE-001..011)", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("shows required field errors when submitting empty register form (TC-FE-001)", async () => {
    const user = userEvent.setup();
    renderApp(["/register"]);

    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(screen.getByText(/name is required/i)).toBeInTheDocument();
    expect(screen.getByText(/email is required/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();
    expect(authApi.registerRequest).not.toHaveBeenCalled();
  });

  it("blocks register submit with inline errors on invalid email and short password (TC-FE-002)", async () => {
    const user = userEvent.setup();
    renderApp(["/register"]);

    await user.type(screen.getByLabelText(/name/i), "Alice");
    await user.type(screen.getByLabelText(/email/i), "not-an-email");
    await user.type(screen.getByLabelText(/password/i), "short");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(screen.getByText(/valid email/i)).toBeInTheDocument();
    expect(screen.getByText(/at least 8 characters/i)).toBeInTheDocument();
    expect(authApi.registerRequest).not.toHaveBeenCalled();
  });

  it("redirects to login with banner on successful registration (TC-FE-003)", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.registerRequest).mockResolvedValue({
      id: 1,
      name: "Alice",
      email: "alice@example.com",
      role: "user",
    });
    renderApp(["/register"]);

    await user.type(screen.getByLabelText(/name/i), "Alice");
    await user.type(screen.getByLabelText(/email/i), "alice@example.com");
    await user.type(screen.getByLabelText(/password/i), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /sign in/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/account created/i)).toBeInTheDocument();
  });

  it("shows email error on 409 EMAIL_ALREADY_REGISTERED (TC-FE-004)", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.registerRequest).mockRejectedValue(
      new ApiError({
        status: 409,
        code: "EMAIL_ALREADY_REGISTERED",
        message: "Email already registered",
      }),
    );
    renderApp(["/register"]);

    await user.type(screen.getByLabelText(/name/i), "Alice");
    await user.type(screen.getByLabelText(/email/i), "alice@example.com");
    await user.type(screen.getByLabelText(/password/i), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText(/already registered/i)).toBeInTheDocument();
    });
  });

  it("stores session and redirects to / on valid login (TC-FE-005)", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.loginRequest).mockResolvedValue({
      access_token: "jwt-token-123",
      token_type: "bearer",
      expires_in: 3600,
      user: { id: 1, name: "Alice", email: "alice@example.com", role: "user" },
    });
    renderApp(["/login"]);

    await user.type(screen.getByLabelText(/email/i), "alice@example.com");
    await user.type(screen.getByLabelText(/password/i), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /upcoming events/i }),
      ).toBeInTheDocument();
    });
    const stored = sessionStorage.getItem("event_booking_session");
    expect(stored).toContain("jwt-token-123");
  });

  it("shows generic error and stores nothing on 401 login (TC-FE-006)", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.loginRequest).mockRejectedValue(
      new ApiError({
        status: 401,
        code: "INVALID_CREDENTIALS",
        message: "Invalid email or password.",
      }),
    );
    renderApp(["/login"]);

    await user.type(screen.getByLabelText(/email/i), "alice@example.com");
    await user.type(screen.getByLabelText(/password/i), "WrongPass123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/invalid email or password/i),
      ).toBeInTheDocument();
    });
    expect(sessionStorage.getItem("event_booking_session")).toBeNull();
  });

  it("redirects unauthenticated /bookings to login and returns after login (TC-FE-007)", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.loginRequest).mockResolvedValue({
      access_token: "jwt-token-123",
      token_type: "bearer",
      expires_in: 3600,
      user: { id: 1, name: "Alice", email: "alice@example.com", role: "user" },
    });
    renderApp(["/bookings"]);

    expect(
      screen.getByRole("heading", { name: /sign in/i }),
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/email/i), "alice@example.com");
    await user.type(screen.getByLabelText(/password/i), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /my bookings/i }),
      ).toBeInTheDocument();
    });
  });

  it("clears session and redirects to login on logout (TC-FE-008)", async () => {
    const user = userEvent.setup();
    sessionStorage.setItem(
      "event_booking_session",
      JSON.stringify({
        token: "jwt-1",
        user: {
          id: 1,
          name: "Alice",
          email: "alice@example.com",
          role: "user",
        },
      }),
    );
    renderApp(["/"]);

    await user.click(screen.getByRole("button", { name: /log out/i }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /sign in/i }),
      ).toBeInTheDocument();
    });
    expect(sessionStorage.getItem("event_booking_session")).toBeNull();
  });

  it("shows Manage events link only for admins and blocks non-admins from /admin/events (TC-FE-010, TC-FE-011)", () => {
    sessionStorage.setItem(
      "event_booking_session",
      JSON.stringify({
        token: "jwt-user",
        user: {
          id: 1,
          name: "Alice",
          email: "alice@example.com",
          role: "user",
        },
      }),
    );
    const { unmount } = renderApp(["/admin/events"]);

    expect(
      screen.queryByRole("link", { name: /manage events/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /upcoming events/i }),
    ).toBeInTheDocument();

    unmount();
    sessionStorage.setItem(
      "event_booking_session",
      JSON.stringify({
        token: "jwt-admin",
        user: {
          id: 2,
          name: "Admin",
          email: "admin@example.com",
          role: "admin",
        },
      }),
    );
    renderApp(["/admin/events"]);

    expect(
      screen.getByRole("link", { name: /manage events/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /manage events/i }),
    ).toBeInTheDocument();
  });

  it("clears session and shows expired message when any API call returns 401 (TC-FE-009)", async () => {
    sessionStorage.setItem(
      "event_booking_session",
      JSON.stringify({
        token: "expired-jwt",
        user: {
          id: 1,
          name: "Alice",
          email: "alice@example.com",
          role: "user",
        },
      }),
    );
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(() =>
        Promise.resolve(
          new Response(
            JSON.stringify({
              error: {
                code: "UNAUTHENTICATED",
                message: "Token expired",
                details: [],
                request_id: "req-401",
              },
            }),
            { status: 401, headers: { "Content-Type": "application/json" } },
          ),
        ),
      ),
    );
    renderApp(["/"]);

    await expect(apiRequest("/api/events")).rejects.toBeInstanceOf(ApiError);

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /sign in/i }),
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText(/your session has expired\. please sign in again\./i),
    ).toBeInTheDocument();
    expect(sessionStorage.getItem("event_booking_session")).toBeNull();
  });
});
