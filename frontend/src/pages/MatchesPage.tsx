import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Sparkles } from 'lucide-react';
import { api } from '../api';
import type { MatchItem } from '../types';

const SEASONS = ['2026-27', '2025-26', '2024-25', '2023-24', '2022-23', '2021-22', '2020-21', '2019-20', '2018-19'];

export function MatchesPage() {
  const [status, setStatus] = useState<'upcoming' | 'played'>('upcoming');
  const [season, setSeason] = useState('2026-27');
  const [matches, setMatches] = useState<MatchItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getMatches({ season, status, limit: 100 })
      .then((res) => active && setMatches(res))
      .catch((e: Error) => active && setError(e.message))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [season, status]);

  return (
    <div className="dashboard-content">
      <div className="dashboard-topbar">
        <div>
          <div className="breadcrumb">
            Workspace <span>/</span> Matches
          </div>
          <h1>Match Centre</h1>
          <p>Browse historical Premier League results or inspect live pre-match model forecasts.</p>
        </div>
        <div className="topbar-actions">
          <button className="button-primary" onClick={() => navigate('/matches/predict')}>
            <Sparkles size={15} /> Predict a custom match
          </button>
        </div>
      </div>

      <div className="filter-toolbar">
        <div className="chip-group">
          <button
            className={`filter-chip ${status === 'upcoming' ? 'active' : ''}`}
            onClick={() => {
              setStatus('upcoming');
              setSeason('2026-27');
            }}
          >
            Upcoming
          </button>
          <button
            className={`filter-chip ${status === 'played' ? 'active' : ''}`}
            onClick={() => setStatus('played')}
          >
            Played Results
          </button>
        </div>

        <select className="club-select" value={season} onChange={(e) => setSeason(e.target.value)}>
          {SEASONS.map((s) => (
            <option key={s} value={s}>
              Season {s}
            </option>
          ))}
        </select>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="panel skeleton-box">Loading fixtures...</div>
      ) : matches.length === 0 ? (
        <div className="panel empty-state">
          <h3>No {status} fixtures in {season}</h3>
          <p>Switch to Played Results or select another season.</p>
        </div>
      ) : (
        <div className="panel">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Home</th>
                  <th>Score</th>
                  <th>Away</th>
                  <th>Shots</th>
                  <th>Possession</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {matches.map((m) => (
                  <tr key={m.id}>
                    <td className="mono">{m.match_date}</td>
                    <td>
                      <strong>{m.home_team_name}</strong>
                    </td>
                    <td className="mono">
                      {m.result ? `${m.home_goals} – ${m.away_goals} (${m.result})` : 'Scheduled'}
                    </td>
                    <td>
                      <strong>{m.away_team_name}</strong>
                    </td>
                    <td className="mono">
                      {m.home_shots !== null && m.home_shots !== undefined ? `${m.home_shots} : ${m.away_shots}` : '—'}
                    </td>
                    <td className="mono">
                      {m.home_possession_pct !== null && m.home_possession_pct !== undefined
                        ? `${Math.round(m.home_possession_pct)}% / ${Math.round(m.away_possession_pct || 0)}%`
                        : '—'}
                    </td>
                    <td>
                      <Link to={`/matches/${m.id}`} className="text-action">
                        Inspect <ArrowRight size={13} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
