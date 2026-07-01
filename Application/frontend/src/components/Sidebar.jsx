import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { BarChart3, BookOpen, Gamepad2, History, Heart, User, LogOut, Video } from 'lucide-react';

const SidebarItem = ({ icon: Icon, label, to }) => (
    <NavLink
        to={to}
        className={({ isActive }) =>
            `flex items-center space-x-3 px-4 py-3 rounded-xl transition-all duration-200 group ${isActive
                ? 'bg-blue-600 text-white shadow-md'
                : 'text-slate-500 hover:bg-slate-100 hover:text-blue-600'
            }`
        }
    >
        <Icon size={20} />
        <span className="font-medium">{label}</span>
    </NavLink>
);

const Sidebar = () => {
    const navigate = useNavigate();

    const handleLogout = () => {
        localStorage.removeItem('user');
        navigate('/login');
    };

    return (
        <div className="h-screen w-64 bg-white border-r border-slate-100 flex flex-col p-6 fixed left-0 top-0 z-50">
            {/* Logo area */}
            <div className="flex items-center space-x-3 px-2 mb-10">
                <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
                    <Heart className="text-white" size={18} fill="currentColor" />
                </div>
                <span className="text-xl font-bold text-slate-800">MindBalance</span>
            </div>

            {/* Navigation Items */}
            <div className="flex-1 space-y-2">

                <SidebarItem icon={Video} label="Analyze Stress" to="/analyze" />
                <SidebarItem icon={History} label="History" to="/history" />
                <SidebarItem icon={Heart} label="Self-Care Tools" to="/tools" />
                <SidebarItem icon={Gamepad2} label="Mini Game" to="/mini-game" />
                <SidebarItem icon={BookOpen} label="Feeling Journal" to="/feeling-journal" />
                <SidebarItem icon={BarChart3} label="Insights" to="/insights" />
                <SidebarItem icon={User} label="Profile" to="/profile" />
            </div>

            {/* Logout Button */}
            <button
                onClick={handleLogout}
                className="flex items-center space-x-3 px-4 py-3 rounded-xl text-slate-500 hover:bg-red-50 hover:text-red-600 transition-colors w-full mt-auto"
            >
                <LogOut size={20} />
                <span className="font-medium">Sign Out</span>
            </button>
        </div>
    );
};

export default Sidebar;
