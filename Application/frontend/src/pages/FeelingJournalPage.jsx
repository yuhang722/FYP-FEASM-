import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { BookOpen, Edit3, Save, Trash2, X } from 'lucide-react';
import { authFetch } from '../api';

const MAX_NOTE_LENGTH = 500;

const FeelingJournalPage = () => {
    const location = useLocation();
    const [feelingNote, setFeelingNote] = useState('');
    const [latestStressLevel, setLatestStressLevel] = useState(location.state?.stressLevel || '');
    const [stressResultId, setStressResultId] = useState(location.state?.stressResultId || null);
    const [reflections, setReflections] = useState([]);
    const [message, setMessage] = useState('');
    const [error, setError] = useState('');
    const [isSaving, setIsSaving] = useState(false);
    const [isLoading, setIsLoading] = useState(true);
    const [deletingId, setDeletingId] = useState(null);
    const [editingId, setEditingId] = useState(null);
    const [editNote, setEditNote] = useState('');
    const [isUpdating, setIsUpdating] = useState(false);

    const loadReflections = async () => {
        setIsLoading(true);
        try {
            const response = await authFetch('/stress-reflections');
            if (!response.ok) return;

            const data = await response.json();
            setReflections(Array.isArray(data) ? data : []);
        } catch (err) {
            console.error('Failed to load feeling journal entries:', err);
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        loadReflections();
    }, []);

    const handleSave = async () => {
        const trimmedNote = feelingNote.trim();
        setMessage('');
        setError('');

        if (!trimmedNote) {
            setError('Please write your feeling before saving.');
            return;
        }

        if (trimmedNote.length > MAX_NOTE_LENGTH) {
            setError(`Please keep your feeling note under ${MAX_NOTE_LENGTH} characters.`);
            return;
        }

        setIsSaving(true);
        try {
            const response = await authFetch('/stress-reflections', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    stress_result_id: stressResultId,
                    stress_level: latestStressLevel || null,
                    feeling_note: trimmedNote,
                }),
            });

            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                setError(data.detail || 'Could not save your feeling note.');
                return;
            }

            setMessage(data.message || 'Your feeling note has been saved.');
            setFeelingNote('');
            setStressResultId(null);
            setLatestStressLevel('');
            await loadReflections();
        } catch (err) {
            console.error('Failed to save feeling note:', err);
            setError('Could not connect to server.');
        } finally {
            setIsSaving(false);
        }
    };

    const handleDelete = async (reflectionId) => {
        const confirmed = window.confirm('Delete this feeling note?');
        if (!confirmed) return;

        setMessage('');
        setError('');
        setDeletingId(reflectionId);

        try {
            const response = await authFetch(`/stress-reflections/${reflectionId}`, {
                method: 'DELETE',
            });
            const data = await response.json().catch(() => ({}));

            if (!response.ok) {
                setError(data.detail || 'Could not delete this feeling note.');
                return;
            }

            setReflections((currentReflections) => (
                currentReflections.filter((reflection) => reflection.id !== reflectionId)
            ));
            setMessage(data.message || 'Feeling note deleted successfully.');
        } catch (err) {
            console.error('Failed to delete feeling note:', err);
            setError('Could not connect to server.');
        } finally {
            setDeletingId(null);
        }
    };

    const startEdit = (reflection) => {
        setEditingId(reflection.id);
        setEditNote(reflection.feeling_note || '');
        setError('');
        setMessage('');
    };

    const cancelEdit = () => {
        setEditingId(null);
        setEditNote('');
        setError('');
    };

    const handleUpdate = async (reflectionId) => {
        const trimmedNote = editNote.trim();
        setMessage('');
        setError('');

        if (!trimmedNote) {
            setError('Please write your feeling before saving.');
            return;
        }

        if (trimmedNote.length > MAX_NOTE_LENGTH) {
            setError(`Please keep your feeling note under ${MAX_NOTE_LENGTH} characters.`);
            return;
        }

        setIsUpdating(true);
        try {
            const response = await authFetch(`/stress-reflections/${reflectionId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ feeling_note: trimmedNote }),
            });
            const data = await response.json().catch(() => ({}));

            if (!response.ok) {
                setError(data.detail || 'Could not update this feeling note.');
                return;
            }

            setReflections((currentReflections) => (
                currentReflections.map((reflection) => (
                    reflection.id === reflectionId ? { ...reflection, ...data } : reflection
                ))
            ));
            setEditingId(null);
            setEditNote('');
            setMessage(data.message || 'Your feeling note has been updated.');
        } catch (err) {
            console.error('Failed to update feeling note:', err);
            setError('Could not connect to server.');
        } finally {
            setIsUpdating(false);
        }
    };

    return (
        <div className="min-h-screen bg-slate-50 p-6 md:p-10">
            <div className="mx-auto max-w-4xl">
                <div className="mb-8">
                    <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700">
                        <BookOpen size={18} />
                        Stress Reflection Note
                    </div>
                    <h1 className="text-3xl font-bold text-slate-900">Feeling Journal</h1>
                    <p className="mt-2 max-w-2xl text-slate-500">
                        Write how you feel after a stress check, or add a reflection anytime you want more personal context.
                    </p>
                </div>

                <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm mb-8">
                    <div className="flex items-start justify-between gap-4 mb-4">
                        <div>
                            <h2 className="text-xl font-bold text-slate-900">How are you feeling right now?</h2>
                            <p className="text-sm text-slate-500 mt-1">
                                {latestStressLevel ? `Related stress level: ${latestStressLevel}` : 'No stress result selected. Your note will be saved as a standalone reflection.'}
                            </p>
                        </div>
                        <span className="text-xs text-slate-400 whitespace-nowrap">{feelingNote.length}/{MAX_NOTE_LENGTH}</span>
                    </div>

                    <textarea
                        value={feelingNote}
                        onChange={(event) => {
                            setFeelingNote(event.target.value.slice(0, MAX_NOTE_LENGTH));
                            setError('');
                            setMessage('');
                        }}
                        maxLength={MAX_NOTE_LENGTH}
                        rows={6}
                        className="w-full resize-none rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 outline-none transition-all focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                        placeholder="Example: I feel nervous because I have a presentation tomorrow."
                    />

                    {error && <p className="mt-3 text-sm font-medium text-red-500">{error}</p>}
                    {message && <p className="mt-3 text-sm font-medium text-green-600">{message}</p>}

                    <div className="mt-5 max-w-xs">
                        <button
                            type="button"
                            onClick={handleSave}
                            disabled={isSaving}
                            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-3 font-semibold text-white shadow-sm transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                        >
                            <Save size={18} />
                            {isSaving ? 'Saving...' : 'Save Feeling Note'}
                        </button>
                    </div>
                </div>

                <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
                    <h2 className="text-xl font-bold text-slate-900 mb-4">Recent Feeling Notes</h2>
                    {isLoading ? (
                        <p className="text-slate-400">Loading notes...</p>
                    ) : reflections.length === 0 ? (
                        <p className="text-slate-400">No feeling notes saved yet.</p>
                    ) : (
                        <div className="space-y-3">
                            {reflections.map((reflection) => (
                                <div key={reflection.id} className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-4">
                                    <div className="mb-2 flex flex-wrap items-center justify-between gap-3 text-sm">
                                        <div>
                                            <span className="font-semibold text-indigo-700">
                                                {reflection.stress_level ? `${reflection.stress_level} Stress` : 'Standalone Reflection'}
                                            </span>
                                            <span className="ml-3 text-slate-400">
                                                {new Date(reflection.created_at).toLocaleString()}
                                            </span>
                                        </div>
                                        <div className="flex items-center gap-2">
                                            {editingId !== reflection.id && (
                                                <button
                                                    type="button"
                                                    onClick={() => startEdit(reflection)}
                                                    className="inline-flex items-center gap-1 rounded-lg border border-indigo-100 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-600 transition-colors hover:bg-indigo-50"
                                                >
                                                    <Edit3 size={14} />
                                                    Edit
                                                </button>
                                            )}
                                            <button
                                                type="button"
                                                onClick={() => handleDelete(reflection.id)}
                                                disabled={deletingId === reflection.id || editingId === reflection.id}
                                                className="inline-flex items-center gap-1 rounded-lg border border-red-100 bg-white px-3 py-1.5 text-xs font-semibold text-red-500 transition-colors hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-60"
                                            >
                                                <Trash2 size={14} />
                                                {deletingId === reflection.id ? 'Deleting...' : 'Delete'}
                                            </button>
                                        </div>
                                    </div>
                                    {editingId === reflection.id ? (
                                        <div>
                                            <textarea
                                                value={editNote}
                                                onChange={(event) => {
                                                    setEditNote(event.target.value.slice(0, MAX_NOTE_LENGTH));
                                                    setError('');
                                                    setMessage('');
                                                }}
                                                maxLength={MAX_NOTE_LENGTH}
                                                rows={4}
                                                className="w-full resize-none rounded-xl border border-indigo-100 bg-white px-4 py-3 text-sm text-slate-700 outline-none transition-all focus:border-indigo-400 focus:ring-4 focus:ring-indigo-100"
                                            />
                                            <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                                                <span className="text-xs text-slate-400">{editNote.length}/{MAX_NOTE_LENGTH}</span>
                                                <div className="flex gap-2">
                                                    <button
                                                        type="button"
                                                        onClick={() => handleUpdate(reflection.id)}
                                                        disabled={isUpdating}
                                                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                                                    >
                                                        <Save size={14} />
                                                        {isUpdating ? 'Saving...' : 'Save'}
                                                    </button>
                                                    <button
                                                        type="button"
                                                        onClick={cancelEdit}
                                                        disabled={isUpdating}
                                                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                                                    >
                                                        <X size={14} />
                                                        Cancel
                                                    </button>
                                                </div>
                                            </div>
                                        </div>
                                    ) : (
                                        <p className="text-sm leading-relaxed text-slate-700">{reflection.feeling_note}</p>
                                    )}
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default FeelingJournalPage;
