import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import {
  ArrowLeft,
  BarChart3,
  ChevronDown,
  Crosshair,
  LayoutDashboard,
  Menu,
  Sparkles,
  Target,
  Users,
  X,
} from 'lucide-react';
import { BrandMark } from './BrandMark';

const primaryNav = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/players', label: 'Players', icon: Users, badge: '1.3k+' },
  { to: '/matches', label: 'Matches', icon: Crosshair },
  { to: '/scouting', label: 'Scouting', icon: Target },
];

export function DashboardLayout() {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="dashboard-shell">
      <aside className={`sidebar ${isOpen ? 'sidebar-open' : ''}`}>
        <div className="sidebar-head">
          <Link to="/" onClick={() => setIsOpen(false)}>
            <BrandMark light />
          </Link>
          <button className="mobile-close" onClick={() => setIsOpen(false)} aria-label="Close menu">
            <X size={18} />
          </button>
        </div>

        <div className="workspace-switch">
          <span className="workspace-avatar">OB</span>
          <span>
            <small>Workspace</small>
            <strong>OffTheBall HQ</strong>
          </span>
          <ChevronDown size={15} />
        </div>

        <div className="nav-label">Workspace</div>
        <nav className="side-nav">
          {primaryNav.map(({ to, label, icon: Icon, badge }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setIsOpen(false)}
              className={({ isActive }) => (isActive ? 'side-nav-active' : '')}
            >
              <Icon size={17} />
              <span>{label}</span>
              {badge && <span className="nav-count">{badge}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="nav-label nav-label-lower">ML Engine</div>
        <nav className="side-nav">
          <NavLink
            to="/matches/predict"
            onClick={() => setIsOpen(false)}
            className={({ isActive }) => (isActive ? 'side-nav-active' : '')}
          >
            <Sparkles size={17} />
            <span>Fixture Predictor</span>
          </NavLink>
          <NavLink
            to="/models"
            onClick={() => setIsOpen(false)}
            className={({ isActive }) => (isActive ? 'side-nav-active' : '')}
          >
            <BarChart3 size={17} />
            <span>Model runs</span>
            <span className="live-pill">Live</span>
          </NavLink>
        </nav>

        <div className="sidebar-foot">
          <div className="upgrade-card">
            <div className="upgrade-icon">
              <Sparkles size={15} />
            </div>
            <strong>Premier League v1.0</strong>
            <p>XGBoost value & match models + K-Means player clustering.</p>
            <Link to="/models" className="upgrade-link">
              Inspect model metrics →
            </Link>
          </div>
          <Link to="/" className="sidebar-setting">
            <ArrowLeft size={16} /> Landing page
          </Link>
          <div className="profile-row">
            <div className="profile-avatar">SS</div>
            <div>
              <strong>Samarth Sharma</strong>
              <small>Analyst</small>
            </div>
            <ChevronDown size={14} />
          </div>
        </div>
      </aside>

      <main className="dashboard-main">
        <div className="dashboard-mobile-header">
          <Link to="/">
            <BrandMark />
          </Link>
          <button onClick={() => setIsOpen(true)} aria-label="Open menu">
            <Menu size={20} />
          </button>
        </div>
        <Outlet />
      </main>
    </div>
  );
}
