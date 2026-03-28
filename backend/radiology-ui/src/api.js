import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  headers: { 'Content-Type': 'application/json' },
});

export const login = async (payload) => {
  const { data } = await api.post('/login', payload);
  return data;
};

export const register = async (payload) => {
  const { data } = await api.post('/register', payload);
  return data;
};

export const forgotPassword = async (payload) => {
  const { data } = await api.post('/forgot-password', payload);
  return data;
};

export const resetPassword = async (payload) => {
  const { data } = await api.post('/reset-password', payload);
  return data;
};

export default api;
