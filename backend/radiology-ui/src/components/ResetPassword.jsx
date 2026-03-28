import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { resetPassword } from '../api';

const ResetPassword = () => {
  const params = useMemo(() => new URLSearchParams(window.location.search), []);
  const token = params.get('token') || '';

  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ loading: false, message: '' });

  const validate = () => {
    const nextErrors = {};
    if (!token) nextErrors.token = 'Missing reset token.';
    if (!password) nextErrors.password = 'Password is required.';
    if (password && password.length < 6) nextErrors.password = 'Minimum 6 characters.';
    if (!confirm) nextErrors.confirm = 'Please confirm your password.';
    if (password && confirm && password !== confirm) nextErrors.confirm = 'Passwords do not match.';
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
      const data = await resetPassword({ token, password });
      setStatus({ loading: false, message: data?.message || 'Password reset successful.' });
    } catch (err) {
      const message = err?.response?.data?.message || 'Reset failed. Please try again.';
      setStatus({ loading: false, message });
    }
  };

  return (
    <div className="page">
      <div className="card">
        <h1>Reset Password</h1>
        <p className="subtitle">Create a new password for your account</p>

        <form onSubmit={handleSubmit} className="form">
          <label>
            New Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a new password"
              autoComplete="new-password"
            />
            {errors.password && <span className="error">{errors.password}</span>}
          </label>

          <label>
            Confirm Password
            <input
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="Re-enter your password"
              autoComplete="new-password"
            />
            {errors.confirm && <span className="error">{errors.confirm}</span>}
          </label>

          {errors.token && <span className="error">{errors.token}</span>}

          <button type="submit" className="primary" disabled={status.loading}>
            {status.loading ? 'Updating...' : 'Reset password'}
          </button>
        </form>

        {status.message && <p className="status">{status.message}</p>}

        <p className="link-row">
          <Link to="/">Back to Login</Link>
        </p>
      </div>
    </div>
  );
};

export default ResetPassword;
