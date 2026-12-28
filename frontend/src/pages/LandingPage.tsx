import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  FileText,
  Globe,
  Lock,
  Network,
  Phone,
  Shield,
  Smartphone,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  const capabilities = [
    { icon: Phone, title: 'Phone Intelligence', desc: 'E.164 numbering-plan validation, carrier prefix & authorized HLR/CNAM attribution.' },
    { icon: Smartphone, title: 'IMEI & TAC Intelligence', desc: '15-digit Luhn verification, GSMA TAC model specs & authorized blacklist status.' },
    { icon: Globe, title: 'Domain, IP & Email OSINT', desc: 'Live DNS, SPF/DKIM/DMARC, RDAP, TLS inspection, crt.sh CT logs & ASN routing.' },
    { icon: Users, title: 'Social & Digital Footprint', desc: 'Publicly accessible profile verification across 8 platforms without bypassing logins.' },
    { icon: Network, title: 'Entity Correlation', desc: 'Independent-source verification, duplicate detection, and conflict flagging.' },
    { icon: FileText, title: '7-Page PDF Dossiers', desc: 'Print-ready A4 dark-navy forensic reports with SHA-256 verification IDs.' },
  ];

  return (
    <div className="min-h-screen bg-[#071426] text-[#EAF2FF]">
      {/* Navbar */}
      <header className="border-b border-[#1E3A5F] bg-[#0D1D33]/80 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-[#00E5FF]/15 border border-[#00E5FF]/40 flex items-center justify-center text-[#00E5FF]">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <span className="font-bold tracking-wider text-sm">ISTARON INTELLIGENCE</span>
              <span className="hidden sm:block text-[10px] tracking-widest text-[#00E5FF]">
                DIGITAL INVESTIGATION PLATFORM
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Link to="/docs" className="text-xs text-[#A8B7CA] hover:text-[#EAF2FF] px-3 py-1.5">
              Documentation
            </Link>
            {user ? (
              <Link
                to="/dashboard"
                className="rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426] hover:bg-[#00E5FF]/90"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/auth/login"
                  className="rounded-lg border border-[#1E3A5F] px-4 py-2 text-xs font-medium text-[#EAF2FF] hover:border-[#00E5FF]"
                >
                  Sign In
                </Link>
                <Link
                  to="/auth/register"
                  className="rounded-lg bg-[#00E5FF] px-4 py-2 text-xs font-semibold text-[#071426] hover:bg-[#00E5FF]/90"
                >
                  Launch Platform
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-7xl mx-auto px-6 py-20 grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
        <div className="space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#00E5FF]/30 bg-[#00E5FF]/10 px-3 py-1 text-xs font-medium text-[#00E5FF]">
            <Lock className="h-3.5 w-3.5" /> Authorized Multi-Source OSINT Architecture
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight leading-tight">
            One Search. <br />
            Multiple Intelligence Sources. <br />
            <span className="text-[#00E5FF]">One Consolidated Report.</span>
          </h1>
          <p className="text-sm sm:text-base text-[#A8B7CA] leading-relaxed max-w-xl">
            ISTARON INTELLIGENCE is an enterprise cyber-intelligence and digital investigation platform
            combining phone metadata, IMEI/TAC verification, email & domain telemetry, network OSINT,
            entity correlation, and automated seven-page forensic PDF dossiers.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link
              to={user ? '/investigate' : '/auth/register'}
              className="inline-flex items-center gap-2 rounded-lg bg-[#00E5FF] px-5 py-3 text-sm font-semibold text-[#071426] hover:bg-[#00E5FF]/90 transition-colors"
            >
              Start Investigation <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/auth/login"
              className="inline-flex items-center gap-2 rounded-lg border border-[#1E3A5F] bg-[#11243B] px-5 py-3 text-sm font-medium text-[#EAF2FF] hover:border-[#00E5FF]"
            >
              Investigator Sign In
            </Link>
          </div>
        </div>

        {/* Live Telemetry Preview Card */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#0D1D33] p-6 space-y-4 shadow-2xl">
          <div className="flex items-center justify-between border-b border-[#1E3A5F] pb-3">
            <span className="text-xs font-mono text-[#00E5FF]">ISTARON-PIPELINE // 10-STAGE ENGINE</span>
            <span className="rounded-full bg-[#20C997]/15 px-2.5 py-0.5 text-[10px] font-semibold text-[#20C997]">
              ZERO FABRICATION
            </span>
          </div>
          <div className="space-y-2.5 text-xs">
            {[
              '1. Input Validation & Syntax Parsing (E.164, Luhn, RFC, CIDR)',
              '2. Concurrent Authorized Provider Execution',
              '3. Record Normalization & Duplicate Detection',
              '4. Independent-Source Entity Correlation',
              '5. Seven-Page A4 PDF Dossier Generation',
            ].map((step) => (
              <div key={step} className="flex items-center gap-2.5 rounded-lg bg-[#11243B] px-3.5 py-2.5 border border-[#1E3A5F]/60">
                <CheckCircle2 className="h-4 w-4 text-[#20C997] shrink-0" />
                <span>{step}</span>
              </div>
            ))}
          </div>
          <div className="rounded-lg bg-[#071426] p-3 border border-[#1E3A5F] text-[11px] text-[#A8B7CA]">
            Non-Government Platform Notice: ISTARON queries only public records, deterministic standards,
            and user-configured authorized APIs. Unavailable fields are explicitly marked <code className="text-[#00E5FF]">UNAVAILABLE</code>.
          </div>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="max-w-7xl mx-auto px-6 py-12 border-t border-[#1E3A5F]">
        <h2 className="text-xl font-bold mb-6">Integrated Intelligence Modules</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {capabilities.map((cap) => {
            const Icon = cap.icon;
            return (
              <div key={cap.title} className="rounded-xl border border-[#1E3A5F] bg-[#11243B] p-5 space-y-2">
                <div className="h-9 w-9 rounded-lg bg-[#00E5FF]/10 border border-[#00E5FF]/30 flex items-center justify-center text-[#00E5FF]">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-semibold text-[#EAF2FF]">{cap.title}</h3>
                <p className="text-xs text-[#A8B7CA] leading-relaxed">{cap.desc}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
};
