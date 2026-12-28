import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, FileText, FolderSearch, ShieldCheck, ArrowUpRight } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/Badges';
import { apiRequest } from '../lib/api';

interface DashboardStats {
  total_investigations: number;
  completed_investigations: number;
  total_reports: number;
  by_category: Record<string, number>;
  recent_investigations: any[];
  recent_audit_logs: any[];
}

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<DashboardStats>('/investigations/dashboard/stats')
      .then(setStats)
      .catch((e) => setError(e.message || 'Failed to load dashboard statistics.'));
  }, []);

  return (
    <Layout title="Intelligence Command Dashboard">
      <div className="space-y-6">
        {error && (
          <div className="rounded-xl border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">
            {error}
          </div>
        )}
        {/* KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <div className="flex items-center justify-between text-xs text-[#A8B7CA]">
              <span>Total Investigations</span>
              <FolderSearch className="h-4 w-4 text-[#00E5FF]" />
            </div>
            <div className="text-3xl font-bold text-[#EAF2FF] mt-2">{stats?.total_investigations ?? 0}</div>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <div className="flex items-center justify-between text-xs text-[#A8B7CA]">
              <span>Completed Dossiers</span>
              <ShieldCheck className="h-4 w-4 text-[#20C997]" />
            </div>
            <div className="text-3xl font-bold text-[#20C997] mt-2">{stats?.completed_investigations ?? 0}</div>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <div className="flex items-center justify-between text-xs text-[#A8B7CA]">
              <span>Generated 7-Page PDFs</span>
              <FileText className="h-4 w-4 text-[#3278FF]" />
            </div>
            <div className="text-3xl font-bold text-[#EAF2FF] mt-2">{stats?.total_reports ?? 0}</div>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <div className="flex items-center justify-between text-xs text-[#A8B7CA]">
              <span>Active Categories</span>
              <Activity className="h-4 w-4 text-[#FFB020]" />
            </div>
            <div className="text-3xl font-bold text-[#EAF2FF] mt-2">
              {Object.keys(stats?.by_category || {}).length}
            </div>
          </div>
        </div>

        {/* Quick Launch Banner */}
        <div className="rounded-xl border border-[#00E5FF]/30 bg-gradient-to-r from-[#0D1D33] to-[#11243B] p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-[#EAF2FF]">Central Multi-Source Intelligence Engine</h2>
            <p className="text-xs text-[#A8B7CA] mt-1">
              Launch concurrent phone, IMEI, email, domain, IP, social, vehicle, or UPI investigations with automated PDF reporting.
            </p>
          </div>
          <Link
            to="/investigate"
            className="inline-flex items-center gap-2 rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426] hover:bg-[#00E5FF]/90"
          >
            New Investigation <ArrowUpRight className="h-4 w-4" />
          </Link>
        </div>

        {/* Recent Investigations & Audit Trail */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-[#EAF2FF]">Recent Investigations</h3>
              <Link to="/history" className="text-xs text-[#00E5FF] hover:underline">View All</Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#1E3A5F] text-[#A8B7CA]">
                    <th className="py-2 pr-3">Report ID</th>
                    <th className="py-2 pr-3">Category</th>
                    <th className="py-2 pr-3">Identifier</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E3A5F]/60">
                  {(stats?.recent_investigations || []).map((inv) => (
                    <tr key={inv.id} className="hover:bg-[#0D1D33]/60">
                      <td className="py-2.5 pr-3 font-mono text-[#00E5FF]">
                        <Link to={`/investigate?id=${inv.id}`} className="hover:underline">{inv.report_code}</Link>
                      </td>
                      <td className="py-2.5 pr-3 uppercase">{inv.category}</td>
                      <td className="py-2.5 pr-3 font-mono truncate max-w-[160px]">{inv.normalized_identifier || inv.identifier}</td>
                      <td className="py-2.5 pr-3"><StatusBadge status={inv.status} /></td>
                      <td className="py-2.5 font-mono">{Math.round((inv.confidence_score || 0) * 100)}%</td>
                    </tr>
                  ))}
                  {(!stats || stats.recent_investigations.length === 0) && (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-[#A8B7CA]">
                        No investigations yet. Launch your first search to populate the dashboard.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <h3 className="text-sm font-semibold text-[#EAF2FF] mb-4">Security Audit Trail</h3>
            <div className="space-y-2.5">
              {(stats?.recent_audit_logs || []).map((log) => (
                <div key={log.id} className="rounded-lg border border-[#1E3A5F] bg-[#071426] p-2.5 text-xs">
                  <div className="font-mono text-[#00E5FF] text-[11px]">{log.action}</div>
                  <div className="text-[10px] text-[#A8B7CA] mt-0.5">
                    {log.resource_type} • {new Date(log.created_at).toLocaleString()}
                  </div>
                </div>
              ))}
              {(!stats || stats.recent_audit_logs.length === 0) && (
                <div className="text-xs text-[#A8B7CA]">No audit events recorded yet.</div>
              )}
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
};
