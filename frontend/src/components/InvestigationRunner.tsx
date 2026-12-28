import React, { useEffect, useState } from 'react';
import { Download, Loader2, CheckCircle2, AlertTriangle, ShieldCheck } from 'lucide-react';
import { apiRequest, getReportDownloadUrl, getStoredToken } from '../lib/api';
import { ConfidenceMeter, StatusBadge } from './Badges';
import { RelationshipGraph } from './RelationshipGraph';

const STAGE_LABELS = [
  'Input validation',
  'Module initialization',
  'Provider discovery',
  'Authorized data retrieval',
  'Record normalization',
  'Duplicate analysis',
  'Relationship analysis',
  'Confidence assessment',
  'Intelligence summary',
  'Report generation',
];

export interface InvestigationDetail {
  id: string;
  report_code: string;
  category: string;
  identifier: string;
  normalized_identifier: string | null;
  country: string | null;
  purpose: string;
  status: string;
  current_stage: number;
  stage_label: string;
  modules_executed: string[];
  module_statuses: Record<string, string>;
  confidence_score: number;
  confidence_label: string;
  summary: {
    sources_queried?: number;
    records_returned?: number;
    duplicate_records?: number;
    conflicting_records?: number;
    verified_findings?: number;
    unverified_findings?: number;
    unavailable_fields?: string[];
    warnings?: string[];
  };
  created_at: string;
  completed_at: string | null;
  records: Record<string, any[]>;
  provider_results: any[];
  correlations: any[];
  reports: any[];
}

const TERMINAL_STATUSES = new Set(['completed', 'failed', 'no_results', 'unavailable']);

const isTerminalStatus = (st?: string | null) => Boolean(st && TERMINAL_STATUSES.has(st));

export const InvestigationResultsView: React.FC<{
  investigationId: string;
  onComplete?: (detail: InvestigationDetail) => void;
}> = ({ investigationId, onComplete }) => {
  const [detail, setDetail] = useState<InvestigationDetail | null>(null);
  const [liveStage, setLiveStage] = useState<number>(0);
  const [liveLabel, setLiveLabel] = useState<string>('Initializing...');
  const [liveModules, setLiveModules] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  const fetchDetail = async () => {
    try {
      const data = await apiRequest<InvestigationDetail>(`/investigations/${investigationId}`);
      setDetail(data);
      setLiveStage(data.current_stage);
      setLiveLabel(data.stage_label);
      setLiveModules(data.module_statuses || {});
      if (isTerminalStatus(data.status)) {
        onComplete?.(data);
      }
      return data.status;
    } catch (e: any) {
      setError(e.message);
      return 'failed';
    }
  };

  useEffect(() => {
    let es: EventSource | null = null;
    let pollTimer: number | null = null;

    const start = async () => {
      const initialStatus = await fetchDetail();
      if (isTerminalStatus(initialStatus)) return;

      const token = getStoredToken();
      const url = `/api/investigations/${investigationId}/stream${token ? `?token=${encodeURIComponent(token)}` : ''}`;
      es = new EventSource(url);
      es.onmessage = async (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.current_stage !== undefined) setLiveStage(msg.current_stage);
          if (msg.stage_label) setLiveLabel(msg.stage_label);
          if (msg.module_statuses) setLiveModules(msg.module_statuses);
          if (isTerminalStatus(msg.status)) {
            es?.close();
            await fetchDetail();
          }
        } catch {
          // ignore
        }
      };
      es.onerror = () => {
        es?.close();
        pollTimer = window.setInterval(async () => {
          const st = await fetchDetail();
          if (isTerminalStatus(st)) {
            if (pollTimer) clearInterval(pollTimer);
          }
        }, 1200);
      };
    };

    start();
    return () => {
      es?.close();
      if (pollTimer) clearInterval(pollTimer);
    };
  }, [investigationId]);

  if (error) {
    return (
      <div className="rounded-xl border border-[#FF5252]/40 bg-[#FF5252]/10 p-4 text-sm text-[#FF5252]">
        {error}
      </div>
    );
  }

  const isRunning = !detail || !isTerminalStatus(detail.status);

  return (
    <div className="space-y-6">
      {/* Real-Time Progress Panel */}
      <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div>
            <div className="flex items-center gap-2">
              {isRunning ? (
                <Loader2 className="h-4 w-4 animate-spin text-[#00E5FF]" />
              ) : (
                <CheckCircle2 className="h-4 w-4 text-[#20C997]" />
              )}
              <span className="text-sm font-semibold text-[#EAF2FF]">
                {detail ? `${detail.report_code} — ${liveLabel}` : 'Initializing Investigation...'}
              </span>
            </div>
            <p className="text-xs text-[#A8B7CA] mt-1">
              Target: <span className="font-mono text-[#00E5FF]">{detail?.normalized_identifier || detail?.identifier}</span>
            </p>
          </div>
          <div className="flex items-center gap-3">
            {detail && <StatusBadge status={isRunning ? 'RUNNING' : detail.confidence_label} />}
            {detail?.reports?.[0] && (
              <a
                href={getReportDownloadUrl(detail.reports[0].id)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 rounded-lg bg-[#00E5FF] px-3.5 py-2 text-xs font-semibold text-[#071426] hover:bg-[#00E5FF]/90 transition-colors"
              >
                <Download className="h-3.5 w-3.5" />
                Download 7-Page PDF
              </a>
            )}
          </div>
        </div>

        {/* 10-Stage Pipeline */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 mb-4">
          {STAGE_LABELS.map((lbl, idx) => {
            const stageNum = idx + 1;
            const done = liveStage > stageNum || isTerminalStatus(detail?.status);
            const active = liveStage === stageNum && isRunning;
            return (
              <div
                key={lbl}
                className={`rounded-lg border px-2.5 py-2 text-[11px] ${
                  done
                    ? 'border-[#20C997]/40 bg-[#20C997]/10 text-[#20C997]'
                    : active
                    ? 'border-[#00E5FF]/50 bg-[#00E5FF]/15 text-[#00E5FF]'
                    : 'border-[#1E3A5F] bg-[#071426] text-[#A8B7CA]/60'
                }`}
              >
                <div className="font-mono text-[10px]">STAGE {stageNum}</div>
                <div className="truncate font-medium">{lbl}</div>
              </div>
            );
          })}
        </div>

        {/* Module Statuses */}
        <div className="flex flex-wrap gap-2">
          {Object.entries(liveModules).map(([mod, st]) => (
            <div key={mod} className="flex items-center gap-2 rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs">
              <span className="uppercase font-semibold text-[#EAF2FF]">{mod}</span>
              <StatusBadge status={st} />
            </div>
          ))}
        </div>
      </div>

      {detail && isTerminalStatus(detail.status) && (
        <>
          {/* Summary KPI Row */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4">
              <div className="text-xs text-[#A8B7CA]">Sources Queried</div>
              <div className="text-2xl font-bold text-[#EAF2FF] mt-1">{detail.summary?.sources_queried ?? 0}</div>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4">
              <div className="text-xs text-[#A8B7CA]">Records Returned</div>
              <div className="text-2xl font-bold text-[#00E5FF] mt-1">{detail.summary?.records_returned ?? 0}</div>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4">
              <div className="text-xs text-[#A8B7CA]">Verified Findings</div>
              <div className="text-2xl font-bold text-[#20C997] mt-1">{detail.summary?.verified_findings ?? 0}</div>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4">
              <div className="text-xs text-[#A8B7CA]">Duplicates / Conflicts</div>
              <div className="text-2xl font-bold text-[#FFB020] mt-1">
                {detail.summary?.duplicate_records ?? 0} / {detail.summary?.conflicting_records ?? 0}
              </div>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4">
              <ConfidenceMeter score={detail.confidence_score} label="Overall Confidence" />
            </div>
          </div>

          {/* Warnings */}
          {(detail.summary?.warnings?.length ?? 0) > 0 && (
            <div className="rounded-xl border border-[#FFB020]/40 bg-[#FFB020]/10 p-4 space-y-1">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#FFB020]">
                <AlertTriangle className="h-4 w-4" /> Data-Quality & Availability Notices
              </div>
              {detail.summary.warnings!.map((w, i) => (
                <p key={i} className="text-xs text-[#EAF2FF]/90">• {w}</p>
              ))}
            </div>
          )}

          {/* Module-specific Structured Cards */}
          {Object.entries(detail.records || {}).map(([mod, recs]) => {
            if (!recs || recs.length === 0) return null;
            return (
              <div key={mod} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-3">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-[#00E5FF]">
                  {mod} Intelligence Records
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <tbody className="divide-y divide-[#1E3A5F]">
                      {recs.map((rec, idx) => (
                        <tr key={idx} className="align-top">
                          <td className="py-2 pr-4 font-mono text-[#00E5FF] w-24">REC #{idx + 1}</td>
                          <td className="py-2">
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                              {Object.entries(rec).map(([k, v]) => {
                                if (k === 'id' || v === null || v === undefined) return null;
                                return (
                                  <div key={k} className="rounded bg-[#071426] px-3 py-1.5 border border-[#1E3A5F]/60">
                                    <span className="text-[10px] uppercase text-[#A8B7CA] block">{k.replace(/_/g, ' ')}</span>
                                    <span className="text-xs text-[#EAF2FF] break-all">
                                      {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                                    </span>
                                  </div>
                                );
                              })}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })}

          {/* Correlation & Graph */}
          {detail.correlations?.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <RelationshipGraph
                rootLabel={detail.normalized_identifier || detail.identifier}
                correlations={detail.correlations}
              />
              <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-3">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-[#00E5FF] flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4" /> Entity Correlation & Provenance
                </h3>
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                  {detail.correlations.map((c) => (
                    <div key={c.id} className="rounded-lg border border-[#1E3A5F] bg-[#071426] p-3 text-xs space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#EAF2FF]">{c.entity_type}: {c.entity_value}</span>
                        <StatusBadge status={c.classification} />
                      </div>
                      <p className="text-[#A8B7CA]">{c.rationale}</p>
                      <div className="text-[10px] text-[#00E5FF]">
                        Sources: {(c.sources || []).join(', ')} | Independent: {c.sources_independent ? 'Yes' : 'No'} | Conf: {Math.round(c.confidence_score * 100)}%
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Provider Attribution Table */}
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5">
            <h3 className="text-sm font-semibold uppercase tracking-wider text-[#00E5FF] mb-3">
              Source Attribution & Provider Telemetry
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#1E3A5F] text-[#A8B7CA]">
                    <th className="py-2 pr-3">Module</th>
                    <th className="py-2 pr-3">Provider</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Confidence</th>
                    <th className="py-2 pr-3">Latency</th>
                    <th className="py-2">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E3A5F]/60">
                  {detail.provider_results.map((pr) => (
                    <tr key={pr.id}>
                      <td className="py-2 pr-3 font-semibold uppercase">{pr.module_name}</td>
                      <td className="py-2 pr-3">{pr.provider_name}</td>
                      <td className="py-2 pr-3"><StatusBadge status={pr.status} /></td>
                      <td className="py-2 pr-3 font-mono">{Math.round((pr.confidence || 0) * 100)}%</td>
                      <td className="py-2 pr-3 font-mono">{pr.latency_ms ?? 0} ms</td>
                      <td className="py-2 text-[#A8B7CA]">{pr.error_message || 'OK'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
