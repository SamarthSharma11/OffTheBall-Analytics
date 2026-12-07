import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Target, TrendingUp } from 'lucide-react';
import { api, formatDelta, formatEur, pushRecentlyViewed } from '../api';
import type { PlayerDetail, ScoutingSimilar, ValuePrediction } from '../types';

function RadarChart({ profile }: { profile: Record<string, number> }) {
  const axes = [
    { key: 'goals_p90', label: 'Goals/90', max: 0.8 },
    { key: 'xg_p90', label: 'xG/90', max: 0.8 },
    { key: 'xa_p90', label: 'xA/90', max: 0.45 },
    { key: 'shots_p90', label: 'Shots/90', max: 4.0 },
    { key: 'dribbles_p90', label: 'Dribbles/90', max: 3.0 },
    { key: 'tackles_p90', label: 'Tackles/90', max: 3.5 },
  ];
  const cx = 130;
  const cy = 120;
  const rMax = 82;

  const points = axes
    .map((ax, i) => {
      const angle = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
      const norm = Math.min(1, Math.max(0.08, (profile[ax.key] || 0) / ax.max));
      const x = cx + Math.cos(angle) * rMax * norm;
      const y = cy + Math.sin(angle) * rMax * norm;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <svg viewBox="0 0 260 240" className="radar-svg" aria-label="Per-90 attribute radar">
      {[0.33, 0.66, 1].map((scale) => (
        <polygon
          key={scale}
          points={axes
            .map((_, i) => {
              const a = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
              return `${(cx + Math.cos(a) * rMax * scale).toFixed(1)},${(cy + Math.sin(a) * rMax * scale).toFixed(1)}`;
            })
            .join(' ')}
          fill="none"
          stroke="#e1e7e0"
          strokeWidth="1"
        />
      ))}
      {axes.map((ax, i) => {
        const a = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
        const x2 = cx + Math.cos(a) * rMax;
        const y2 = cy + Math.sin(a) * rMax;
        const lx = cx + Math.cos(a) * (rMax + 22);
        const ly = cy + Math.sin(a) * (rMax + 16);
        return (
          <g key={ax.key}>
            <line x1={cx} y1={cy} x2={x2} y2={y2} stroke="#e1e7e0" strokeWidth="1" />
            <text x={lx} y={ly} textAnchor="middle" fontSize="9.5" fill="#5e6b60" fontFamily="DM Mono, monospace">
              {ax.label}
            </text>
          </g>
        );
      })}
      <polygon points={points} fill="rgba(115, 191, 112, 0.28)" stroke="#4c9b58" strokeWidth="2" />
    </svg>
  );
}

export function PlayerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [player, setPlayer] = useState<PlayerDetail | null>(null);
  const [valuePred, setValuePred] = useState<ValuePrediction | null>(null);
  const [scout, setScout] = useState<ScoutingSimilar | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [valError, setValError] = useState<string | null>(null);
  const [scoutError, setScoutError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setPlayer(null);
    setValuePred(null);
    setScout(null);
    setError(null);
    setValError(null);
    setScoutError(null);

    api
      .getPlayer(id)
      .then((p) => {
        if (!active) return;
        setPlayer(p);
        pushRecentlyViewed({
          type: 'player',
          id: p.id,
          label: p.full_name,
          sublabel: `${p.team_name || 'PL'} · ${p.position}`,
        });
      })
      .catch((e: Error) => active && setError(e.message));

    api
      .predictValue(id)
      .then((v) => active && setValuePred(v))
      .catch((e: Error) => active && setValError(e.message));

    api
      .getSimilarPlayers(id, 6)
      .then((s) => active && setScout(s))
      .catch((e: Error) => active && setScoutError(e.message));

    return () => {
      active = false;
    };
  }, [id]);

  if (error) {
    return (
      <div className="dashboard-content">
        <div className="error-banner">
          <strong>Player not found</strong>
          <p>{error}</p>
          <Link to="/players" className="text-action" style={{ marginTop: 10 }}>
            <ArrowLeft size={14} /> Back to players
          </Link>
        </div>
      </div>
    );
  }

  const maxVal = Math.max(
    1,
    valuePred?.predicted_value_eur ?? 0,
    valuePred?.actual_value_eur ?? 0
  );

  return (
    <div className="dashboard-content">
      <div className="breadcrumb">
        <Link to="/players">Players</Link> <span>/</span> {player?.full_name || 'Loading...'}
      </div>

      <div className="detail-header">
        <div>
          <div className="detail-badges">
            <span className="pos-badge">{player?.position ?? '—'}</span>
            {player?.cluster_id !== null && player?.cluster_id !== undefined && (
              <Link to={`/scouting/clusters/${player.cluster_id}`} className="cluster-pill">
                <Target size={12} /> {player.cluster_label}
              </Link>
            )}
          </div>
          <h1>{player?.full_name ?? 'Loading player...'}</h1>
          <p>
            {player?.team_name || 'Premier League'}
            {player?.age ? ` · Age ${player.age}` : ''}
            {player?.nationality ? ` · ${player.nationality}` : ''}
          </p>
        </div>
        <Link to="/players" className="filter-button">
          <ArrowLeft size={14} /> All players
        </Link>
      </div>

      <div className="detail-grid-3">
        {/* Section A: Transfer Value */}
        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Module A · Value Model</span>
              <h2>Transfer value signal</h2>
            </div>
            <TrendingUp size={18} color="#4c9b58" />
          </div>

          {valError ? (
            <p className="muted-copy">{valError}</p>
          ) : !valuePred ? (
            <div className="skeleton-box">Running XGBoost valuation...</div>
          ) : (
            <>
              <div className="val-kpis">
                <div>
                  <small>Predicted</small>
                  <strong>{formatEur(valuePred.predicted_value_eur)}</strong>
                </div>
                <div>
                  <small>Transfermarkt</small>
                  <strong>{formatEur(valuePred.actual_value_eur)}</strong>
                </div>
                <div>
                  <small>Delta</small>
                  <strong className={valuePred.delta_pct && valuePred.delta_pct > 0 ? 'pos-text' : 'neg-text'}>
                    {formatDelta(valuePred.delta_pct)}
                  </strong>
                </div>
              </div>

              <div className="compare-bars">
                <div className="compare-row">
                  <span>Predicted</span>
                  <div className="track">
                    <div
                      className="fill predicted"
                      style={{ width: `${(valuePred.predicted_value_eur / maxVal) * 100}%` }}
                    />
                  </div>
                </div>
                {valuePred.actual_value_eur && (
                  <div className="compare-row">
                    <span>Market</span>
                    <div className="track">
                      <div
                        className="fill market"
                        style={{ width: `${(valuePred.actual_value_eur / maxVal) * 100}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>

              <div className="driver-list">
                <span className="panel-kicker" style={{ marginBottom: 8 }}>
                  Signal drivers ({valuePred.model_used})
                </span>
                {valuePred.drivers.map((d) => (
                  <div key={d.feature} className="driver-row">
                    <span>{d.feature}</span>
                    <strong>{d.value}</strong>
                  </div>
                ))}
              </div>
            </>
          )}
        </section>

        {/* Section B: Style & Per-90 Radar */}
        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Module C · Style Profile</span>
              <h2>{scout?.cluster_label || 'Tactical profile'}</h2>
            </div>
          </div>
          {scoutError ? (
            <p className="muted-copy">{scoutError}</p>
          ) : !scout ? (
            <div className="skeleton-box">Loading per-90 profile...</div>
          ) : (
            <>
              <RadarChart profile={scout.per90_profile} />
              <div className="per90-pills">
                {Object.entries(scout.per90_profile).map(([k, v]) => (
                  <div key={k} className="per90-pill">
                    <small>{k.replace('_p90', '/90')}</small>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
            </>
          )}
        </section>

        {/* Section C: Similar Players */}
        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Cosine Similarity</span>
              <h2>Similar players</h2>
            </div>
          </div>
          {scoutError ? (
            <p className="muted-copy">{scoutError}</p>
          ) : !scout ? (
            <div className="skeleton-box">Finding lookalikes...</div>
          ) : scout.similar_players.length === 0 ? (
            <p className="muted-copy">Insufficient minutes (&lt;360) for similarity matching.</p>
          ) : (
            <div className="sim-list">
              {scout.similar_players.map((sp) => (
                <Link key={sp.player_id} to={`/players/${sp.player_id}`} className="sim-row">
                  <div>
                    <strong>{sp.name}</strong>
                    <small>
                      {sp.team_name || 'PL'} · {sp.position} · {formatEur(sp.market_value_eur)}
                    </small>
                  </div>
                  <span className="sim-score">{Math.round(sp.similarity_score * 100)}%</span>
                  <ArrowRight size={14} />
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Season History Table */}
      {player && player.history.length > 0 && (
        <section className="panel" style={{ marginTop: 17 }}>
          <div className="panel-head" style={{ marginBottom: 14 }}>
            <div>
              <span className="panel-kicker">Historical archive</span>
              <h2>Season-by-season statistics</h2>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Season</th>
                  <th>Club</th>
                  <th>Mins</th>
                  <th>Goals</th>
                  <th>Assists</th>
                  <th>xG</th>
                  <th>xA</th>
                  <th>Shots</th>
                  <th>Tackles</th>
                  <th>Int</th>
                </tr>
              </thead>
              <tbody>
                {player.history.map((h) => (
                  <tr key={h.season}>
                    <td className="mono">{h.season}</td>
                    <td>{h.team_name || '—'}</td>
                    <td>{h.minutes_played}</td>
                    <td>{h.goals}</td>
                    <td>{h.assists}</td>
                    <td>{h.xg !== null && h.xg !== undefined ? h.xg.toFixed(2) : '—'}</td>
                    <td>{h.xa !== null && h.xa !== undefined ? h.xa.toFixed(2) : '—'}</td>
                    <td>{h.shots ?? '—'}</td>
                    <td>{h.tackles ?? '—'}</td>
                    <td>{h.interceptions ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
