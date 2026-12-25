import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AdminPage } from './pages/AdminPage';
import { AuthPage } from './pages/AuthPage';
import { CodePage } from './pages/CodePage';
import { CoursesPage } from './pages/CoursesPage';
import { DashboardPage } from './pages/DashboardPage';
import { DiscussionsPage } from './pages/DiscussionsPage';
import { FlashcardsPage } from './pages/FlashcardsPage';
import { FocusPage } from './pages/FocusPage';
import { InterviewsPage } from './pages/InterviewsPage';
import { NotesPage } from './pages/NotesPage';
import { PortfolioPage } from './pages/PortfolioPage';
import { TutorPage } from './pages/TutorPage';

function AppRoutes() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="auth-page">
        <div className="card">Loading LearnMate AI workspace...</div>
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/courses" element={<CoursesPage />} />
        <Route path="/tutor" element={<TutorPage />} />
        <Route path="/flashcards" element={<FlashcardsPage />} />
        <Route path="/code" element={<CodePage />} />
        <Route path="/interviews" element={<InterviewsPage />} />
        <Route path="/focus" element={<FocusPage />} />
        <Route path="/notes" element={<NotesPage />} />
        <Route path="/discussions" element={<DiscussionsPage />} />
        <Route path="/portfolio" element={<PortfolioPage />} />
        <Route
          path="/admin"
          element={user.is_superuser ? <AdminPage /> : <Navigate to="/" replace />}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
