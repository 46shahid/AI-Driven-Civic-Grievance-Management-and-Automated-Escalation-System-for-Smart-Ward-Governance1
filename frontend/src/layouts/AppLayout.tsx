import React, { Suspense, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  AlertTriangle, BarChart3, Bell, Building2, ClipboardList, FileText, LayoutDashboard, LogOut, Menu, Moon,
  PanelLeftClose, PanelLeftOpen, PlusCircle, Scale, ScrollText, Settings, Sun, KeyRound, X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { listNotifications } from "../services/notifications";
import { Logo, Skeleton } from "../components/ui";

type Item = [to: string, label: string, icon: React.ElementType];
const NAV: Record<string, Item[]> = {
  CITIZEN: [["/dashboard", "Dashboard", LayoutDashboard], ["/complaints", "My complaints", FileText], ["/complaints/new", "Report an issue", PlusCircle]],
  OFFICER: [["/officer/dashboard", "Dashboard", LayoutDashboard], ["/officer/complaints", "Assigned to me", ClipboardList]],
  DEPARTMENT_HEAD: [
    ["/head/dashboard", "Dashboard", LayoutDashboard], ["/head/complaints", "Complaints", FileText], ["/head/escalations", "Escalations", AlertTriangle],
    ["/head/analytics", "Analytics", BarChart3], ["/head/equity", "Ward equity", Scale],
  ],
  ADMIN: [
    ["/admin/dashboard", "Dashboard", LayoutDashboard], ["/admin/complaints", "Complaints", FileText], ["/admin/escalations", "Escalations", AlertTriangle],
    ["/admin/analytics", "Analytics", BarChart3], ["/admin/equity", "Ward equity", Scale], ["/admin/users", "Users", KeyRound],
    ["/admin/departments", "Departments", Building2], ["/admin/settings", "System settings", Settings], ["/admin/audit-logs", "Audit log", ScrollText],
  ],
};
export const ROLE: Record<string, string> = { CITIZEN: "Citizen", OFFICER: "Officer", DEPARTMENT_HEAD: "Department head", ADMIN: "Administrator" };

export const initials = (name: string) => name.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();

export const ThemeToggle: React.FC = () => {
  const { dark, setChoice } = useTheme();
  return (
    <button className="btn-icon" onClick={() => setChoice(dark ? "light" : "dark")} aria-label={dark ? "Use light theme" : "Use dark theme"}>
      {dark ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
    </button>
  );
};

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [unread, setUnread] = useState(0);
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("civicai_sidebar") === "collapsed");
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    if (!user) return;
    const refresh = () => { listNotifications(true).then((n) => setUnread(n.length)).catch(() => {}); };
    refresh();
    window.addEventListener("civicai:notifications", refresh);
    return () => window.removeEventListener("civicai:notifications", refresh);
  }, [user, pathname]);
  useEffect(() => { setDrawer(false); window.scrollTo(0, 0); }, [pathname]);
  useEffect(() => {
    if (!drawer) return;
    const close = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [drawer]);

  if (!user) return null;
  const toggle = () => { localStorage.setItem("civicai_sidebar", collapsed ? "open" : "collapsed"); setCollapsed(!collapsed); };
  const signOut = () => { logout(); navigate("/login"); };

  const sidebar = (mini: boolean) => (
    <>
      <div className={`flex h-16 shrink-0 items-center ${mini ? "justify-center" : "px-5"}`}><Link to="/" className="rounded-lg"><Logo light compact={mini} /></Link></div>
      <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto px-3 py-3">
        {(NAV[user.role] || []).map(([to, label, Icon]) => (
          <NavLink key={to} to={to} end={to === "/complaints"} title={mini ? label : undefined}
            className={({ isActive }) => `flex min-h-[40px] items-center gap-3 rounded-xl text-sm transition-colors ${mini ? "justify-center px-0" : "px-3"} ${isActive ? "bg-white/10 font-medium text-white" : "text-indigo-100/80 hover:bg-white/5 hover:text-white"}`}>
            <Icon aria-hidden className="h-[18px] w-[18px] shrink-0" /><span className={mini ? "sr-only" : ""}>{label}</span>
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-white/10 p-3">
        <button onClick={signOut} title={mini ? "Sign out" : undefined} className={`flex min-h-[40px] w-full items-center gap-3 rounded-xl text-sm text-indigo-100/80 hover:bg-white/5 hover:text-white ${mini ? "justify-center" : "px-3"}`}>
          <LogOut aria-hidden className="h-[18px] w-[18px]" /><span className={mini ? "sr-only" : ""}>Sign out</span>
        </button>
      </div>
    </>
  );
  const shell = "flex-col bg-navy bg-gradient-to-b from-indigo-500/10 to-transparent";

  return (
    <div className="min-h-screen">
      <a href="#main" className="btn-primary sr-only z-50 focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
      <aside className={`fixed inset-y-0 left-0 z-30 hidden transition-[width] duration-200 lg:flex ${shell} ${collapsed ? "w-[72px]" : "w-60"}`}>{sidebar(collapsed)}</aside>
      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button type="button" tabIndex={-1} aria-hidden className="absolute inset-0 h-full w-full cursor-default bg-navy/60 backdrop-blur-sm" onClick={() => setDrawer(false)} />
          <aside className={`absolute inset-y-0 left-0 flex w-72 max-w-[85%] animate-rise shadow-pop ${shell}`}>
            <button autoFocus onClick={() => setDrawer(false)} aria-label="Close menu" className="absolute right-3 top-3 flex h-10 w-10 items-center justify-center rounded-xl text-white hover:bg-white/10"><X className="h-5 w-5" /></button>
            {sidebar(false)}
          </aside>
        </div>
      )}
      <div className={`transition-[padding] duration-200 ${collapsed ? "lg:pl-[72px]" : "lg:pl-60"}`}>
        <header className="sticky top-0 z-20 flex h-16 items-center gap-1 border-b border-line bg-canvas/85 px-4 backdrop-blur sm:px-6">
          <button className="btn-icon lg:hidden" onClick={() => setDrawer(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <button className="btn-icon hidden lg:inline-flex" onClick={toggle} aria-expanded={!collapsed} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
            {collapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
          </button>
          <span className="ml-2 text-sm text-muted">{ROLE[user.role]}</span>
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
            <Link to="/notifications" className="btn-icon relative" aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`}>
              <Bell className="h-5 w-5" />
              {unread > 0 && <span aria-hidden className="absolute right-1 top-1 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-red-700 px-1 text-[10px] font-semibold text-white">{unread > 99 ? "99+" : unread}</span>}
            </Link>
            <Link to="/profile" className="ml-1 flex min-h-[40px] items-center gap-2 rounded-xl px-2 text-sm hover:bg-raised">
              <span aria-hidden className="flex h-8 w-8 items-center justify-center rounded-full bg-brand/10 text-xs font-semibold text-brand">{initials(user.name)}</span>
              <span className="sr-only sm:not-sr-only sm:max-w-[160px] sm:truncate">{user.name}</span><span className="sr-only">, profile and settings</span>
            </Link>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto max-w-7xl p-4 outline-none focus-visible:ring-0 sm:p-6 lg:p-8">
          <Suspense fallback={<Skeleton />}><div key={pathname} className="animate-rise"><Outlet /></div></Suspense>
        </main>
      </div>
    </div>
  );
};
