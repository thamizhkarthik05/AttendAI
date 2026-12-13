import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import { authApi } from "../services/api";
import { useAuth } from "../features/auth/AuthContext";

const schema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: z.string().min(12, "New password must be at least 12 characters"),
    confirm_password: z.string().min(12, "Please confirm your new password"),
  })
  .refine((d) => d.new_password === d.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });

type FormData = z.infer<typeof schema>;

export function ChangePasswordPage() {
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  const onSubmit = async (data: FormData) => {
    setError(null);
    try {
      await authApi.changePassword(data.current_password, data.new_password);
      await refreshUser();
      if (user?.role === "ADMIN") navigate("/admin", { replace: true });
      else if (user?.role === "FACULTY") navigate("/faculty", { replace: true });
      else navigate("/student", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password change failed");
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4 text-slate-100">
      <div className="w-full max-w-md rounded-xl border border-slate-800 bg-slate-900 p-8">
        <h1 className="text-xl font-bold">Change Password</h1>
        <p className="mt-1 text-sm text-slate-400">
          Choose a strong password (minimum 12 characters).
        </p>
        {error && (
          <div role="alert" className="mt-4 rounded-md bg-red-950/60 border border-red-700 p-3 text-sm text-red-200">
            {error}
          </div>
        )}
        <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
          <div>
            <label className="block text-sm font-medium">Current Password</label>
            <input
              type="password"
              {...register("current_password")}
              className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
            />
            {errors.current_password && <p className="text-xs text-red-400 mt-1">{errors.current_password.message}</p>}
          </div>
          <div>
            <label className="block text-sm font-medium">New Password</label>
            <input
              type="password"
              {...register("new_password")}
              className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
            />
            {errors.new_password && <p className="text-xs text-red-400 mt-1">{errors.new_password.message}</p>}
          </div>
          <div>
            <label className="block text-sm font-medium">Confirm New Password</label>
            <input
              type="password"
              {...register("confirm_password")}
              className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
            />
            {errors.confirm_password && <p className="text-xs text-red-400 mt-1">{errors.confirm_password.message}</p>}
          </div>
          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-md bg-blue-600 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            {isSubmitting ? "Updating..." : "Update Password"}
          </button>
        </form>
      </div>
    </div>
  );
}
