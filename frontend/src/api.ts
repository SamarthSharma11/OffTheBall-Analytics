import type {
  MatchDetail,
  MatchItem,
  MatchPrediction,
  ModelRun,
  OverviewData,
  PlayerDetail,
  PlayerListResponse,
  ScoutingExplorer,
  ScoutingSimilar,
  Team,
  ValuePrediction,
} from './types';

const isLocalhost =
  typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');

function resolveApiBase(): string {
  const raw = (import.meta.env.VITE_API_BASE_URL || '').trim();
  let sanitized = raw.replace(/^https?:\/\/(https?:\/\/)+/i, '$1').replace(/\/+$/, '');
  if (sanitized && !/^https?:\/\//i.test(sanitized)) {
    sanitized = `https://${sanitized}`;
  }
  if (sanitized && (isLocalhost || !sanitized.includes('localhost'))) {
    return sanitized;
  }
  return isLocalhost ? 'http://localhost:8000/api/v1' : 'https://offtheball-analytics.onrender.com/api/v1';
}

export const API_BASE = resolveApiBase();

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(text || `API error ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getOverview: (season?: string) =>
    getJson<OverviewData>(`/overview${season ? `?season=${encodeURIComponent(season)}` : ''}`),
  getTeams: () => getJson<Team[]>('/teams'),
  getPlayers: (params: {
    search?: string;
    position?: string;
    team_id?: string;
    cluster_id?: number;
    season?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set('search', params.search);
    if (params.position && params.position !== 'ALL') qs.set('position', params.position);
    if (params.team_id) qs.set('team_id', params.team_id);
    if (params.cluster_id !== undefined) qs.set('cluster_id', String(params.cluster_id));
    if (params.season) qs.set('season', params.season);
    if (params.limit !== undefined) qs.set('limit', String(params.limit));
    if (params.offset !== undefined) qs.set('offset', String(params.offset));
    return getJson<PlayerListResponse>(`/players?${qs.toString()}`);
  },
  getPlayer: (id: string) => getJson<PlayerDetail>(`/players/${encodeURIComponent(id)}`),
  predictValue: (playerId: string) =>
    getJson<ValuePrediction>(`/predict/value?player_id=${encodeURIComponent(playerId)}`),
  getSimilarPlayers: (playerId: string, topN = 6) =>
    getJson<ScoutingSimilar>(`/scout/similar?player_id=${encodeURIComponent(playerId)}&top_n=${topN}`),
  getClusters: () => getJson<ScoutingExplorer>('/scout/clusters'),
  getMatches: (params: { season?: string; status?: 'all' | 'played' | 'upcoming'; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params.season) qs.set('season', params.season);
    if (params.status) qs.set('status', params.status);
    if (params.limit !== undefined) qs.set('limit', String(params.limit));
    return getJson<MatchItem[]>(`/matches?${qs.toString()}`);
  },
  getMatch: (id: string) => getJson<MatchDetail>(`/matches/${encodeURIComponent(id)}`),
  predictMatch: (home: string, away: string) =>
    getJson<MatchPrediction>(`/predict/match?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}`),
  getModelRuns: () => getJson<ModelRun[]>('/models/runs'),
};

export function formatEur(val?: number | null): string {
  if (val === null || val === undefined) return '—';
  if (val >= 1_000_000) return `€${(val / 1_000_000).toFixed(1)}m`;
  if (val >= 1_000) return `€${Math.round(val / 1_000)}k`;
  return `€${Math.round(val)}`;
}

export function formatDelta(delta?: number | null): string {
  if (delta === null || delta === undefined) return '—';
  const sign = delta > 0 ? '+' : '';
  return `${sign}${delta.toFixed(1)}%`;
}

export interface RecentItem {
  type: 'player' | 'match';
  id: string;
  label: string;
  sublabel: string;
}

const RECENT_KEY = 'otb_recently_viewed';

export function getRecentlyViewed(): RecentItem[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    return raw ? (JSON.parse(raw) as RecentItem[]) : [];
  } catch {
    return [];
  }
}

export function pushRecentlyViewed(item: RecentItem): void {
  try {
    const current = getRecentlyViewed().filter((x) => !(x.type === item.type && x.id === item.id));
    localStorage.setItem(RECENT_KEY, JSON.stringify([item, ...current].slice(0, 6)));
  } catch {
    // ignore storage quota errors
  }
}
