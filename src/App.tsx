import { useEffect } from 'react';
import { Route, Routes, useLocation } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import DashboardPage from '@/pages/DashboardPage';
import NewResearchPage from '@/pages/NewResearchPage';
import PlanningPage from '@/pages/PlanningPage';
import WorkspacePage from '@/pages/WorkspacePage';
import ResultsPage from '@/pages/ResultsPage';
import ReportPage from '@/pages/ReportPage';
import HistoryPage from '@/pages/HistoryPage';
import SavedReportsPage from '@/pages/SavedReportsPage';
import AnalyticsPage from '@/pages/AnalyticsPage';
import SettingsPage from '@/pages/SettingsPage';
import NotFoundPage from '@/pages/NotFoundPage';

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export default function App() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/research/new" element={<NewResearchPage />} />
          <Route path="/research/plan" element={<PlanningPage />} />
          <Route path="/research/:id/live" element={<WorkspacePage />} />
          <Route path="/research/:id/results" element={<ResultsPage />} />
          <Route path="/reports/:id" element={<ReportPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/saved" element={<SavedReportsPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </>
  );
}
