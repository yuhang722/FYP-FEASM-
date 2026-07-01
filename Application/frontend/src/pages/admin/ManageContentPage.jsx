import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Save, Trash2, Edit2, Plus, X } from 'lucide-react';
import { Button, Input } from '../../components/ui';
import { authFetch } from '../../api';

const ManageContentPage = () => {
    const navigate = useNavigate();
    const [activeTab, setActiveTab] = useState('tips'); // 'tips' or 'resources'
    const [items, setItems] = useState([]);
    const [loading, setLoading] = useState(true);

    // Modal State
    const [showModal, setShowModal] = useState(false);
    const [editingItem, setEditingItem] = useState(null);
    const [formData, setFormData] = useState({});
    const [pageMessage, setPageMessage] = useState('');
    const [modalError, setModalError] = useState('');

    useEffect(() => {
        fetchItems();
    }, [activeTab]);

    const fetchItems = async () => {
        setLoading(true);
        setItems([]); // Clear previous items to avoid confusion
        try {
            let endpoint = '';
            if (activeTab === 'tips') endpoint = '/admin/tips';
            else if (activeTab === 'resources') endpoint = '/admin/resources';
            else if (activeTab === 'sounds') endpoint = '/sounds';
            else if (activeTab === 'breathing') endpoint = '/breathing';

            const response = await authFetch(endpoint);
            if (response.ok) {
                const data = await response.json();
                setItems(data);
            }
        } catch (error) {
            console.error("Failed to fetch items", error);
        } finally {
            setLoading(false);
        }
    };

    const handleDelete = async (id) => {
        if (!window.confirm("Are you sure you want to delete this item?")) return;

        setPageMessage('');
        try {
            let endpoint = '';
            if (activeTab === 'tips') endpoint = `/admin/tips/${id}`;
            else if (activeTab === 'resources') endpoint = `/admin/resources/${id}`;
            else if (activeTab === 'sounds') endpoint = `/admin/sounds/${id}`;
            else if (activeTab === 'breathing') endpoint = `/admin/breathing/${id}`;
            const response = await authFetch(endpoint, { method: 'DELETE' });
            if (!response.ok) {
                const data = await response.json().catch(() => ({}));
                setPageMessage(data.detail || 'Failed to delete item.');
                return;
            }
            setPageMessage('Item deleted successfully.');
            fetchItems(); // Refresh
        } catch (error) {
            setPageMessage('Connection error. Could not delete item.');
        }
    };

    const openModal = (item = null) => {
        setEditingItem(item);
        setModalError('');
        if (item) {
            setFormData(item);
        } else {
            // Defaults
            // Defaults
            if (activeTab === 'tips') setFormData({ title: '', content: '', level: 'Low' });
            else if (activeTab === 'resources') setFormData({ name: '', type: 'Hotline', contact_info: '', description: '' });
            else if (activeTab === 'sounds') setFormData({ name: '', url: '' });
            else if (activeTab === 'breathing') setFormData({
                name: '',
                inhale: 4,
                hold1: 4,
                exhale: 4,
                hold2: 0,
                description: 'A guided breathing exercise helps users slow their breathing rhythm and relax after stress.',
            });
        }
        setShowModal(true);
    };

    const handleSave = async () => {
        setModalError('');
        try {
            let url = '';
            if (activeTab === 'tips') url = editingItem ? `/admin/tips/${editingItem.id}` : '/admin/tips';
            else if (activeTab === 'resources') url = editingItem ? `/admin/resources/${editingItem.id}` : '/admin/resources';
            else if (activeTab === 'sounds') url = `/admin/sounds${editingItem ? '/' + editingItem.id : ''}`;
            else if (activeTab === 'breathing') url = `/admin/breathing${editingItem ? '/' + editingItem.id : ''}`;

            const method = editingItem ? 'PUT' : 'POST';

            const response = await authFetch(url, {
                method: method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(formData)
            });

            if (response.ok) {
                setShowModal(false);
                setPageMessage(editingItem ? 'Item updated successfully.' : 'Item created successfully.');
                fetchItems();
            } else {
                const data = await response.json().catch(() => ({}));
                setModalError(data.detail || 'Failed to save. Check inputs.');
            }
        } catch (error) {
            setModalError('Connection error. Could not save item.');
        }
    };

    return (
        <div>
            <div className="mb-6">
                <h1 className="text-3xl font-bold text-slate-800">Manage Content</h1>
                <p className="text-slate-500 mt-2">Create and edit tips, exercises, and support resources.</p>
                {pageMessage && (
                    <p className={`mt-4 rounded-lg px-4 py-3 text-sm font-medium ${pageMessage.toLowerCase().includes('error') || pageMessage.toLowerCase().includes('failed')
                        ? 'bg-red-50 text-red-600'
                        : 'bg-green-50 text-green-600'
                    }`}>
                        {pageMessage}
                    </p>
                )}
            </div>

            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
                <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-white">
                    <div className="flex space-x-2 bg-slate-100 p-1 rounded-lg">
                        <button
                            onClick={() => setActiveTab('tips')}
                            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${activeTab === 'tips' ? 'bg-white text-indigo-600 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}
                        >
                            Tips
                        </button>
                        <button
                            onClick={() => setActiveTab('resources')}
                            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${activeTab === 'resources' ? 'bg-white text-indigo-600 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}
                        >
                            Resources
                        </button>
                        <button
                            onClick={() => setActiveTab('sounds')}
                            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${activeTab === 'sounds' ? 'bg-white text-indigo-600 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}
                        >
                            Sounds
                        </button>
                        <button
                            onClick={() => setActiveTab('breathing')}
                            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${activeTab === 'breathing' ? 'bg-white text-indigo-600 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}
                        >
                            Breathing
                        </button>
                    </div>
                    <Button onClick={() => openModal()} className="px-4 py-2 text-sm h-10 flex items-center" style={{ width: 'auto' }}>
                        <Plus size={16} className="mr-2" /> Add New
                    </Button>
                </div>

                <div className="p-0">
                    {loading ? (
                        <p className="text-center text-slate-500 py-10">Loading...</p>
                    ) : (
                        <div className="overflow-x-auto">
                            <table className="w-full text-left">
                                <thead className="bg-slate-50 text-slate-500 text-sm uppercase">
                                    <tr>
                                        <th className="p-4 font-semibold">
                                            {activeTab === 'tips' ? 'Title' : (activeTab === 'breathing' ? 'Pattern Name' : 'Name')}
                                        </th>
                                        <th className="p-4 font-semibold">
                                            {activeTab === 'tips' ? 'Level' : (activeTab === 'breathing' ? 'Duration' : (activeTab === 'resources' ? 'Type' : 'Format'))}
                                        </th>
                                        <th className="p-4 font-semibold">
                                            {activeTab === 'tips' ? 'Content' : (activeTab === 'breathing' ? 'User Brief' : 'Details')}
                                        </th>
                                        <th className="p-4 font-semibold text-right">Actions</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-100">
                                    {items.map((item) => (
                                        <tr key={item.id} className="hover:bg-slate-50">
                                            <td className="p-4 font-medium text-slate-900">
                                                {activeTab === 'tips' ? item.title : item.name}
                                            </td>
                                            <td className="p-4">
                                                {activeTab === 'tips' && (
                                                    <span className={`px-2 py-1 rounded text-xs font-semibold ${item.level === 'High' ? 'bg-red-100 text-red-600' : 'bg-green-100 text-green-600'}`}>
                                                        {item.level}
                                                    </span>
                                                )}
                                                {activeTab === 'resources' && (
                                                    <span className="px-2 py-1 rounded text-xs font-semibold bg-indigo-100 text-indigo-600">
                                                        {item.type}
                                                    </span>
                                                )}
                                                {activeTab === 'sounds' && (
                                                    <span className="px-2 py-1 rounded text-xs font-semibold bg-violet-100 text-violet-600">
                                                        MP3
                                                    </span>
                                                )}
                                                {activeTab === 'breathing' && (
                                                    <span className="px-2 py-1 rounded text-xs font-semibold bg-sky-100 text-sky-600">
                                                        {item.inhale}-{item.hold1}-{item.exhale}-{item.hold2}
                                                    </span>
                                                )}
                                            </td>
                                            <td className="p-4 text-sm text-slate-600 max-w-xs truncate">
                                                {activeTab === 'tips' ? item.content :
                                                    activeTab === 'resources' ? item.contact_info :
                                                        activeTab === 'sounds' ? item.url : item.description}
                                            </td>
                                            <td className="p-4 text-right">
                                                <button onClick={() => openModal(item)} className="text-slate-400 hover:text-blue-600 mr-3">
                                                    <Edit2 size={18} />
                                                </button>
                                                <button onClick={() => handleDelete(item.id)} className="text-slate-400 hover:text-red-500">
                                                    <Trash2 size={18} />
                                                </button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                            {items.length === 0 && <p className="text-center text-slate-400 py-10">No items found.</p>}
                        </div>
                    )}
                </div>
            </div>

            {/* Modal */}
            {
                showModal && (
                    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
                        <div className="bg-white rounded-xl shadow-xl w-full max-w-lg overflow-hidden">
                            <div className="p-6 border-b border-slate-100 flex justify-between items-center">
                                <h3 className="font-bold text-lg">{editingItem ? 'Edit Item' : 'Create New Item'}</h3>
                                <button onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-800"><X size={20} /></button>
                            </div>
                            <div className="p-6 space-y-4">
                                {modalError && (
                                    <p className="rounded-lg bg-red-50 px-4 py-3 text-sm font-medium text-red-600">
                                        {modalError}
                                    </p>
                                )}
                                {activeTab === 'tips' && (
                                    <>
                                        <Input label="Title" value={formData.title} onChange={e => setFormData({ ...formData, title: e.target.value })} />
                                        <div>
                                            <label className="block text-sm font-medium text-slate-700 mb-1">Level</label>
                                            <select
                                                value={formData.level}
                                                onChange={e => setFormData({ ...formData, level: e.target.value })}
                                                className="w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 p-2 border"
                                            >
                                                <option value="Low">Low Stress</option>
                                                <option value="Moderate">Moderate Stress</option>
                                                <option value="High">High Stress</option>
                                            </select>
                                        </div>
                                        <div>
                                            <label className="block text-sm font-medium text-slate-700 mb-1">Content</label>
                                            <textarea
                                                className="w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 p-2 border"
                                                rows="3"
                                                value={formData.content}
                                                onChange={e => setFormData({ ...formData, content: e.target.value })}
                                            ></textarea>
                                        </div>
                                    </>
                                )}

                                {activeTab === 'resources' && (
                                    <>
                                        <Input label="Name" value={formData.name} onChange={e => setFormData({ ...formData, name: e.target.value })} />
                                        <div>
                                            <label className="block text-sm font-medium text-slate-700 mb-1">Type</label>
                                            <select
                                                value={formData.type}
                                                onChange={e => setFormData({ ...formData, type: e.target.value })}
                                                className="w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 p-2 border"
                                            >
                                                <option value="Hotline">Hotline</option>
                                                <option value="Counseling">Counseling Center</option>
                                                <option value="Website">Website</option>
                                            </select>
                                        </div>
                                        <Input label="Contact Info (Phone/URL)" value={formData.contact_info} onChange={e => setFormData({ ...formData, contact_info: e.target.value })} />
                                        <Input label="Description" value={formData.description} onChange={e => setFormData({ ...formData, description: e.target.value })} />
                                    </>
                                )}

                                {activeTab === 'sounds' && (
                                    <>
                                        <Input label="Name" value={formData.name} onChange={e => setFormData({ ...formData, name: e.target.value })} />
                                        <Input label="Audio URL (MP3)" value={formData.url} onChange={e => setFormData({ ...formData, url: e.target.value })} placeholder="https://example.com/sound.mp3" />
                                    </>
                                )}

                                {activeTab === 'breathing' && (
                                    <>
                                        <Input
                                            label="Pattern Name"
                                            value={formData.name}
                                            onChange={e => setFormData({ ...formData, name: e.target.value })}
                                            placeholder="e.g. Box Breathing"
                                            required
                                        />
                                        <div className="grid grid-cols-2 gap-4">
                                            <Input
                                                label="Inhale (seconds)"
                                                type="number"
                                                value={formData.inhale}
                                                onChange={e => setFormData({ ...formData, inhale: parseInt(e.target.value) || 0 })}
                                                min="1"
                                                max="10"
                                                required
                                            />
                                            <Input
                                                label="Hold 1 (seconds)"
                                                type="number"
                                                value={formData.hold1}
                                                onChange={e => setFormData({ ...formData, hold1: parseInt(e.target.value) || 0 })}
                                                min="0"
                                                max="10"
                                            />
                                        </div>
                                        <div className="grid grid-cols-2 gap-4">
                                            <Input
                                                label="Exhale (seconds)"
                                                type="number"
                                                value={formData.exhale}
                                                onChange={e => setFormData({ ...formData, exhale: parseInt(e.target.value) || 0 })}
                                                min="1"
                                                max="10"
                                                required
                                            />
                                            <Input
                                                label="Hold 2 (seconds)"
                                                type="number"
                                                value={formData.hold2}
                                                onChange={e => setFormData({ ...formData, hold2: parseInt(e.target.value) || 0 })}
                                                min="0"
                                                max="10"
                                            />
                                        </div>
                                        <div>
                                            <label className="block text-sm font-medium text-slate-700 mb-1">User Brief</label>
                                            <p className="mb-2 text-xs text-slate-500">
                                                This short explanation is shown to users before they start the breathing exercise.
                                            </p>
                                            <textarea
                                                className="w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 p-2 border"
                                                rows="3"
                                                value={formData.description}
                                                onChange={e => setFormData({ ...formData, description: e.target.value })}
                                                placeholder="Example: Slow breathing helps calm the body and refocus the mind."
                                            ></textarea>
                                        </div>
                                    </>
                                )}
                            </div>
                            <div className="p-6 bg-slate-50 flex justify-end space-x-3">
                                <Button variant="secondary" onClick={() => setShowModal(false)}>Cancel</Button>
                                <Button onClick={handleSave}>Save Item</Button>
                            </div>
                        </div>
                    </div>
                )
            }
        </div >
    );
};

export default ManageContentPage;
