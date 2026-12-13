import { Link } from "react-router-dom";

export function UnauthorizedPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 text-slate-100">
      <h1 className="text-2xl font-bold text-red-400">403 — Unauthorized</h1>
      <p className="mt-2 text-sm text-slate-400">You do not have permission to access this portal.</p>
      <Link to="/login" className="mt-4 text-sm text-blue-400 hover:underline">
        Return to Login
      </Link>
    </div>
  );
}

export function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 text-slate-100">
      <h1 className="text-2xl font-bold">404 — Page Not Found</h1>
      <Link to="/login" className="mt-4 text-sm text-blue-400 hover:underline">
        Return to Login
      </Link>
    </div>
  );
}
