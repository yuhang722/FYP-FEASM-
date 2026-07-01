import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, User, Mail, Phone, Heart, Save, X, Edit2 } from 'lucide-react';
import { Button, Input } from '../components/ui';
import { authFetch, getStoredUser } from '../api';

const UserProfilePage = () => {
    const navigate = useNavigate();
    const [isEditing, setIsEditing] = useState(false);
    const [loading, setLoading] = useState(true);
    const [user, setUser] = useState(null);
    const [formData, setFormData] = useState({});
    const [message, setMessage] = useState({ type: '', text: '' });

    // Initial Data Fetch
    useEffect(() => {
        const fetchProfile = async () => {
            try {
                const storedUser = getStoredUser();
                if (!storedUser || !storedUser.id) {
                    navigate('/login');
                    return;
                }

                const response = await authFetch(`/users/${storedUser.id}`);
                if (response.ok) {
                    const data = await response.json();
                    setUser(data);
                    setFormData({
                        fullName: data.full_name,
                        email: data.email,
                        emergencyNumber: data.emergency_contact_number || '',
                        emergencyRelation: data.emergency_contact_relationship || ''
                    });
                }
            } catch (error) {
                console.error("Failed to load profile", error);
            } finally {
                setLoading(false);
            }
        };
        fetchProfile();
    }, [navigate]);

    const handleSave = async () => {
        setMessage({ type: '', text: '' });
        try {
            const response = await authFetch(`/users/${user.id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    full_name: formData.fullName,
                    email: formData.email,
                    emergency_contact_number: formData.emergencyNumber,
                    emergency_contact_relationship: formData.emergencyRelation
                }),
            });

            if (response.ok) {
                const updatedUser = await response.json();
                setUser(updatedUser);
                setIsEditing(false);
                setMessage({ type: 'success', text: 'Profile updated successfully!' });

                // Update localStorage to keep Dashboard greeting in sync
                const localData = getStoredUser();
                localStorage.setItem('user', JSON.stringify({ ...localData, full_name: updatedUser.full_name }));
            } else {
                setMessage({ type: 'error', text: 'Failed to update profile.' });
            }
        } catch (error) {
            setMessage({ type: 'error', text: 'Connection error.' });
        }
    };

    if (loading) return <div className="p-10 text-center text-slate-500">Loading profile...</div>;

    return (
        <div className="min-h-screen bg-slate-50 p-6 md:p-10">
            <div className="max-w-2xl mx-auto">


                <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
                    {/* Header */}
                    <div className="bg-slate-900 p-8 text-white flex justify-between items-start">
                        <div>
                            <h1 className="text-3xl font-bold">{user?.full_name}</h1>
                            <p className="text-slate-400 mt-1">{user?.role === 'admin' ? 'Administrator' : 'Student Account'}</p>
                        </div>
                        <div className="w-16 h-16 bg-indigo-500 rounded-full flex items-center justify-center text-2xl font-bold">
                            {user?.full_name?.charAt(0)}
                        </div>
                    </div>

                    <div className="p-8">
                        <div className="flex justify-between items-center mb-6">
                            <h2 className="text-xl font-bold text-slate-800">Personal Information</h2>
                            {!isEditing && (
                                <button onClick={() => setIsEditing(true)} className="flex items-center text-indigo-600 font-medium hover:text-indigo-800">
                                    <Edit2 size={16} className="mr-2" /> Edit Details
                                </button>
                            )}
                        </div>

                        {message.text && (
                            <div className={`p-3 rounded-lg mb-6 text-sm ${message.type === 'success' ? 'bg-green-50 text-green-600' : 'bg-red-50 text-red-600'}`}>
                                {message.text}
                            </div>
                        )}

                        <div className="space-y-6">
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div>
                                    <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Full Name</label>
                                    {isEditing ? (
                                        <Input value={formData.fullName} onChange={(e) => setFormData({ ...formData, fullName: e.target.value })} />
                                    ) : (
                                        <div className="flex items-center text-slate-700 font-medium bg-slate-50 p-3 rounded-lg border border-slate-100">
                                            <User size={18} className="mr-3 text-slate-400" /> {user?.full_name}
                                        </div>
                                    )}
                                </div>
                                <div>
                                    <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Email Address</label>
                                    {isEditing ? (
                                        <Input value={formData.email} onChange={(e) => setFormData({ ...formData, email: e.target.value })} />
                                    ) : (
                                        <div className="flex items-center text-slate-700 font-medium bg-slate-50 p-3 rounded-lg border border-slate-100">
                                            <Mail size={18} className="mr-3 text-slate-400" /> {user?.email}
                                        </div>
                                    )}
                                </div>
                            </div>

                            <hr className="border-slate-100" />

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div>
                                    <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Emergency Contact No.</label>
                                    {isEditing ? (
                                        <Input value={formData.emergencyNumber} onChange={(e) => setFormData({ ...formData, emergencyNumber: e.target.value })} placeholder="e.g. 012-3456789" />
                                    ) : (
                                        <div className="flex items-center text-slate-700 font-medium bg-slate-50 p-3 rounded-lg border border-slate-100">
                                            <Phone size={18} className="mr-3 text-slate-400" /> {user?.emergency_contact_number || <span className="text-slate-400 italic">Not set</span>}
                                        </div>
                                    )}
                                </div>
                                <div>
                                    <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Relationship</label>
                                    {isEditing ? (
                                        <Input value={formData.emergencyRelation} onChange={(e) => setFormData({ ...formData, emergencyRelation: e.target.value })} placeholder="e.g. Mother" />
                                    ) : (
                                        <div className="flex items-center text-slate-700 font-medium bg-slate-50 p-3 rounded-lg border border-slate-100">
                                            <Heart size={18} className="mr-3 text-slate-400" /> {user?.emergency_contact_relationship || <span className="text-slate-400 italic">Not set</span>}
                                        </div>
                                    )}
                                </div>
                            </div>
                        </div>

                        {isEditing && (
                            <div className="mt-8 flex justify-end space-x-3">
                                <Button variant="secondary" onClick={() => { setIsEditing(false); setMessage({ type: '', text: '' }); }}>
                                    <X size={18} className="mr-2" /> Cancel
                                </Button>
                                <Button onClick={handleSave}>
                                    <Save size={18} className="mr-2" /> Save Changes
                                </Button>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default UserProfilePage;
