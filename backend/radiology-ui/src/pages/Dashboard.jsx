import React from 'react';
import { useNavigate } from 'react-router-dom';

const Dashboard = () => {
  const navigate = useNavigate();

  const handleSignOut = () => {
    localStorage.removeItem('auth_token');
    navigate('/');
  };

  return (
    <div className="page">
      <div className="card">
        <h1>Radiology Dashboard</h1>
        <p className="subtitle">Protected area (JWT required)</p>
        <div className="divider" />
        <p className="body">Welcome to the AI workspace. Your studies and models will appear here.</p>
        <button type="button" className="secondary" onClick={handleSignOut}>
          Sign out
        </button>
      </div>
    </div>
  );
};

export default Dashboard;
