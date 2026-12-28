import React from 'react';
import { CheckCircle2, AlertTriangle, HelpCircle, XCircle, Clock, Loader2 } from 'lucide-react';

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = (status || 'UNAVAILABLE').toUpperCase();
  if (['VERIFIED', 'COMPLETED', 'HEALTHY', 'ACTIVE', 'CONNECTED', 'CLEAN', 'LOW', 'PUBLIC_PROFILE_FOUND', 'INTACT', 'OPEN', 'SUBMITTED'].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#20C997]/15 px-2.5 py-0.5 text-xs font-medium text-[#20C997] border border-[#20C997]/30">
        <CheckCircle2 className="h-3 w-3" /> {s}
      </span>
    );
  }
  if (['SOURCE-REPORTED', 'PROBABLE', 'MEDIUM', 'RUNNING', 'PUBLIC_URL_REACHABLE'].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#00E5FF]/15 px-2.5 py-0.5 text-xs font-medium text-[#00E5FF] border border-[#00E5FF]/30">
        {s === 'RUNNING' ? <Loader2 className="h-3 w-3 animate-spin" /> : <Clock className="h-3 w-3" />} {s}
      </span>
    );
  }
  if (['CONFLICTING', 'WARNING', 'DEGRADED', 'RATE LIMITED', 'UNVERIFIED', 'REQUIRES_PLATFORM_AUTH_TO_VERIFY', 'NO_RESULTS', 'NO RESULTS', 'PENDING'].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#FFB020]/15 px-2.5 py-0.5 text-xs font-medium text-[#FFB020] border border-[#FFB020]/30">
        <AlertTriangle className="h-3 w-3" /> {s}
      </span>
    );
  }
  if (['FAILED', 'BLACKLISTED', 'HIGH', 'UNREACHABLE', 'INVALID', 'AUTHENTICATION FAILED', 'ERROR'].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#FF5252]/15 px-2.5 py-0.5 text-xs font-medium text-[#FF5252] border border-[#FF5252]/30">
        <XCircle className="h-3 w-3" /> {s}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-[#A8B7CA]/15 px-2.5 py-0.5 text-xs font-medium text-[#A8B7CA] border border-[#A8B7CA]/30">
      <HelpCircle className="h-3 w-3" /> {s}
    </span>
  );
};

export const ConfidenceMeter: React.FC<{ score: number; label?: string }> = ({ score, label }) => {
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  const color = pct >= 80 ? 'bg-[#20C997]' : pct >= 55 ? 'bg-[#00E5FF]' : pct > 0 ? 'bg-[#FFB020]' : 'bg-[#A8B7CA]';
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-[#A8B7CA]">{label || 'Confidence'}</span>
        <span className="font-mono font-semibold text-[#EAF2FF]">{pct}%</span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#071426]">
        <div className={`h-full ${color} transition-all duration-500`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
};
