import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { api, formatEur } from '../api';
import type { ClusterSummary, PlayerSummary } from '../types';

export function ClusterDetailPage() {
  const { clusterId } = useParams<{ clusterId: string }>();
  const cid = Number(clusterId);
  const [cluster, setCluster] = useState<ClusterSummary | null>(null);
  const [players, setPlayers] = useState<PlayerSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (Number.isNaN(cid)) {
      setError('Invalid cluster ID');
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    Promise.all([api.getClusters(), api.getPlayers({ cluster_id: cid, limit: 120 })])
      .then(([explorer, plRes]) => {
        if (!active) return;
        setCluster(explorer.clusters.find((c) => c.cluster_id === cid) || null);
        setPlayers(plRes.items);
      })
      .catch((e: Error) => active && setError(e.message))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [cid]);

  if (error) {
    return (
      <div className="dashboard-content">
        <div className="error-banner">{error}</div>
      </div>
    );
  }

  return (
    <div className="dashboard-content">
      <div className="breadcrumb">
        <Link to="/scouting">Scouting</Link> <span>/</span> Cluster {clusterId}
      </div>

      <div className="detail-header">
        <div>
          <span className="panel-kicker">Style Cluster · {players.length} players</span>
          <h1>{cluster?.cluster_label || `Cluster ${clusterId}`}</h1>
          <p>{cluster?.description || 'Players grouped by standardized per-90 statistical profile.'}</p>
        </div>
        <Link to="/scouting" className="filter-button">
          <ArrowLeft size={14} /> All clusters
        </Link>
      </div>

      {loading ? (
        <div className="panel skeleton-box">Loading cluster members...</div>
      ) : (
        <div className="card-grid-3">
          {players.map((p) => (
            <Link key={p.id} to={`/players/${p.id}`} className="panel player-card">
              <div className="player-card-head">
                <span className="pos-badge">{p.position}</span>
                <span className="mono">{p.latest_season || ''}</span>
              </div>
              <h3>{p.full_name}</h3>
              <p className="player-sub">{p.team_name || 'Premier League'}</p>
              <div className="player-card-stats">
                <div>
                  <small>G / A</small>
                  <strong>
                    {p.goals} / {p.assists}
                  </strong>
                </div>
                <div>
                  <small>Mins</small>
                  <strong>{p.minutes_played}</strong>
                </div>
                <div>
                  <small>Value</small>
                  <strong>{formatEur(p.market_value_eur)}</strong>
                </div>
              </div>
              <div className="card-link-row">
                <span>Open profile</span>
                <ArrowRight size={14} />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
