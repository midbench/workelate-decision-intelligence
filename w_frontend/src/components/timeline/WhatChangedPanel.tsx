import { ArrowRight, GitCompareArrows } from 'lucide-react'
import type { WhatChangedSnapshot } from '../../types'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'
import { EmptyState } from '../ui/EmptyState'

interface WhatChangedPanelProps {
  whatChanged: WhatChangedSnapshot | undefined
}

function displayValue(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? 'true' : 'false'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function WhatChangedPanel({ whatChanged }: WhatChangedPanelProps) {
  if (!whatChanged) {
    return (
      <Card>
        <CardHeader title="What changed?" subtitle="Diff vs previous simulated checkpoint" />
        <EmptyState
          title="Intelligence unavailable"
          description="No checkpoint diff was returned for this timestamp."
        />
      </Card>
    )
  }

  const { current } = whatChanged

  return (
    <Card>
      <CardHeader
        title="What changed?"
        subtitle={
          whatChanged.isFirstCheckpoint
            ? `${whatChanged.currentLabel} · opening checkpoint`
            : `${whatChanged.previousLabel} → ${whatChanged.currentLabel}`
        }
        action={<Badge tone="navy">Engine diff</Badge>}
      />

      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        <StateChip label="Reservation" value={displayValue(current.reservationState)} />
        <StateChip label="Owner" value={displayValue(current.owner)} mono />
        <StateChip label="Recommended action" value={displayValue(current.action)} />
        <StateChip label="Overall cleared" value={displayValue(current.cleared)} />
        <StateChip label="Receipt" value={displayValue(current.receipt)} mono />
        <StateChip label="Quote" value={displayValue(current.quote)} mono />
      </div>

      <p className="mb-3 text-sm leading-relaxed text-navy-800">{whatChanged.summary}</p>

      {whatChanged.isFirstCheckpoint ? (
        <EmptyState
          title="No prior checkpoint"
          description="Advance the timeline to see field-level changes derived from engine snapshots."
        />
      ) : whatChanged.changes.length === 0 && whatChanged.newEvidenceCount === 0 ? (
        <EmptyState
          title="No material changes"
          description="Engine fields and available evidence IDs match the previous checkpoint."
        />
      ) : (
        <div className="space-y-3">
          {whatChanged.changes.length > 0 ? (
            <ul className="divide-y divide-border-subtle overflow-hidden rounded-md border border-border">
              {whatChanged.changes.map((change) => (
                <li
                  key={change.field}
                  className="flex flex-col gap-1 bg-canvas px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <span className="text-xs font-semibold tracking-wide text-navy-700 uppercase">
                    {change.field}
                  </span>
                  <span className="flex flex-wrap items-center gap-2 text-sm text-navy-900">
                    <span className="font-mono text-xs text-muted">
                      {displayValue(change.from)}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5 text-muted" aria-hidden />
                    <span className="font-mono text-xs font-medium text-navy-900">
                      {displayValue(change.to)}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          ) : null}

          {whatChanged.newEvidenceCount > 0 ? (
            <div className="rounded-md border border-border-subtle bg-canvas px-3 py-3">
              <div className="mb-2 flex items-center gap-2">
                <GitCompareArrows className="h-4 w-4 text-navy-700" aria-hidden />
                <p className="text-xs font-semibold tracking-wide text-navy-700 uppercase">
                  Newly available evidence ({whatChanged.newEvidenceCount})
                </p>
              </div>
              <ul className="flex flex-wrap gap-1.5">
                {whatChanged.newEvidenceIds.map((id) => (
                  <li key={id}>
                    <span className="rounded border border-border bg-surface px-2 py-0.5 font-mono text-[11px] text-navy-800">
                      {id}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </Card>
  )
}

function StateChip({
  label,
  value,
  mono,
}: {
  label: string
  value: string
  mono?: boolean
}) {
  return (
    <div className="rounded-md border border-border-subtle bg-slate-50 px-3 py-2">
      <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">{label}</p>
      <p className={`mt-1 truncate text-sm text-navy-900 ${mono ? 'font-mono text-xs' : ''}`}>
        {value}
      </p>
    </div>
  )
}
