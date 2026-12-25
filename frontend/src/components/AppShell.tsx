import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Award,
  Bell,
  BookOpen,
  Bot,
  Briefcase,
  Code2,
  FileText,
  Flame,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  MessageSquare,
  Mic,
  Search,
  ShieldCheck,
  Sparkles,
  Timer,
  X,
} from 'lucide-react';
import { ThemeToggle } from './ThemeToggle';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { NotificationItem } from '../types/api';

const BASE_NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/courses', label: 'Courses & Roadmaps', icon: BookOpen },
  { to: '/tutor', label: 'AI Tutor', icon: Bot },
  { to: '/flashcards', label: 'Flashcards & Review', icon: Layers },
  { to: '/code', label: 'Code Playground', icon: Code2 },
  { to: '/interviews', label: 'Mock Interviews', icon: Mic },
  { to: '/focus', label: 'Focus Timer', icon: Timer },
  { to: '/notes', label: 'Study Notes', icon: FileText },
  { to: '/discussions', label: 'Community Q&A', icon: MessageSquare },
  { to: '/portfolio', label: 'Career Portfolio', icon: Briefcase },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, gamification, logout } = useAuth();
  const navItems = user?.is_superuser
    ? [...BASE_NAV_ITEMS, { to: '/admin', label: 'Instructor Studio', icon: ShieldCheck }]
    : BASE_NAV_ITEMS;
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [searchQuery, setSearchQuery] = useState('');
  const notifWrapperRef = useRef<HTMLDivElement>(null);
  const notifId = useId();

  const loadNotifications = async () => {
    try {
      const res = await api.notifications.list();
      setNotifications(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      // Non-fatal
    }
  };

  useEffect(() => {
    void loadNotifications();
  }, []);

  useEffect(() => {
    if (!notifOpen) return;
    const onDown = (e: MouseEvent) => {
      if (notifWrapperRef.current && !notifWrapperRef.current.contains(e.target as Node)) {
        setNotifOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setNotifOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [notifOpen]);

  useEffect(() => {
    if (!sidebarOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSidebarOpen(false);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [sidebarOpen]);

  const isMobileViewport = () =>
    typeof window !== 'undefined' && window.matchMedia('(max-width: 960px)').matches;

  const handleToggleSidebar = () => {
    if (isMobileViewport()) {
      setSidebarOpen((v) => !v);
    } else {
      setSidebarCollapsed((v) => !v);
    }
  };

  const handleCloseSidebar = () => {
    if (isMobileViewport()) {
      setSidebarOpen(false);
    } else {
      setSidebarCollapsed(true);
    }
  };

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    navigate(`/courses?q=${encodeURIComponent(searchQuery.trim())}`);
    setSearchQuery('');
  };

  const handleCheckReminders = async () => {
    try {
      await api.notifications.checkReminders();
      await loadNotifications();
    } catch {
      // Non-fatal
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.notifications.markAllRead();
      await loadNotifications();
    } catch {
      // Non-fatal
    }
  };

  return (
    <div className={`app-shell ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
      <div
        className={`sidebar-backdrop ${sidebarOpen ? 'open' : ''}`}
        aria-hidden="true"
        onClick={() => setSidebarOpen(false)}
      />
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`} aria-label="Main navigation">
        <div className="brand" style={{ justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
            <span className="brand-mark">
              <Sparkles size={17} />
            </span>
            <span>LearnMate AI</span>
          </div>
          <button
            type="button"
            className="btn btn-sm sidebar-toggle-btn"
            onClick={handleCloseSidebar}
            aria-label="Close navigation menu"
            title="Close navigation menu"
          >
            <X size={16} />
          </button>
        </div>

        <nav className="nav-list">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
              onClick={() => setSidebarOpen(false)}
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div
          style={{
            borderTop: '1px solid var(--border-subtle)',
            paddingTop: '0.75rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.5rem',
          }}
        >
          <div style={{ paddingInline: '0.5rem' }}>
            <div style={{ fontWeight: 600, fontSize: '0.88rem' }}>
              {user?.full_name || user?.email}
            </div>
            <div className="hint" style={{ textTransform: 'capitalize' }}>
              {user?.skill_level} · {user?.daily_study_minutes}m/day goal
            </div>
          </div>
          <button type="button" className="btn btn-sm" onClick={() => void logout()}>
            <LogOut size={15} />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="btn btn-sm sidebar-toggle-btn"
              onClick={handleToggleSidebar}
              aria-label="Toggle navigation menu"
              aria-expanded={isMobileViewport() ? sidebarOpen : !sidebarCollapsed}
              title="Toggle navigation menu"
            >
              <Menu size={18} />
            </button>
            <search style={{ flex: 1 }}>
              <form onSubmit={handleGlobalSearch} style={{ position: 'relative' }}>
                <Search
                  size={16}
                  style={{
                    position: 'absolute',
                    left: '0.75rem',
                    top: '50%',
                    transform: 'translateY(-50%)',
                    color: 'var(--text-muted)',
                    pointerEvents: 'none',
                  }}
                />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search courses or topics..."
                  aria-label="Search courses or topics"
                  style={{ paddingInlineStart: '2.25rem', minHeight: '38px' }}
                />
              </form>
            </search>
          </div>

          <div className="topbar-right">
            <ThemeToggle />
            <div className="notif-wrapper" ref={notifWrapperRef}>
              <button
                type="button"
                className="btn btn-sm"
                aria-expanded={notifOpen}
                aria-controls={notifId}
                onClick={() => {
                  const next = !notifOpen;
                  setNotifOpen(next);
                  if (next) void loadNotifications();
                }}
              >
                <Bell size={16} />
                {unreadCount > 0 && <span className="pill pill-rose">{unreadCount}</span>}
              </button>

              {notifOpen && (
                <section id={notifId} className="notif-popover" aria-label="Notifications">
                  <div className="card-header" style={{ marginBottom: '0.625rem' }}>
                    <strong style={{ fontSize: '0.92rem' }}>Notifications ({unreadCount})</strong>
                    <div className="row" style={{ gap: '0.35rem' }}>
                      <button type="button" className="btn btn-sm" onClick={() => void handleCheckReminders()}>
                        Check Reminders
                      </button>
                      <button type="button" className="btn btn-sm" onClick={() => void handleMarkAllRead()}>
                        Mark all read
                      </button>
                    </div>
                  </div>
                  <div className="stack" style={{ maxHeight: '280px', overflowY: 'auto', gap: '0.5rem' }}>
                    {notifications.length === 0 ? (
                      <p className="hint" style={{ margin: '0.5rem 0' }}>
                        You're all caught up! Click Check Reminders to scan for due flashcards or study streaks.
                      </p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          style={{
                            padding: '0.6rem',
                            borderRadius: '8px',
                            background: n.is_read ? 'var(--bg-canvas)' : 'var(--indigo-50)',
                            border: '1px solid var(--border-subtle)',
                          }}
                        >
                          <div style={{ fontWeight: 600, fontSize: '0.84rem' }}>{n.title}</div>
                          <div className="hint">{n.message}</div>
                        </div>
                      ))
                    )}
                  </div>
                </section>
              )}
            </div>

            <span className="pill pill-amber">
              <Flame size={14} />
              {gamification?.current_streak ?? 0} Day Streak
            </span>

            <span className="pill pill-indigo">
              <Award size={14} />
              Level {gamification?.current_level ?? 1} · {gamification?.total_xp ?? 0} XP
            </span>
          </div>
        </header>

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
