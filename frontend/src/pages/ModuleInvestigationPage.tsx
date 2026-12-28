import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Search, ShieldAlert, Play } from 'lucide-react';
import { Layout } from '../components/Layout';
import { InvestigationResultsView } from '../components/InvestigationRunner';
import { apiRequest } from '../lib/api';

const CATEGORY_META: Record<
  string,
  {
    title: string;
    placeholder: string;
    helper: string;
    showCountry?: boolean;
    showIfsc?: boolean;
  }
> = {
  phone: {
    title: 'Phone Number Intelligence',
    placeholder: '+14155552671 or +919876543210',
    helper: 'E.164 or national format. Uses libphonenumber + optional authorized carrier/CNAM providers.',
    showCountry: true,
  },
  imei: {
    title: 'IMEI & Device Intelligence',
    placeholder: '353915101234561',
    helper: '15-digit IMEI. Validates Luhn checksum, extracts 8-digit TAC, and queries authorized blacklist APIs if configured.',
  },
  email: {
    title: 'Email Intelligence',
    placeholder: 'security@example.com',
    helper: 'Validates format and inspects live MX, SPF, DKIM, DMARC, domain RDAP, and optional HIBP breach API.',
  },
  username: {
    title: 'Digital Footprint & Social Media OSINT',
    placeholder: 'torvalds',
    helper: 'Checks publicly accessible profiles across GitHub, Reddit, YouTube, Telegram, Instagram, X, LinkedIn, Facebook.',
  },
  ip: {
    title: 'IP Network Intelligence',
    placeholder: '8.8.8.8 or 2001:4860:4860::8888',
    helper: 'IPv4/IPv6 validation, reverse DNS (PTR), ASN/ISP routing, and estimated network geolocation.',
  },
  domain: {
    title: 'Domain & Infrastructure Intelligence',
    placeholder: 'example.com',
    helper: 'Live DNS (A/AAAA/MX/NS/TXT), RDAP registration, TLS certificate inspection, and crt.sh CT logs.',
  },
  vehicle: {
    title: 'Vehicle Intelligence',
    placeholder: '1HGCM82633A004352 (VIN) or MH12AB1234',
    helper: 'ISO 3779 VIN checksum & NHTSA vPIC decoding, or regional plate syntax validation.',
  },
  upi: {
    title: 'UPI & Financial Metadata',
    placeholder: 'merchant@okicici',
    helper: 'UPI VPA syntax validation, PSP handle mapping, and optional Razorpay open IFSC bank branch lookup.',
    showIfsc: true,
  },
  multi: {
    title: 'Multi-Source Investigation Orchestrator',
    placeholder: 'Enter primary identifier (or fill secondary targets below)',
    helper: 'Executes selected OSINT modules concurrently, normalizes records, detects duplicates/conflicts, and correlates entities.',
  },
};

export const ModuleInvestigationPage: React.FC<{
  defaultCategory?: string;
  pageTitle?: string;
}> = ({ defaultCategory = 'multi', pageTitle }) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialId = searchParams.get('id');
  const initialQ = searchParams.get('q') || '';

  const [category, setCategory] = useState(defaultCategory);
  const [identifier, setIdentifier] = useState(initialQ);
  const [country, setCountry] = useState('');
  const [ifscCode, setIfscCode] = useState('');
  const [purpose, setPurpose] = useState('Authorized Cyber Threat & OSINT Investigation');
  const [authorized, setAuthorized] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(initialId);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // Multi-source secondary inputs
  const [multiTargets, setMultiTargets] = useState<Record<string, string>>({
    phone: '',
    imei: '',
    email: '',
    domain: '',
    ip: '',
    social: '',
  });

  useEffect(() => {
    setCategory(defaultCategory);
    setActiveId(searchParams.get('id'));
  }, [defaultCategory, searchParams]);

  const meta = CATEGORY_META[category] || CATEGORY_META.multi;

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!authorized) {
      setError('You must confirm investigation authorization before executing.');
      return;
    }
    setSubmitting(true);
    try {
      const payload: any = {
        category,
        identifier: identifier.trim() || Object.values(multiTargets).find((v) => v.trim()) || 'multi-target',
        country: country.trim() || null,
        ifsc_code: ifscCode.trim() || null,
        purpose: purpose.trim(),
        authorization_confirmed: authorized,
      };
      if (category === 'multi') {
        const filtered = Object.fromEntries(
          Object.entries(multiTargets).filter(([, v]) => v.trim().length > 0)
        );
        if (Object.keys(filtered).length > 0) {
          payload.secondary_identifiers = filtered;
        }
      }
      const res = await apiRequest<{ id: string }>('/investigations', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      setActiveId(res.id);
      setSearchParams({ id: res.id });
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Layout title={pageTitle || meta.title}>
      <div className="space-y-6">
        <div className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-[#EAF2FF]">{meta.title}</h2>
              <p className="text-xs text-[#A8B7CA] mt-0.5">{meta.helper}</p>
            </div>
            {defaultCategory === 'multi' && (
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#00E5FF] font-medium"
              >
                <option value="multi">Multi-Source Orchestrator</option>
                <option value="phone">Mobile Number</option>
                <option value="imei">IMEI</option>
                <option value="email">Email Address</option>
                <option value="username">Username / Social</option>
                <option value="ip">IP Address</option>
                <option value="domain">Domain</option>
                <option value="vehicle">Vehicle Registration / VIN</option>
                <option value="upi">UPI ID</option>
              </select>
            )}
          </div>

          {error && (
            <div className="rounded-lg border border-[#FF5252]/40 bg-[#FF5252]/10 p-3 text-xs text-[#FF5252]">
              {error}
            </div>
          )}

          <form onSubmit={handleLaunch} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="md:col-span-2">
                <label className="block text-xs text-[#A8B7CA] mb-1">Target Identifier</label>
                <div className="relative">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-[#A8B7CA]" />
                  <input
                    type="text"
                    required={category !== 'multi'}
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder={meta.placeholder}
                    className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] pl-9 pr-3 py-2 text-sm text-[#EAF2FF] font-mono focus:border-[#00E5FF] focus:outline-none"
                  />
                </div>
              </div>

              {meta.showCountry && (
                <div>
                  <label className="block text-xs text-[#A8B7CA] mb-1">Country Region</label>
                  <select
                    value={country}
                    onChange={(e) => setCountry(e.target.value)}
                    className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF] font-mono"
                  >
                    <option value="">Auto-detect</option>
                    <option value="IN">IN (+91 India)</option>
                    <option value="US">US (+1 USA/Canada)</option>
                    <option value="GB">GB (+44 UK)</option>
                    <option value="AE">AE (+971 UAE)</option>
                    <option value="SG">SG (+65 Singapore)</option>
                    <option value="AU">AU (+61 Australia)</option>
                    <option value="DE">DE (+49 Germany)</option>
                  </select>
                </div>
              )}

              {meta.showIfsc && (
                <div>
                  <label className="block text-xs text-[#A8B7CA] mb-1">IFSC Code (Optional)</label>
                  <input
                    type="text"
                    maxLength={11}
                    value={ifscCode}
                    onChange={(e) => setIfscCode(e.target.value.toUpperCase())}
                    placeholder="SBIN0000001"
                    className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF] font-mono"
                  />
                </div>
              )}

              {!meta.showCountry && !meta.showIfsc && (
                <div>
                  <label className="block text-xs text-[#A8B7CA] mb-1">Investigation Purpose</label>
                  <input
                    type="text"
                    required
                    value={purpose}
                    onChange={(e) => setPurpose(e.target.value)}
                    className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-sm text-[#EAF2FF]"
                  />
                </div>
              )}
            </div>

            {category === 'multi' && (
              <div className="space-y-2 pt-2 border-t border-[#1E3A5F]">
                <div className="text-[11px] text-[#00E5FF]">
                  Smart Auto-Routing: A single identifier is automatically routed only to its matching module(s) instead of blindly running unrelated checks. Fill optional secondary targets below for a multi-target scan.
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {Object.entries(multiTargets).map(([key, val]) => (
                  <div key={key}>
                    <label className="block text-[11px] uppercase text-[#A8B7CA] mb-1">{key} Target (Optional)</label>
                    <input
                      type="text"
                      value={val}
                      onChange={(e) => setMultiTargets({ ...multiTargets, [key]: e.target.value })}
                      placeholder={`Optional ${key} input`}
                      className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#EAF2FF] font-mono"
                    />
                  </div>
                ))}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
              <label className="flex items-center gap-2 text-xs text-[#A8B7CA]">
                <input
                  type="checkbox"
                  checked={authorized}
                  onChange={(e) => setAuthorized(e.target.checked)}
                  className="accent-[#00E5FF]"
                />
                <ShieldAlert className="h-3.5 w-3.5 text-[#FFB020]" />
                <span>I confirm lawful authorization for this OSINT lookup.</span>
              </label>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-lg bg-[#00E5FF] px-5 py-2 text-xs font-semibold text-[#071426] hover:bg-[#00E5FF]/90 disabled:opacity-60"
              >
                <Play className="h-3.5 w-3.5" />
                {submitting ? 'Launching...' : 'Run Intelligence Scan'}
              </button>
            </div>
          </form>
        </div>

        {activeId && <InvestigationResultsView investigationId={activeId} />}
      </div>
    </Layout>
  );
};
