import React, { useEffect, useState } from 'react';
import { Briefcase, FileText, Plus, ShieldCheck, Trash2, Upload } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/Badges';
import { apiRequest, getStoredToken } from '../lib/api';

export const PoliceCasesPage: React.FC = () => {
  const [cases, setCases] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [error, setError] = useState('');
  const [verifyMsg, setVerifyMsg] = useState<Record<string, string>>({});
  const [form, setForm] = useState({ fir_reference: '', investigator_name: '', investigator_badge_id: '', organization: '', purpose: '' });
  const [noteForm, setNoteForm] = useState({ source: 'Investigator Note', content: '' });
  const [evForm, setEvForm] = useState({ title: '', source_attribution: '', evidence_type: 'DOCUMENT' });
  const [evFile, setEvFile] = useState<File | null>(null);

  const load = () => {
    apiRequest<any[]>('/cases')
      .then((list) => {
        setCases(list);
        if (selected) {
          const found = list.find((c) => c.id === selected.id);
          setSelected(found || list[0] || null);
        } else if (list.length > 0) {
          setSelected(list[0]);
        }
      })
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const createCase = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const created = await apiRequest<any>('/cases', { method: 'POST', body: JSON.stringify(form) });
      setForm({ fir_reference: '', investigator_name: '', investigator_badge_id: '', organization: '', purpose: '' });
      setCases((prev) => [created, ...prev.filter((c) => c.id !== created.id)]);
      setSelected(created);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const addNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      const updated = await apiRequest<any>(`/cases/${selected.id}/notes`, { method: 'POST', body: JSON.stringify(noteForm) });
      setNoteForm({ source: 'Investigator Note', content: '' });
      setSelected(updated);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const addEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      const fd = new FormData();
      fd.append('title', evForm.title);
      fd.append('source_attribution', evForm.source_attribution || 'Authorized Case Filing');
      fd.append('evidence_type', evForm.evidence_type);
      if (evFile) fd.append('file', evFile);
      const token = getStoredToken();
      const resp = await fetch(`/api/cases/${selected.id}/evidence`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!resp.ok) throw new Error((await resp.json()).detail || 'Failed');
      const updated = await resp.json();
      setEvForm({ title: '', source_attribution: '', evidence_type: 'DOCUMENT' });
      setEvFile(null);
      setSelected(updated);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const verifyEvidence = async (evidenceId: string) => {
    if (!selected) return;
    const res = await apiRequest<any>(`/cases/${selected.id}/evidence/${evidenceId}/verify`);
    setVerifyMsg((m) => ({ ...m, [evidenceId]: `${res.integrity_status} (${new Date(res.verified_at).toLocaleTimeString()})` }));
  };

  const exportPdf = async (caseId: string, ref: string) => {
    const token = getStoredToken();
    const resp = await fetch(`/api/cases/${caseId}/pdf`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
    if (!resp.ok) {
      setError('Failed to export Case Summary PDF');
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ISTARON_${ref}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const deleteCase = async (id: string) => {
    if (!window.confirm('Permanently delete this case and its attached evidence?')) return;
    await apiRequest(`/cases/${id}`, { method: 'DELETE' });
    setSelected(null);
    load();
  };

  return (
    <Layout title="Police Case Management">
      <div className="space-y-6">
        <div className="rounded-xl border border-[#FFB020]/30 bg-[#0D1D33] p-4 text-xs text-[#A8B7CA]">
          <strong className="text-[#FFB020]">Non-Government Tool Notice:</strong> This module helps authorized personnel organize
          legitimate evidence, FIR references, notes, and SHA-256 checksums. ISTARON is a private platform with no government affiliation.
        </div>

        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}

        <form onSubmit={createCase} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-4">
          <h2 className="text-sm font-semibold flex items-center gap-2 text-[#EAF2FF]">
            <Plus className="h-4 w-4 text-[#00E5FF]" /> Open New Investigation Case
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
            <input required value={form.investigator_name} onChange={(e) => setForm({ ...form, investigator_name: e.target.value })} placeholder="Investigator Name *" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
            <input value={form.investigator_badge_id} onChange={(e) => setForm({ ...form, investigator_badge_id: e.target.value })} placeholder="Badge / Officer ID" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 font-mono text-[#EAF2FF]" />
            <input value={form.fir_reference} onChange={(e) => setForm({ ...form, fir_reference: e.target.value })} placeholder="FIR / Complaint Ref" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 font-mono text-[#EAF2FF]" />
            <input value={form.organization} onChange={(e) => setForm({ ...form, organization: e.target.value })} placeholder="Unit / Organization" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
            <input required value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} placeholder="Authorized Purpose *" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
          </div>
          <button type="submit" className="rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426]">
            Create Case
          </button>
        </form>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#A8B7CA] flex items-center gap-1.5 mb-2">
              <Briefcase className="h-3.5 w-3.5" /> Active Cases ({cases.length})
            </h3>
            {cases.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelected(c)}
                className={`w-full text-left rounded-lg border p-3 text-xs ${
                  selected?.id === c.id ? 'border-[#00E5FF] bg-[#00E5FF]/10' : 'border-[#1E3A5F] bg-[#071426]'
                }`}
              >
                <div className="flex justify-between">
                  <span className="font-mono font-semibold text-[#00E5FF]">{c.case_reference}</span>
                  <StatusBadge status={c.status} />
                </div>
                <div className="text-[11px] text-[#EAF2FF] mt-1">{c.investigator_name}</div>
                <div className="text-[10px] text-[#A8B7CA]">FIR: {c.fir_reference || 'N/A'}</div>
              </button>
            ))}
            {cases.length === 0 && <p className="text-xs text-[#A8B7CA]">No cases created yet.</p>}
          </div>

          <div className="lg:col-span-2 rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-5">
            {selected ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E3A5F] pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-[#EAF2FF]">{selected.case_reference} — {selected.purpose}</h3>
                    <p className="text-xs text-[#A8B7CA]">{selected.investigator_name} ({selected.investigator_badge_id || 'No Badge ID'}) • FIR: {selected.fir_reference || 'N/A'}</p>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => exportPdf(selected.id, selected.case_reference)} className="inline-flex items-center gap-1 rounded bg-[#00E5FF] px-3 py-1.5 text-xs font-semibold text-[#071426]">
                      <FileText className="h-3.5 w-3.5" /> Export PDF
                    </button>
                    <button onClick={() => deleteCase(selected.id)} className="inline-flex items-center gap-1 rounded border border-[#FF5252]/40 px-2.5 py-1.5 text-xs text-[#FF5252]">
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {/* Case Notes */}
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold uppercase text-[#00E5FF]">Investigation Notes Timeline</h4>
                  {(selected.notes || []).map((n: any) => (
                    <div key={n.id} className="rounded bg-[#071426] border border-[#1E3A5F] p-2.5 text-xs">
                      <div className="flex justify-between text-[10px] text-[#00E5FF]">
                        <span>{n.author_name} • {n.source}</span>
                        <span>{new Date(n.created_at).toLocaleString()}</span>
                      </div>
                      <p className="text-[#EAF2FF] mt-1">{n.content}</p>
                    </div>
                  ))}
                  <form onSubmit={addNote} className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1 text-xs">
                    <input value={noteForm.source} onChange={(e) => setNoteForm({ ...noteForm, source: e.target.value })} placeholder="Source" className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <input required value={noteForm.content} onChange={(e) => setNoteForm({ ...noteForm, content: e.target.value })} placeholder="Add timeline note..." className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <button type="submit" className="rounded border border-[#00E5FF] bg-[#00E5FF]/10 text-[#00E5FF] font-semibold px-3 py-1.5">Add Note</button>
                  </form>
                </div>

                {/* Evidence Integrity */}
                <div className="space-y-2 pt-2 border-t border-[#1E3A5F]">
                  <h4 className="text-xs font-semibold uppercase text-[#00E5FF]">Evidence Log & SHA-256 Verification</h4>
                  {(selected.evidence || []).map((ev: any) => (
                    <div key={ev.id} className="rounded bg-[#071426] border border-[#1E3A5F] p-2.5 text-[11px] space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#EAF2FF]">{ev.title} ({ev.evidence_type}) — {ev.source_attribution}</span>
                        <button onClick={() => verifyEvidence(ev.id)} className="inline-flex items-center gap-1 rounded border border-[#20C997]/40 px-2 py-0.5 text-[10px] text-[#20C997]">
                          <ShieldCheck className="h-3 w-3" /> Verify SHA-256
                        </button>
                      </div>
                      <div className="font-mono text-[#20C997] break-all">SHA-256: {ev.sha256_hash}</div>
                      {verifyMsg[ev.id] && <div className="text-[10px] text-[#00E5FF]">Verified: {verifyMsg[ev.id]}</div>}
                    </div>
                  ))}
                  <form onSubmit={addEvidence} className="grid grid-cols-1 sm:grid-cols-4 gap-2 pt-1 text-xs">
                    <input required value={evForm.title} onChange={(e) => setEvForm({ ...evForm, title: e.target.value })} placeholder="Evidence title" className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <input required value={evForm.source_attribution} onChange={(e) => setEvForm({ ...evForm, source_attribution: e.target.value })} placeholder="Source attribution" className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <input type="file" onChange={(e) => setEvFile(e.target.files?.[0] || null)} className="rounded border border-[#1E3A5F] bg-[#071426] px-2 py-1 text-[11px] text-[#A8B7CA]" />
                    <button type="submit" className="inline-flex items-center justify-center gap-1 rounded border border-[#20C997] bg-[#20C997]/10 text-[#20C997] font-semibold px-3 py-1.5">
                      <Upload className="h-3.5 w-3.5" /> Log Evidence
                    </button>
                  </form>
                </div>
              </>
            ) : (
              <div className="py-10 text-center text-xs text-[#A8B7CA]">Select or open a case to manage notes and SHA-256 evidence.</div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
};
