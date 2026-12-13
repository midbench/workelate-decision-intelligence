import type { ReactNode } from 'react'
import { Clock3, ShieldCheck, UserRound } from 'lucide-react'
import type { DecisionSnapshot, FinancialSnapshot } from '../../types'
import { bookingLabel, formatCurrency, percentLabel } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card } from '../ui/Card'

interface DecisionCardProps {
  decision: DecisionSnapshot
  financials: FinancialSnapshot
}

function bookingTone(status: DecisionSnapshot['bookingStatus']) {
  switch (status) {
    case 'confirmed':
      return 'success' as const
    case 'partially_confirmed':
      return 'info' as const
    case 'at_risk':
    case 'missed':
      return 'danger' as const
    case 'unconfirmed':
      return 'warning' as const
    default:
      return 'neutral' as const
  }
}

/**
 * `decision.urgency` is a presentation-only bucket from minutes until the
 * agreement cut-off (≤15 critical, ≤30 high, else medium). The countdown
 * already surfaces that information — do not show the raw "medium" label.
 */
export function DecisionCard({ decision, financials }: DecisionCardProps) {
  const increaseEmphasized = financials.percentageIncrease > 8

  return (
    <Card className="h-full overflow-hidden" padding="none">
      <div className="border-b border-border bg-slate-50 px-5 py-3.5 sm:px-6">
        <p className="text-[11px] font-semibold tracking-[0.1em] text-navy-600 uppercase">
          Primary decision
        </p>
        <p className="mt-1 text-sm text-muted">
          {decision.busesRequired} buses · {decision.location} · {decision.shift}
        </p>
      </div>

      <div className="px-5 py-4 sm:px-6 sm:py-5">
        <div className="rounded-md border border-navy-100 bg-navy-50/60 px-4 py-3.5">
          <div className="flex items-start gap-3">
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-navy-700" aria-hidden />
            <div className="min-w-0">
              <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
                Recommended action
              </p>
              <p className="mt-1 text-lg font-semibold tracking-tight text-navy-950 sm:text-xl">
                {decision.recommendedAction}
              </p>
              <p className="mt-1.5 text-sm leading-relaxed text-navy-800">
                {decision.recommendedActionDetail}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-3 grid gap-2.5 sm:grid-cols-3">
          <Metric
            label="Reservation"
            value={bookingLabel(decision.bookingStatus)}
            badge={
              <Badge tone={bookingTone(decision.bookingStatus)}>
                {bookingLabel(decision.bookingStatus)}
              </Badge>
            }
            hint="Engine follow-up state"
          />
          <Metric
            label="Current owner"
            value={decision.currentOwner}
            hint={decision.ownerRole}
            icon={<UserRound className="h-4 w-4 text-navy-600" />}
          />
          <Metric
            label="Supplier cut-off"
            value={decision.countdownLabel}
            hint={
              decision.deadlineAt
                ? `Agreement cut-off ${decision.deadlineAt}`
                : 'No agreement cut-off in this snapshot'
            }
            icon={<Clock3 className="h-4 w-4 text-navy-600" />}
          />
        </div>

        <div className="mt-3 rounded-md border border-border-subtle bg-slate-50 px-3 py-3">
          <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
            Financial impact
          </p>
          <div className="mt-2.5 grid grid-cols-2 gap-2 sm:grid-cols-4">
            <FinanceCell
              label="Original annual"
              value={formatCurrency(
                financials.originalAnnualCost,
                financials.currency,
              )}
            />
            <FinanceCell
              label="Current annual"
              value={formatCurrency(
                financials.currentAnnualCost,
                financials.currency,
              )}
            />
            <FinanceCell
              label="Proposed annual"
              value={formatCurrency(
                financials.proposedAnnualCost,
                financials.currency,
              )}
            />
            <FinanceCell
              label="Increase"
              value={percentLabel(financials.percentageIncrease)}
              emphasize={increaseEmphasized}
            />
          </div>
        </div>
      </div>
    </Card>
  )
}

function Metric({
  label,
  value,
  hint,
  icon,
  badge,
}: {
  label: string
  value: string
  hint?: string
  icon?: ReactNode
  badge?: ReactNode
}) {
  return (
    <div className="rounded-md border border-border-subtle bg-slate-50/80 p-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <p className="text-[11px] font-medium tracking-wide text-muted uppercase">{label}</p>
        {icon}
      </div>
      {badge ?? <p className="text-sm font-semibold text-navy-900">{value}</p>}
      {hint ? <p className="mt-1 text-xs text-muted">{hint}</p> : null}
      {badge ? <p className="sr-only">{value}</p> : null}
    </div>
  )
}

function FinanceCell({
  label,
  value,
  emphasize,
}: {
  label: string
  value: string
  emphasize?: boolean
}) {
  return (
    <div className="min-w-0">
      <p className="text-[10px] font-medium tracking-wide text-muted uppercase">{label}</p>
      <p
        className={`mt-1 truncate font-mono text-sm font-semibold tracking-tight ${
          emphasize ? 'text-warning' : 'text-navy-950'
        }`}
      >
        {value}
      </p>
    </div>
  )
}
