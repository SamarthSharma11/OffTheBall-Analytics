import { useEffect, useState } from 'react';
import { ArrowLeftRight, Sparkles } from 'lucide-react';
import { api } from '../api';
import type { MatchPrediction, Team } from '../types';

export function MatchPredictorPage() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [home, setHome] = useState('Arsenal');
  const [away, setAway] = useState('Chelsea');
  const [result, setResult] = useState<MatchPrediction | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getTeams().then(setTeams).catch(() => {});
    runPredict('Arsenal', 'Chelsea');
  }, []);

  function runPredict(h: string, a: string) {
    if (!h || !a || h === a) {
      setError('Select two different Premier League clubs.');
      return;
    }
    setLoading(true);
    setError(null);
    api
      .predictMatch(h, a)
      .then(setResult)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }

  function swap() {
    setHome(away);
    setAway(home);
    runPredict(away, home);
  }

  return (
    <div className="dashboard-content">
      <div className="dashboard-topbar">
        <div>
          <div className="breadcrumb">
            Matches <span>/</span> Ad-hoc Predictor
          </div>
          <h1>Fixture Outcome Predictor</h1>
          <p>Pick any two Premier League clubs to forecast outcome probabilities using rolling 5-match form &amp; Elo.</p>
        </div>
      </div>

      <section className="panel predictor-form-panel">
        <div className="predictor-controls">
          <div>
            <label className="field-label">Home Team</label>
            <select className="club-select full-w" value={home} onChange={(e) => setHome(e.target.value)}>
              {(teams.length ? teams : [{ id: '1', name: 'Arsenal' }, { id: '2', name: 'Chelsea' }]).map((t) => (
                <option key={t.id} value={t.name}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>

          <button type="button" className="swap-btn" onClick={swap} title="Swap home & away">
            <ArrowLeftRight size={16} />
          </button>

          <div>
            <label className="field-label">Away Team</label>
            <select className="club-select full-w" value={away} onChange={(e) => setAway(e.target.value)}>
              {(teams.length ? teams : [{ id: '1', name: 'Arsenal' }, { id: '2', name: 'Chelsea' }]).map((t) => (
                <option key={t.id} value={t.name}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>

          <button type="button" className="button-primary" onClick={() => runPredict(home, away)} disabled={loading}>
            <Sparkles size={15} /> {loading ? 'Predicting...' : 'Predict Match'}
          </button>
        </div>
      </section>

      {error && <div className="error-banner" style={{ marginTop: 16 }}>{error}</div>}

      {result && (
        <section className="panel" style={{ marginTop: 17 }}>
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Model Output · {result.model_used}</span>
              <h2>
                {result.home_team} (Home) vs {result.away_team} (Away)
              </h2>
            </div>
          </div>

          <div className="prob-big-bar">
            <div style={{ width: `${Math.round(result.prediction.home_win * 100)}%` }} className="seg-home">
              {result.home_team} {Math.round(result.prediction.home_win * 100)}%
            </div>
            <div style={{ width: `${Math.round(result.prediction.draw * 100)}%` }} className="seg-draw">
              Draw {Math.round(result.prediction.draw * 100)}%
            </div>
            <div style={{ width: `${Math.round(result.prediction.away_win * 100)}%` }} className="seg-away">
              {result.away_team} {Math.round(result.prediction.away_win * 100)}%
            </div>
          </div>

          {result.home_context && result.away_context && (
            <div className="table-wrap" style={{ marginTop: 22 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Rolling 5-Match Metric</th>
                    <th>{result.home_context.team_name} (Home)</th>
                    <th>{result.away_context.team_name} (Away)</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Goals scored / match</td>
                    <td className="mono">{result.home_context.avg_goals_scored}</td>
                    <td className="mono">{result.away_context.avg_goals_scored}</td>
                  </tr>
                  <tr>
                    <td>Goals conceded / match</td>
                    <td className="mono">{result.home_context.avg_goals_conceded}</td>
                    <td className="mono">{result.away_context.avg_goals_conceded}</td>
                  </tr>
                  <tr>
                    <td>Shots / match</td>
                    <td className="mono">{result.home_context.avg_shots}</td>
                    <td className="mono">{result.away_context.avg_shots}</td>
                  </tr>
                  <tr>
                    <td>Possession %</td>
                    <td className="mono">{result.home_context.avg_possession}%</td>
                    <td className="mono">{result.away_context.avg_possession}%</td>
                  </tr>
                  <tr>
                    <td>Last 5 form</td>
                    <td className="mono">{result.home_context.recent_form}</td>
                    <td className="mono">{result.away_context.recent_form}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
