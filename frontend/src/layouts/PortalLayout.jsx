import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Award,
  BarChart3,
  Bell,
  BookOpen,
  ClipboardCheck,
  FileCheck2,
  FileText,
  Compass,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  Sparkles,
  User,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

export default function PortalLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    api
      .get("notifications/")
      .then((res) => {
        const unread = (res.data || []).filter((n) => !n.is_read).length;
        setUnreadCount(unread);
      })
      .catch(() => {});
  }, []);

  const isAdmin = user?.role === "admin";

  const employeeLinks = [
    { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/competencies", label: "Competencies & Gaps", icon: Award },
    { to: "/recommendations", label: "Learning & Paths", icon: BookOpen },
    { to: "/igot", label: "iGOT Karmayogi", icon: Compass },
    { to: "/assessments", label: "Assessments", icon: ClipboardCheck },
    { to: "/profile", label: "My Profile", icon: User },
  ];

  const adminLinks = [
    { to: "/admin/dashboard", label: "Admin Analytics", icon: BarChart3 },
    { to: "/admin/documents", label: "Documents & RAG", icon: FileText },
    { to: "/admin/ai-generator", label: "AI Quiz Generator", icon: Sparkles },
    { to: "/admin/question-bank", label: "Question Bank", icon: ClipboardCheck },
    { to: "/admin/assessments", label: "Assessment Builder", icon: Award },
    { to: "/admin/verifications", label: "Verifications & Sync", icon: FileCheck2 },
    { to: "/admin/management", label: "Org & Competency Setup", icon: Users },
  ];

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const navClass = ({ isActive }) =>
    `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
      isActive
        ? "bg-[#0f2942] text-white shadow-sm"
        : "text-slate-700 hover:bg-slate-100 hover:text-[#0f2942]"
    }`;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      {/* Top Government-Tech Header */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              className="lg:hidden p-2 rounded-md text-slate-600 hover:bg-slate-100"
              aria-label="Toggle Menu"
            >
              {mobileOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <Link to="/dashboard" className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-lg bg-[#0f2942] text-white flex items-center justify-center font-bold text-sm">
                OSS
              </div>
              <div>
                <div className="text-sm font-bold text-[#0f2942] leading-tight">
                  Official Statistical System
                </div>
                <div className="text-xs text-emerald-700 font-medium">
                  AI Competency &amp; Learning Portal
                </div>
              </div>
            </Link>
          </div>

          <div className="flex items-center gap-4">
            <Link
              to="/notifications"
              className="relative p-2 rounded-lg text-slate-600 hover:bg-slate-100 transition-colors"
              title="Notifications"
            >
              <Bell size={19} />
              {unreadCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 bg-emerald-600 text-white text-[10px] font-bold w-4 h-4 rounded-full flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </Link>

            <div className="hidden sm:flex flex-col items-end">
              <span className="text-sm font-semibold text-slate-800">
                {user?.first_name ? `${user.first_name} ${user.last_name}` : user?.username}
              </span>
              <span className="text-[11px] uppercase tracking-wider text-emerald-700 font-semibold">
                {user?.role?.replace("_", " ")}
              </span>
            </div>

            <button
              onClick={handleLogout}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut size={15} />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        </div>
      </header>

      <div className="max-w-7xl w-full mx-auto flex-1 flex gap-6 px-4 sm:px-6 py-6">
        {/* Clean Sidebar */}
        <aside
          className={`${
            mobileOpen ? "fixed inset-y-16 left-0 z-20 bg-white p-4 shadow-xl w-64" : "hidden"
          } lg:block w-60 shrink-0`}
        >
          <div className="bg-white border border-slate-200 rounded-xl p-3 space-y-5 sticky top-22">
            <div>
              <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Employee Learning
              </div>
              <nav className="space-y-1">
                {employeeLinks.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      className={navClass}
                      onClick={() => setMobileOpen(false)}
                    >
                      <Icon size={17} />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </nav>
            </div>

            {isAdmin && (
              <div className="pt-3 border-t border-slate-100">
                <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-emerald-700">
                  Admin Portal
                </div>
                <nav className="space-y-1">
                  {adminLinks.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        className={navClass}
                        onClick={() => setMobileOpen(false)}
                      >
                        <Icon size={17} />
                        <span>{item.label}</span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>
            )}
          </div>
        </aside>

        {/* Main Content */}
        <main className="flex-1 min-w-0">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
