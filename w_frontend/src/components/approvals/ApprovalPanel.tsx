import type { ApprovalItem, ApprovalSnapshot } from '../../types'
import { approvalLabel, formatTimestamp } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'

interface ApprovalPanelProps {
  approvals: ApprovalSnapshot
}

function toneFor(status: ApprovalItem['status']) {
  switch (status) {
    case 'approved':
      return 'success' as const
    case 'requested':
      return 'info' as const
    case 'pending':
      return 'warning' as const
    case 'rejected':
    case 'expired':
      return 'danger' as const
    default:
      return 'neutral' as const
  }
}

export function ApprovalPanel({ approvals }: ApprovalPanelProps) {
  return (
    <Card className="h-full">
      <CardHeader
        title="Approvals"
        subtitle="Policy gates required before supplier confirmation"
      />

      <div className="mb-4 rounded-md border border-border-subtle bg-slate-50 p-3">
        <p className="text-xs font-semibold tracking-wide text-navy-600 uppercase">
          Current policy
        </p>
        <p className="mt-1 text-sm text-navy-900">{approvals.currentPolicy}</p>
        <p className="mt-1 font-mono text-xs text-muted">{approvals.policyReference}</p>
      </div>

      <ul className="space-y-2.5">
        {approvals.items.map((item) => (
          <li
            key={item.id}
            className="flex items-start justify-between gap-3 rounded-md border border-border-subtle px-3 py-2.5"
          >
            <div className="min-w-0">
              <p className="text-sm font-medium text-navy-900">{item.label}</p>
              {item.actor ? (
                <p className="mt-0.5 text-xs text-muted">{item.actor}</p>
              ) : null}
              {item.detail ? (
                <p className="mt-1 text-xs leading-relaxed text-muted">{item.detail}</p>
              ) : null}
              {item.updatedAt ? (
                <p className="mt-1 text-[11px] text-muted">
                  Updated {formatTimestamp(item.updatedAt)}
                </p>
              ) : null}
            </div>
            <Badge tone={toneFor(item.status)}>{approvalLabel(item.status)}</Badge>
          </li>
        ))}
      </ul>
    </Card>
  )
}
