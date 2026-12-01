import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { DashboardLayout } from './components/DashboardLayout';
import { ClusterDetailPage } from './pages/ClusterDetailPage';
import { LandingPage } from './pages/LandingPage';
import { MatchDetailPage } from './pages/MatchDetailPage';
import { MatchPredictorPage } from './pages/MatchPredictorPage';
import { MatchesPage } from './pages/MatchesPage';
import { ModelRunsPage } from './pages/ModelRunsPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { OverviewPage } from './pages/OverviewPage';
import { PlayerDetailPage } from './pages/PlayerDetailPage';
import { PlayersPage } from './pages/PlayersPage';
import { ScoutingPage } from './pages/ScoutingPage';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route element={<DashboardLayout />}>
          <Route path="/dashboard" element={<OverviewPage />} />
          <Route path="/players" element={<PlayersPage />} />
          <Route path="/players/:id" element={<PlayerDetailPage />} />
          <Route path="/matches" element={<MatchesPage />} />
          <Route path="/matches/predict" element={<MatchPredictorPage />} />
          <Route path="/matches/:id" element={<MatchDetailPage />} />
          <Route path="/scouting" element={<ScoutingPage />} />
          <Route path="/scouting/clusters/:clusterId" element={<ClusterDetailPage />} />
          <Route path="/models" element={<ModelRunsPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
