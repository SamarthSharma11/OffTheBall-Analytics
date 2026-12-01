import { useEffect, useState } from 'react';
import { api } from '../api';
import type { ModelRun } from '../types';

export function ModelRunsPage() {
  const [runs, setRuns] = useState<ModelRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getModelRuns()
      .then(setRuns)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="dashboard-content">
      <div className="dashboard-topbar">
        <div>
          <div className="breadcrumb">
            ML Engine <span>/</span> Model Runs
          </div>
          <h1>Model Registry &amp; Benchmarks</h1>
          <p>Baseline vs. production algorithms logged directly from training runs into model_runs.</p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="panel skeleton-box">Loading model runs...</div>
      ) : (
        <div className="panel" style={{ marginTop: 22 }}>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Module</th>
                  <th>Algorithm</th>
                  <th>Status</th>
                  <th>Key Evaluation Metrics</th>
                  <th>Artifact</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">{r.model_type}</td>
                    <td>
                      <strong>{r.algorithm}</strong>
                    </td>
                    <td>
                      <span className={r.is_active ? 'status-active' : 'status-baseline'}>
                        {r.is_active ? 'ACTIVE' : 'BASELINE'}
                      </span>
                    </td>
                    <td className="mono" style={{ fontSize: 11 }}>
                      {Object.entries(r.metrics)
                        .filter(([k]) => k !== 'confusion_matrix' && k !== 'silhouette_sweep')
                        .map(([k, v]) => `${k}: ${v}`)
                        .join(' · ')}
                    </td>
                    <td className="mono" style={{ fontSize: 11 }}>
                      {r.artifact_path}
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
