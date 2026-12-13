import { Bell, History, ShieldCheck } from 'lucide-react'
import type { ReminderActivitySnapshot, ReminderLifecycleStatus } from '../../types'
import { formatTimestamp } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'
import { EmptyState } from '../ui/EmptyState'

interface ReminderActivityPanelProps {
  activity?: ReminderActivitySnapshot | null
  replayMessage?: string | null
}

function statusTone(status: ReminderLifecycleStatus) {
  switch (status) {
    case 'resolved':
      return 'success' as const
    case 'created':
      return 'info' as const
    case 'stopped':
      return 'warning' as const
    case 'pending':
    default:
      return 'neutral' as const
  }
}

function outcomeTone(outcome: string) {
  switch (outcome) {
    case 'reused':
      return 'success' as const
    case 'recorded':
      return 'info' as const
    case 'updated':
      return 'warning' as const
    default:
      return 'neutral' as const
  }
}

export function ReminderActivityPanel({
  activity,
  replayMessage,
}: ReminderActivityPanelProps) {
  if (!activity) {
    return (
      <Card id="reminder-activity">
        <CardHeader
          title="Reminder activity"
          subtitle="Idempotent proposal state from SQLite"
        />
        <EmptyState
          title="No reminder activity"
          description="Replay a checkpoint to persist a proposal, or wait for dashboard activity data."
        />
      </Card>
    )
  }

  const idemp = activity.idempotency

  return (
    <Card id="reminder-activity" className="overflow-hidden" padding="none">
      <div className="border-b border-border bg-slate-50 px-5 py-3.5 sm:px-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-navy-700" aria-hidden />
              <h2 className="text-xs font-semibold tracking-[0.08em] text-navy-800 uppercase">
                Reminder activity
              </h2>
            </div>
            <p className="mt-1 text-sm text-muted">
              Visual proof of reminder idempotency — proposals, not outbound mail.
            </p>
          </div>
          <Badge tone={statusTone(activity.status)}>{activity.status}</Badge>
        </div>
      </div>

      <div className="space-y-4 px-5 py-4 sm:px-6 sm:py-5">
        <div className="rounded-md border border-border bg-surface px-4 py-3">
          <p className="text-sm font-semibold text-navy-950">{activity.title}</p>
          <p className="mt-1 text-sm text-navy-800">
            Task: <span className="font-medium">{activity.taskTitle}</span>
            <span className="ml-2 font-mono text-xs text-muted">{activity.taskId}</span>
          </p>
          <p className="mt-2 text-sm leading-relaxed text-muted">{activity.statusDetail}</p>
        </div>

        <dl className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          <Fact label="Recipient" value={activity.recipient} mono />
          <Fact label="Reminder ID" value={activity.reminderId || 'not verified'} mono />
          <Fact
            label="Created"
            value={
              activity.createdAt ? formatTimestamp(activity.createdAt) : 'Not yet recorded'
            }
          />
          <Fact
            label="Trigger reason"
            value={activity.triggerReason}
            className="sm:col-span-2 lg:col-span-3"
          />
        </dl>

        <div className="rounded-md border border-amber-200 bg-warning-bg px-4 py-3">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.08em] text-warning uppercase">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
            Email delivery
          </p>
          <p className="mt-1 text-sm font-medium text-navy-900">
            {activity.emailDelivery.status === 'sent' ? 'Sent' : 'Not sent'}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            {activity.emailDelivery.detail}
          </p>
        </div>

        <div className="rounded-md border border-navy-100 bg-navy-50/50 px-4 py-3">
          <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
            Idempotency
          </p>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <Stat label="Replay attempts" value={idemp.replayAttempts} />
            <Stat label="Reminder records created" value={idemp.recordsCreated} />
            <Stat
              label="Duplicate attempts prevented"
              value={idemp.duplicateAttemptsPrevented}
            />
          </div>
          {idemp.lastOutcome === 'reused' ? (
            <p className="mt-3 rounded-md border border-teal-200 bg-success-bg px-3 py-2 text-xs text-success">
              Last replay reused the existing proposal — no second SQLite row was created.
            </p>
          ) : null}
          <p className="mt-2 text-xs leading-relaxed text-muted">{idemp.note}</p>
        </div>

        {replayMessage ? (
          <p className="rounded-md border border-teal-200 bg-success-bg px-3 py-2 text-xs text-success">
            {replayMessage}
          </p>
        ) : null}

        <div>
          <div className="mb-2 flex items-center gap-2">
            <History className="h-3.5 w-3.5 text-navy-700" aria-hidden />
            <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
              Audit history
            </p>
          </div>
          {activity.history.length === 0 ? (
            <p className="text-sm text-muted">
              No replay events recorded yet. Press Replay to create the first audit entry.
            </p>
          ) : (
            <ol className="space-y-2">
              {activity.history.map((event) => (
                <li
                  key={event.id}
                  className="rounded-md border border-border-subtle bg-slate-50/80 px-3 py-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={outcomeTone(event.outcome)}>{event.outcome}</Badge>
                      {event.reusedExisting ? (
                        <Badge tone="success">reused existing</Badge>
                      ) : null}
                    </div>
                    <span className="text-xs text-muted">
                      {event.at ? formatTimestamp(event.at) : '—'}
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm text-navy-900">{event.message}</p>
                  <p className="mt-1 font-mono text-[11px] text-muted">
                    reminder={event.reminder ?? '—'} · ledger={event.ledger ?? '—'}
                    {event.timestampKey ? ` · clock=${event.timestampKey}` : ''}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
    </Card>
  )
}

function Fact({
  label,
  value,
  mono,
  className,
}: {
  label: string
  value: string
  mono?: boolean
  className?: string
}) {
  return (
    <div className={`rounded-md border border-border-subtle bg-slate-50/80 px-3 py-2 ${className ?? ''}`}>
      <dt className="text-[11px] font-semibold tracking-wide text-navy-600 uppercase">
        {label}
      </dt>
      <dd className={`mt-1 text-sm text-navy-900 ${mono ? 'font-mono text-xs break-all' : ''}`}>
        {value}
      </dd>
    </div>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-border bg-surface px-3 py-2 text-center">
      <p className="text-xl font-semibold tabular-nums text-navy-950">{value}</p>
      <p className="mt-0.5 text-[11px] text-muted">{label}</p>
    </div>
  )
}
