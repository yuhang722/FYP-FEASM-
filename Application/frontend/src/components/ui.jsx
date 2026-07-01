import React from 'react';

export const Button = ({ children, onClick, variant = 'primary', className = '', ...props }) => {
    const baseStyle = "w-full py-3 px-4 rounded-lg font-semibold transition-all duration-300 transform hover:-translate-y-0.5 active:translate-y-0 shadow-lg";
    const variants = {
        primary: "bg-gradient-to-r from-primary to-indigo-500 text-white hover:shadow-indigo-500/30",
        secondary: "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 hover:shadow-slate-200/50",
        ghost: "bg-transparent text-primary hover:bg-indigo-50"
    };

    return (
        <button className={`${baseStyle} ${variants[variant]} ${className}`} onClick={onClick} {...props}>
            {children}
        </button>
    );
};

export const Input = ({ label, type = "text", id, placeholder, ...props }) => (
    <div className="mb-4">
        <label htmlFor={id} className="block text-sm font-medium text-slate-700 mb-2 ml-1">{label}</label>
        <input
            type={type}
            id={id}
            className="w-full px-4 py-3 rounded-lg border border-slate-200 focus:border-primary focus:ring-4 focus:ring-primary/10 transition-all outline-none bg-slate-50 focus:bg-white"
            placeholder={placeholder}
            {...props}
        />
    </div>
);
