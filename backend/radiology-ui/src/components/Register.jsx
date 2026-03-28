import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { register } from '../api';

const Register = () => {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ loading: false, message: '' });

  const validate = () => {
    const nextErrors = {};
    if (!email.trim()) nextErrors.email = 'Email is required.';
    if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      nextErrors.email = 'Enter a valid email address.';
    }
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
      await register({ email, password });
      setStatus({ loading: false, message: 'Registration successful. Please log in.' });
      navigate('/');
    } catch (err) {
      const message = err?.response?.data?.message || 'Registration failed. Please try again.';
      setStatus({ loading: false, message });
    }
  };

  return (
    <div className="page">
      <div className="card">
        <h1>Register Page</h1>
        <p className="subtitle">Create your Radiology AI account</p>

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

          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a password"
              autoComplete="new-password"
            />
            {errors.password && <span className="error">{errors.password}</span>}
          </label>

          <button type="submit" className="primary" disabled={status.loading}>
            {status.loading ? 'Submitting...' : 'Submit'}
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

export default Register;
