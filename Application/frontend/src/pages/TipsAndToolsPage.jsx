import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Wind, Music, Phone, Play, Pause } from 'lucide-react';
import { authFetch, getStoredUser } from '../api';

const ToolCard = ({ title, description, icon: Icon, onClick, color, active, listening, breathingMode }) => (
    <div
        onClick={onClick}
        className={`relative p-6 rounded-2xl border cursor-pointer transition-all duration-500 ${breathingMode
            ? active
                ? 'bg-white/90 shadow-lg border-emerald-200 ring-2 ring-emerald-100 backdrop-blur'
                : 'bg-white/45 border-white/70 text-slate-600 shadow-sm backdrop-blur hover:bg-white/65 hover:-translate-y-1'
            : listening
            ? active
                ? 'bg-white/85 shadow-lg border-cyan-200 ring-2 ring-cyan-100 backdrop-blur'
                : 'bg-white/55 border-white/70 text-slate-600 shadow-sm backdrop-blur hover:bg-white/75 hover:-translate-y-1'
            : active
                ? 'bg-white shadow-md border-indigo-200 ring-2 ring-indigo-100'
                : 'bg-white border-slate-100 hover:shadow-lg hover:-translate-y-1'
        }`}
    >
        <div className={`w-12 h-12 rounded-xl flex items-center justify-center mb-4 ${breathingMode ? 'bg-gradient-to-br from-emerald-500 to-sky-500' : listening ? 'bg-gradient-to-br from-cyan-500 to-violet-500' : color} text-white shadow-sm`}>
            <Icon size={24} />
        </div>
        <h3 className={`text-xl font-bold mb-2 ${listening || breathingMode ? 'text-slate-900' : 'text-slate-800'}`}>{title}</h3>
        <p className={`text-sm leading-relaxed ${listening || breathingMode ? 'text-slate-600' : 'text-slate-500'}`}>{description}</p>
    </div>
);

const BreathingExercise = ({ patterns, listening, breathingMode, onActiveChange }) => {
    const defaultPattern = {
        name: '4-7-8',
        inhale: 4,
        hold1: 7,
        exhale: 8,
        hold2: 0,
        description: 'A guided breathing exercise helps you slow your breathing rhythm, relax your body, and bring your attention back to the present moment.',
    };
    const [phase, setPhase] = useState('Ready');
    const [active, setActive] = useState(false);
    const [selectedPattern, setSelectedPattern] = useState(patterns[0] || defaultPattern);
    const timerRef = React.useRef(null);

    // Update selected pattern if patterns change/load
    React.useEffect(() => {
        if (patterns.length > 0 && (!selectedPattern.id || !patterns.some((pattern) => pattern.id === selectedPattern.id))) {
            setSelectedPattern(patterns[0]);
        }
    }, [patterns]);

    const stopBreathing = () => {
        clearInterval(timerRef.current);
        clearTimeout(timerRef.current);
        setActive(false);
        onActiveChange(false);
        setPhase("Ready");
    };

    const startBreathing = () => {
        setActive(true);
        onActiveChange(true);
        setPhase("Inhale...");

        const runCycle = () => {
            const { inhale, hold1, exhale, hold2 } = selectedPattern;

            setPhase(`Inhale (${inhale}s)`);
            timerRef.current = setTimeout(() => {
                if (hold1 > 0) {
                    setPhase(`Hold (${hold1}s)`);
                    timerRef.current = setTimeout(() => {
                        setPhase(`Exhale (${exhale}s)`);
                        timerRef.current = setTimeout(() => {
                            if (hold2 > 0) {
                                setPhase(`Hold (${hold2}s)`);
                                timerRef.current = setTimeout(runCycle, hold2 * 1000);
                            } else {
                                runCycle(); // Loop immediately
                            }
                        }, exhale * 1000);
                    }, hold1 * 1000);
                } else {
                    // Skip hold1
                    setPhase(`Exhale (${exhale}s)`);
                    timerRef.current = setTimeout(() => {
                        if (hold2 > 0) {
                            setPhase(`Hold (${hold2}s)`);
                            timerRef.current = setTimeout(runCycle, hold2 * 1000);
                        } else {
                            runCycle(); // Loop immediately
                        }
                    }, exhale * 1000);
                }
            }, inhale * 1000);
        };
        runCycle();
    };

    // Cleanup on unmount
    React.useEffect(() => {
        return () => stopBreathing();
    }, []);

    return (
        <div className={`rounded-2xl p-8 text-center mt-6 animate-fade-in relative transition-all duration-500 ${breathingMode ? 'border border-white/80 bg-white/70 shadow-xl backdrop-blur' : listening ? 'border border-white/75 bg-white/60 shadow-lg backdrop-blur' : 'bg-indigo-50 border border-indigo-100'}`}>
            <h3 className={`text-2xl font-bold mb-3 ${breathingMode ? 'text-emerald-950' : listening ? 'text-slate-900' : 'text-indigo-900'}`}>{selectedPattern.name} Breathing</h3>
            <div className={`mx-auto mb-6 max-w-2xl rounded-xl px-4 py-3 text-sm leading-relaxed ${breathingMode
                ? 'border border-emerald-100 bg-white/75 text-emerald-900'
                : listening
                    ? 'border border-cyan-100 bg-white/70 text-slate-700'
                    : 'border border-indigo-100 bg-white/70 text-indigo-900'
            }`}>
                <p>{selectedPattern.description || defaultPattern.description}</p>
            </div>

            {/* Mode Switcher */}
            {!active && (
                <div className="flex justify-center flex-wrap gap-2 mb-8">
                    {patterns.map((pat, i) => (
                        <button
                            key={i}
                            onClick={() => setSelectedPattern(pat)}
                            className={`px-4 py-1.5 rounded-full text-sm font-medium transition-colors ${selectedPattern.name === pat.name
                                ? breathingMode ? 'bg-emerald-600 text-white' : listening ? 'bg-cyan-600 text-white' : 'bg-indigo-600 text-white'
                                : breathingMode ? 'bg-white/80 text-emerald-700 border border-emerald-100' : listening ? 'bg-white/70 text-cyan-700 border border-white/80' : 'bg-white text-indigo-600 border border-indigo-100'
                            }`}
                        >
                            {pat.name}
                        </button>
                    ))}
                </div>
            )}

            <div className={`w-56 h-56 mx-auto rounded-full border-8 flex items-center justify-center mb-8 relative transition-all duration-[4000ms] ${breathingMode ? 'breathing-focus-ring border-emerald-100 shadow-xl shadow-emerald-100/70' : listening ? 'border-cyan-100 shadow-lg shadow-cyan-100/60' : 'border-indigo-200'} ${phase.includes('Inhale') ? breathingMode ? 'scale-110 bg-emerald-50' : listening ? 'scale-110 bg-cyan-50' : 'scale-110 bg-indigo-100' : phase.includes('Exhale') ? 'scale-90 bg-white' : 'bg-white'}`}>
                <span className={`text-2xl font-black ${breathingMode ? 'text-emerald-700' : listening ? 'text-cyan-700' : 'text-indigo-600'}`}>{phase}</span>
            </div>

            {active ? (
                <button onClick={stopBreathing} className="bg-red-50 text-red-600 border border-red-200 px-8 py-3 rounded-full font-bold hover:bg-red-100 transition-colors">
                    Stop Exercise
                </button>
            ) : (
                <button onClick={startBreathing} className={`${breathingMode ? 'bg-emerald-600 hover:shadow-emerald-500/30' : listening ? 'bg-cyan-600 hover:shadow-cyan-500/30' : 'bg-indigo-600 hover:shadow-indigo-500/30'} text-white px-8 py-3 rounded-full font-bold shadow-lg transition-transform hover:scale-105 active:scale-95`}>
                    Start Exercise
                </button>
            )}
        </div>
    );
};

const TipsAndToolsPage = () => {
    const navigate = useNavigate();
    const [activeTab, setActiveTab] = useState('breathing');
    const [tips, setTips] = useState([]);
    const [resources, setResources] = useState({ public: [], personal: null });
    const [sounds, setSounds] = useState([]);
    const [breathingPatterns, setBreathingPatterns] = useState([]);
    const [currentAudio, setCurrentAudio] = useState(null);
    const [playingTrack, setPlayingTrack] = useState(null);
    const [isBreathingMode, setIsBreathingMode] = useState(false);

    // Fetch Tips & Resources & Sounds & Breathing
    React.useEffect(() => {
        const fetchData = async () => {
            try {
                const user = getStoredUser();
                if (!user || !user.id) return;

                const tipRes = await authFetch(`/tips/recommended/${user.id}`);
                const resRes = await authFetch(`/resources/${user.id}`);
                const soundRes = await authFetch('/sounds');
                const breathingRes = await authFetch('/breathing');

                if (tipRes.ok) {
                    const data = await tipRes.json();
                    setTips(data.tips || []);
                }
                if (resRes.ok) {
                    const data = await resRes.json();
                    setResources(data);
                }
                if (soundRes.ok) {
                    const data = await soundRes.json();
                    setSounds(data);
                }
                if (breathingRes.ok) {
                    const data = await breathingRes.json();
                    if (data.length > 0) {
                        setBreathingPatterns(data);
                    } else {
                        setBreathingPatterns([
                            {
                                name: '4-7-8 Relax',
                                inhale: 4,
                                hold1: 7,
                                exhale: 8,
                                hold2: 0,
                                description: 'Inhale, hold, and exhale slowly to help your body settle after stress.',
                            },
                            {
                                name: 'Box Focus',
                                inhale: 4,
                                hold1: 4,
                                exhale: 4,
                                hold2: 4,
                                description: 'Use equal breathing intervals to steady your attention and regain focus.',
                            }
                        ]);
                    }
                }
            } catch (err) {
                console.error("Failed to fetch content", err);
            }
        };
        fetchData();
    }, []);

    React.useEffect(() => {
        return () => {
            if (currentAudio) {
                currentAudio.pause();
            }
        };
    }, [currentAudio]);

    const playAudio = (track) => {
        if (currentAudio) {
            currentAudio.pause();
        }
        const audio = new Audio(track.url);
        audio.addEventListener('ended', () => {
            setCurrentAudio(null);
            setPlayingTrack(null);
        });
        audio.play().then(() => {
            setPlayingTrack(track);
        }).catch((error) => {
            console.error('Failed to play audio:', error);
            setCurrentAudio(null);
            setPlayingTrack(null);
        });
        setCurrentAudio(audio);
    };

    const stopAudio = () => {
        if (currentAudio) {
            currentAudio.pause();
            setCurrentAudio(null);
            setPlayingTrack(null);
        }
    };

    const handleBreathingActiveChange = (isActive) => {
        if (isActive) {
            stopAudio();
        }
        setIsBreathingMode(isActive);
    };

    const changeSection = (section) => {
        if (section !== 'sounds') {
            stopAudio();
        }
        setActiveTab(section);
    };

    const isListening = Boolean(playingTrack);
    const isCalmMode = isListening || isBreathingMode;
    const pageModeClass = isBreathingMode ? 'bg-breathing-focus' : isListening ? 'bg-calm-listening' : 'bg-slate-50';
    const panelClass = isBreathingMode
        ? 'border border-white/80 bg-white/65 shadow-xl backdrop-blur'
        : isListening
        ? 'border border-white/75 bg-white/60 shadow-lg backdrop-blur'
        : 'border border-slate-100 bg-white shadow-sm';

    return (
        <div className={`relative min-h-screen overflow-hidden p-6 transition-colors duration-700 md:p-10 ${pageModeClass}`}>
            {isListening && <div className="calm-listening-texture" />}
            {isListening && <div className="calm-listening-wash" />}
            {isBreathingMode && <div className="breathing-focus-texture" />}
            {isBreathingMode && <div className="breathing-focus-wash" />}
            <div className="relative z-10 max-w-4xl mx-auto">


                <div className={`mb-10 rounded-3xl transition-all duration-500 ${isCalmMode ? 'border border-white/70 bg-white/45 p-6 shadow-lg backdrop-blur' : ''}`}>
                    <h1 className={`text-3xl font-bold transition-colors duration-500 ${isCalmMode ? 'text-slate-950' : 'text-slate-900'}`}>Self-Care Tools</h1>
                    <p className={`mt-2 transition-colors duration-500 ${isCalmMode ? 'text-slate-600' : 'text-slate-500'}`}>Curated resources based on your recent stress levels.</p>
                    {isBreathingMode && (
                        <div className="mt-5 rounded-2xl border border-emerald-100 bg-white/80 p-4 shadow-sm backdrop-blur">
                            <p className="text-xs font-semibold uppercase text-emerald-500">Breathing Session</p>
                            <p className="font-bold text-slate-800">Follow the circle and breathe slowly.</p>
                        </div>
                    )}
                    {isListening && !isBreathingMode && (
                        <div className="mt-5 flex flex-col gap-3 rounded-2xl border border-cyan-100 bg-white/80 p-4 shadow-sm backdrop-blur sm:flex-row sm:items-center sm:justify-between">
                            <div>
                                <p className="text-xs font-semibold uppercase text-violet-500">Now Playing</p>
                                <p className="font-bold text-slate-800">{playingTrack.name}</p>
                            </div>
                            <div className="flex items-center gap-1" aria-hidden="true">
                                {[0, 1, 2, 3, 4].map((bar) => (
                                    <span
                                        key={bar}
                                        className="calm-equalizer-bar"
                                        style={{ animationDelay: `${bar * 0.14}s` }}
                                    />
                                ))}
                            </div>
                        </div>
                    )}
                </div>

                {/* Recommended Tips Section */}
                {tips.length > 0 && (
                    <div className={`mb-10 rounded-3xl transition-all duration-500 ${isCalmMode ? 'border border-white/60 bg-white/35 p-5 backdrop-blur' : ''} ${isBreathingMode ? 'opacity-80' : ''}`}>
                        <h2 className={`text-xl font-bold mb-4 ${isCalmMode ? 'text-slate-900' : 'text-slate-800'}`}>Recommended for You</h2>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {tips.map((tip, i) => (
                                <div key={i} className={`p-5 rounded-xl border shadow-sm border-l-4 transition-all duration-500 ${isBreathingMode ? 'bg-white/60 border-white/70 border-l-emerald-400 backdrop-blur' : isListening ? 'bg-white/70 border-white/70 border-l-cyan-400 backdrop-blur' : 'bg-white border-slate-100 border-l-indigo-500'}`}>
                                    <h4 className="font-bold text-slate-900">{tip.title}</h4>
                                    <p className="text-slate-600 text-sm mt-1">{tip.content}</p>
                                    <span className={`text-xs px-2 py-1 rounded mt-3 inline-block ${isBreathingMode ? 'bg-emerald-50 text-emerald-700' : isListening ? 'bg-cyan-50 text-cyan-700' : 'bg-slate-100 text-slate-500'}`}>{tip.level} Intensity</span>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-10">
                    <ToolCard title="Breathing" description="Guided exercises." icon={Wind} color="bg-sky-500" active={activeTab === 'breathing'} listening={isListening} breathingMode={isBreathingMode} onClick={() => changeSection('breathing')} />
                    <ToolCard title="Calming Sounds" description="Rain, white noise." icon={Music} color="bg-violet-500" active={activeTab === 'sounds'} listening={isListening} breathingMode={isBreathingMode} onClick={() => changeSection('sounds')} />
                    <ToolCard title="Support" description="Emergency contacts." icon={Phone} color="bg-rose-500" active={activeTab === 'support'} listening={isListening} breathingMode={isBreathingMode} onClick={() => changeSection('support')} />
                </div>

                {/* Dynamic Content Area */}
                <div className="min-h-[300px]">
                    {activeTab === 'breathing' && <BreathingExercise patterns={breathingPatterns} listening={isListening} breathingMode={isBreathingMode} onActiveChange={handleBreathingActiveChange} />}

                    {activeTab === 'sounds' && (
                        <div className={`rounded-2xl p-6 animate-fade-in transition-all duration-500 ${panelClass}`}>
                            <h3 className="text-xl font-bold text-slate-800 mb-4 flex justify-between items-center">
                                Sound Library
                                {currentAudio && <button onClick={stopAudio} className={`${isBreathingMode ? 'border-emerald-200 bg-white/70 text-emerald-700 hover:bg-white' : isListening ? 'border-cyan-200 bg-white/70 text-cyan-700 hover:bg-white' : 'text-red-500 border-red-200 hover:bg-red-50'} text-sm font-bold border px-3 py-1 rounded-full transition-colors`}>Stop Playing</button>}
                            </h3>
                            {sounds.length === 0 ? (
                                <p className="text-slate-500 italic">No sounds available at the moment.</p>
                            ) : (
                                sounds.map((track, i) => (
                                    <div
                                        key={i}
                                        onClick={() => playAudio(track)}
                                        className={`flex items-center justify-between p-4 border-b border-slate-50 last:border-0 rounded-lg transition-all cursor-pointer group ${playingTrack?.id === track.id
                                            ? 'bg-violet-50 shadow-sm ring-1 ring-violet-100'
                                            : isBreathingMode ? 'hover:bg-emerald-50/70' : 'hover:bg-slate-50'
                                        }`}
                                    >
                                        <div className="flex items-center">
                                            <div className={`w-10 h-10 rounded-full flex items-center justify-center mr-4 transition-colors ${playingTrack?.id === track.id
                                                ? 'bg-violet-600 text-white'
                                                : 'bg-violet-100 text-violet-600 group-hover:bg-violet-600 group-hover:text-white'
                                            }`}>
                                                {playingTrack?.id === track.id ? <Pause size={18} /> : <Play size={18} className="ml-1" />}
                                            </div>
                                            <span className="font-medium text-slate-700">{track.name}</span>
                                        </div>
                                        <span className={`text-sm ${playingTrack?.id === track.id ? 'font-semibold text-violet-600' : 'text-slate-400'}`}>
                                            {playingTrack?.id === track.id ? 'Playing' : 'Play'}
                                        </span>
                                    </div>
                                ))
                            )}
                        </div>
                    )}

                    {activeTab === 'support' && (
                        <div className={`rounded-2xl p-8 animate-fade-in transition-all duration-500 ${isCalmMode ? panelClass : 'bg-rose-50 border border-rose-100'}`}>
                            <h3 className={`text-xl font-bold mb-4 ${isCalmMode ? 'text-slate-900' : 'text-rose-900'}`}>Emergency Support</h3>

                            {/* Personal SOS */}
                            {resources.personal && (
                                <div className={`p-6 rounded-xl border-l-4 shadow-md mb-6 ${isBreathingMode ? 'bg-white/75 border-l-emerald-400' : isListening ? 'bg-white/75 border-l-cyan-400' : 'bg-white border-l-rose-500'}`}>
                                    <h4 className="font-bold text-slate-900 text-lg mb-1">{resources.personal.name}</h4>
                                    <p className="text-slate-600 mb-4">{resources.personal.description}</p>
                                    <a href={`tel:${resources.personal.contact_info}`} className={`${isBreathingMode ? 'bg-emerald-600 hover:bg-emerald-700' : isListening ? 'bg-cyan-600 hover:bg-cyan-700' : 'bg-rose-600 hover:bg-rose-700'} text-white px-6 py-2 rounded-lg font-bold inline-block`}>
                                        Call {resources.personal.contact_info}
                                    </a>
                                </div>
                            )}

                            <div className="grid grid-cols-1 gap-4">
                                {resources.public.map((res, i) => (
                                    <div key={i} className={`p-4 rounded-xl border flex justify-between items-center shadow-sm ${isCalmMode ? 'bg-white/75 border-white/80' : 'bg-white border-rose-100'}`}>
                                        <div>
                                            <div className="font-bold text-slate-900">{res.name}</div>
                                            <div className="text-sm text-slate-500">{res.description}</div>
                                        </div>
                                        <button className={`${isBreathingMode ? 'bg-emerald-50 text-emerald-700' : isListening ? 'bg-cyan-50 text-cyan-700' : 'bg-rose-100 text-rose-700'} px-4 py-2 rounded-lg font-bold`}>{res.contact_info}</button>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

export default TipsAndToolsPage;
