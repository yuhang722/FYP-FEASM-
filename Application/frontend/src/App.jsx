import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import SignUpPage from './pages/SignUpPage';
import { getStoredUser } from './api';

import VideoStressScanPage from './pages/VideoStressScanPage';
import HistoryPage from './pages/HistoryPage';
import TipsAndToolsPage from './pages/TipsAndToolsPage';
import MiniGamePage from './pages/MiniGamePage';
import FeelingJournalPage from './pages/FeelingJournalPage';
import InsightsPage from './pages/InsightsPage';
import ManageContentPage from './pages/admin/ManageContentPage';
import AnalyticsPage from './pages/admin/AnalyticsPage';

import AdminLayout from './components/AdminLayout';
import ManageUsersPage from './pages/admin/ManageUsersPage';

import UserProfilePage from './pages/UserProfilePage';

const RequireAuth = ({ children }) => {
    const user = getStoredUser();
    return user?.access_token ? children : <Navigate to="/login" replace />;
};

const RequireAdmin = ({ children }) => {
    const user = getStoredUser();
    if (!user?.access_token) return <Navigate to="/login" replace />;
    return user.role === 'admin' ? children : <Navigate to="/tools" replace />;
};

function App() {
    return (
        <Router>
            <div className="min-h-screen">
                <Routes>
                    <Route path="/" element={<Navigate to="/login" replace />} />
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/signup" element={<SignUpPage />} />

                    {/* Protected Routes with Sidebar Layout */}
                    <Route element={<RequireAuth><Layout /></RequireAuth>}>

                        <Route path="/analyze" element={<VideoStressScanPage />} />
                        <Route path="/video-scan" element={<Navigate to="/analyze" replace />} />
                        <Route path="/history" element={<HistoryPage />} />
                        <Route path="/tools" element={<TipsAndToolsPage />} />
                        <Route path="/mini-game" element={<MiniGamePage />} />
                        <Route path="/feeling-journal" element={<FeelingJournalPage />} />
                        <Route path="/insights" element={<InsightsPage />} />
                        <Route path="/profile" element={<UserProfilePage />} />
                    </Route>

                    {/* Admin Routes with AdminLayout */}
                    <Route path="/admin" element={<RequireAdmin><AdminLayout /></RequireAdmin>}>
                        <Route index element={<Navigate to="/admin/analytics" replace />} />
                        <Route path="dashboard" element={<Navigate to="/admin/analytics" replace />} />
                        <Route path="analytics" element={<AnalyticsPage />} />
                        <Route path="content" element={<ManageContentPage />} />
                        <Route path="users" element={<ManageUsersPage />} />
                    </Route>
                </Routes>
            </div>
        </Router>
    );
}

export default App;