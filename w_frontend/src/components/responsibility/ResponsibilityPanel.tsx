import { ArrowRightLeft, UserCheck } from 'lucide-react'
import type { ResponsibilitySnapshot } from '../../types'
import { handoffLabel } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'

interface ResponsibilityPanelProps {
  responsibility: ResponsibilitySnapshot
}

function handoffTone(status: ResponsibilitySnapshot['handoffStatus']) {
  switch (status) {
    case 'completed':
    case 'owned':
      return 'success' as const
    case 'handed_off':
      return 'info' as const
    case 'awaiting_handoff':
      return 'warning' as const
    case 'blocked':
      return 'danger' as const
    default:
      return 'neutral' as const
  }
}

export function ResponsibilityPanel({ responsibility }: ResponsibilityPanelProps) {
  return (
    <Card className="h-full">
      <CardHeader
        title="Responsibility"
        subtitle="Task ownership and handoff before the supplier deadline"
      />

      <div className="space-y-3">
        <div className="flex items-start gap-3 rounded-md border border-border-subtle p-3">
          <UserCheck className="mt-0.5 h-4 w-4 text-navy-600" />
          <div>
            <p className="text-xs font-medium tracking-wide text-muted uppercase">
              Task owner
            </p>
            <p className="mt-1 text-sm font-semibold text-navy-950">
              {responsibility.taskOwner}
            </p>
            <p className="text-xs text-muted">{responsibility.ownerRole}</p>
          </div>
        </div>

        <div className="flex items-start justify-between gap-3 rounded-md border border-border-subtle p-3">
          <div className="flex items-start gap-3">
            <ArrowRightLeft className="mt-0.5 h-4 w-4 text-navy-600" />
            <div>
              <p className="text-xs font-medium tracking-wide text-muted uppercase">
                Handoff status
              </p>
              <p className="mt-1 text-sm text-navy-900">
                {responsibility.handoffTo
                  ? `Next: ${responsibility.handoffTo}`
                  : 'No handoff pending'}
              </p>
            </div>
          </div>
          <Badge tone={handoffTone(responsibility.handoffStatus)}>
            {handoffLabel(responsibility.handoffStatus)}
          </Badge>
        </div>

        <div className="rounded-md border border-border-subtle p-3">
          <p className="text-xs font-medium tracking-wide text-muted uppercase">
            Due time
          </p>
          <p className="mt-1 font-mono text-sm font-semibold text-navy-950">
            {responsibility.dueTime}
          </p>
          <p className="mt-2 text-sm leading-relaxed text-navy-800">
            {responsibility.taskDescription}
          </p>
        </div>

        {responsibility.blockers.length > 0 ? (
          <div className="rounded-md border border-amber-200 bg-warning-bg p-3">
            <p className="text-xs font-semibold tracking-wide text-warning uppercase">
              Blockers
            </p>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-sm text-navy-800">
              {responsibility.blockers.map((blocker) => (
                <li key={blocker}>{blocker}</li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-xs text-success">No open blockers for this task.</p>
        )}
      </div>
    </Card>
  )
}
