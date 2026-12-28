import React from 'react';

interface CorrelationItem {
  id: string;
  entity_type: string;
  entity_value: string;
  classification: string;
  confidence_score: number;
  sources: string[];
}

export const RelationshipGraph: React.FC<{
  rootLabel: string;
  correlations: CorrelationItem[];
}> = ({ rootLabel, correlations }) => {
  const nodes = correlations.slice(0, 8);
  const cx = 320;
  const cy = 150;
  const radius = 105;

  return (
    <div className="rounded-xl border border-[#1E3A5F] bg-[#071426] p-4">
      <div className="mb-2 flex items-center justify-between">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-[#00E5FF]">
          Entity Relationship Graph
        </h4>
        <span className="text-xs text-[#A8B7CA]">{nodes.length} linked nodes</span>
      </div>
      <svg viewBox="0 0 640 300" className="w-full h-64">
        {nodes.map((node, idx) => {
          const angle = (idx / Math.max(nodes.length, 1)) * Math.PI * 2 - Math.PI / 2;
          const nx = cx + Math.cos(angle) * radius * 1.6;
          const ny = cy + Math.sin(angle) * radius;
          const stroke =
            node.classification === 'VERIFIED'
              ? '#20C997'
              : node.classification === 'CONFLICTING'
              ? '#FF5252'
              : '#00E5FF';
          return (
            <g key={node.id}>
              <line x1={cx} y1={cy} x2={nx} y2={ny} stroke={stroke} strokeOpacity={0.45} strokeWidth={1.5} strokeDasharray={node.classification === 'VERIFIED' ? undefined : '4 3'} />
              <circle cx={nx} cy={ny} r={18} fill="#11243B" stroke={stroke} strokeWidth={1.8} />
              <text x={nx} y={ny + 3} textAnchor="middle" fill="#EAF2FF" fontSize="8.5" fontWeight="600">
                {node.entity_type.slice(0, 10).toUpperCase()}
              </text>
              <text x={nx} y={ny + 29} textAnchor="middle" fill="#A8B7CA" fontSize="8">
                {node.entity_value.length > 22 ? node.entity_value.slice(0, 20) + '…' : node.entity_value}
              </text>
            </g>
          );
        })}
        <circle cx={cx} cy={cy} r={30} fill="#0D1D33" stroke="#00E5FF" strokeWidth={2.5} />
        <text x={cx} y={cy - 2} textAnchor="middle" fill="#00E5FF" fontSize="8.5" fontWeight="700">
          TARGET
        </text>
        <text x={cx} y={cy + 10} textAnchor="middle" fill="#EAF2FF" fontSize="8">
          {rootLabel.length > 16 ? rootLabel.slice(0, 14) + '…' : rootLabel}
        </text>
      </svg>
    </div>
  );
};
