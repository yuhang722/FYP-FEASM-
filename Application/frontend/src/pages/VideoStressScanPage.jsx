import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Webcam from 'react-webcam';
import { Camera, RefreshCw, Video } from 'lucide-react';
import { authFetch, getStoredUser } from '../api';

const FRAME_COUNT = 10;
const FRAME_INTERVAL_MS = 1000;
const LOW_CONFIDENCE_THRESHOLD = 0.5;
const MAX_LOW_CONFIDENCE_RETRIES = 3;
const stressCauseOptions = [
    'Study',
    'Assignment',
    'Exam',
    'Presentation',
    'Work',
    'Relationship',
    'Family',
    'Sleep Problem',
    'Health',
    'Financial Issue',
    'Social Pressure',
    'Unknown',
    'Other',
];

const getResultColors = (level) => {
    const normalizedLevel = String(level || '').toLowerCase();
    if (normalizedLevel.includes('high')) {
        return {
            color: 'text-red-500',
            bgColor: 'bg-red-50',
            borderColor: 'border-red-200',
        };
    }
    if (normalizedLevel.includes('medium') || normalizedLevel.includes('moderate')) {
        return {
            color: 'text-amber-500',
            bgColor: 'bg-amber-50',
            borderColor: 'border-amber-200',
        };
    }
    return {
        color: 'text-green-500',
        bgColor: 'bg-green-50',
        borderColor: 'border-green-200',
    };
};

const needsStressCause = (level) => {
    const normalizedLevel = String(level || '').toLowerCase();
    return normalizedLevel.includes('medium') || normalizedLevel.includes('moderate') || normalizedLevel.includes('high');
};

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const dataUrlToFile = async (dataUrl, index) => {
    const response = await fetch(dataUrl);
    const blob = await response.blob();
    return new File([blob], `video-frame-${index}.jpg`, { type: 'image/jpeg' });
};

const VideoStressScanPage = () => {
    const navigate = useNavigate();
    const webcamRef = useRef(null);
    const [isScanning, setIsScanning] = useState(false);
    const [capturedCount, setCapturedCount] = useState(0);
    const [result, setResult] = useState(null);
    const [error, setError] = useState('');
    const [selectedCause, setSelectedCause] = useState('');
    const [customCause, setCustomCause] = useState('');
    const [causeMessage, setCauseMessage] = useState('');
    const [causeError, setCauseError] = useState('');
    const [isSavingCause, setIsSavingCause] = useState(false);
    const [lowConfidenceAttempts, setLowConfidenceAttempts] = useState(0);

    const startScan = async () => {
        const user = getStoredUser();
        if (!user?.id || !user?.access_token) {
            navigate('/login');
            return;
        }

        setIsScanning(true);
        setCapturedCount(0);
        setResult(null);
        setError('');
        setSelectedCause('');
        setCustomCause('');
        setCauseMessage('');
        setCauseError('');

        try {
            const frames = [];
            for (let index = 0; index < FRAME_COUNT; index += 1) {
                const screenshot = webcamRef.current?.getScreenshot();
                if (screenshot) {
                    frames.push(await dataUrlToFile(screenshot, index));
                    setCapturedCount(frames.length);
                }
                if (index < FRAME_COUNT - 1) {
                    await delay(FRAME_INTERVAL_MS);
                }
            }

            if (frames.length === 0) {
                setError('No frames were captured. Please check your camera and try again.');
                return;
            }

            const formData = new FormData();
            frames.forEach((frame) => formData.append('frames', frame));

            const response = await authFetch('/analyze-video', {
                method: 'POST',
                body: formData,
            });
            const data = await response.json().catch(() => ({}));

            if (!response.ok) {
                setError(data.detail || 'Video scan failed. Please try again.');
                return;
            }

            const isLowConfidence = Number(data.confidence || 0) < LOW_CONFIDENCE_THRESHOLD;
            const nextLowConfidenceAttempts = isLowConfidence ? lowConfidenceAttempts + 1 : 0;

            setLowConfidenceAttempts(nextLowConfidenceAttempts);
            setResult({
                ...data,
                isLowConfidence,
                reachedRedoLimit: isLowConfidence && nextLowConfidenceAttempts >= MAX_LOW_CONFIDENCE_RETRIES,
                ...getResultColors(data.level),
            });
        } catch (err) {
            console.error('Video stress scan failed:', err);
            setError('Could not connect to server.');
        } finally {
            setIsScanning(false);
        }
    };

    const reset = () => {
        setCapturedCount(0);
        setResult(null);
        setError('');
        setSelectedCause('');
        setCustomCause('');
        setCauseMessage('');
        setCauseError('');
        setLowConfidenceAttempts(0);
    };

    const handleSaveStressCause = async () => {
        setCauseMessage('');
        setCauseError('');

        if (!selectedCause) {
            setCauseError('Please select a stress cause before saving.');
            return;
        }

        if (selectedCause === 'Other' && !customCause.trim()) {
            setCauseError('Please write your custom stress cause.');
            return;
        }

        setIsSavingCause(true);
        try {
            const response = await authFetch('/stress-causes', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    stress_result_id: result?.stress_result_id,
                    stress_level: result?.level || null,
                    stress_cause: selectedCause,
                    custom_cause: selectedCause === 'Other' ? customCause.trim() : null,
                }),
            });

            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                setCauseError(data.detail || 'Could not save the stress cause.');
                return;
            }

            setCauseMessage(data.message || 'Stress cause has been saved.');
        } catch (err) {
            console.error('Failed to save stress cause:', err);
            setCauseError('Could not connect to server.');
        } finally {
            setIsSavingCause(false);
        }
    };

    return (
        <div className="min-h-screen bg-slate-50 p-6 md:p-10">
            <div className="mx-auto max-w-4xl">
                <div className="mb-8">
                    <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700">
                        <Video size={18} />
                        Facial Stress Analysis
                    </div>
                    <h1 className="text-3xl font-bold text-slate-900">Analyze Stress</h1>
                    <p className="mt-2 max-w-2xl text-slate-500">
                        Capture a 10-second webcam sequence so the system can estimate stress from facial features over time.
                    </p>
                </div>

                <div className="rounded-2xl border border-slate-100 bg-white p-8 shadow-sm">
                    {!result ? (
                        <>
                            <div className="relative mb-8 aspect-video overflow-hidden rounded-xl bg-black">
                                <Webcam
                                    audio={false}
                                    ref={webcamRef}
                                    screenshotFormat="image/jpeg"
                                    className="h-full w-full object-cover"
                                    videoConstraints={{ facingMode: 'user' }}
                                />
                                {isScanning && (
                                    <div className="absolute inset-x-0 bottom-0 bg-black/60 px-5 py-4 text-white">
                                        <div className="mb-2 flex items-center justify-between text-sm font-semibold">
                                            <span>Capturing frames</span>
                                            <span>{capturedCount}/{FRAME_COUNT}</span>
                                        </div>
                                        <div className="h-2 overflow-hidden rounded-full bg-white/20">
                                            <div
                                                className="h-full rounded-full bg-indigo-400 transition-all duration-300"
                                                style={{ width: `${(capturedCount / FRAME_COUNT) * 100}%` }}
                                            />
                                        </div>
                                    </div>
                                )}
                            </div>

                            <div className="flex flex-col gap-3 sm:flex-row">
                                <button
                                    type="button"
                                    onClick={startScan}
                                    disabled={isScanning}
                                    className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-3 font-semibold text-white shadow-sm transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                                >
                                    <Camera size={20} />
                                    {isScanning ? 'Scanning...' : 'Start 10-Second Scan'}
                                </button>
                                <button
                                    type="button"
                                    onClick={reset}
                                    disabled={isScanning}
                                    className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                                >
                                    <RefreshCw size={18} />
                                    Reset
                                </button>
                            </div>

                            {error && <p className="mt-4 text-center text-sm font-medium text-red-500">{error}</p>}
                        </>
                    ) : (
                        <div className={`rounded-xl border ${result.bgColor} ${result.borderColor} p-8 text-center`}>
                            <h2 className={`mb-2 text-3xl font-bold ${result.isLowConfidence ? 'text-amber-600' : result.color}`}>
                                {result.isLowConfidence ? 'Redo Analysis Recommended' : `${result.level} Stress`}
                            </h2>
                            {!result.isLowConfidence && (
                                <div className="mb-4 text-5xl font-black text-slate-800">
                                    {result.score}<span className="text-xl font-medium text-slate-400">/100</span>
                                </div>
                            )}
                            <p className="mx-auto mb-6 max-w-md text-slate-700">
                                {result.isLowConfidence
                                    ? result.reachedRedoLimit
                                        ? 'The confidence stayed low after several attempts. Please improve lighting, face the camera clearly, and start a new scan session.'
                                        : 'The model confidence is low for this scan. Please redo the analysis with your face clearly visible and steady lighting.'
                                    : result.message}
                            </p>
                            {result.isLowConfidence && (
                                <p className="mx-auto mb-6 max-w-md rounded-lg border border-amber-200 bg-white/75 px-4 py-3 text-sm text-amber-700">
                                    This scan was not saved to your history. Redo attempts used: {lowConfidenceAttempts}/{MAX_LOW_CONFIDENCE_RETRIES}.
                                </p>
                            )}

                            {!result.isLowConfidence && needsStressCause(result.level) && (
                                <div className="mb-6 rounded-xl border border-slate-200 bg-white/90 p-5 text-left">
                                <h3 className="text-lg font-bold text-slate-900">What may be causing your stress?</h3>
                                <p className="mt-1 mb-4 text-sm text-slate-500">
                                    Choose the most likely reason so your stress record has more useful context.
                                </p>

                                <div className="flex flex-wrap gap-2">
                                    {stressCauseOptions.map((cause) => (
                                        <button
                                            key={cause}
                                            type="button"
                                            onClick={() => {
                                                setSelectedCause(cause);
                                                setCauseError('');
                                                setCauseMessage('');
                                            }}
                                            className={`rounded-full border px-4 py-2 text-sm font-semibold transition-colors ${selectedCause === cause
                                                ? 'border-indigo-500 bg-indigo-600 text-white'
                                                : 'border-slate-200 bg-white text-slate-600 hover:border-indigo-200 hover:bg-indigo-50'
                                            }`}
                                        >
                                            {cause}
                                        </button>
                                    ))}
                                </div>

                                {selectedCause === 'Other' && (
                                    <input
                                        value={customCause}
                                        onChange={(event) => {
                                            setCustomCause(event.target.value.slice(0, 80));
                                            setCauseError('');
                                            setCauseMessage('');
                                        }}
                                        maxLength={80}
                                        className="mt-4 w-full rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 outline-none transition-all focus:border-indigo-400 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                                        placeholder="Type your stress cause"
                                    />
                                )}

                                {causeError && <p className="mt-3 text-sm font-medium text-red-500">{causeError}</p>}
                                {causeMessage && <p className="mt-3 text-sm font-medium text-green-600">{causeMessage}</p>}

                                <button
                                    type="button"
                                    onClick={handleSaveStressCause}
                                    disabled={isSavingCause}
                                    className="mt-4 rounded-lg bg-indigo-600 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                                >
                                    {isSavingCause ? 'Saving...' : 'Save Stress Cause'}
                                </button>
                            </div>
                            )}
                            <div className="flex flex-col justify-center gap-3 sm:flex-row">
                                {!result.isLowConfidence && (
                                    <>
                                        <button
                                            type="button"
                                            onClick={() => navigate('/tools')}
                                            className="rounded-lg bg-indigo-600 px-5 py-3 font-semibold text-white transition-colors hover:bg-indigo-700"
                                        >
                                            Get Relief Tools
                                        </button>
                                        <button
                                            type="button"
                                            onClick={() => navigate('/feeling-journal', { state: { stressResultId: result.stress_result_id, stressLevel: result.level } })}
                                            className="rounded-lg border border-slate-200 bg-white px-5 py-3 font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                                        >
                                            Open Feeling Journal
                                        </button>
                                        <button
                                            type="button"
                                            onClick={() => navigate('/mini-game', { state: { stressLevel: result.level } })}
                                            className="rounded-lg border border-slate-200 bg-white px-5 py-3 font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                                        >
                                            Start Stress Reset Game
                                        </button>
                                    </>
                                )}
                                <button
                                    type="button"
                                    onClick={() => navigate('/history')}
                                    className="rounded-lg border border-slate-200 bg-white px-5 py-3 font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                                >
                                    View History
                                </button>
                                {result.isLowConfidence && !result.reachedRedoLimit ? (
                                    <button
                                        type="button"
                                        onClick={() => {
                                            setCapturedCount(0);
                                            setResult(null);
                                            setError('');
                                        }}
                                        className="rounded-lg bg-indigo-600 px-5 py-3 font-semibold text-white transition-colors hover:bg-indigo-700"
                                    >
                                        Redo Analysis
                                    </button>
                                ) : (
                                    <button
                                        type="button"
                                        onClick={reset}
                                        className={`${result.isLowConfidence ? 'bg-indigo-600 text-white hover:bg-indigo-700' : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'} rounded-lg px-5 py-3 font-semibold transition-colors`}
                                    >
                                        {result.isLowConfidence ? 'Start New Session' : 'Scan Again'}
                                    </button>
                                )}
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default VideoStressScanPage;
