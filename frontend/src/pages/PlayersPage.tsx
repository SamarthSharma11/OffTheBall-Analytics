import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Search } from 'lucide-react';
import { api, formatEur } from '../api';
import type { PlayerSummary, Team } from '../types';

const POSITIONS = ['ALL', 'FWD', 'MID', 'DEF', 'GK'];

export function PlayersPage() {
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [position, setPosition] = useState('ALL');
  const [teamId, setTeamId] = useState('');
  const [teams, setTeams] = useState<Team[]>([]);
  const [players, setPlayers] = useState<PlayerSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const limit = 24;

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search);
      setOffset(0);
    }, 250);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    api.getTeams().then(setTeams).catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getPlayers({
        search: debouncedSearch || undefined,
        position,
        team_id: teamId || undefined,
        limit,
        offset,
      })
      .then((res) => {
        if (!active) return;
        setPlayers(res.items);
        setTotal(res.total);
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [debouncedSearch, position, teamId, offset]);

  return (
    <div className="dashboard-content">
      <div className="dashboard-topbar">
        <div>
          <div className="breadcrumb">
            Workspace <span>/</span> Players
          </div>
          <h1>Player Intelligence</h1>
          <p>Search {total.toLocaleString()} Premier League players for valuations, stats, and lookalikes.</p>
        </div>
      </div>

      <div className="filter-toolbar">
        <div className="search-box">
          <Search size={16} />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search player name (e.g. Palmer, Saka, Haaland)..."
          />
        </div>

        <div className="chip-group">
          {POSITIONS.map((pos) => (
            <button
              key={pos}
              className={`filter-chip ${position === pos ? 'active' : ''}`}
              onClick={() => {
                setPosition(pos);
                setOffset(0);
              }}
            >
              {pos}
            </button>
          ))}
        </div>

        <select
          className="club-select"
          value={teamId}
          onChange={(e) => {
            setTeamId(e.target.value);
            setOffset(0);
          }}
        >
          <option value="">All clubs</option>
          {teams.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="card-grid-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="panel skeleton-card" />
          ))}
        </div>
      ) : players.length === 0 ? (
        <div className="panel empty-state">
          <h3>No players found</h3>
          <p>Try clearing your club or position filter or adjusting your search query.</p>
        </div>
      ) : (
        <>
          <div className="card-grid-3">
            {players.map((p) => (
              <Link key={p.id} to={`/players/${p.id}`} className="panel player-card">
                <div className="player-card-head">
                  <span className="pos-badge">{p.position}</span>
                  {p.cluster_label && <span className="cluster-pill">{p.cluster_label}</span>}
                </div>
                <h3>{p.full_name}</h3>
                <p className="player-sub">
                  {p.team_name || 'Premier League'} {p.age ? `· Age ${p.age}` : ''}
                </p>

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
                    <small>Market Val</small>
                    <strong>{formatEur(p.market_value_eur)}</strong>
                  </div>
                </div>

                <div className="card-link-row">
                  <span>Inspect value &amp; comps</span>
                  <ArrowRight size={14} />
                </div>
              </Link>
            ))}
          </div>

          <div className="pagination-bar">
            <button
              className="filter-button"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - limit))}
            >
              Previous
            </button>
            <span>
              Showing {offset + 1}–{Math.min(offset + limit, total)} of {total}
            </span>
            <button
              className="filter-button"
              disabled={offset + limit >= total}
              onClick={() => setOffset(offset + limit)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
