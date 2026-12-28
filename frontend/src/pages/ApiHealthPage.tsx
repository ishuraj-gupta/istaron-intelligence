import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/Badges';
import { apiRequest } from '../lib/api';

export const ApiHealthPage: React.FC = () => {
  const [data, setData] = useState<{ summary: Record<string, number>; providers: any[] } | null>(null);
  const [checking, setChecking] = useState(false);
  const [testingKey, setTestingKey] = useState<string | null>(null);
  const [error, setError] = useState('');

  const load = () => {
    apiRequest<{ summary: Record<string, number>; providers: any[] }>('/providers/health')
      .then(setData)
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const checkAll = async () => {
    setChecking(true);
    setError('');
    try {
      await apiRequest('/providers/health/check-all', { method: 'POST' });
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setChecking(false);
    }
  };

  const testOne = async (key: string) => {
    setTestingKey(key);
    setError('');
    try {
      await apiRequest(`/providers/${key}/test`, { method: 'POST' });
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setTestingKey(null);
    }
  };

  const s = data?.summary || {};

  return (
    <Layout title="Central API Health Monitor">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
          <div className="flex items-center gap-3">
            <Activity className="h-5 w-5 text-[#00E5FF]" />
            <div>
              <h2 className="text-sm font-semibold text-[#EAF2FF]">Live Provider Health & Telemetry</h2>
              <p className="text-xs text-[#A8B7CA]">
                Connection checks are separate from investigation results. Only verified tests show CONNECTED.
              </p>
            </div>
          </div>
          <button
            onClick={checkAll}
            disabled={checking}
            className="inline-flex items-center gap-2 rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426] hover:bg-[#00E5FF]/90 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${checking ? 'animate-spin' : ''}`} />
            {checking ? 'Checking All...' : 'Test All Providers'}
          </button>
        </div>

        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: 'Connected', val: s.connected ?? 0, color: 'text-[#20C997]', icon: CheckCircle2 },
            { label: 'Degraded', val: s.degraded ?? 0, color: 'text-[#FFB020]', icon: AlertTriangle },
            { label: 'Not Configured', val: s.not_configured ?? 0, color: 'text-[#A8B7CA]', icon: Activity },
            { label: 'Auth Failed', val: s.auth_failed ?? 0, color: 'text-[#FF5252]', icon: XCircle },
            { label: 'Rate Limited', val: s.rate_limited ?? 0, color: 'text-[#FFB020]', icon: AlertTriangle },
            { label: 'Unavailable / Err', val: s.unavailable ?? 0, color: 'text-[#FF5252]', icon: XCircle },
          ].map((kpi) => (
            <div key={kpi.label} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4">
              <div className="text-[11px] text-[#A8B7CA]">{kpi.label}</div>
              <div className={`text-2xl font-bold mt-1 ${kpi.color}`}>{kpi.val}</div>
            </div>
          ))}
        </div>

        <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#1E3A5F] text-[#A8B7CA]">
                <th className="py-2 pr-3">Provider</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">HTTP</th>
                <th className="py-2 pr-3">Latency</th>
                <th className="py-2 pr-3">Error Category</th>
                <th className="py-2 pr-3">Last Verified</th>
                <th className="py-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/60">
              {(data?.providers || []).map((p) => (
                <tr key={p.provider_key} className="hover:bg-[#0D1D33]/50">
                  <td className="py-2.5 pr-3">
                    <div className="font-semibold text-[#EAF2FF]">{p.provider_name}</div>
                    <div className="text-[10px] font-mono text-[#A8B7CA]">{p.has_api_key ? 'KEY CONFIGURED' : 'NO KEY'}</div>
                  </td>
                  <td className="py-2.5 pr-3 uppercase text-[#00E5FF]">{p.category}</td>
                  <td className="py-2.5 pr-3"><StatusBadge status={p.connection_status} /></td>
                  <td className="py-2.5 pr-3 font-mono">{p.last_http_status ?? '—'}</td>
                  <td className="py-2.5 pr-3 font-mono">{p.last_response_time_ms != null ? `${p.last_response_time_ms} ms` : '—'}</td>
                  <td className="py-2.5 pr-3 text-[#FFB020]">{p.last_error_category || '—'}</td>
                  <td className="py-2.5 pr-3 text-[#A8B7CA]">
                    {p.last_verified_at ? new Date(p.last_verified_at).toLocaleString() : 'Never'}
                  </td>
                  <td className="py-2.5 text-right">
                    <button
                      onClick={() => testOne(p.provider_key)}
                      disabled={testingKey === p.provider_key}
                      className="rounded border border-[#1E3A5F] px-2.5 py-1 text-[11px] text-[#00E5FF] hover:border-[#00E5FF] disabled:opacity-50"
                    >
                      {testingKey === p.provider_key ? 'Testing...' : 'Test'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
};
