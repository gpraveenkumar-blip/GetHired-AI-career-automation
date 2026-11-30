import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  BookOpen,
  Briefcase,
  Cpu,
  FileText,
  FolderOpen,
  LayoutDashboard,
  LogOut,
  Mail,
  MailOpen,
  Settings as SettingsIcon,
  Sparkles,
  User,
  Globe,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/profile", label: "Career Profile", icon: User },
  { to: "/resume-guide", label: "Resume Writing Guide", icon: BookOpen },
  { to: "/resume", label: "Resume Builder", icon: FileText },
  { to: "/cover-letter", label: "Cover Letter", icon: Mail },
  { to: "/emails", label: "Email Templates", icon: MailOpen },
  { to: "/portfolio", label: "Portfolio Builder", icon: Globe },
  { to: "/jobs", label: "Job Analyzer", icon: Briefcase },
  { to: "/providers", label: "AI Provider Settings", icon: Cpu },
  { to: "/documents", label: "Documents", icon: FolderOpen },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 flex-col bg-navy-900 text-slate-300 md:flex">
        <div className="flex items-center gap-2 px-6 py-5">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-brand-500 to-violet-600">
            <Sparkles className="h-5 w-5 text-white" aria-hidden />
          </span>
          <div>
            <p className="text-base font-semibold text-white">GetHired</p>
            <p className="text-[11px] uppercase tracking-wider text-slate-400">Career automation</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-2">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                  isActive ? "bg-navy-700 text-white" : "text-slate-300 hover:bg-navy-800 hover:text-white"
                }`}>
              <Icon className="h-4 w-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-navy-700 px-4 py-4">
          <p className="truncate text-sm text-white">{user?.full_name || "Your account"}</p>
          <p className="truncate text-xs text-slate-400">{user?.email}</p>
          <button className="mt-3 flex items-center gap-2 text-xs text-slate-300 hover:text-white"
            onClick={() => {
              logout();
              navigate("/login");
            }}>
            <LogOut className="h-3.5 w-3.5" aria-hidden /> Sign out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 md:px-8">
          <div className="md:hidden text-sm font-semibold text-navy-900">GetHired</div>
          <div className="hidden text-xs text-slate-500 md:block">
            One profile · Three career assets · Better opportunities
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span className="badge bg-emerald-50 text-emerald-700">Connected</span>
            <span className="hidden sm:inline">{user?.email}</span>
          </div>
        </header>

        <motion.main initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2 }} className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-8">
          <Outlet />
        </motion.main>

        <nav className="flex justify-around border-t border-slate-200 bg-white py-2 md:hidden">
          {NAV.slice(0, 5).map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}
              className={({ isActive }) => `flex flex-col items-center gap-1 px-2 text-[10px] ${
                isActive ? "text-brand-600" : "text-slate-500"}`}>
              <Icon className="h-4 w-4" aria-hidden />
              {label.split(" ")[0]}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  );
}
