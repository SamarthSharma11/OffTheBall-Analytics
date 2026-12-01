import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { api, formatEur, pushRecentlyViewed } from '../api';
import type { MatchDetail, PlayerSummary } from '../types';

function RosterColumn({ title, players }: { title: string; players: PlayerSummary[] }) {
  return (
    <section className="panel">
      <div className="panel-head" style={{ marginBottom: 12 }}>
        <div>
          <span className="panel-kicker">Key contributors</span>
          <h2>{title}</h2>
        </div>
      </div>
      {players.length === 0 ? (
        <p className="muted-copy">No roster stats available.</p>
      ) : (
        <div className="sim-list">
          {players.map((p) => (
            <Link key={p.id} to={`/players/${p.id}`} className="sim-row">
              <div>
                <strong>{p.full_name}</strong>
                <small>
                  {p.position} · {p.goals}G {p.assists}A · {formatEur(p.market_value_eur)}
                </small>
              </div>
              <ArrowRight size={14} />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

export function MatchDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [match, setMatch] = useState<MatchDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setError(null);
    api
      .getMatch(id)
      .then((res) => {
        if (!active) return;
        setMatch(res);
        pushRecentlyViewed({
          type: 'match',
          id: res.id,
          label: `${res.home_team_name} vs ${res.away_team_name}`,
          sublabel: `${res.match_date} · ${res.season}`,
        });
      })
      .catch((e: Error) => active && setError(e.message));
    return () => {
      active = false;
    };
  }, [id]);

  if (error) {
    return (
      <div className="dashboard-content">
        <div className="error-banner">
          <strong>Match not found</strong>
          <p>{error}</p>
          <Link to="/matches" className="text-action" style={{ marginTop: 10 }}>
            <ArrowLeft size={14} /> Back to matches
          </Link>
        </div>
      </div>
    );
  }

  if (!match) {
    return (
      <div className="dashboard-content">
        <div className="panel skeleton-box">Loading match detail &amp; prediction...</div>
      </div>
    );
  }

  const hPct = Math.round(match.prediction.home_win * 100);
  const dPct = Math.round(match.prediction.draw * 100);
  const aPct = Math.round(match.prediction.away_win * 100);

  return (
    <div className="dashboard-content">
      <div className="breadcrumb">
        <Link to="/matches">Matches</Link> <span>/</span> {match.home_team_short || match.home_team_name} vs{' '}
        {match.away_team_short || match.away_team_name}
      </div>

      <div className="detail-header">
        <div>
          <span className="panel-kicker">
            {match.season} · {match.match_date}
          </span>
          <h1>
            {match.home_team_name} {match.result ? `${match.home_goals} – ${match.away_goals}` : 'vs'}{' '}
            {match.away_team_name}
          </h1>
          <p>
            {match.result
              ? `Final Result: ${match.result === 'H' ? match.home_team_name + ' Win' : match.result === 'A' ? match.away_team_name + ' Win' : 'Draw'}`
              : 'Scheduled fixture — pre-match forecast'}
          </p>
        </div>
        <Link to="/matches" className="filter-button">
          <ArrowLeft size={14} /> Back to fixtures
        </Link>
      </div>

      <section className="panel" style={{ marginBottom: 17 }}>
        <div className="panel-head">
          <div>
            <span className="panel-kicker">Module B · {match.model_used}</span>
            <h2>Win / Draw / Loss Probability</h2>
          </div>
        </div>

        <div className="prob-big-bar">
          <div style={{ width: `${hPct}%` }} className="seg-home">
            {match.home_team_short || 'HOME'} {hPct}%
          </div>
          <div style={{ width: `${dPct}%` }} className="seg-draw">
            DRAW {dPct}%
          </div>
          <div style={{ width: `${aPct}%` }} className="seg-away">
            {match.away_team_short || 'AWAY'} {aPct}%
          </div>
        </div>

        {match.result && (
          <div className="match-metrics-strip">
            <div>
              <small>Shots</small>
              <strong>
                {match.home_shots ?? '—'} : {match.away_shots ?? '—'}
              </strong>
            </div>
            <div>
              <small>Possession</small>
              <strong>
                {match.home_possession_pct ? `${Math.round(match.home_possession_pct)}%` : '—'} :{' '}
                {match.away_possession_pct ? `${Math.round(match.away_possession_pct)}%` : '—'}
              </strong>
            </div>
          </div>
        )}
      </section>

      <div className="detail-grid-2">
        <RosterColumn title={`${match.home_team_name} Key Players`} players={match.home_players} />
        <RosterColumn title={`${match.away_team_name} Key Players`} players={match.away_players} />
      </div>
    </div>
  );
}
