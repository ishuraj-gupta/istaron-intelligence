import React, { useEffect, useState } from 'react';
import { BookOpen, KeyRound, Lock, Plug, Save, TestTube2, Trash2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/Badges';
import { apiRequest } from '../lib/api';
import { useAuth } from '../context/AuthContext';

export const ProvidersPage: React.FC = () => {
  const [providers, setProviders] = useState<any[]>([]);
  const [editing, setEditing] = useState<Record<string, { api_key: string; endpoint_url: string; is_enabled: boolean }>>({});
  const [testMsgs, setTestMsgs] = useState<Record<string, string>>({});
  const [loadError, setLoadError] = useState('');

  const load = () => {
    apiRequest<any[]>('/providers')
      .then((list) => {
        setLoadError('');
        setProviders(list);
        const init: Record<string, any> = {};
        list.forEach((p) => {
          init[p.provider_key] = { api_key: '', endpoint_url: p.endpoint_url, is_enabled: p.is_enabled };
        });
        setEditing(init);
      })
      .catch((e) => setLoadError(e.message || 'Failed to load provider configurations.'));
  };

  useEffect(() => {
    load();
  }, []);

  const saveProvider = async (key: string) => {
    const ed = editing[key];
    try {
      await apiRequest('/providers', {
        method: 'PUT',
        body: JSON.stringify({
          provider_key: key,
          endpoint_url: ed.endpoint_url,
          api_key: ed.api_key || undefined,
          is_enabled: ed.is_enabled,
        }),
      });
      setTestMsgs((m) => ({ ...m, [key]: 'Configuration encrypted and saved. Run Test to verify connection.' }));
      load();
    } catch (err: any) {
      setTestMsgs((m) => ({ ...m, [key]: `ERROR: ${err.message}` }));
    }
  };

  const testProvider = async (key: string) => {
    try {
      setTestMsgs((m) => ({ ...m, [key]: 'Testing endpoint...' }));
      const res = await apiRequest<{ status: string; message: string }>(`/providers/${key}/test`, { method: 'POST' });
      setTestMsgs((m) => ({ ...m, [key]: `${res.status}: ${res.message}` }));
      load();
    } catch (err: any) {
      setTestMsgs((m) => ({ ...m, [key]: `ERROR: ${err.message}` }));
    }
  };

  return (
    <Layout title="API Provider Integrations">
      <div className="space-y-4">
        {loadError && (
          <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">
            {loadError}
          </div>
        )}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4 flex items-center gap-3 text-xs text-[#A8B7CA]">
          <Plug className="h-5 w-5 text-[#00E5FF] shrink-0" />
          <span>
            Configure authorized external OSINT provider credentials. API keys are encrypted at rest with Fernet (AES-128-CBC + HMAC) and never exposed to the frontend.
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {providers.map((p) => {
            const ed = editing[p.provider_key] || { api_key: '', endpoint_url: p.endpoint_url, is_enabled: p.is_enabled };
            return (
              <div key={p.provider_key} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-[#EAF2FF]">{p.provider_name}</h3>
                    <div className="text-[11px] text-[#00E5FF] uppercase">{p.category} • {p.rate_limit_info}</div>
                  </div>
                  <StatusBadge status={p.connection_status} />
                </div>

                <div className="space-y-2 text-xs">
                  <div>
                    <label className="block text-[11px] text-[#A8B7CA] mb-1">Endpoint URL</label>
                    <input
                      type="text"
                      value={ed.endpoint_url}
                      onChange={(e) => setEditing({ ...editing, [p.provider_key]: { ...ed, endpoint_url: e.target.value } })}
                      className="w-full rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-xs font-mono text-[#EAF2FF]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[#A8B7CA] mb-1">
                      API Key {p.has_api_key ? `(Saved: ${p.masked_api_key})` : '(Optional / Required for live lookup)'}
                    </label>
                    <div className="relative">
                      <KeyRound className="absolute left-2.5 top-2 h-3.5 w-3.5 text-[#A8B7CA]" />
                      <input
                        type="password"
                        value={ed.api_key}
                        onChange={(e) => setEditing({ ...editing, [p.provider_key]: { ...ed, api_key: e.target.value } })}
                        placeholder={p.has_api_key ? 'Enter new key to rotate' : 'Paste authorized API key'}
                        className="w-full rounded border border-[#1E3A5F] bg-[#071426] pl-8 pr-2.5 py-1.5 text-xs font-mono text-[#EAF2FF]"
                      />
                    </div>
                  </div>
                </div>

                {testMsgs[p.provider_key] && (
                  <div className="text-[11px] text-[#00E5FF] bg-[#071426] rounded px-2.5 py-1.5 border border-[#1E3A5F]">
                    {testMsgs[p.provider_key]}
                  </div>
                )}

                <div className="flex items-center justify-between pt-1">
                  <label className="flex items-center gap-2 text-xs text-[#A8B7CA]">
                    <input
                      type="checkbox"
                      checked={ed.is_enabled}
                      onChange={(e) => setEditing({ ...editing, [p.provider_key]: { ...ed, is_enabled: e.target.checked } })}
                      className="accent-[#00E5FF]"
                    />
                    Enabled
                  </label>
                  <div className="flex gap-2">
                    <button
                      onClick={() => testProvider(p.provider_key)}
                      className="inline-flex items-center gap-1 rounded border border-[#1E3A5F] px-2.5 py-1 text-xs text-[#EAF2FF] hover:border-[#00E5FF]"
                    >
                      <TestTube2 className="h-3.5 w-3.5" /> Test
                    </button>
                    <button
                      onClick={() => saveProvider(p.provider_key)}
                      className="inline-flex items-center gap-1 rounded bg-[#00E5FF] px-3 py-1 text-xs font-semibold text-[#071426]"
                    >
                      <Save className="h-3.5 w-3.5" /> Save
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </Layout>
  );
};

export const SettingsPage: React.FC = () => {
  const { user, refreshUser, clearSession } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [org, setOrg] = useState(user?.organization || '');
  const [retention, setRetention] = useState(user?.retention_days || 90);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
      setOrg(user.organization || '');
      setRetention(user.retention_days || 90);
    }
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg('');
    setError('');
    try {
      await apiRequest('/auth/me', {
        method: 'PATCH',
        body: JSON.stringify({ full_name: fullName, organization: org, retention_days: Number(retention) }),
      });
      await refreshUser();
      setMsg('Profile & retention policy updated.');
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleDeleteAccount = async () => {
    if (!window.confirm('Permanently delete your account and all investigations?')) return;
    try {
      await apiRequest('/auth/me', { method: 'DELETE' });
      clearSession();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <Layout title="Account Settings">
      <div className="max-w-2xl space-y-6">
        <form onSubmit={handleSave} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-6 space-y-4">
          <h2 className="text-sm font-semibold">Investigator Profile & Data Retention</h2>
          {error && <div className="rounded border border-[#FF5252]/40 bg-[#FF5252]/10 p-2.5 text-xs text-[#FF5252]">{error}</div>}
          {msg && <div className="rounded border border-[#20C997]/40 bg-[#20C997]/10 p-2.5 text-xs text-[#20C997]">{msg}</div>}
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Full Name</label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
            />
          </div>
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Organization</label>
            <input
              type="text"
              value={org}
              onChange={(e) => setOrg(e.target.value)}
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
            />
          </div>
          <div>
            <label className="block text-xs text-[#A8B7CA] mb-1">Investigation Retention Limit (Days)</label>
            <input
              type="number"
              min={1}
              max={365}
              value={retention}
              onChange={(e) => setRetention(Number(e.target.value))}
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
            />
          </div>
          <button type="submit" className="rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426]">
            Save Settings
          </button>
        </form>

        <div className="rounded-xl border border-[#FF5252]/40 bg-[#FF5252]/5 p-6 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-[#FF5252]">Danger Zone: Account Deletion</h3>
            <p className="text-xs text-[#A8B7CA] mt-1">Permanently removes your account, investigations, and generated PDF files.</p>
          </div>
          <button
            onClick={handleDeleteAccount}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#FF5252] px-3.5 py-2 text-xs font-semibold text-white"
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete Account
          </button>
        </div>
      </div>
    </Layout>
  );
};

export const PrivacyPage: React.FC = () => (
  <Layout title="Privacy & Security Architecture">
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {[
        { title: 'Argon2id & Encrypted Credentials', desc: 'User passwords use Argon2id (64 MiB memory cost). External OSINT API keys are encrypted with Fernet before database storage.' },
        { title: 'Strict User-Level Data Isolation', desc: 'Every investigation, provider configuration, and PDF report is scoped to the authenticated user_id with ownership checks.' },
        { title: 'Zero Unauthorized Access', desc: 'ISTARON never accesses private telecom subscriber databases, private social accounts, bank balances, or real-time GPS.' },
        { title: 'Audit Logging & Retention', desc: 'Authentication, investigation launches, report downloads, and deletions are recorded in immutable AuditLogs.' },
      ].map((card) => (
        <div key={card.title} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-2">
          <div className="flex items-center gap-2 text-[#00E5FF] text-sm font-semibold">
            <Lock className="h-4 w-4" /> {card.title}
          </div>
          <p className="text-xs text-[#A8B7CA] leading-relaxed">{card.desc}</p>
        </div>
      ))}
    </div>
  </Layout>
);

export const DocsPage: React.FC = () => (
  <Layout title="Documentation & Help">
    <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-6 space-y-5 text-xs leading-relaxed">
      <div className="flex items-center gap-2 text-[#00E5FF] text-base font-semibold">
        <BookOpen className="h-5 w-5" /> ISTARON INTELLIGENCE Operator Guide
      </div>
      <div className="space-y-3 text-[#A8B7CA]">
        <p><strong className="text-[#EAF2FF]">1. Universal & Module Search:</strong> Select Phone, IMEI, Email, Username, IP, Domain, Vehicle, UPI, or Multi-Source. Confirm lawful authorization before execution.</p>
        <p><strong className="text-[#EAF2FF]">2. Real-Time 10-Stage Pipeline:</strong> Track live backend execution over Server-Sent Events (SSE) from input validation through PDF generation.</p>
        <p><strong className="text-[#EAF2FF]">3. Confidence & Provenance:</strong> Findings are classified as VERIFIED, SOURCE-REPORTED, PROBABLE, UNVERIFIED, CONFLICTING, or UNAVAILABLE. ISTARON never fabricates missing data.</p>
        <p><strong className="text-[#EAF2FF]">4. Seven-Page PDF Dossier:</strong> Every completed investigation generates a 7-page A4 report modeled on forensic intelligence standards with SHA-256 verification.</p>
      </div>
    </div>
  </Layout>
);
