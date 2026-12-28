import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, ExternalLink, FileText, Network, RefreshCw, Trash2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/Badges';
import { RelationshipGraph } from '../components/RelationshipGraph';
import { apiRequest, getReportDownloadUrl } from '../lib/api';

export const CorrelationPage: React.FC = () => {
  const [investigations, setInvestigations] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [detail, setDetail] = useState<any>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<any[]>('/investigations')
      .then((list) => {
        setInvestigations(list);
        if (list.length > 0) setSelectedId(list[0].id);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    apiRequest<any>(`/investigations/${selectedId}`)
      .then((d) => {
        setError('');
        setDetail(d);
      })
      .catch((e) => setError(e.message));
  }, [selectedId]);

  return (
    <Layout title="Intelligence Correlation Engine">
      <div className="space-y-6">
        {error && <div className="rounded border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Network className="h-5 w-5 text-[#00E5FF]" />
            <div>
              <h2 className="text-sm font-semibold">Entity Resolution & Source Independence</h2>
              <p className="text-xs text-[#A8B7CA]">Inspect matched fields, provenance, and confidence classifications.</p>
            </div>
          </div>
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs text-[#EAF2FF]"
          >
            {investigations.map((i) => (
              <option key={i.id} value={i.id}>
                {i.report_code} — {i.category.toUpperCase()} ({i.identifier})
              </option>
            ))}
          </select>
        </div>

        {detail ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <RelationshipGraph
              key={detail.id}
              rootLabel={detail.normalized_identifier || detail.identifier}
              correlations={detail.correlations || []}
            />
            <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-3">
              <h3 className="text-sm font-semibold text-[#00E5FF]">Correlated Entities</h3>
              {(detail.correlations || []).map((c: any) => (
                <div key={c.id} className="rounded-lg border border-[#1E3A5F] bg-[#071426] p-3 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#EAF2FF]">{c.entity_type}: {c.entity_value}</span>
                    <StatusBadge status={c.classification} />
                  </div>
                  <p className="text-[#A8B7CA]">{c.rationale}</p>
                  <p className="text-[11px] text-[#FFB020]">Uncertainty: {c.uncertainties || 'None noted'}</p>
                  <div className="text-[10px] text-[#00E5FF]">
                    Matched: {(c.matched_fields || []).join(', ')} | Independent Sources: {c.sources_independent ? 'Yes' : 'No'}
                  </div>
                </div>
              ))}
              {(detail.correlations || []).length === 0 && (
                <p className="text-xs text-[#A8B7CA]">No entity correlations found for this investigation.</p>
              )}
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-8 text-center text-xs text-[#A8B7CA]">
            Run an investigation first to inspect entity correlations.
          </div>
        )}
      </div>
    </Layout>
  );
};

export const HistoryPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState('all');

  const [error, setError] = useState('');

  const load = () => {
    apiRequest<any[]>('/investigations').then(setItems).catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async (id: string) => {
    if (!window.confirm('Permanently delete this investigation and its PDF reports?')) return;
    try {
      await apiRequest(`/investigations/${id}`, { method: 'DELETE' });
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const filtered = filter === 'all' ? items : items.filter((i) => i.category === filter);

  return (
    <Layout title="Investigation History">
      <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-4">
        {error && <div className="rounded border border-[#FF5252]/40 bg-[#FF5252]/10 p-2.5 text-xs text-[#FF5252]">{error}</div>}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">Saved Investigations ({filtered.length})</h2>
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#EAF2FF]"
          >
            <option value="all">All Categories</option>
            <option value="phone">Phone</option>
            <option value="imei">IMEI</option>
            <option value="email">Email</option>
            <option value="domain">Domain</option>
            <option value="ip">IP</option>
            <option value="username">Social / Username</option>
            <option value="vehicle">Vehicle</option>
            <option value="upi">UPI</option>
            <option value="multi">Multi-Source</option>
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#1E3A5F] text-[#A8B7CA]">
                <th className="py-2 pr-3">Report ID</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Identifier</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Date</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/60">
              {filtered.map((inv) => (
                <tr key={inv.id} className="hover:bg-[#0D1D33]/50">
                  <td className="py-2.5 pr-3 font-mono text-[#00E5FF]">{inv.report_code}</td>
                  <td className="py-2.5 pr-3 uppercase">{inv.category}</td>
                  <td className="py-2.5 pr-3 font-mono">{inv.normalized_identifier || inv.identifier}</td>
                  <td className="py-2.5 pr-3"><StatusBadge status={inv.status} /></td>
                  <td className="py-2.5 pr-3 text-[#A8B7CA]">{new Date(inv.created_at).toLocaleString()}</td>
                  <td className="py-2.5 text-right space-x-2">
                    <Link
                      to={`/investigate?id=${inv.id}`}
                      className="inline-flex items-center gap-1 rounded border border-[#1E3A5F] px-2 py-1 text-[11px] text-[#00E5FF] hover:border-[#00E5FF]"
                    >
                      <ExternalLink className="h-3 w-3" /> Open
                    </Link>
                    <button
                      onClick={() => handleDelete(inv.id)}
                      className="inline-flex items-center gap-1 rounded border border-[#FF5252]/30 px-2 py-1 text-[11px] text-[#FF5252] hover:bg-[#FF5252]/10"
                    >
                      <Trash2 className="h-3 w-3" /> Delete
                    </button>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-[#A8B7CA]">No investigations found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
};

export const ReportsPage: React.FC = () => {
  const [reports, setReports] = useState<any[]>([]);
  const [error, setError] = useState('');
  const [regenId, setRegenId] = useState<string | null>(null);

  const load = () => {
    apiRequest<any[]>('/reports')
      .then(setReports)
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const regenerate = async (investigationId: string) => {
    setError('');
    setRegenId(investigationId);
    try {
      await apiRequest(`/investigations/${investigationId}/report`, { method: 'POST' });
      load();
    } catch (e: any) {
      setError(e.message || 'Failed to regenerate PDF report.');
    } finally {
      setRegenId(null);
    }
  };

  return (
    <Layout title="PDF Report Center">
      <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-4">
        {error && <div className="rounded border border-[#FF5252]/40 bg-[#FF5252]/10 p-2.5 text-xs text-[#FF5252]">{error}</div>}
        <div className="flex items-center gap-2">
          <FileText className="h-5 w-5 text-[#00E5FF]" />
          <div>
            <h2 className="text-sm font-semibold">Seven-Page Intelligence Dossiers</h2>
            <p className="text-xs text-[#A8B7CA]">Cryptographically checksummed A4 PDF dossiers with SHA-256 verification IDs.</p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#1E3A5F] text-[#A8B7CA]">
                <th className="py-2 pr-3">Report Code</th>
                <th className="py-2 pr-3">Pages</th>
                <th className="py-2 pr-3">Verification ID</th>
                <th className="py-2 pr-3">SHA-256</th>
                <th className="py-2 pr-3">Generated</th>
                <th className="py-2 text-right">Download</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/60">
              {reports.map((r) => (
                <tr key={r.id}>
                  <td className="py-2.5 pr-3 font-mono text-[#00E5FF]">{r.report_code}</td>
                  <td className="py-2.5 pr-3">{r.page_count} pages</td>
                  <td className="py-2.5 pr-3 font-mono text-[#20C997]">{r.verification_id}</td>
                  <td className="py-2.5 pr-3 font-mono text-[#A8B7CA]">{r.sha256_checksum.slice(0, 16)}…</td>
                  <td className="py-2.5 pr-3 text-[#A8B7CA]">{new Date(r.generated_at).toLocaleString()}</td>
                  <td className="py-2.5 text-right space-x-2">
                    <button
                      onClick={() => regenerate(r.investigation_id)}
                      disabled={regenId === r.investigation_id}
                      className="inline-flex items-center gap-1 rounded border border-[#1E3A5F] px-2 py-1 text-[11px] text-[#A8B7CA] hover:text-white disabled:opacity-50"
                    >
                      <RefreshCw className={`h-3 w-3 ${regenId === r.investigation_id ? 'animate-spin' : ''}`} /> Regenerate
                    </button>
                    <a
                      href={getReportDownloadUrl(r.id)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded bg-[#00E5FF] px-2.5 py-1 text-[11px] font-semibold text-[#071426]"
                    >
                      <Download className="h-3 w-3" /> PDF
                    </a>
                  </td>
                </tr>
              ))}
              {reports.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-[#A8B7CA]">No PDF reports generated yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
};
