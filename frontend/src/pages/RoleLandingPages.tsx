import { PortalLayout } from "../layouts/PortalLayout";

export function AdminLandingPage() {
  return (
    <PortalLayout title="Administrator Portal" navItems={[{ label: "Overview", path: "/admin" }]}>
      <div className="rounded-xl border border-slate-800/40 p-6">
        <h2 className="text-xl font-bold">Administrator Portal</h2>
        <p className="mt-2 text-sm text-slate-400">
          Phase 1 foundation active. Academic management, user provisioning, and analytics will be enabled in Phases 2–4.
        </p>
      </div>
    </PortalLayout>
  );
}

export function FacultyLandingPage() {
  return (
    <PortalLayout title="Faculty Portal" navItems={[{ label: "Overview", path: "/faculty" }]}>
      <div className="rounded-xl border border-slate-800/40 p-6">
        <h2 className="text-xl font-bold">Faculty Portal</h2>
        <p className="mt-2 text-sm text-slate-400">
          Phase 1 foundation active. Live attendance and course management will be enabled in Phases 2–4.
        </p>
      </div>
    </PortalLayout>
  );
}

export function StudentLandingPage() {
  return (
    <PortalLayout title="Student Portal" navItems={[{ label: "Overview", path: "/student" }]}>
      <div className="rounded-xl border border-slate-800/40 p-6">
        <h2 className="text-xl font-bold">Student Portal</h2>
        <p className="mt-2 text-sm text-slate-400">
          Phase 1 foundation active. Attendance history and subject analytics will be enabled in Phases 3–4.
        </p>
      </div>
    </PortalLayout>
  );
}
