export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const getStoredUser = () => {
    try {
        return JSON.parse(localStorage.getItem('user'));
    } catch {
        return null;
    }
};

export const getAuthToken = () => getStoredUser()?.access_token || '';

export const clearSession = () => {
    localStorage.removeItem('user');
};

export const authHeaders = (headers = {}) => {
    const token = getAuthToken();
    return {
        ...headers,
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
};

export const authFetch = (path, options = {}) => {
    const url = path.startsWith('http') ? path : `${API_BASE_URL}${path}`;
    return fetch(url, {
        ...options,
        headers: authHeaders(options.headers || {}),
    });
};
