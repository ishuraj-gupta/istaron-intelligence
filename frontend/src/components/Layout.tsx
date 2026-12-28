import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BookOpen,
  Briefcase,
  Car,
  CreditCard,
  FileText,
  Fingerprint,
  Globe,
  History,
  LayoutDashboard,
  Lock,
  LogOut,
  Mail,
  Menu,
  Network,
  Phone,
  Plug,
  Search,
  Settings,
  Share2,
  Shield,
  Smartphone,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const NAV_GROUPS = [
  {
    title: 'Core Platform',
    items: [
      { to: '/dashboard', label: 'Intelligence Dashboard', icon: LayoutDashboard },
      { to: '/investigate', label: 'Multi-Source Search', icon: Search },
      { to: '/correlation', label: 'Intelligence Correlation', icon: Network },
      { to: '/cases', label: 'Case Management', icon: Briefcase },
      { to: '/ceir', label: 'CEIR / Sanchar Saathi', icon: Smartphone },
      { to: '/history', label: 'Investigation History', icon: History },
      { to: '/reports', label: 'PDF Report Center', icon: FileText },
    ],
  },
  {
    title: 'Intelligence Modules',
    items: [
      { to: '/phone', label: 'Phone Intelligence', icon: Phone },
      { to: '/imei', label: 'IMEI Intelligence', icon: Smartphone },
      { to: '/email', label: 'Email Intelligence', icon: Mail },
      { to: '/footprint', label: 'Digital Footprint', icon: Fingerprint },
      { to: '/social', label: 'Social Media OSINT', icon: Users },
      { to: '/ip', label: 'IP Intelligence', icon: Activity },
      { to: '/domain', label: 'Domain Intelligence', icon: Globe },
      { to: '/vehicle', label: 'Vehicle Intelligence', icon: Car },
      { to: '/upi', label: 'UPI Intelligence', icon: CreditCard },
    ],
  },
  {
    title: 'System & Governance',
    items: [
      { to: '/providers', label: 'Provider Integrations', icon: Plug },
      { to: '/health', label: 'API Health Monitor', icon: Activity },
      { to: '/settings', label: 'Account Settings', icon: Settings },
      { to: '/privacy', label: 'Privacy & Security', icon: Lock },
      { to: '/docs', label: 'Documentation & Help', icon: BookOpen },
    ],
  },
];

export const Layout: React.FC<{ children: React.ReactNode; title?: string }> = ({ children, title }) => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    navigate(`/investigate?q=${encodeURIComponent(quickQuery.trim())}`);
    setQuickQuery('');
  };

  return (
    <div className="min-h-screen bg-[#071426] text-[#EAF2FF] flex">
      {mobileOpen && (
        <div
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-xs lg:hidden"
        />
      )}
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform border-r border-[#1E3A5F] bg-[#0D1D33] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#1E3A5F] px-4">
          <Link to="/dashboard" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#00E5FF]/15 border border-[#00E5FF]/40 text-[#00E5FF]">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wider text-[#EAF2FF]">ISTARON</div>
              <div className="text-[10px] font-medium tracking-widest text-[#00E5FF]">INTELLIGENCE</div>
            </div>
          </Link>
          <button onClick={() => setMobileOpen(false)} className="lg:hidden text-[#A8B7CA] hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="h-[calc(100vh-4rem)] overflow-y-auto px-3 py-4 space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <div className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-widest text-[#A8B7CA]/70">
                {group.title}
              </div>
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = location.pathname === item.to;
                  return (
                    <Link
                      key={item.to}
                      to={item.to}
                      onClick={() => setMobileOpen(false)}
                      className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                        active
                          ? 'bg-[#00E5FF]/15 text-[#00E5FF] border border-[#00E5FF]/30'
                          : 'text-[#A8B7CA] hover:bg-[#11243B] hover:text-[#EAF2FF]'
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#1E3A5F] bg-[#0D1D33]/90 backdrop-blur px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg p-1.5 text-[#A8B7CA] hover:bg-[#11243B] hover:text-white"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-sm font-semibold tracking-wide text-[#EAF2FF] truncate">
              {title || 'ISTARON INTELLIGENCE'}
            </h1>
          </div>

          <form onSubmit={handleQuickSearch} className="hidden md:flex items-center gap-2 w-80">
            <div className="relative w-full">
              <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-[#A8B7CA]" />
              <input
                type="text"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Quick search: phone, IMEI, domain, IP..."
                className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] pl-8 pr-3 py-1.5 text-xs text-[#EAF2FF] placeholder-[#A8B7CA]/60 focus:border-[#00E5FF] focus:outline-none"
              />
            </div>
          </form>

          <div className="flex items-center gap-3">
            <div className="hidden sm:block text-right">
              <div className="text-xs font-medium text-[#EAF2FF]">{user?.full_name}</div>
              <div className="text-[10px] text-[#A8B7CA]">{user?.organization || 'Authorized Investigator'}</div>
            </div>
            <button
              onClick={async () => {
                await logout();
                navigate('/');
              }}
              title="Sign Out"
              className="flex items-center gap-1.5 rounded-lg border border-[#1E3A5F] bg-[#11243B] px-2.5 py-1.5 text-xs text-[#A8B7CA] hover:border-[#FF5252]/50 hover:text-[#FF5252] transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
