import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { forgotPassword } from '../api';

const ForgotPassword = () => {
  const [email, setEmail] = useState('');
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ loading: false, message: '' });

  const validate = () => {
    const nextErrors = {};
    if (!email.trim()) nextErrors.email = 'Email is required.';
    if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      nextErrors.email = 'Enter a valid email address.';
    }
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
      const data = await forgotPassword({ email });
      setStatus({ loading: false, message: data?.message || 'If the email exists, a reset link has been sent.' });
    } catch (err) {
      const message = err?.response?.data?.message || 'Request failed. Please try again.';
      setStatus({ loading: false, message });
    }
  };

  return (
    <div className="page">
      <div className="card">
        <h1>Forgot Password</h1>
        <p className="subtitle">We will send a reset link to your email</p>

        <form onSubmit={handleSubmit} className="form">
          <label>
            Email ID
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@hospital.com"
              autoComplete="email"
            />
            {errors.email && <span className="error">{errors.email}</span>}
          </label>

          <button type="submit" className="primary" disabled={status.loading}>
            {status.loading ? 'Sending...' : 'Send reset link'}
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

export default ForgotPassword;
