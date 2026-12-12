import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center px-4 text-center">
      <h1 className="text-2xl font-semibold text-slate-900">Page not found</h1>
      <Link
        to="/"
        className="mt-4 text-sm font-medium text-indigo-600 hover:underline"
      >
        Back to events
      </Link>
    </main>
  );
}
