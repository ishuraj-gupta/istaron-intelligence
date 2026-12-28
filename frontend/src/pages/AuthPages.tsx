import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Shield, Lock, Mail, User as UserIcon, Building2 } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useAuth, User } from '../context/AuthContext';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { setSession } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await apiRequest<{ access_token: string; csrf_token?: string; user: User }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      setSession(res.access_token, res.user, res.csrf_token);
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0D1D33] p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="mx-auto h-11 w-11 rounded-xl bg-[#00E5FF]/15 border border-[#00E5FF]/40 flex items-center justify-center text-[#00E5FF]">
            <Shield className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-[#EAF2FF]">ISTARON INTELLIGENCE</h1>
          <p className="text-xs text-[#A8B7CA]">Investigator Authentication Portal</p>
        </div>

        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-[#A8B7CA] mb-1">Email Address</label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-[#A8B7CA]" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] pl-9 pr-3 py-2 text-sm text-[#EAF2FF] focus:border-[#00E5FF] focus:outline-none"
                placeholder="investigator@domain.com"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-[#A8B7CA] mb-1">Password</label>
            <div className="relative">
              <Lock className="absolute left-3 top-2.5 h-4 w-4 text-[#A8B7CA]" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] pl-9 pr-3 py-2 text-sm text-[#EAF2FF] focus:border-[#00E5FF] focus:outline-none"
                placeholder="••••••••"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-[#00E5FF] py-2.5 text-sm font-semibold text-[#071426] hover:bg-[#00E5FF]/90 disabled:opacity-60"
          >
            {loading ? 'Authenticating...' : 'Sign In'}
          </button>
        </form>

        <div className="flex items-center justify-between text-xs text-[#A8B7CA]">
          <Link to="/auth/register" className="text-[#00E5FF] hover:underline">Create Account</Link>
          <Link to="/auth/reset-password" className="hover:text-[#EAF2FF]">Reset Password</Link>
        </div>
      </div>
    </div>
  );
};

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { setSession } = useAuth();
  const [form, setForm] = useState({ email: '', password: '', full_name: '', organization: '', consent_accepted: true });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await apiRequest<{ access_token: string; csrf_token?: string; user: User }>('/auth/register', {
        method: 'POST',
        body: JSON.stringify(form),
      });
      setSession(res.access_token, res.user, res.csrf_token);
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0D1D33] p-8 space-y-5">
        <div className="text-center space-y-1">
          <h1 className="text-xl font-bold text-[#EAF2FF]">Register Investigator Account</h1>
          <p className="text-xs text-[#A8B7CA]">Argon2id-secured isolated workspace</p>
        </div>
        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}
        <form onSubmit={handleSubmit} className="space-y-3.5">
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Full Name</label>
            <div className="relative">
              <UserIcon className="absolute left-3 top-2.5 h-4 w-4 text-[#A8B7CA]" />
              <input
                type="text"
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] pl-9 pr-3 py-2 text-sm text-[#EAF2FF]"
                placeholder="Alex Mercer"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Organization (Optional)</label>
            <div className="relative">
              <Building2 className="absolute left-3 top-2.5 h-4 w-4 text-[#A8B7CA]" />
              <input
                type="text"
                value={form.organization}
                onChange={(e) => setForm({ ...form, organization: e.target.value })}
                className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] pl-9 pr-3 py-2 text-sm text-[#EAF2FF]"
                placeholder="Cyber Threat Unit"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Email</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
              placeholder="analyst@org.com"
            />
          </div>
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Password (min 8 chars)</label>
            <input
              type="password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
              placeholder="••••••••"
            />
          </div>
          <label className="flex items-start gap-2 text-xs text-[#A8B7CA]">
            <input
              type="checkbox"
              checked={form.consent_accepted}
              onChange={(e) => setForm({ ...form, consent_accepted: e.target.checked })}
              className="mt-0.5 accent-[#00E5FF]"
            />
            <span>I confirm I will use ISTARON strictly for lawful, authorized OSINT investigations.</span>
          </label>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-[#00E5FF] py-2.5 text-sm font-semibold text-[#071426] hover:bg-[#00E5FF]/90"
          >
            {loading ? 'Creating Workspace...' : 'Create Account'}
          </button>
        </form>
        <div className="text-center text-xs text-[#A8B7CA]">
          Already registered? <Link to="/auth/login" className="text-[#00E5FF] hover:underline">Sign In</Link>
        </div>
      </div>
    </div>
  );
};

export const ResetPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [token, setToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const [step, setStep] = useState<1 | 2>(1);

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest<{ message: string; reset_token_preview?: string }>('/auth/password-reset/request', {
        method: 'POST',
        body: JSON.stringify({ email }),
      });
      if (res.reset_token_preview) setToken(res.reset_token_preview);
      setMsg(res.message);
      setStep(2);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const confirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest<{ message: string }>('/auth/password-reset/confirm', {
        method: 'POST',
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setMsg(res.message);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0D1D33] p-8 space-y-5">
        <h1 className="text-lg font-bold text-[#EAF2FF]">Password Reset</h1>
        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}
        {msg && <div className="rounded-lg border border-[#20C997]/40 bg-[#20C997]/10 p-3 text-xs text-[#20C997]">{msg}</div>}
        {step === 1 ? (
          <form onSubmit={requestReset} className="space-y-4">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Account email"
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
            />
            <button type="submit" className="w-full rounded-lg bg-[#00E5FF] py-2.5 text-sm font-semibold text-[#071426]">
              Request Reset Token
            </button>
          </form>
        ) : (
          <form onSubmit={confirmReset} className="space-y-4">
            <input
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Reset token"
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New password"
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
            />
            <button type="submit" className="w-full rounded-lg bg-[#00E5FF] py-2.5 text-sm font-semibold text-[#071426]">
              Update Password
            </button>
          </form>
        )}
        <Link to="/auth/login" className="block text-center text-xs text-[#00E5FF] hover:underline">
          Back to Sign In
        </Link>
      </div>
    </div>
  );
};

export const VerifyEmailPage: React.FC = () => {
  const [token, setToken] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setMsg('');
    try {
      const res = await apiRequest<{ message: string }>('/auth/verify-email', {
        method: 'POST',
        body: JSON.stringify({ token }),
      });
      setMsg(res.message);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0D1D33] p-8 space-y-5">
        <h1 className="text-lg font-bold text-[#EAF2FF]">Email Verification</h1>
        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}
        {msg && <div className="rounded-lg border border-[#20C997]/40 bg-[#20C997]/10 p-3 text-xs text-[#20C997]">{msg}</div>}
        <form onSubmit={handleVerify} className="space-y-4">
          <input
            type="text"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste verification token"
            className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
          />
          <button type="submit" className="w-full rounded-lg bg-[#00E5FF] py-2.5 text-sm font-semibold text-[#071426]">
            Verify Email
          </button>
        </form>
        <Link to="/dashboard" className="block text-center text-xs text-[#00E5FF] hover:underline">
          Go to Dashboard
        </Link>
      </div>
    </div>
  );
};
