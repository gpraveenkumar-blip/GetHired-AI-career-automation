import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout.jsx";
import { useAuth } from "./context/AuthContext.jsx";
import { Spinner } from "./components/UI.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import CareerProfile from "./pages/CareerProfile.jsx";
import ResumeBuilder from "./pages/ResumeBuilder.jsx";
import ResumeGuide from "./pages/ResumeGuide.jsx";
import CoverLetter from "./pages/CoverLetter.jsx";
import PortfolioBuilder from "./pages/PortfolioBuilder.jsx";
import JobAnalyzer from "./pages/JobAnalyzer.jsx";
import Emails from "./pages/Emails.jsx";
import ProviderSettings from "./pages/ProviderSettings.jsx";
import Documents from "./pages/Documents.jsx";
import Settings from "./pages/Settings.jsx";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="grid min-h-screen place-items-center">
        <Spinner label="Loading your workspace" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route
        element={
          <Protected>
            <AppLayout />
          </Protected>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="/profile" element={<CareerProfile />} />
        <Route path="/resume-guide" element={<ResumeGuide />} />
        <Route path="/resume" element={<ResumeBuilder />} />
        <Route path="/cover-letter" element={<CoverLetter />} />
        <Route path="/portfolio" element={<PortfolioBuilder />} />
        <Route path="/jobs" element={<JobAnalyzer />} />
        <Route path="/emails" element={<Emails />} />
        <Route path="/providers" element={<ProviderSettings />} />
        <Route path="/documents" element={<Documents />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
