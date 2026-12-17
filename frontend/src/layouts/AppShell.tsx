import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Database,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Menu,
  Play,
  SearchCode,
  Settings,
} from "lucide-react";

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/playground", label: "SQL Playground", icon: Play },
  { to: "/datasets", label: "Datasets", icon: Database },
  { to: "/evaluations", label: "Evaluations", icon: FlaskConical },
  { to: "/comparison", label: "Model Comparison", icon: BarChart3 },
  { to: "/explorer", label: "Test Case Explorer", icon: SearchCode },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    localStorage.removeItem("evalforge_token");
    localStorage.removeItem("evalforge_user");
    navigate("/login");
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100">
      <aside
        className={`${
          collapsed ? "w-16" : "w-64"
        } flex flex-col border-r border-slate-800 bg-slate-900 transition-all duration-200`}
      >
        <div className="flex h-14 items-center justify-between border-b border-slate-800 px-4">
          {!collapsed && (
            <div className="flex items-center gap-2 font-semibold text-indigo-400">
              <FileSpreadsheet className="h-5 w-5" />
              <span>SQL-EvalForge</span>
            </div>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
            title="Toggle sidebar"
          >
            <Menu className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-2">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-600/20 text-indigo-400"
                    : "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-2">
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-400 hover:bg-slate-800 hover:text-rose-400"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto p-6">
        <Outlet />
      </main>
    </div>
  );
}
