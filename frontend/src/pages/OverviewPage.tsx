import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowDownRight,
  ArrowRight,
  BarChart3,
  Bell,
  ChevronDown,
  Search,
  Target,
  TrendingUp,
  Users,
  Zap,
} from 'lucide-react';
import { api, formatDelta, formatEur, getRecentlyViewed } from '../api';
import type { OverviewData } from '../types';

function MetricCard({
  label,
  value,
  sub,
  icon: Icon,
  tone,
}: {
  label: string;
  value: string;
  sub: string;
  icon: typeof TrendingUp;
  tone: string;
}) {
  return (
    <div className="metric-card">
      <div className="metric-top">
        <span>{label}</span>
        <span className={`metric-icon ${tone}`}>
          <Icon size={17} />
        </span>
      </div>
      <strong>{value}</strong>
      <div className="metric-change">
        <TrendingUp size={13} /> {sub}
      </div>
    </div>
  );
}

export function OverviewPage() {
  const [data, setData] = useState<OverviewData | null>(null);
  const [season, setSeason] = useState<string>('');
  const [hoveredIdx, setHoveredIdx] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const recents = getRecentlyViewed();

  useEffect(() => {
    let active = true;
    setError(null);
    api
      .getOverview(season || undefined)
      .then((res) => {
        if (!active) return;
        setData(res);
        if (!season && res.seasons.length > 0) {
          setSeason(res.seasons[0]);
        }
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [season]);

  if (error) {
    return (
      <div className="dashboard-content">
        <div className="error-banner">
          <strong>Could not reach the OffTheBall API</strong>
          <p>{error} — Make sure FastAPI is running on port 8000.</p>
        </div>
      </div>
    );
  }

  const movers = data?.top_value_movers ?? [];
  const maxChartVal = Math.max(120, ...movers.map((m) => Math.max(m.actual_value_m, m.predicted_value_m)));
  const activeMover = movers[hoveredIdx] ?? movers[0];
  const spotlight = data?.spotlight_player;
  const spotPred = data?.spotlight_prediction;

  return (
    <div className="dashboard-content">
      <div className="dashboard-topbar">
        <div>
          <div className="breadcrumb">
            Workspace <span>/</span> Overview
          </div>
          <h1>
            Good morning, Samarth <span>✦</span>
          </h1>
          <p>Live Premier League intelligence powered by XGBoost &amp; K-Means.</p>
        </div>
        <div className="topbar-actions">
          <Link to="/models" className="icon-button" title="Model Runs">
            <Bell size={17} />
            <span className="notification-dot" />
          </Link>
          <div className="select-wrap">
            <span className="season-dot" />
            <select
              className="date-select-native"
              value={season}
              onChange={(e) => setSeason(e.target.value)}
              aria-label="Select season"
            >
              {(data?.seasons ?? ['2026-27', '2025-26', '2024-25', '2023-24']).map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
            <ChevronDown size={14} />
          </div>
        </div>
      </div>

      <div className="metric-grid">
        <MetricCard
          label="Players tracked"
          value={data ? data.players_tracked.toLocaleString() : '—'}
          sub="PL database"
          icon={Users}
          tone="green"
        />
        <MetricCard
          label="Value signals"
          value={data ? data.value_signals_count.toLocaleString() : '—'}
          sub="Active discrepancies"
          icon={TrendingUp}
          tone="yellow"
        />
        <MetricCard
          label="Match accuracy"
          value={data ? `${data.match_accuracy_pct}%` : '—'}
          sub="Held-out test split"
          icon={Target}
          tone="blue"
        />
        <MetricCard
          label="Value model R²"
          value={data ? `${data.value_r2_pct}%` : '—'}
          sub="Log-EUR explained"
          icon={Zap}
          tone="pink"
        />
      </div>

      <div className="content-grid">
        <section className="panel wide-panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Market intelligence · {season || 'Latest'}</span>
              <h2>Predicted vs. market valuation</h2>
            </div>
            <div className="panel-head-actions">
              <div className="legend">
                <span className="legend-value" /> Predicted <span className="legend-market" /> Market
              </div>
              <button className="filter-button" onClick={() => navigate('/players')}>
                Browse all
              </button>
            </div>
          </div>

          <div className="chart-area">
            <div className="y-axis">
              <span>€{Math.round(maxChartVal)}m</span>
              <span>€{Math.round(maxChartVal * 0.75)}m</span>
              <span>€{Math.round(maxChartVal * 0.5)}m</span>
              <span>€{Math.round(maxChartVal * 0.25)}m</span>
              <span>€0</span>
            </div>
            <div className="chart">
              <div className="grid-lines">
                <i />
                <i />
                <i />
                <i />
                <i />
              </div>
              <div className="bars">
                {movers.map((m, idx) => (
                  <div
                    className="bar-group"
                    key={m.player_id}
                    onMouseEnter={() => setHoveredIdx(idx)}
                    onClick={() => navigate(`/players/${m.player_id}`)}
                    style={{ cursor: 'pointer' }}
                    title={`${m.name} (${m.team_short})`}
                  >
                    <div className="bar-pair">
                      <span
                        className="bar market"
                        style={{ height: `${Math.min(100, (m.actual_value_m / maxChartVal) * 100)}%` }}
                      />
                      <span
                        className="bar predicted"
                        style={{ height: `${Math.min(100, (m.predicted_value_m / maxChartVal) * 100)}%` }}
                      />
                    </div>
                    <small>{m.name.split(' ').slice(-1)[0].slice(0, 6)}</small>
                  </div>
                ))}
              </div>
              {activeMover && (
                <div className="chart-tooltip">
                  <span>{activeMover.name}</span>
                  <strong>€{activeMover.predicted_value_m}m</strong>
                  <small>
                    <i /> {formatDelta(activeMover.delta_pct)} vs €{activeMover.actual_value_m}m
                  </small>
                </div>
              )}
            </div>
          </div>

          <div className="chart-footer">
            <span>
              <i className="up-dot" /> Click any bar to open the player&apos;s full valuation &amp; scouting profile
            </span>
            <button onClick={() => navigate('/players')}>
              View player breakdown <ArrowRight size={14} />
            </button>
          </div>
        </section>

        <section className="panel insight-panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Model insight</span>
              <h2>Worth watching</h2>
            </div>
            <span className="chip-dark">{spotlight?.position ?? 'FWD'}</span>
          </div>
          {spotlight && spotPred ? (
            <>
              <div className="insight-hero">
                <div className="player-monogram">
                  {spotlight.full_name
                    .split(' ')
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join('')}
                  <span className="photo-badge">01</span>
                </div>
                <div>
                  <span className="player-role">{spotlight.cluster_label || 'Breakout profile'}</span>
                  <h3>{spotlight.full_name}</h3>
                  <p>
                    {spotlight.team_name || 'Premier League'} · {spotlight.position}
                  </p>
                </div>
                <span className="confidence">{spotlight.latest_stats?.goals ?? 0}G</span>
              </div>
              <div className="insight-copy">
                XGBoost sees a <strong>{formatDelta(spotPred.delta_pct)}</strong> valuation gap between reported
                Transfermarkt value and on-pitch output ({spotlight.latest_stats?.goals ?? 0}G,{' '}
                {spotlight.latest_stats?.assists ?? 0}A in {spotlight.latest_stats?.minutes_played ?? 0} mins).
              </div>
              <div className="insight-stats">
                <div>
                  <small>Market</small>
                  <strong>{formatEur(spotPred.actual_value_eur)}</strong>
                </div>
                <div>
                  <small>Predicted</small>
                  <strong>{formatEur(spotPred.predicted_value_eur)}</strong>
                </div>
                <div>
                  <small>Gap</small>
                  <strong className={spotPred.delta_pct && spotPred.delta_pct > 0 ? 'positive' : ''}>
                    {formatDelta(spotPred.delta_pct)}
                  </strong>
                </div>
              </div>
              <button className="full-button" onClick={() => navigate(`/players/${spotlight.id}`)}>
                Open full profile <ArrowRight size={15} />
              </button>
            </>
          ) : (
            <div className="skeleton-box">Loading spotlight profile...</div>
          )}
        </section>
      </div>

      <div className="bottom-grid">
        <section className="panel fixtures-panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Match centre</span>
              <h2>Upcoming fixtures</h2>
            </div>
            <button className="text-action" onClick={() => navigate('/matches')}>
              View all <ArrowRight size={14} />
            </button>
          </div>
          <div className="fixture-list">
            {(data?.upcoming_fixtures ?? []).map((fx) => (
              <Link to={`/matches/${fx.id}`} className="fixture-row" key={fx.id}>
                <div className="fixture-time">
                  <span className="live-dot" />
                  {fx.date}
                </div>
                <div className="fixture-teams">
                  <strong>{fx.home}</strong>
                  <span>vs</span>
                  <strong>{fx.away}</strong>
                </div>
                <div className="probability">
                  <div className="prob-bars">
                    <i style={{ width: `${fx.home_chance}%` }} />
                    <i style={{ width: `${fx.draw_chance}%` }} />
                    <i style={{ width: `${fx.away_chance}%` }} />
                  </div>
                  <small>
                    {fx.home_chance}% <span>draw {fx.draw_chance}%</span> {fx.away_chance}%
                  </small>
                </div>
                <ArrowRight size={15} className="row-arrow" />
              </Link>
            ))}
          </div>
        </section>

        <section className="panel activity-panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Your workspace</span>
              <h2>{recents.length > 0 ? 'Recently viewed' : 'Quick entry'}</h2>
            </div>
            <Link to="/scouting" className="text-action">
              Scouting <ArrowRight size={13} />
            </Link>
          </div>
          <div className="activity-list">
            {recents.length > 0 ? (
              recents.slice(0, 4).map((item) => (
                <Link
                  key={`${item.type}-${item.id}`}
                  to={item.type === 'player' ? `/players/${item.id}` : `/matches/${item.id}`}
                  className="activity-row-link"
                >
                  <span className={`activity-icon ${item.type === 'player' ? 'green' : 'blue'}`}>
                    {item.type === 'player' ? <Search size={14} /> : <BarChart3 size={14} />}
                  </span>
                  <p>
                    <strong>{item.label}</strong>
                    <small>{item.sublabel}</small>
                  </p>
                  <ArrowDownRight size={14} />
                </Link>
              ))
            ) : (
              <>
                <Link to="/players" className="activity-row-link">
                  <span className="activity-icon green">
                    <Search size={14} />
                  </span>
                  <p>
                    <strong>Player intelligence</strong>
                    <small>Search 1,359 PL profiles &amp; valuations</small>
                  </p>
                  <ArrowDownRight size={14} />
                </Link>
                <Link to="/matches/predict" className="activity-row-link">
                  <span className="activity-icon yellow">
                    <BarChart3 size={14} />
                  </span>
                  <p>
                    <strong>Ad-hoc fixture predictor</strong>
                    <small>Compare any two PL clubs</small>
                  </p>
                  <ArrowDownRight size={14} />
                </Link>
                <Link to="/scouting" className="activity-row-link">
                  <span className="activity-icon blue">
                    <Target size={14} />
                  </span>
                  <p>
                    <strong>Scouting explorer</strong>
                    <small>5 K-Means style clusters &amp; PCA map</small>
                  </p>
                  <ArrowDownRight size={14} />
                </Link>
              </>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
