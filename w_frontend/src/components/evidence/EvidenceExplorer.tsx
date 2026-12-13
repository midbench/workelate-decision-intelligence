import { Fragment, useEffect, useMemo, useState } from 'react'
import clsx from 'clsx'
import { ChevronDown } from 'lucide-react'
import type {
  EvidenceCategory,
  EvidenceInsight,
  EvidenceSnapshot,
} from '../../types'
import {
  evidenceCategoryLabel,
  formatTimestamp,
  recordStatusLabel,
} from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'
import { EmptyState } from '../ui/EmptyState'

interface EvidenceExplorerProps {
  evidence: EvidenceSnapshot
  insights?: EvidenceInsight[]
  /** Expand a record when navigating from Chief AI / alerts. */
  focusRecordId?: string | null
}

function statusTone(status: string) {
  switch (status) {
    case 'verified':
      return 'success' as const
    case 'flagged':
      return 'danger' as const
    case 'pending':
      return 'warning' as const
    case 'active':
      return 'info' as const
    default:
      return 'neutral' as const
  }
}

function verdictTone(verdict: string) {
  switch (verdict) {
    case 'accepted':
      return 'success' as const
    case 'rejected':
      return 'danger' as const
    case 'supporting':
      return 'info' as const
    default:
      return 'neutral' as const
  }
}

export function EvidenceExplorer({
  evidence,
  insights = [],
  focusRecordId = null,
}: EvidenceExplorerProps) {
  const [active, setActive] = useState<EvidenceCategory | 'all'>('all')
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [showInsights, setShowInsights] = useState(true)

  useEffect(() => {
    if (!focusRecordId) return
    const match = evidence.records.find(
      (r) => r.id === focusRecordId || r.sourceId === focusRecordId,
    )
    if (!match) return
    setActive('all')
    setExpandedId(match.id)
    // Scroll after expand paints.
    requestAnimationFrame(() => {
      document.getElementById(`evidence-record-${match.id}`)?.scrollIntoView({
        block: 'nearest',
        behavior: 'smooth',
      })
    })
  }, [focusRecordId, evidence.records])

  const insightById = useMemo(() => {
    const map = new Map<string, EvidenceInsight[]>()
    for (const insight of insights) {
      if (!insight.recordId) continue
      const list = map.get(insight.recordId) ?? []
      list.push(insight)
      map.set(insight.recordId, list)
    }
    return map
  }, [insights])

  const filtered = useMemo(() => {
    if (active === 'all') return evidence.records
    return evidence.records.filter((r) => r.category === active)
  }, [active, evidence.records])

  const counts = useMemo(() => {
    const map = Object.fromEntries(
      evidence.categories.map((c) => [c, 0]),
    ) as Record<EvidenceCategory, number>
    for (const record of evidence.records) {
      map[record.category] += 1
    }
    return map
  }, [evidence])

  return (
    <Card>
      <CardHeader
        title="Evidence explorer"
        subtitle={`${evidence.totalCount} records · intelligence grounded in engine IDs`}
        action={
          insights.length > 0 ? (
            <button
              type="button"
              className="text-xs font-medium text-navy-700 underline-offset-2 hover:underline"
              onClick={() => setShowInsights((v) => !v)}
            >
              {showInsights ? 'Hide intelligence' : 'Show intelligence'}
            </button>
          ) : undefined
        }
      />

      {showInsights && insights.length > 0 ? (
        <div className="mb-5 space-y-2">
          <p className="text-xs font-semibold tracking-wide text-navy-700 uppercase">
            Evidence intelligence
          </p>
          <ul className="grid gap-2 lg:grid-cols-2">
            {insights.map((insight, index) => (
              <li
                key={`${insight.decision}-${insight.recordId ?? 'none'}-${index}`}
                className="rounded-md border border-border-subtle bg-slate-50 px-3 py-2.5"
              >
                <div className="mb-1.5 flex flex-wrap items-center gap-2">
                  <Badge tone={verdictTone(insight.verdict)}>{insight.verdict}</Badge>
                  {insight.isBookingDeskReceipt ? (
                    <Badge tone="success">Booking-desk receipt</Badge>
                  ) : null}
                  {insight.isOrdinarySupplierMail ? (
                    <Badge tone="warning">Ordinary supplier mail</Badge>
                  ) : null}
                </div>
                <p className="text-sm font-medium text-navy-900">{insight.decision}</p>
                <p className="mt-1 font-mono text-[11px] text-navy-700">
                  {insight.sourceId ?? insight.recordId ?? '—'}
                  {insight.recordType ? ` · ${insight.recordType}` : ''}
                  {insight.timestamp ? ` · ${formatTimestamp(insight.timestamp)}` : ''}
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-muted">{insight.reason}</p>
                <p className="mt-1 text-xs leading-relaxed text-navy-800">
                  Impact: {insight.impact}
                </p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="mb-4 flex flex-wrap gap-2">
        <FilterChip
          label="All"
          count={evidence.totalCount}
          active={active === 'all'}
          onClick={() => setActive('all')}
        />
        {evidence.categories.map((category) => (
          <FilterChip
            key={category}
            label={evidenceCategoryLabel(category)}
            count={counts[category]}
            active={active === category}
            onClick={() => setActive(category)}
          />
        ))}
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No evidence in this group"
          description="Try another category or advance the simulated timeline."
        />
      ) : (
        <div className="overflow-x-auto rounded-md border border-border">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-canvas text-xs tracking-wide text-muted uppercase">
              <tr>
                <th className="w-8 px-2 py-2.5" aria-hidden />
                <th className="px-3 py-2.5 font-semibold">Source ID</th>
                <th className="px-3 py-2.5 font-semibold">Record</th>
                <th className="px-3 py-2.5 font-semibold">Timestamp</th>
                <th className="px-3 py-2.5 font-semibold">Sender</th>
                <th className="px-3 py-2.5 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((record) => {
                const open = expandedId === record.id
                const linked = insightById.get(record.id) ?? []
                return (
                  <Fragment key={record.id}>
                    <tr
                      id={`evidence-record-${record.id}`}
                      className="border-t border-border-subtle align-top hover:bg-navy-50/40"
                    >
                      <td className="px-2 py-3">
                        <button
                          type="button"
                          className="rounded p-0.5 text-muted hover:bg-navy-100 hover:text-navy-900"
                          aria-expanded={open}
                          aria-label={open ? 'Collapse evidence' : 'Expand evidence'}
                          onClick={() => setExpandedId(open ? null : record.id)}
                        >
                          <ChevronDown
                            className={clsx(
                              'h-4 w-4 transition-transform',
                              open && 'rotate-180',
                            )}
                          />
                        </button>
                      </td>
                      <td className="px-3 py-3 font-mono text-xs text-navy-700">
                        {record.sourceId}
                      </td>
                      <td className="px-3 py-3">
                        <p className="font-medium text-navy-900">{record.title}</p>
                        <p className="mt-0.5 text-xs text-muted">
                          {evidenceCategoryLabel(record.category)}
                          {linked.length > 0
                            ? ` · ${linked.length} intelligence link${linked.length > 1 ? 's' : ''}`
                            : ''}
                        </p>
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap text-xs text-muted">
                        {formatTimestamp(record.timestamp)}
                      </td>
                      <td className="px-3 py-3 text-xs text-navy-800">{record.sender}</td>
                      <td className="px-3 py-3">
                        <Badge tone={statusTone(record.status)}>
                          {recordStatusLabel(record.status)}
                        </Badge>
                      </td>
                    </tr>
                    {open ? (
                      <tr className="border-t border-border-subtle bg-canvas">
                        <td colSpan={6} className="px-4 py-3">
                          <p className="text-sm leading-relaxed text-navy-800">
                            {record.summary}
                          </p>
                          {record.category === 'handoffs' ? (
                            <dl className="mt-2 grid gap-1 text-xs text-navy-800 sm:grid-cols-2">
                              <div>
                                <dt className="text-muted">Handoff status</dt>
                                <dd className="font-medium">
                                  {record.handoffStatus || record.status}
                                </dd>
                              </div>
                              <div>
                                <dt className="text-muted">Sender / origin</dt>
                                <dd className="font-medium">{record.sender}</dd>
                              </div>
                              <div>
                                <dt className="text-muted">Recipient</dt>
                                <dd className="font-medium">
                                  {record.recipientName || '—'}
                                  {record.recipientId
                                    ? ` (${record.recipientId})`
                                    : ''}
                                </dd>
                              </div>
                              <div>
                                <dt className="text-muted">Source ID</dt>
                                <dd className="font-mono">{record.sourceId}</dd>
                              </div>
                            </dl>
                          ) : null}
                          <p className="mt-2 font-mono text-[11px] text-muted">
                            Record ID: {record.id}
                          </p>
                          {linked.length > 0 ? (
                            <ul className="mt-3 space-y-2">
                              {linked.map((insight, idx) => (
                                <li
                                  key={`${insight.decision}-${idx}`}
                                  className="rounded border border-border bg-surface px-3 py-2"
                                >
                                  <div className="mb-1 flex flex-wrap gap-2">
                                    <Badge tone={verdictTone(insight.verdict)}>
                                      {insight.verdict}
                                    </Badge>
                                    <span className="text-xs font-medium text-navy-800">
                                      {insight.decision}
                                    </span>
                                  </div>
                                  <p className="text-xs text-muted">{insight.reason}</p>
                                  <p className="mt-1 text-xs text-navy-800">
                                    Impact: {insight.impact}
                                  </p>
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <p className="mt-2 text-xs text-muted">
                              No engine accept/reject annotation for this record at this
                              timestamp.
                            </p>
                          )}
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}

function FilterChip({
  label,
  count,
  active,
  onClick,
}: {
  label: string
  count: number
  active: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={clsx(
        'rounded-md border px-2.5 py-1 text-xs font-medium transition-colors',
        active
          ? 'border-navy-800 bg-navy-900 text-white'
          : 'border-border bg-surface text-navy-800 hover:bg-navy-50',
      )}
    >
      {label}
      <span className={clsx('ml-1.5', active ? 'text-navy-100' : 'text-muted')}>
        {count}
      </span>
    </button>
  )
}
