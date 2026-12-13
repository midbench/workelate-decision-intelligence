import type { ReminderSnapshot } from '../../types'
import { formatTimestamp, reminderActionLabel } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'

interface ReminderPanelProps {
  reminder: ReminderSnapshot
  replayMessage?: string | null
}

function actionTone(action: ReminderSnapshot['action']) {
  switch (action) {
    case 'create':
      return 'info' as const
    case 'keep':
      return 'success' as const
    case 'replace':
      return 'warning' as const
    case 'cancel':
      return 'danger' as const
    default:
      return 'neutral' as const
  }
}

export function ReminderPanel({ reminder, replayMessage }: ReminderPanelProps) {
  return (
    <Card className="h-full">
      <CardHeader
        title="Reminder"
        subtitle="Create, keep, replace or cancel — no emails are sent"
        action={
          <Badge tone={actionTone(reminder.action)}>
            {reminderActionLabel(reminder.action)}
          </Badge>
        }
      />

      <div className="space-y-3">
        <div className="rounded-md border border-border-subtle bg-slate-50 p-3">
          <p className="text-sm font-semibold text-navy-950">{reminder.statusLabel}</p>
          <p className="mt-1 text-sm leading-relaxed text-muted">{reminder.rationale}</p>
        </div>

        <dl className="grid gap-2 text-sm">
          <div className="flex justify-between gap-3 border-b border-border-subtle py-2">
            <dt className="text-muted">Recipient</dt>
            <dd className="font-mono text-xs text-navy-900">{reminder.recipient}</dd>
          </div>
          <div className="flex justify-between gap-3 border-b border-border-subtle py-2">
            <dt className="text-muted">Subject</dt>
            <dd className="text-right text-navy-900">{reminder.subject}</dd>
          </div>
          <div className="flex justify-between gap-3 py-2">
            <dt className="text-muted">Last action</dt>
            <dd className="text-navy-900">
              {reminder.lastActionAt
                ? formatTimestamp(reminder.lastActionAt)
                : 'Not yet recorded'}
            </dd>
          </div>
        </dl>

        <p className="text-xs text-muted">
          Replay is {reminder.replaySafe ? 'safe' : 'not available'} — replaying the same
          timestamp will not create duplicate reminders.
        </p>

        {replayMessage ? (
          <p className="rounded-md border border-teal-200 bg-success-bg px-3 py-2 text-xs text-success">
            {replayMessage}
          </p>
        ) : null}

        <a
          href="#reminder-activity"
          className="inline-flex text-xs font-medium text-navy-700 underline-offset-2 hover:underline"
        >
          View Reminder Activity (idempotency)
        </a>
      </div>
    </Card>
  )
}
