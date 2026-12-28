import React, { useEffect, useState } from 'react';
import { ExternalLink, FileText, Plus, ShieldAlert, Trash2, Upload } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatusBadge } from '../components/Badges';
import { apiRequest, getStoredToken } from '../lib/api';

export const CeirCasePage: React.FC = () => {
  const [guidance, setGuidance] = useState<any>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    fir_reference: '',
    police_station: '',
    imei_1: '',
    imei_2: '',
    device_brand: '',
    device_model: '',
    ceir_request_id: '',
    incident_date: '',
  });
  const [updateForm, setUpdateForm] = useState({ source: '', channel: 'Official CEIR / Police Channel', status: 'BLOCK_REQUESTED', note: '' });
  const [evForm, setEvForm] = useState({ title: '', source: 'Original Purchase Invoice / FIR', note: '' });
  const [evFile, setEvFile] = useState<File | null>(null);

  const loadCases = () => {
    apiRequest<any[]>('/ceir/cases')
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
    apiRequest<any>('/ceir/guidance').then(setGuidance).catch(() => {});
    loadCases();
  }, []);

  const createCase = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const created = await apiRequest<any>('/ceir/cases', { method: 'POST', body: JSON.stringify(form) });
      setForm({ fir_reference: '', police_station: '', imei_1: '', imei_2: '', device_brand: '', device_model: '', ceir_request_id: '', incident_date: '' });
      setCases((prev) => [created, ...prev.filter((c) => c.id !== created.id)]);
      setSelected(created);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const addUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      const updated = await apiRequest<any>(`/ceir/cases/${selected.id}/updates`, {
        method: 'POST',
        body: JSON.stringify(updateForm),
      });
      setUpdateForm({ source: '', channel: 'Official CEIR / Police Channel', status: 'TRACEABILITY_RECEIVED', note: '' });
      setSelected(updated);
      loadCases();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const attachEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      const fd = new FormData();
      fd.append('title', evForm.title);
      fd.append('source', evForm.source);
      fd.append('note', evForm.note);
      if (evFile) fd.append('file', evFile);
      const token = getStoredToken();
      const resp = await fetch(`/api/ceir/cases/${selected.id}/evidence`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!resp.ok) throw new Error((await resp.json()).detail || 'Upload failed');
      const updated = await resp.json();
      setEvForm({ title: '', source: 'Original Purchase Invoice / FIR', note: '' });
      setEvFile(null);
      setSelected(updated);
      loadCases();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const downloadPdf = async (caseId: string, caseNo: string) => {
    const token = getStoredToken();
    const resp = await fetch(`/api/ceir/cases/${caseId}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!resp.ok) {
      setError('Failed to generate CEIR Case PDF');
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ISTARON_${caseNo}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const deleteCase = async (id: string) => {
    if (!window.confirm('Delete this CEIR case record?')) return;
    await apiRequest(`/ceir/cases/${id}`, { method: 'DELETE' });
    setSelected(null);
    loadCases();
  };

  return (
    <Layout title="Official Indian CEIR & Sanchar Saathi Workflow">
      <div className="space-y-6">
        {/* Official Portals & Compliance Banner */}
        <div className="rounded-xl border border-[#00E5FF]/30 bg-[#0D1D33] p-5 space-y-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="h-5 w-5 text-[#FFB020] shrink-0 mt-0.5" />
            <div className="space-y-1">
              <h2 className="text-sm font-semibold text-[#EAF2FF]">Official Non-Scraping Compliance Notice</h2>
              <p className="text-xs text-[#A8B7CA]">
                {guidance?.api_integration_status?.onboarding_requirements ||
                  'ISTARON never scrapes CEIR, bypasses OTP/CAPTCHA, or automates unauthorized police-account access.'}
              </p>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {(guidance?.official_portals || [
              {
                name: 'CEIR — Central Equipment Identity Register (DoT, Govt. of India)',
                url: 'https://www.ceir.gov.in/',
                purpose: 'Official portal to block/unblock lost or stolen mobile devices across Indian telecom networks.',
              },
              {
                name: 'Sanchar Saathi — Department of Telecommunications Citizen Portal',
                url: 'https://www.sancharsaathi.gov.in/',
                purpose: 'Check IMEI genuineness (KYM), report lost/stolen phones, and check mobile connections in your name.',
              },
            ]).map((p: any) => (
              <a
                key={p.url}
                href={p.url}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between rounded-lg border border-[#1E3A5F] bg-[#11243B] p-3.5 hover:border-[#00E5FF] transition-colors"
              >
                <div>
                  <div className="text-xs font-semibold text-[#00E5FF]">{p.name}</div>
                  <div className="text-[11px] text-[#A8B7CA] mt-0.5">{p.purpose}</div>
                </div>
                <ExternalLink className="h-4 w-4 text-[#00E5FF] shrink-0 ml-2" />
              </a>
            ))}
          </div>
          <ol className="text-xs text-[#A8B7CA] space-y-1 list-inside">
            {(guidance?.reporting_steps || []).map((s: string) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </div>

        {error && <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">{error}</div>}

        {/* Create New CEIR Support Record */}
        <form onSubmit={createCase} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-4">
          <h3 className="text-sm font-semibold flex items-center gap-2 text-[#EAF2FF]">
            <Plus className="h-4 w-4 text-[#00E5FF]" /> Register Lost/Stolen Device Case Record
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <input required maxLength={15} minLength={15} value={form.imei_1} onChange={(e) => setForm({ ...form, imei_1: e.target.value.replace(/\D/g, '') })} placeholder="IMEI 1 (15 digits) *" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 font-mono text-[#EAF2FF]" />
            <input maxLength={15} value={form.imei_2} onChange={(e) => setForm({ ...form, imei_2: e.target.value.replace(/\D/g, '') })} placeholder="IMEI 2 (optional)" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 font-mono text-[#EAF2FF]" />
            <input value={form.fir_reference} onChange={(e) => setForm({ ...form, fir_reference: e.target.value })} placeholder="FIR / Complaint Ref" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
            <input value={form.police_station} onChange={(e) => setForm({ ...form, police_station: e.target.value })} placeholder="Police Station" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
            <input value={form.device_brand} onChange={(e) => setForm({ ...form, device_brand: e.target.value })} placeholder="Brand (e.g. Samsung)" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
            <input value={form.device_model} onChange={(e) => setForm({ ...form, device_model: e.target.value })} placeholder="Model" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
            <input value={form.ceir_request_id} onChange={(e) => setForm({ ...form, ceir_request_id: e.target.value })} placeholder="Official CEIR Request ID" className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 font-mono text-[#EAF2FF]" />
            <input type="date" value={form.incident_date} onChange={(e) => setForm({ ...form, incident_date: e.target.value })} className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#EAF2FF]" />
          </div>
          <button type="submit" className="rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426]">
            Save CEIR Case Record
          </button>
        </form>

        {/* Cases List & Detail */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#A8B7CA] mb-2">Your CEIR Cases ({cases.length})</h3>
            {cases.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelected(c)}
                className={`w-full text-left rounded-lg border p-3 text-xs transition-colors ${
                  selected?.id === c.id ? 'border-[#00E5FF] bg-[#00E5FF]/10' : 'border-[#1E3A5F] bg-[#071426] hover:border-[#00E5FF]/40'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-[#00E5FF]">{c.case_number}</span>
                  <StatusBadge status={c.status} />
                </div>
                <div className="text-[11px] font-mono text-[#EAF2FF] mt-1">IMEI: {c.imei_1}</div>
                <div className="text-[10px] text-[#A8B7CA]">FIR: {c.fir_reference || 'Not entered'}</div>
              </button>
            ))}
            {cases.length === 0 && <p className="text-xs text-[#A8B7CA]">No CEIR cases recorded yet.</p>}
          </div>

          <div className="lg:col-span-2 rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-5">
            {selected ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E3A5F] pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-[#EAF2FF]">{selected.case_number}</h3>
                    <p className="text-xs text-[#A8B7CA]">
                      IMEI 1: <span className="font-mono text-[#00E5FF]">{selected.imei_1}</span> (Luhn: {selected.imei_1_luhn_valid ? 'Valid' : 'Invalid'})
                      {selected.ceir_request_id ? ` • Req ID: ${selected.ceir_request_id}` : ''}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => downloadPdf(selected.id, selected.case_number)} className="inline-flex items-center gap-1 rounded bg-[#00E5FF] px-3 py-1.5 text-xs font-semibold text-[#071426]">
                      <FileText className="h-3.5 w-3.5" /> Export PDF
                    </button>
                    <button onClick={() => deleteCase(selected.id)} className="inline-flex items-center gap-1 rounded border border-[#FF5252]/40 px-2.5 py-1.5 text-xs text-[#FF5252]">
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {/* Traceability Updates */}
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold uppercase text-[#00E5FF]">Traceability Timeline</h4>
                  {(selected.traceability_updates || []).map((u: any) => (
                    <div key={u.id} className="rounded bg-[#071426] border border-[#1E3A5F] p-2.5 text-xs">
                      <div className="flex justify-between text-[10px] text-[#00E5FF]">
                        <span>{u.source} ({u.channel})</span>
                        <span>{new Date(u.timestamp).toLocaleString()}</span>
                      </div>
                      <p className="text-[#EAF2FF] mt-1">{u.note}</p>
                    </div>
                  ))}
                  <form onSubmit={addUpdate} className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1 text-xs">
                    <input required value={updateForm.source} onChange={(e) => setUpdateForm({ ...updateForm, source: e.target.value })} placeholder="Official source" className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <input required value={updateForm.note} onChange={(e) => setUpdateForm({ ...updateForm, note: e.target.value })} placeholder="Update received..." className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <button type="submit" className="rounded border border-[#00E5FF] bg-[#00E5FF]/10 text-[#00E5FF] font-semibold px-3 py-1.5">
                      Log Official Update
                    </button>
                  </form>
                </div>

                {/* Evidence Attachments */}
                <div className="space-y-2 pt-2 border-t border-[#1E3A5F]">
                  <h4 className="text-xs font-semibold uppercase text-[#00E5FF]">Evidence Attachments (SHA-256)</h4>
                  {(selected.evidence_items || []).map((it: any) => (
                    <div key={it.id} className="rounded bg-[#071426] border border-[#1E3A5F] p-2.5 text-[11px]">
                      <div className="font-semibold text-[#EAF2FF]">{it.title} — {it.filename}</div>
                      <div className="font-mono text-[#20C997] break-all">SHA-256: {it.sha256}</div>
                    </div>
                  ))}
                  <form onSubmit={attachEvidence} className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1 text-xs">
                    <input required value={evForm.title} onChange={(e) => setEvForm({ ...evForm, title: e.target.value })} placeholder="Evidence title" className="rounded border border-[#1E3A5F] bg-[#071426] px-2.5 py-1.5 text-[#EAF2FF]" />
                    <input type="file" onChange={(e) => setEvFile(e.target.files?.[0] || null)} className="rounded border border-[#1E3A5F] bg-[#071426] px-2 py-1 text-[11px] text-[#A8B7CA]" />
                    <button type="submit" className="inline-flex items-center justify-center gap-1 rounded border border-[#20C997] bg-[#20C997]/10 text-[#20C997] font-semibold px-3 py-1.5">
                      <Upload className="h-3.5 w-3.5" /> Attach & Hash
                    </button>
                  </form>
                </div>
              </>
            ) : (
              <div className="py-10 text-center text-xs text-[#A8B7CA]">Select or create a CEIR case record to manage updates and evidence.</div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
};
