import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import CasesPage from "./pages/CasesPage";
import CasePage from "./pages/CasePage";
import GlobalSearchPage from "./pages/GlobalSearchPage";
import AuditPage from "./pages/AuditPage";
import ProtectedRoute from "./components/ProtectedRoute";
import Sidebar from "./components/Sidebar";

function Shell({ children }) {
  return (
    <div className="app-shell">
      <Sidebar />
      <main className="app-main">{children}</main>
    </div>
  );
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/dashboard" element={<ProtectedRoute><Shell><DashboardPage /></Shell></ProtectedRoute>} />
      <Route path="/cases" element={<ProtectedRoute><Shell><CasesPage /></Shell></ProtectedRoute>} />
      <Route path="/cases/:id" element={<ProtectedRoute><Shell><CasePage /></Shell></ProtectedRoute>} />
      <Route path="/search" element={<ProtectedRoute><Shell><GlobalSearchPage /></Shell></ProtectedRoute>} />
      <Route path="/audit" element={<ProtectedRoute><Shell><AuditPage /></Shell></ProtectedRoute>} />
    </Routes>
  );
}
export default App;