import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LandingPage } from './pages/LandingPage';
import { LoginPage, RegisterPage, ResetPasswordPage, VerifyEmailPage } from './pages/AuthPages';
import { DashboardPage } from './pages/DashboardPage';
import { ModuleInvestigationPage } from './pages/ModuleInvestigationPage';
import { CorrelationPage, HistoryPage, ReportsPage } from './pages/CorrelationHistoryReportsPages';
import { DocsPage, PrivacyPage, ProvidersPage, SettingsPage } from './pages/ProvidersSettingsPages';
import { ApiHealthPage } from './pages/ApiHealthPage';
import { CeirCasePage } from './pages/CeirCasePage';
import { PoliceCasesPage } from './pages/PoliceCasesPage';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#071426] flex items-center justify-center text-xs text-[#00E5FF]">
        Verifying session...
      </div>
    );
  }
  if (!user) return <Navigate to="/auth/login" replace />;
  return <>{children}</>;
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/auth/login" element={<LoginPage />} />
          <Route path="/auth/register" element={<RegisterPage />} />
          <Route path="/auth/reset-password" element={<ResetPasswordPage />} />
          <Route path="/auth/verify-email" element={<VerifyEmailPage />} />

          <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
          <Route path="/investigate" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="multi" pageTitle="Multi-Source Investigation" /></ProtectedRoute>} />
          <Route path="/phone" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="phone" pageTitle="Phone Intelligence" /></ProtectedRoute>} />
          <Route path="/imei" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="imei" pageTitle="IMEI Intelligence" /></ProtectedRoute>} />
          <Route path="/email" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="email" pageTitle="Email Intelligence" /></ProtectedRoute>} />
          <Route path="/footprint" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="username" pageTitle="Digital Footprint Intelligence" /></ProtectedRoute>} />
          <Route path="/social" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="username" pageTitle="Social Media OSINT" /></ProtectedRoute>} />
          <Route path="/ip" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="ip" pageTitle="IP Intelligence" /></ProtectedRoute>} />
          <Route path="/domain" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="domain" pageTitle="Domain Intelligence" /></ProtectedRoute>} />
          <Route path="/vehicle" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="vehicle" pageTitle="Vehicle Intelligence" /></ProtectedRoute>} />
          <Route path="/upi" element={<ProtectedRoute><ModuleInvestigationPage defaultCategory="upi" pageTitle="UPI & Financial Metadata" /></ProtectedRoute>} />

          <Route path="/correlation" element={<ProtectedRoute><CorrelationPage /></ProtectedRoute>} />
          <Route path="/history" element={<ProtectedRoute><HistoryPage /></ProtectedRoute>} />
          <Route path="/reports" element={<ProtectedRoute><ReportsPage /></ProtectedRoute>} />
          <Route path="/providers" element={<ProtectedRoute><ProvidersPage /></ProtectedRoute>} />
          <Route path="/health" element={<ProtectedRoute><ApiHealthPage /></ProtectedRoute>} />
          <Route path="/ceir" element={<ProtectedRoute><CeirCasePage /></ProtectedRoute>} />
          <Route path="/cases" element={<ProtectedRoute><PoliceCasesPage /></ProtectedRoute>} />
          <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
          <Route path="/privacy" element={<ProtectedRoute><PrivacyPage /></ProtectedRoute>} />
          <Route path="/docs" element={<DocsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
