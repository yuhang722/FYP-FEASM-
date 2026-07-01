import React, { useState, useEffect } from 'react';
import { Users, Search, X, TrendingUp, Calendar } from 'lucide-react';
import { authFetch } from '../../api';

const ManageUsersPage = () => {
    const [users, setUsers] = useState([]);
    const [filteredUsers, setFilteredUsers] = useState([]);
    const [searchQuery, setSearchQuery] = useState('');
    const [loading, setLoading] = useState(true);
    const [selectedUser, setSelectedUser] = useState(null);
    const [userDetails, setUserDetails] = useState(null);

    // Fetch all users
    useEffect(() => {
        fetchUsers();
    }, []);

    // Filter users based on search
    useEffect(() => {
        if (searchQuery.trim() === '') {
            setFilteredUsers(users);
        } else {
            const filtered = users.filter(user =>
                user.full_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                user.email.toLowerCase().includes(searchQuery.toLowerCase())
            );
            setFilteredUsers(filtered);
        }
    }, [searchQuery, users]);

    const fetchUsers = async () => {
        setLoading(true);
        try {
            const response = await authFetch('/admin/users');
            if (response.ok) {
                const data = await response.json();
                setUsers(data);
                setFilteredUsers(data);
            }
        } catch (error) {
            console.error('Failed to fetch users', error);
        } finally {
            setLoading(false);
        }
    };

    const fetchUserDetails = async (userId) => {
        try {
            const response = await authFetch(`/admin/users/${userId}/details`);
            if (response.ok) {
                const data = await response.json();
                setUserDetails(data);
                setSelectedUser(userId);
            }
        } catch (error) {
            console.error('Failed to fetch user details', error);
        }
    };

    const closeModal = () => {
        setSelectedUser(null);
        setUserDetails(null);
    };

    const formatDate = (dateString) => {
        if (!dateString) return 'N/A';
        return new Date(dateString).toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    };

    return (
        <div>
            <div className="mb-8">
                <h1 className="text-3xl font-bold text-slate-800">Manage Users</h1>
                <p className="text-slate-500 mt-2">View and manage registered users.</p>
            </div>

            <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
                <div className="p-6 border-b border-slate-100 flex justify-between items-center">
                    <div className="relative">
                        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-slate-400" size={18} />
                        <input
                            type="text"
                            placeholder="Search users..."
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="pl-10 pr-4 py-2 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        />
                    </div>
                    <div className="text-sm text-slate-500">
                        Showing {filteredUsers.length} of {users.length} users
                    </div>
                </div>

                {loading ? (
                    <div className="p-10 text-center text-slate-500">Loading users...</div>
                ) : (
                    <table className="w-full text-left">
                        <thead className="bg-slate-50 text-slate-500 text-sm uppercase">
                            <tr>
                                <th className="p-4 font-semibold">User</th>
                                <th className="p-4 font-semibold">Role</th>
                                <th className="p-4 font-semibold">Joined</th>
                                <th className="p-4 font-semibold text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {filteredUsers.map((user) => (
                                <tr key={user.id} className="hover:bg-slate-50 cursor-pointer" onClick={() => fetchUserDetails(user.id)}>
                                    <td className="p-4">
                                        <div className="flex items-center">
                                            <div className="w-8 h-8 rounded-full bg-indigo-100 text-indigo-600 flex items-center justify-center font-bold mr-3">
                                                {user.full_name.charAt(0).toUpperCase()}
                                            </div>
                                            <div>
                                                <div className="font-medium text-slate-900">{user.full_name}</div>
                                                <div className="text-xs text-slate-500">{user.email}</div>
                                            </div>
                                        </div>
                                    </td>
                                    <td className="p-4 text-slate-600 capitalize">{user.role}</td>
                                    <td className="p-4 text-slate-500 text-sm">{formatDate(user.created_at)}</td>
                                    <td className="p-4 text-right">
                                        <button
                                            onClick={(e) => {
                                                e.stopPropagation();
                                                fetchUserDetails(user.id);
                                            }}
                                            className="text-indigo-600 hover:text-indigo-800 text-sm font-medium"
                                        >
                                            View Details
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}

                {!loading && filteredUsers.length === 0 && (
                    <div className="p-10 text-center text-slate-400">No users found.</div>
                )}
            </div>

            {/* User Details Modal */}
            {selectedUser && userDetails && (
                <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
                    <div className="bg-white rounded-xl shadow-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
                        <div className="p-6 border-b border-slate-100 flex justify-between items-center sticky top-0 bg-white">
                            <h3 className="font-bold text-xl">User Details</h3>
                            <button onClick={closeModal} className="text-slate-400 hover:text-slate-800">
                                <X size={20} />
                            </button>
                        </div>

                        <div className="p-6 space-y-6">
                            {/* Basic Info */}
                            <div>
                                <h4 className="font-semibold text-slate-800 mb-3">Basic Information</h4>
                                <div className="grid grid-cols-2 gap-4">
                                    <div>
                                        <p className="text-sm text-slate-500">Full Name</p>
                                        <p className="font-medium">{userDetails.full_name}</p>
                                    </div>
                                    <div>
                                        <p className="text-sm text-slate-500">Email</p>
                                        <p className="font-medium">{userDetails.email}</p>
                                    </div>
                                    <div>
                                        <p className="text-sm text-slate-500">Role</p>
                                        <p className="font-medium capitalize">{userDetails.role}</p>
                                    </div>
                                    <div>
                                        <p className="text-sm text-slate-500">Joined</p>
                                        <p className="font-medium">{formatDate(userDetails.created_at)}</p>
                                    </div>
                                </div>
                            </div>

                            {/* Emergency Contact */}
                            {userDetails.emergency_contact_number && (
                                <div>
                                    <h4 className="font-semibold text-slate-800 mb-3">Emergency Contact</h4>
                                    <div className="grid grid-cols-2 gap-4">
                                        <div>
                                            <p className="text-sm text-slate-500">Relationship</p>
                                            <p className="font-medium">{userDetails.emergency_contact_relationship || 'N/A'}</p>
                                        </div>
                                        <div>
                                            <p className="text-sm text-slate-500">Contact Number</p>
                                            <p className="font-medium">{userDetails.emergency_contact_number}</p>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Stress Results */}
                            <div>
                                <h4 className="font-semibold text-slate-800 mb-3 flex items-center">
                                    <TrendingUp size={18} className="mr-2" />
                                    Recent Stress Results
                                </h4>
                                {userDetails.stress_results.length > 0 ? (
                                    <div className="space-y-2">
                                        {userDetails.stress_results.map((result) => (
                                            <div key={result.id} className="flex justify-between items-center p-3 bg-slate-50 rounded-lg">
                                                <div className="flex items-center">
                                                    <Calendar size={16} className="text-slate-400 mr-2" />
                                                    <span className="text-sm text-slate-600">{formatDate(result.created_at)}</span>
                                                </div>
                                                <div className="flex items-center gap-3">
                                                    <span className={`px-3 py-1 rounded-full text-xs font-semibold ${result.stress_level === 'High' ? 'bg-red-100 text-red-600' :
                                                            result.stress_level === 'Moderate' ? 'bg-yellow-100 text-yellow-600' :
                                                                'bg-green-100 text-green-600'
                                                        }`}>
                                                        {result.stress_level}
                                                    </span>
                                                    <span className="text-sm font-medium text-slate-700">Score: {result.score}</span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <p className="text-slate-400 italic">No stress assessments yet.</p>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default ManageUsersPage;
