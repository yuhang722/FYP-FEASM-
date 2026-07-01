import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { RotateCcw, Sparkles, Volume2, VolumeX, Waves } from 'lucide-react';
import { authFetch, getStoredUser } from '../api';

const TAP_INTERVAL_MS = 900;
const PROGRESS_STEP = 10;
const floatingObjects = [
    { id: 'shell', symbol: '◡', left: 16, top: 64, delay: 0 },
    { id: 'leaf', symbol: '◆', left: 36, top: 72, delay: 1.2 },
    { id: 'star', symbol: '✦', left: 64, top: 66, delay: 0.7 },
    { id: 'stone', symbol: '●', left: 79, top: 76, delay: 1.8 },
];

const normalizeStressLevel = (level) => {
    const value = String(level || '').toLowerCase();
    if (value.includes('very')) return 'Very High';
    if (value.includes('high')) return 'High';
    if (value.includes('medium') || value.includes('moderate')) return 'Moderate';
    if (value.includes('low')) return 'Low';
    return 'Moderate';
};

const oceanProfilesByLevel = {
    Low: {
        intensity: 26,
        skyClass: 'from-sky-200 via-cyan-100 to-teal-50',
        waterClass: 'from-teal-300/60 via-cyan-500/70 to-blue-600/80',
        stormOpacity: 0,
        label: 'gentle waves',
    },
    Moderate: {
        intensity: 54,
        skyClass: 'from-sky-400 via-cyan-200 to-blue-100',
        waterClass: 'from-cyan-400/70 via-blue-500/75 to-blue-700/85',
        stormOpacity: 0.12,
        label: 'rolling waves',
    },
    High: {
        intensity: 78,
        skyClass: 'from-slate-500 via-sky-500 to-cyan-200',
        waterClass: 'from-cyan-500/75 via-blue-700/85 to-slate-800/90',
        stormOpacity: 0.28,
        label: 'rough waves',
    },
    'Very High': {
        intensity: 96,
        skyClass: 'from-slate-800 via-slate-600 to-sky-300',
        waterClass: 'from-blue-700/80 via-slate-800/90 to-slate-950/95',
        stormOpacity: 0.45,
        label: 'stormy waves',
    },
};

const WaveLayer = ({ className, duration, height, travel, scale, opacity }) => (
    <div
        className={`ocean-wave ${className}`}
        style={{
            '--wave-duration': `${duration}s`,
            '--wave-height': `${height}px`,
            '--wave-travel': `${travel}px`,
            '--wave-scale': scale,
            opacity,
        }}
        aria-hidden="true"
    >
        <svg className="ocean-wave-svg" viewBox="0 0 2880 320" preserveAspectRatio="none">
            <path
                className="ocean-wave-fill"
                d="M0,168 C120,120 230,112 360,158 C490,204 610,214 760,164 C910,114 1030,100 1180,148 C1330,196 1430,218 1580,170 C1730,122 1870,102 2020,152 C2170,202 2300,214 2440,166 C2580,118 2700,110 2880,154 L2880,320 L0,320 Z"
            />
            <path
                className="ocean-wave-foam"
                d="M0,168 C120,120 230,112 360,158 C490,204 610,214 760,164 C910,114 1030,100 1180,148 C1330,196 1430,218 1580,170 C1730,122 1870,102 2020,152 C2170,202 2300,214 2440,166 C2580,118 2700,110 2880,154"
            />
            <path
                className="ocean-wave-highlight"
                d="M120,186 C250,154 370,158 510,188 M850,182 C1010,138 1140,144 1290,178 M1640,184 C1780,148 1940,146 2080,180 M2350,184 C2490,150 2620,148 2760,176"
            />
        </svg>
    </div>
);

const MiniGamePage = () => {
    const location = useLocation();
    const [progress, setProgress] = useState(0);
    const [started, setStarted] = useState(false);
    const [completed, setCompleted] = useState(false);
    const [lastTapTime, setLastTapTime] = useState(null);
    const [message, setMessage] = useState('Start when you are ready, then tap slowly with the waves.');
    const [latestStressLevel, setLatestStressLevel] = useState('Moderate');
    const [tapEffects, setTapEffects] = useState([]);
    const [soundEnabled, setSoundEnabled] = useState(true);
    const audioContextRef = useRef(null);
    const ambientNodesRef = useRef(null);
    const chimeIntervalRef = useRef(null);

    useEffect(() => {
        if (location.state?.stressLevel) {
            setLatestStressLevel(normalizeStressLevel(location.state.stressLevel));
            return;
        }

        const fetchLatestStressLevel = async () => {
            try {
                const user = getStoredUser();
                if (!user?.id) return;

                const response = await authFetch(`/history/${user.id}`);
                if (!response.ok) return;

                const history = await response.json();
                if (!Array.isArray(history) || history.length === 0) return;

                const latestResult = history[history.length - 1];
                setLatestStressLevel(normalizeStressLevel(latestResult.level || latestResult.stress_level));
            } catch (error) {
                console.error('Unable to load latest stress level for mini game:', error);
            }
        };

        fetchLatestStressLevel();
    }, [location.state]);

    useEffect(() => {
        if (!soundEnabled && ambientNodesRef.current) {
            ambientNodesRef.current.stop();
            ambientNodesRef.current = null;
        }

        return () => {
            if (ambientNodesRef.current) {
                ambientNodesRef.current.stop();
                ambientNodesRef.current = null;
            }
            if (chimeIntervalRef.current) {
                window.clearInterval(chimeIntervalRef.current);
                chimeIntervalRef.current = null;
            }
        };
    }, [soundEnabled]);

    const oceanState = useMemo(() => {
        const profile = oceanProfilesByLevel[latestStressLevel] || oceanProfilesByLevel.Moderate;
        const calmRatio = progress / 100;
        const intensity = Math.max(0, profile.intensity * (1 - calmRatio));
        const waveDuration = 3.1 + calmRatio * 6 + (100 - profile.intensity) / 42;
        const waveHeight = 12 + intensity * 0.74;
        const waveTravel = 22 + intensity * 0.95;
        const waveScale = 1 + intensity / 170;
        const stormOpacity = profile.stormOpacity * (1 - calmRatio);
        const cloudOpacity = Math.min(0.82, (profile.stormOpacity + 0.18) * (1 - calmRatio));
        const rainOpacity = latestStressLevel === 'High' || latestStressLevel === 'Very High'
            ? Math.max(0, (1 - calmRatio) * 0.34)
            : 0;
        const sunsetOpacity = Math.max(0, (calmRatio - 0.38) / 0.62);
        const skyClass = progress >= 92
            ? 'from-rose-100 via-sky-100 to-teal-50'
            : progress > 58
                ? 'from-amber-100 via-cyan-100 to-teal-50'
                : profile.skyClass;
        const waterClass = progress >= 92
            ? 'from-teal-200/55 via-cyan-400/65 to-blue-500/70'
            : profile.waterClass;
        const surfaceClass = progress >= 100 ? 'ocean-smooth' : progress > 62 ? 'ocean-settling' : 'ocean-rough';

        return {
            calmRatio,
            cloudOpacity,
            intensity,
            label: profile.label,
            rainOpacity,
            stormOpacity,
            sunsetOpacity,
            skyClass,
            surfaceClass,
            waterClass,
            waveDuration,
            waveHeight,
            waveScale,
            waveTravel,
        };
    }, [latestStressLevel, progress]);

    const playTone = (type) => {
        if (!soundEnabled) return;

        try {
            const audioContext = getAudioContext();
            if (!audioContext) return;
            const oscillator = audioContext.createOscillator();
            const gain = audioContext.createGain();
            const now = audioContext.currentTime;
            const tones = {
                calm: { frequency: 523.25, endFrequency: 659.25, volume: 0.035, length: 0.22 },
                rushed: { frequency: 220, endFrequency: 185, volume: 0.025, length: 0.12 },
                complete: { frequency: 392, endFrequency: 783.99, volume: 0.04, length: 0.55 },
            };
            const tone = tones[type] || tones.calm;

            oscillator.type = 'sine';
            oscillator.frequency.setValueAtTime(tone.frequency, now);
            oscillator.frequency.exponentialRampToValueAtTime(tone.endFrequency, now + tone.length);
            gain.gain.setValueAtTime(0, now);
            gain.gain.linearRampToValueAtTime(tone.volume, now + 0.025);
            gain.gain.exponentialRampToValueAtTime(0.001, now + tone.length);
            oscillator.connect(gain);
            gain.connect(audioContext.destination);
            oscillator.start(now);
            oscillator.stop(now + tone.length + 0.04);
        } catch (error) {
            console.error('Mini game sound failed:', error);
        }
    };

    const stopAmbientSound = () => {
        if (ambientNodesRef.current) {
            ambientNodesRef.current.stop();
            ambientNodesRef.current = null;
        }
        if (chimeIntervalRef.current) {
            window.clearInterval(chimeIntervalRef.current);
            chimeIntervalRef.current = null;
        }
    };

    const getAudioContext = () => {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return null;
        const audioContext = audioContextRef.current || new AudioContext();
        audioContextRef.current = audioContext;
        if (audioContext.state === 'suspended') {
            audioContext.resume();
        }
        return audioContext;
    };

    const playChime = (force = false) => {
        if (!soundEnabled && !force) return;

        try {
            const audioContext = getAudioContext();
            if (!audioContext) return;
            const now = audioContext.currentTime;
            const notes = [329.63, 392.0, 440.0, 493.88, 523.25];
            const frequency = notes[Math.floor(Math.random() * notes.length)];
            const oscillator = audioContext.createOscillator();
            const gain = audioContext.createGain();

            oscillator.type = 'sine';
            oscillator.frequency.setValueAtTime(frequency, now);
            gain.gain.setValueAtTime(0, now);
            gain.gain.linearRampToValueAtTime(0.018, now + 0.08);
            gain.gain.exponentialRampToValueAtTime(0.001, now + 1.4);
            oscillator.connect(gain);
            gain.connect(audioContext.destination);
            oscillator.start(now);
            oscillator.stop(now + 1.45);
        } catch (error) {
            console.error('Mini game chime failed:', error);
        }
    };

    const startAmbientSound = (force = false) => {
        if ((!soundEnabled && !force) || ambientNodesRef.current) return;

        try {
            const audioContext = getAudioContext();
            if (!audioContext) return;
            const now = audioContext.currentTime;
            const masterGain = audioContext.createGain();
            const padFrequencies = [130.81, 196.0, 261.63];
            const oscillators = padFrequencies.map((frequency) => {
                const oscillator = audioContext.createOscillator();
                const gain = audioContext.createGain();
                oscillator.type = 'sine';
                oscillator.frequency.setValueAtTime(frequency, now);
                gain.gain.setValueAtTime(0.34, now);
                oscillator.connect(gain);
                gain.connect(masterGain);
                oscillator.start(now);
                return oscillator;
            });

            masterGain.gain.setValueAtTime(0, now);
            masterGain.gain.linearRampToValueAtTime(0.012, now + 1.4);
            masterGain.connect(audioContext.destination);

            if (!chimeIntervalRef.current) {
                chimeIntervalRef.current = window.setInterval(() => playChime(true), 4200);
            }

            ambientNodesRef.current = {
                stop: () => {
                    const stopTime = audioContext.currentTime + 0.35;
                    try {
                        masterGain.gain.cancelScheduledValues(audioContext.currentTime);
                        masterGain.gain.setValueAtTime(masterGain.gain.value, audioContext.currentTime);
                        masterGain.gain.linearRampToValueAtTime(0.0001, stopTime);
                        oscillators.forEach((oscillator) => oscillator.stop(stopTime + 0.05));
                        if (chimeIntervalRef.current) {
                            window.clearInterval(chimeIntervalRef.current);
                            chimeIntervalRef.current = null;
                        }
                    } catch (error) {
                        console.error('Mini game ambient sound cleanup failed:', error);
                    }
                },
            };
        } catch (error) {
            console.error('Mini game ambient sound failed:', error);
        }
    };

    const handleStart = () => {
        startAmbientSound();
        setStarted(true);
        setCompleted(false);
        setProgress(0);
        setTapEffects([]);
        setLastTapTime(null);
        setMessage('Tap slowly. Leave a calm pause between each tap.');
    };

    const handleReset = () => {
        setStarted(false);
        setCompleted(false);
        setProgress(0);
        setTapEffects([]);
        setLastTapTime(null);
        setMessage('Start when you are ready, then tap slowly with the waves.');
    };

    const handleSoundToggle = () => {
        setSoundEnabled((current) => {
            const nextValue = !current;
            if (nextValue && (started || completed)) {
                window.setTimeout(() => startAmbientSound(true), 0);
            }
            return nextValue;
        });
    };

    const addTapEffect = (event, isCalmTap) => {
        const bounds = event.currentTarget.getBoundingClientRect();
        const x = event.clientX - bounds.left;
        const y = event.clientY - bounds.top;
        const effectId = `${Date.now()}-${Math.random()}`;

        setTapEffects((currentEffects) => [
            ...currentEffects.slice(-8),
            {
                id: effectId,
                x,
                y,
                calm: isCalmTap,
            },
        ]);

        window.setTimeout(() => {
            setTapEffects((currentEffects) => currentEffects.filter((effect) => effect.id !== effectId));
        }, 1600);
    };

    const handleOceanTap = (event) => {
        if (!started || completed) return;
        startAmbientSound();

        const now = Date.now();
        if (lastTapTime && now - lastTapTime < TAP_INTERVAL_MS) {
            setLastTapTime(now);
            addTapEffect(event, false);
            playTone('rushed');
            setMessage('Try slowing down your taps.');
            return;
        }

        setLastTapTime(now);
        addTapEffect(event, true);
        playTone('calm');
        setProgress((currentProgress) => {
            const nextProgress = Math.min(100, currentProgress + PROGRESS_STEP);
            if (nextProgress >= 100) {
                setCompleted(true);
                setStarted(false);
                playTone('complete');
                stopAmbientSound();
                setMessage('The ocean is calm now. You completed your stress reset session.');
            } else {
                setMessage('Good pace. Keep tapping slowly.');
            }
            return nextProgress;
        });
    };

    return (
        <div className="min-h-screen bg-slate-50 p-6 md:p-10">
            <div className="mx-auto max-w-5xl">
                <div className="mb-8">
                    <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-cyan-50 px-4 py-2 text-sm font-semibold text-cyan-700">
                        <Waves size={18} />
                        Stress Reset Mini Game
                    </div>
                    <h1 className="text-3xl font-bold text-slate-900">Calm the Ocean</h1>
                    <p className="mt-2 max-w-2xl text-slate-500">
                        Start the session, then tap the ocean slowly. Calm taps settle the waves; rushed taps do not.
                    </p>
                </div>

                <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
                    <button
                        type="button"
                        onClick={handleOceanTap}
                        className={`relative min-h-[420px] overflow-hidden rounded-2xl border border-cyan-100 bg-gradient-to-b ${oceanState.skyClass} ${oceanState.surfaceClass} text-left shadow-sm transition-colors duration-700 focus:outline-none focus:ring-4 focus:ring-cyan-100`}
                        aria-label="Tap the ocean slowly to increase calm progress"
                    >
                        <div className="ocean-sunset-glow" style={{ opacity: oceanState.sunsetOpacity }} />
                        <div className="absolute left-8 top-8 h-16 w-16 rounded-full bg-yellow-100/90 shadow-[0_0_55px_rgba(254,240,138,0.75)] transition-opacity duration-700" style={{ opacity: 0.25 + oceanState.calmRatio * 0.75 }} />
                        <div className="ocean-cloud ocean-cloud-one" style={{ opacity: oceanState.cloudOpacity }} />
                        <div className="ocean-cloud ocean-cloud-two" style={{ opacity: oceanState.cloudOpacity * 0.75 }} />
                        <div className="ocean-rain" style={{ opacity: oceanState.rainOpacity }} />
                        <div className="ocean-light-ray ocean-light-ray-left" style={{ opacity: oceanState.calmRatio * 0.42 }} />
                        <div className="ocean-light-ray ocean-light-ray-right" style={{ opacity: oceanState.calmRatio * 0.34 }} />
                        <div className="ocean-storm-overlay" style={{ opacity: oceanState.stormOpacity }} />
                        <div className={`absolute inset-x-0 bottom-0 h-[58%] bg-gradient-to-b ${oceanState.waterClass} transition-colors duration-700`} />
                        {floatingObjects.map((item) => (
                            <span
                                key={item.id}
                                className="ocean-floating-object"
                                style={{
                                    left: `${item.left + oceanState.calmRatio * (50 - item.left) * 0.42}%`,
                                    top: `${item.top + oceanState.calmRatio * 7}%`,
                                    opacity: 0.46 + oceanState.calmRatio * 0.42,
                                    animationDelay: `${item.delay}s`,
                                    '--float-drift': `${12 - oceanState.intensity * 0.045}px`,
                                }}
                                aria-hidden="true"
                            >
                                {item.symbol}
                            </span>
                        ))}
                        <WaveLayer
                            className="ocean-wave-far"
                            duration={oceanState.waveDuration + 2.3}
                            height={oceanState.waveHeight * 0.62}
                            travel={oceanState.waveTravel * 0.5}
                            scale={1 + (oceanState.waveScale - 1) * 0.5}
                            opacity={0.42 + oceanState.calmRatio * 0.12}
                        />
                        <WaveLayer
                            className="ocean-wave-mid"
                            duration={oceanState.waveDuration + 1}
                            height={oceanState.waveHeight * 0.84}
                            travel={oceanState.waveTravel * 0.72}
                            scale={1 + (oceanState.waveScale - 1) * 0.78}
                            opacity={0.58 + oceanState.calmRatio * 0.14}
                        />
                        <WaveLayer
                            className="ocean-wave-near"
                            duration={oceanState.waveDuration}
                            height={oceanState.waveHeight}
                            travel={oceanState.waveTravel}
                            scale={oceanState.waveScale}
                            opacity={0.84}
                        />
                        {tapEffects.map((effect) => (
                            <span
                                key={effect.id}
                                className={effect.calm ? 'ocean-tap-effect calm-tap-effect' : 'ocean-tap-effect rushed-tap-effect'}
                                style={{ left: effect.x, top: effect.y }}
                                aria-hidden="true"
                            >
                                <span className="ocean-ripple ocean-ripple-one" />
                                <span className="ocean-ripple ocean-ripple-two" />
                                <span className="ocean-bubble ocean-bubble-one" />
                                <span className="ocean-bubble ocean-bubble-two" />
                                <span className="ocean-bubble ocean-bubble-three" />
                                <span className="ocean-splash ocean-splash-one" />
                                <span className="ocean-splash ocean-splash-two" />
                                <span className="ocean-splash ocean-splash-three" />
                            </span>
                        ))}
                        {completed && (
                            <div className="ocean-complete-scene" aria-hidden="true">
                                <span className="ocean-horizon-light" />
                                <span className="ocean-message-bottle" />
                                <span className="ocean-final-star ocean-final-star-one">✦</span>
                                <span className="ocean-final-star ocean-final-star-two">✦</span>
                                <span className="ocean-final-star ocean-final-star-three">✦</span>
                            </div>
                        )}
                    </button>

                    <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
                        <div className="mb-6 flex items-center justify-between">
                            <div>
                                <h2 className="text-lg font-bold text-slate-900">Calm Progress</h2>
                                <p className="text-sm text-slate-500">{progress}% complete</p>
                            </div>
                            <Sparkles className="text-cyan-500" size={24} />
                        </div>

                        <div className="mb-6 h-4 overflow-hidden rounded-full bg-slate-100">
                            <div
                                className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-teal-400 transition-all duration-500"
                                style={{ width: `${progress}%` }}
                            />
                        </div>

                        <div className={`mb-6 rounded-xl border p-4 text-sm font-medium ${message.includes('slowing') ? 'border-amber-200 bg-amber-50 text-amber-700' : completed ? 'border-teal-200 bg-teal-50 text-teal-700' : 'border-cyan-100 bg-cyan-50 text-cyan-700'}`}>
                            {message}
                        </div>

                        <div className="grid grid-cols-2 gap-3">
                            <button
                                type="button"
                                onClick={handleStart}
                                disabled={started}
                                className="rounded-lg bg-cyan-600 px-4 py-3 font-semibold text-white shadow-sm transition-colors hover:bg-cyan-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                            >
                                Start
                            </button>
                            <button
                                type="button"
                                onClick={handleReset}
                                className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                            >
                                <RotateCcw size={18} />
                                Reset
                            </button>
                        </div>

                        <button
                            type="button"
                            onClick={handleSoundToggle}
                            className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-lg border border-cyan-100 bg-cyan-50 px-4 py-3 text-sm font-semibold text-cyan-700 transition-colors hover:bg-cyan-100"
                        >
                            {soundEnabled ? <Volume2 size={18} /> : <VolumeX size={18} />}
                            {soundEnabled ? 'Sound On' : 'Sound Off'}
                        </button>

                    </div>
                </div>
            </div>
        </div>
    );
};

export default MiniGamePage;
