import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppShell from "./layouts/AppShell";
import Dashboard from "./pages/Dashboard";
import Datasets from "./pages/Datasets";
import Evaluations from "./pages/Evaluations";
import Explorer from "./pages/Explorer";
import Login from "./pages/Login";
import ModelComparison from "./pages/ModelComparison";
import Playground from "./pages/Playground";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const token = localStorage.getItem("evalforge_token");
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <AppShell />
            </ProtectedRoute>
          }
        >
          <Route index element={<Dashboard />} />
          <Route path="playground" element={<Playground />} />
          <Route path="datasets" element={<Datasets />} />
          <Route path="evaluations" element={<Evaluations />} />
          <Route path="comparison" element={<ModelComparison />} />
          <Route path="explorer" element={<Explorer />} />
          <Route path="reports" element={<Reports />} />
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
