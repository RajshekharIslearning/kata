import { Link } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

export function Navbar() {
  const { session, logout } = useAuth();

  if (!session) {
    return null;
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3">
        <div className="flex items-center gap-6">
          <Link to="/" className="text-lg font-semibold text-slate-900">
            Event Ticket Booking
          </Link>
          <nav className="flex items-center gap-4 text-sm font-medium text-slate-700">
            <Link to="/" className="hover:text-indigo-600">
              Events
            </Link>
            <Link to="/bookings" className="hover:text-indigo-600">
              My Bookings
            </Link>
            {session.user.role === "admin" && (
              <Link to="/admin/events" className="hover:text-indigo-600">
                Manage events
              </Link>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3 text-sm">
          <span className="text-slate-600">{session.user.name}</span>
          <button
            type="button"
            onClick={logout}
            className="min-h-[44px] rounded-md border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            Log out
          </button>
        </div>
      </div>
    </header>
  );
}
