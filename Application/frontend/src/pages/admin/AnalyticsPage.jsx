import React, { useState, useEffect } from 'react';
import { TrendingUp, Users, Activity, Calendar } from 'lucide-react';
import { authFetch } from '../../api';

const AnalyticsPage = () => {
    const [stats, setStats] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetchAnalytics();
    }, []);

    const fetchAnalytics = async () => {
        setLoading(true);
        try {
            const response = await authFetch('/admin/analytics');
            if (response.ok) {
                const data = await response.json();
                setStats(data);
            }
        } catch (error) {
            console.error('Failed to fetch analytics', error);
        } finally {
            setLoading(false);
        }
    };

    if (loading) {
        return (
            <div>
                <div className="mb-8">
                    <h1 className="text-3xl font-bold text-slate-800">Analytics</h1>
                    <p className="text-slate-500 mt-2">System usage statistics and stress trend reports.</p>
                </div>
                <div className="text-center py-10 text-slate-500">Loading analytics...</div>
            </div>
        );
    }

    return (
        <div>
            <div className="mb-8">
                <h1 className="text-3xl font-bold text-slate-800">Analytics</h1>
                <p className="text-slate-500 mt-2">System usage statistics and stress trend reports.</p>
            </div>

            {/* System Overview */}
            <h2 className="text-xl font-bold text-slate-800 mb-6">System Overview</h2>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-10">
                <div className="bg-white p-6 rounded-xl shadow-sm border border-slate-200">
                    <div className="flex items-center justify-between mb-2">
                        <h4 className="text-slate-500 text-sm font-semibold uppercase">Total Users</h4>
                        <Users className="text-indigo-500" size={20} />
                    </div>
                    <div className="text-3xl font-bold text-slate-800">{stats?.total_users || 0}</div>
                    <div className="text-slate-400 text-sm mt-1">Registered accounts</div>
                </div>

                <div className="bg-white p-6 rounded-xl shadow-sm border border-slate-200">
                    <div className="flex items-center justify-between mb-2">
                        <h4 className="text-slate-500 text-sm font-semibold uppercase">Avg Stress Score</h4>
                        <Activity className="text-orange-500" size={20} />
                    </div>
                    <div className="text-3xl font-bold text-slate-800">
                        {stats?.avg_stress_score ? stats.avg_stress_score.toFixed(1) : 'N/A'}
                    </div>
                    <div className={`text-sm mt-1 ${!stats?.avg_stress_score ? 'text-slate-400' :
                            stats.avg_stress_score >= 70 ? 'text-red-500' :
                                stats.avg_stress_score >= 40 ? 'text-yellow-500' :
                                    'text-green-500'
                        }`}>
                        {!stats?.avg_stress_score ? 'No data yet' :
                            stats.avg_stress_score >= 70 ? 'High stress levels' :
                                stats.avg_stress_score >= 40 ? 'Moderate levels' :
                                    'Low stress levels'}
                    </div>
                </div>

                <div className="bg-white p-6 rounded-xl shadow-sm border border-slate-200">
                    <div className="flex items-center justify-between mb-2">
                        <h4 className="text-slate-500 text-sm font-semibold uppercase">Avg Confidence</h4>
                        <Activity className="text-emerald-500" size={20} />
                    </div>
                    <div className="text-3xl font-bold text-slate-800">
                        {stats?.avg_confidence ? `${Math.round(stats.avg_confidence * 100)}%` : 'N/A'}
                    </div>
                    <div className={`text-sm mt-1 ${!stats?.avg_confidence ? 'text-slate-400' :
                            stats.avg_confidence >= 0.7 ? 'text-green-500' :
                                stats.avg_confidence >= 0.5 ? 'text-yellow-500' :
                                    'text-red-500'
                        }`}>
                        {!stats?.avg_confidence ? 'No confidence data' :
                            stats.avg_confidence >= 0.7 ? 'Strong scan quality' :
                                stats.avg_confidence >= 0.5 ? 'Acceptable scan quality' :
                                    'Low scan quality'}
                    </div>
                </div>

                <div className="bg-white p-6 rounded-xl shadow-sm border border-slate-200">
                    <div className="flex items-center justify-between mb-2">
                        <h4 className="text-slate-500 text-sm font-semibold uppercase">Total Assessments</h4>
                        <TrendingUp className="text-blue-500" size={20} />
                    </div>
                    <div className="text-3xl font-bold text-slate-800">{stats?.total_assessments || 0}</div>
                    <div className="text-slate-400 text-sm mt-1">Stress tests completed</div>
                </div>
            </div>

            {/* Stress Level Distribution */}
            <h2 className="text-xl font-bold text-slate-800 mb-6">Stress Level Distribution</h2>
            <div className="bg-white p-6 rounded-xl shadow-sm border border-slate-200 mb-10">
                <div className="grid grid-cols-3 gap-6">
                    <div className="text-center">
                        <div className="text-4xl font-bold text-green-600">{stats?.stress_distribution?.Low || 0}</div>
                        <div className="text-sm text-slate-500 mt-2">Low Stress</div>
                        <div className="text-xs text-slate-400">
                            {stats?.total_assessments > 0
                                ? `${((stats.stress_distribution?.Low || 0) / stats.total_assessments * 100).toFixed(1)}%`
                                : '0%'}
                        </div>
                    </div>
                    <div className="text-center">
                        <div className="text-4xl font-bold text-yellow-600">{stats?.stress_distribution?.Moderate || 0}</div>
                        <div className="text-sm text-slate-500 mt-2">Moderate Stress</div>
                        <div className="text-xs text-slate-400">
                            {stats?.total_assessments > 0
                                ? `${((stats.stress_distribution?.Moderate || 0) / stats.total_assessments * 100).toFixed(1)}%`
                                : '0%'}
                        </div>
                    </div>
                    <div className="text-center">
                        <div className="text-4xl font-bold text-red-600">{stats?.stress_distribution?.High || 0}</div>
                        <div className="text-sm text-slate-500 mt-2">High Stress</div>
                        <div className="text-xs text-slate-400">
                            {stats?.total_assessments > 0
                                ? `${((stats.stress_distribution?.High || 0) / stats.total_assessments * 100).toFixed(1)}%`
                                : '0%'}
                        </div>
                    </div>
                </div>
            </div>

            {/* Recent Activity */}
            <h2 className="text-xl font-bold text-slate-800 mb-6">Recent Activity</h2>
            <div className="bg-white rounded-xl shadow-sm border border-slate-200">
                {stats?.recent_assessments && stats.recent_assessments.length > 0 ? (
                    <div className="divide-y divide-slate-100">
                        {stats.recent_assessments.map((assessment, index) => (
                            <div key={index} className="p-4 flex items-center justify-between hover:bg-slate-50">
                                <div className="flex items-center">
                                    <Calendar className="text-slate-400 mr-3" size={18} />
                                    <div>
                                        <div className="font-medium text-slate-800">{assessment.user_name}</div>
                                        <div className="text-sm text-slate-500">
                                            {new Date(assessment.created_at).toLocaleString()}
                                        </div>
                                    </div>
                                </div>
                                <div className="flex items-center gap-3">
                                    <span className={`px-3 py-1 rounded-full text-xs font-semibold ${assessment.stress_level === 'High' ? 'bg-red-100 text-red-600' :
                                            assessment.stress_level === 'Moderate' ? 'bg-yellow-100 text-yellow-600' :
                                                'bg-green-100 text-green-600'
                                        }`}>
                                        {assessment.stress_level}
                                    </span>
                                    <span className="text-sm font-medium text-slate-700">Score: {assessment.score}</span>
                                </div>
                            </div>
                        ))}
                    </div>
                ) : (
                    <div className="p-10 text-center text-slate-400">No recent assessments</div>
                )}
            </div>
        </div>
    );
};

export default AnalyticsPage;
