import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { Users, FileText, BarChart3, LogOut, Heart } from 'lucide-react';

const SidebarItem = ({ icon: Icon, label, to }) => (
    <NavLink
        to={to}
        className={({ isActive }) =>
            `flex items-center p-3 rounded-lg mb-2 transition-colors ${isActive
                ? 'bg-indigo-600 text-white shadow-md'
                : 'text-slate-400 hover:bg-slate-800 hover:text-white'
            }`
        }
    >
        <Icon size={20} className="mr-3" />
        <span className="font-medium">{label}</span>
    </NavLink>
);

const AdminSidebar = () => {
    const navigate = useNavigate();

    const handleLogout = () => {
        localStorage.removeItem('user');
        navigate('/login');
    };

    return (
        <div className="w-64 bg-slate-900 text-white p-6 flex flex-col h-screen fixed left-0 top-0 overflow-y-auto">
            <div className="mb-10 flex items-center px-2">
                <div className="w-8 h-8 bg-blue-600 rounded-lg mr-3 flex items-center justify-center">
                    <Heart className="text-white" size={18} fill="currentColor" />
                </div>
                <h1 className="text-xl font-bold">MindBalance</h1>
            </div>

            <div className="flex-1">
                <SidebarItem to="/admin/analytics" label="Analytics" icon={BarChart3} />
                <SidebarItem to="/admin/content" label="Manage Content" icon={FileText} />
                <SidebarItem to="/admin/users" label="Manage Users" icon={Users} />
            </div>

            <button
                onClick={handleLogout}
                className="flex items-center p-3 text-slate-400 hover:text-white hover:bg-slate-800 rounded-lg transition-colors mt-auto"
            >
                <LogOut size={20} className="mr-3" />
                Logout
            </button>
        </div>
    );
};

export default AdminSidebar;