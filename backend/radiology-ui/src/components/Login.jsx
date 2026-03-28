import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { login } from '../api';

const Login = () => {
  const navigate = useNavigate();
  const [loginId, setLoginId] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ loading: false, message: '' });

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get('token');
    const googleError = params.get('error');
    if (token) {
      localStorage.setItem('auth_token', token);
      navigate('/dashboard', { replace: true });
    } else if (googleError) {
      setStatus({ loading: false, message: 'Google login failed. Please try again.' });
    }
  }, [navigate]);

  const validate = () => {
    const nextErrors = {};
    if (!loginId.trim()) nextErrors.loginId = 'Login ID is required.';
    if (!password) nextErrors.password = 'Password is required.';
    if (password && password.length < 6) nextErrors.password = 'Minimum 6 characters.';
    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setStatus({ loading: true, message: '' });
    if (!validate()) {
      setStatus({ loading: false, message: '' });
      return;
    }

    try {
      const data = await login({ loginId, password });
      const token = data?.token || 'demo-jwt-token';
      localStorage.setItem('auth_token', token);
      setStatus({ loading: false, message: 'Login successful.' });
      navigate('/dashboard');
    } catch (err) {
      const message = err?.response?.data?.message || 'Login failed. Please try again.';
      setStatus({ loading: false, message });
    }
  };

  const handleGoogleLogin = () => {
    const simulate = import.meta.env.VITE_GOOGLE_SIMULATE === 'true';
    if (simulate) {
      const token = 'google-oauth-simulated-token';
      localStorage.setItem('auth_token', token);
      setStatus({ loading: false, message: 'Google login simulated. You are signed in.' });
      navigate('/dashboard');
      return;
    }

    window.location.href = '/api/auth/google';
  };

  return (
    <div className="page">
      <div className="card">
        <h1>Login Page</h1>
        <p className="subtitle">Radiology AI Platform</p>

        <form onSubmit={handleSubmit} className="form">
          <label>
            Login ID
            <input
              type="text"
              value={loginId}
              onChange={(e) => setLoginId(e.target.value)}
              placeholder="Enter your login ID"
              autoComplete="username"
            />
            {errors.loginId && <span className="error">{errors.loginId}</span>}
          </label>

          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
            />
            {errors.password && <span className="error">{errors.password}</span>}
          </label>

          <button type="submit" className="primary" disabled={status.loading}>
            {status.loading ? 'Signing in...' : 'Submit'}
          </button>
        </form>

        <button type="button" className="secondary" onClick={handleGoogleLogin}>
          Continue with Google
        </button>

        {status.message && <p className="status">{status.message}</p>}

        <p className="link-row">
          <Link to="/forgot-password">Forgot Password?</Link>
        </p>
        <p className="link-row">
          <Link to="/register">Click here for Register</Link>
        </p>
      </div>
    </div>
  );
};

export default Login;
