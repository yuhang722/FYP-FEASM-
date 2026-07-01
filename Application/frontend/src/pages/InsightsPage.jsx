import React, { useEffect, useState } from 'react';
import { Activity, BarChart3, BookOpen, Lightbulb, PieChart, Target, TrendingUp } from 'lucide-react';
import { authFetch } from '../api';

const StatCard = ({ title, value, subtitle, icon: Icon, color }) => (
    <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between mb-3">
            <div className={`w-10 h-10 rounded-lg ${color} flex items-center justify-center text-white`}>
                <Icon size={20} />
            </div>
        </div>
        <div className="text-sm font-semibold text-slate-500">{title}</div>
        <div className="mt-1 text-3xl font-bold text-slate-900">{value}</div>
        <div className="mt-1 text-sm text-slate-400">{subtitle}</div>
    </div>
);

const DistributionRow = ({ label, count, total, color }) => {
    const percent = total > 0 ? Math.round((count / total) * 100) : 0;

    return (
        <div>
            <div className="mb-1 flex items-center justify-between text-sm">
                <span className="font-medium text-slate-700">{label}</span>
                <span className="text-slate-400">{count} ({percent}%)</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                <div className={`h-full rounded-full ${color}`} style={{ width: `${percent}%` }} />
            </div>
        </div>
    );
};

const InsightsPage = () => {
    const [insights, setInsights] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        const fetchInsights = async () => {
            setLoading(true);
            setError('');

            try {
                const response = await authFetch('/insights');
                const data = await response.json().catch(() => ({}));

                if (!response.ok) {
                    setError(data.detail || 'Could not load insights.');
                    return;
                }

                setInsights(data);
            } catch (err) {
                console.error('Failed to fetch insights:', err);
                setError('Could not connect to server.');
            } finally {
                setLoading(false);
            }
        };

        fetchInsights();
    }, []);

    const totalAssessments = insights?.total_assessments || 0;
    const stressDistribution = insights?.stress_distribution || {};
    const causeEntries = Object.entries(insights?.cause_distribution || {});

    return (
        <div className="min-h-screen bg-slate-50 p-6 md:p-10">
            <div className="mx-auto max-w-6xl">
                <div className="mb-8">
                    <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-blue-50 px-4 py-2 text-sm font-semibold text-blue-700">
                        <BarChart3 size={18} />
                        Personal Pattern Summary
                    </div>
                    <h1 className="text-3xl font-bold text-slate-900">Insights</h1>
                    <p className="mt-2 max-w-2xl text-slate-500">
                        A simple overview of your stress results, causes, and reflection activity.
                    </p>
                </div>

                {loading ? (
                    <div className="rounded-xl border border-slate-100 bg-white p-10 text-center text-slate-400 shadow-sm">
                        Loading insights...
                    </div>
                ) : error ? (
                    <div className="rounded-xl border border-red-100 bg-red-50 p-5 text-red-600">
                        {error}
                    </div>
                ) : (
                    <>
                        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4 mb-8">
                            <StatCard
                                title="Average Stress Score"
                                value={insights.average_score ?? 'N/A'}
                                subtitle="Based on saved assessments"
                                icon={Activity}
                                color="bg-blue-500"
                            />
                            <StatCard
                                title="Latest Stress Level"
                                value={insights.latest_level || 'N/A'}
                                subtitle={insights.latest_score != null ? `Latest score: ${insights.latest_score}` : 'No result yet'}
                                icon={TrendingUp}
                                color="bg-indigo-500"
                            />
                            <StatCard
                                title="Most Common Cause"
                                value={insights.most_common_cause || 'N/A'}
                                subtitle="From stress cause selections"
                                icon={Target}
                                color="bg-cyan-500"
                            />
                            <StatCard
                                title="Journal Notes"
                                value={insights.journal_note_count || 0}
                                subtitle="Feeling reflections saved"
                                icon={BookOpen}
                                color="bg-violet-500"
                            />
                        </div>

                        <div className="grid gap-6 lg:grid-cols-2 mb-8">
                            <div className="rounded-xl border border-slate-100 bg-white p-6 shadow-sm">
                                <div className="mb-5 flex items-center gap-3">
                                    <PieChart className="text-blue-500" size={22} />
                                    <h2 className="text-xl font-bold text-slate-900">Stress Distribution</h2>
                                </div>
                                {totalAssessments === 0 ? (
                                    <p className="text-slate-400">No stress assessments yet.</p>
                                ) : (
                                    <div className="space-y-4">
                                        <DistributionRow label="Low" count={stressDistribution.Low || 0} total={totalAssessments} color="bg-green-400" />
                                        <DistributionRow label="Moderate" count={stressDistribution.Moderate || 0} total={totalAssessments} color="bg-amber-400" />
                                        <DistributionRow label="High" count={stressDistribution.High || 0} total={totalAssessments} color="bg-red-400" />
                                    </div>
                                )}
                            </div>

                            <div className="rounded-xl border border-slate-100 bg-white p-6 shadow-sm">
                                <div className="mb-5 flex items-center gap-3">
                                    <Target className="text-cyan-500" size={22} />
                                    <h2 className="text-xl font-bold text-slate-900">Common Stress Causes</h2>
                                </div>
                                {causeEntries.length === 0 ? (
                                    <p className="text-slate-400">No stress causes saved yet.</p>
                                ) : (
                                    <div className="space-y-3">
                                        {causeEntries.map(([cause, count]) => (
                                            <div key={cause} className="flex items-center justify-between rounded-lg bg-slate-50 px-4 py-3">
                                                <span className="font-medium text-slate-700">{cause}</span>
                                                <span className="text-sm font-semibold text-slate-500">{count}</span>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        </div>

                        <div className="grid gap-6 lg:grid-cols-2">
                            <div className="rounded-xl border border-blue-100 bg-blue-50 p-6">
                                <div className="mb-3 flex items-center gap-3">
                                    <TrendingUp className="text-blue-600" size={22} />
                                    <h2 className="text-xl font-bold text-blue-950">Trend</h2>
                                </div>
                                <p className="text-blue-800">{insights.trend_message}</p>
                            </div>

                            <div className="rounded-xl border border-teal-100 bg-teal-50 p-6">
                                <div className="mb-3 flex items-center gap-3">
                                    <Lightbulb className="text-teal-600" size={22} />
                                    <h2 className="text-xl font-bold text-teal-950">Recommendation</h2>
                                </div>
                                <p className="text-teal-800">{insights.recommendation}</p>
                            </div>
                        </div>
                    </>
                )}
            </div>
        </div>
    );
};

export default InsightsPage;
