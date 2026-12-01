import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { api, formatEur } from '../api';
import type { ScatterPoint, ScoutingExplorer } from '../types';

const CLUSTER_COLORS = ['#5ea05b', '#d49a2a', '#4c98be', '#c36d66', '#8d6fd1', '#4aa89c'];

export function ScoutingPage() {
  const [data, setData] = useState<ScoutingExplorer | null>(null);
  const [selectedCluster, setSelectedCluster] = useState<number | null>(null);
  const [hovered, setHovered] = useState<ScatterPoint | null>(null);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    api
      .getClusters()
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="dashboard-content">
        <div className="error-banner">{error}</div>
      </div>
    );
  }

  const points = data?.points ?? [];
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  const minX = Math.min(-3, ...xs);
  const maxX = Math.max(3, ...xs);
  const minY = Math.min(-3, ...ys);
  const maxY = Math.max(3, ...ys);

  const W = 760;
  const H = 360;
  const pad = 28;
  const mapX = (x: number) => pad + ((x - minX) / Math.max(0.01, maxX - minX)) * (W - 2 * pad);
  const mapY = (y: number) => H - pad - ((y - minY) / Math.max(0.01, maxY - minY)) * (H - 2 * pad);

  return (
    <div className="dashboard-content">
      <div className="dashboard-topbar">
        <div>
          <div className="breadcrumb">
            Workspace <span>/</span> Scouting
          </div>
          <h1>Scouting Explorer</h1>
          <p>
            K-Means style clustering across {points.length.toLocaleString()} Premier League players (per-90 PCA
            projection).
          </p>
        </div>
      </div>

      <div className="cluster-cards-grid">
        {(data?.clusters ?? []).map((cl) => {
          const color = CLUSTER_COLORS[cl.cluster_id % CLUSTER_COLORS.length];
          const isSelected = selectedCluster === cl.cluster_id;
          return (
            <div
              key={cl.cluster_id}
              className={`panel cluster-card ${isSelected ? 'selected-cluster' : ''}`}
              onMouseEnter={() => setSelectedCluster(cl.cluster_id)}
              onMouseLeave={() => setSelectedCluster(null)}
            >
              <div className="cluster-card-top">
                <span className="cluster-dot" style={{ background: color }} />
                <span className="mono">{cl.player_count} players</span>
              </div>
              <h3>{cl.cluster_label}</h3>
              <p>{cl.description}</p>
              <Link to={`/scouting/clusters/${cl.cluster_id}`} className="text-action">
                Explore cluster <ArrowRight size={13} />
              </Link>
            </div>
          );
        })}
      </div>

      <section className="panel" style={{ marginTop: 17 }}>
        <div className="panel-head" style={{ marginBottom: 14 }}>
          <div>
            <span className="panel-kicker">2D Feature Space (PCA)</span>
            <h2>Player Style Map</h2>
          </div>
          {hovered ? (
            <div className="scatter-hover-info">
              <strong>{hovered.name}</strong> · {hovered.team_name || 'PL'} ({hovered.position}) ·{' '}
              {hovered.cluster_label} · {formatEur(hovered.market_value_eur)}
            </div>
          ) : (
            <span className="muted-copy">Hover a dot to inspect · Click to open player profile</span>
          )}
        </div>

        <div className="scatter-scroll">
          <svg viewBox={`0 0 ${W} ${H}`} className="scatter-svg">
            <line x1={pad} y1={H / 2} x2={W - pad} y2={H / 2} stroke="#edf0eb" strokeDasharray="4 4" />
            <line x1={W / 2} y1={pad} x2={W / 2} y2={H - pad} stroke="#edf0eb" strokeDasharray="4 4" />
            {points.map((pt) => {
              const color = CLUSTER_COLORS[pt.cluster_id % CLUSTER_COLORS.length];
              const dimmed = selectedCluster !== null && selectedCluster !== pt.cluster_id;
              return (
                <circle
                  key={pt.player_id}
                  cx={mapX(pt.x)}
                  cy={mapY(pt.y)}
                  r={hovered?.player_id === pt.player_id ? 7 : 4.2}
                  fill={color}
                  opacity={dimmed ? 0.14 : 0.85}
                  stroke={hovered?.player_id === pt.player_id ? '#18211a' : 'none'}
                  strokeWidth={1.5}
                  style={{ cursor: 'pointer', transition: 'opacity 0.15s' }}
                  onMouseEnter={() => setHovered(pt)}
                  onClick={() => navigate(`/players/${pt.player_id}`)}
                />
              );
            })}
          </svg>
        </div>
      </section>
    </div>
  );
}
