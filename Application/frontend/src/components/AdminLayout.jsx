import React from 'react';
import { Outlet } from 'react-router-dom';
import AdminSidebar from '../pages/admin/AdminSidebar';

const AdminLayout = () => {
    return (
        <div className="min-h-screen bg-slate-100 pl-64">
            <AdminSidebar />
            <div className="p-8">
                <Outlet />
            </div>
        </div>
    );
};

export default AdminLayout;
