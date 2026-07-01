import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Calendar, TrendingUp } from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { authFetch, getStoredUser } from '../api';

const HistoryPage = () => {
    const navigate = useNavigate();
    const [historyData, setHistoryData] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const fetchHistory = async () => {
            try {
                const user = getStoredUser();
                if (!user || !user.id) return; // Handle no user

                const response = await authFetch(`/history/${user.id}`);
                if (response.ok) {
                    const data = await response.json();

                    if (!Array.isArray(data)) {
                        console.error("API returned non-array:", data);
                        setHistoryData([]);
                        return;
                    }

                    const mappedData = data.map(item => {
                        // Ensure we rely on a proper date object
                        const dateStr = item.created_at;
                        const date = new Date(dateStr);

                        return {
                            created_at: dateStr, // Keep original for debugging
                            dateObj: date, // Keep date object for filtering
                            name: date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }),
                            score: item.score_percent || item.score, // Handle potential naming difference
                            level: item.stress_level || item.level,   // Handle potential naming difference
                            cause: item.custom_cause || item.stress_cause,
                            time: date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
                        };
                    });

                    // Filter for last 7 days
                    const sevenDaysAgo = new Date();
                    sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);

                    const filteredData = mappedData.filter(item => item.dateObj >= sevenDaysAgo);

                    setHistoryData(filteredData);
                }
            } catch (error) {
                console.error("Failed to fetch history:", error);
            } finally {
                setLoading(false);
            }
        };

        fetchHistory();
    }, []);

    // Calculate trend (simple improvement check)
    const isImproving = historyData.length > 1 &&
        historyData[historyData.length - 1].score < historyData[0].score;

    return (
        <div className="min-h-screen bg-slate-50 p-6 md:p-10">
            <div className="max-w-4xl mx-auto">


                <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-8 mb-8">
                    <div className="flex justify-between items-start mb-8">
                        <div>
                            <h1 className="text-3xl font-bold text-slate-900">History & Trends</h1>
                            <p className="text-slate-500 mt-1">Track your stress levels over the past week.</p>
                        </div>
                        {historyData.length > 0 && (
                            <div className={`px-4 py-2 rounded-lg font-medium flex items-center ${isImproving ? 'bg-green-50 text-green-600' : 'bg-indigo-50 text-indigo-600'}`}>
                                <TrendingUp size={18} className="mr-2" />
                                {isImproving ? "Improving Trend" : "Tracking Activity"}
                            </div>
                        )}
                    </div>

                    {/* Chart */}
                    <div className="h-80 w-full mb-8">
                        <ResponsiveContainer width="100%" height="100%">
                            <AreaChart data={historyData}>
                                <defs>
                                    <linearGradient id="colorScore" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                                        <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                                <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: '#64748b' }} dy={10} />
                                <YAxis axisLine={false} tickLine={false} tick={{ fill: '#64748b' }} />
                                <Tooltip
                                    contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                                />
                                <Area type="monotone" dataKey="score" stroke="#6366f1" strokeWidth={3} fillOpacity={1} fill="url(#colorScore)" />
                            </AreaChart>
                        </ResponsiveContainer>
                    </div>

                    {/* Recent Logs */}
                    <h3 className="text-lg font-bold text-slate-800 mb-4">Recent Analysis Logs</h3>
                    <div className="space-y-3">
                        {loading ? (
                            <p className="text-slate-400">Loading history...</p>
                        ) : historyData.length === 0 ? (
                            <p className="text-slate-400">No stress logs found. Go to "Analyze Stress" to start tracking!</p>
                        ) : (
                            historyData.map((item, index) => (
                                <div key={index} className="p-4 bg-slate-50 rounded-xl hover:bg-white hover:shadow-sm border border-transparent hover:border-indigo-100 transition-all">
                                    <div className="flex items-start justify-between gap-4">
                                    <div className="flex items-center">
                                        <div className={`w-2 h-12 rounded-full mr-4 ${item.level === 'High' ? 'bg-red-400' : (item.level === 'Moderate' || item.level === 'Medium' ? 'bg-amber-400' : 'bg-green-400')}`}></div>
                                        <div>
                                            <div className="font-semibold text-slate-900">{item.level} Stress</div>
                                            {item.cause && (
                                                <div className="text-sm text-slate-600 mt-1">
                                                    Cause: <span className="font-medium">{item.cause}</span>
                                                </div>
                                            )}
                                            <div className="text-sm text-slate-500 flex items-center mt-1">
                                                <Calendar size={14} className="mr-1" />
                                                {item.name}, {item.time}
                                            </div>
                                        </div>
                                    </div>
                                    <div className="text-xl font-bold text-slate-700">{item.score}</div>
                                    </div>

                                </div>
                            )).reverse() // Show newest first
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default HistoryPage;
