import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  FileSearch,
  ListTree,
  Sparkles,
  UserRound,
} from 'lucide-react'
import type { AlertsSnapshot, AlertSeverity, ProactiveAlert } from '../../types'
import type { WorkspaceSection } from '../layout/WorkspaceNav'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card, CardHeader } from '../ui/Card'
import { EmptyState } from '../ui/EmptyState'

interface ProactiveAlertsPanelProps {
  alerts?: AlertsSnapshot | null
  onNavigate: (section: WorkspaceSection) => void
}

function severityTone(severity: AlertSeverity) {
  switch (severity) {
    case 'critical':
      return 'danger' as const
    case 'high':
      return 'warning' as const
    case 'medium':
      return 'info' as const
    default:
      return 'neutral' as const
  }
}

function severityLabel(severity: AlertSeverity) {
  return severity.charAt(0).toUpperCase() + severity.slice(1)
}

export function ProactiveAlertsPanel({ alerts, onNavigate }: ProactiveAlertsPanelProps) {
  const active = alerts?.active ?? []
  const resolved = alerts?.resolved ?? []
  const primary = alerts?.primary ?? active[0] ?? null

  return (
    <Card
      id="proactive-intelligence"
      className="overflow-hidden"
      padding="none"
    >
      <div className="border-b border-border bg-slate-50 px-5 py-3.5 sm:px-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-navy-700" aria-hidden />
              <h2 className="text-xs font-semibold tracking-[0.08em] text-navy-800 uppercase">
                Proactive Intelligence
              </h2>
            </div>
            <p className="mt-1 text-sm text-muted">
              Critical unresolved decisions for this checkpoint — derived from the
              deterministic engine, not Gemini.
            </p>
          </div>
          {active.length > 0 ? (
            <Badge tone={severityTone(primary?.severity ?? 'medium')}>
              {active.length} active
            </Badge>
          ) : (
            <Badge tone="success">Clear</Badge>
          )}
        </div>
      </div>

      <div className="space-y-4 px-5 py-4 sm:px-6 sm:py-5">
        {active.length === 0 && resolved.length === 0 ? (
          <EmptyState
            title="No critical decisions flagged"
            description="At this checkpoint the engine snapshot has no unresolved reservation, approval or pause alerts."
          />
        ) : null}

        {active.length === 0 && resolved.length > 0 ? (
          <div className="rounded-md border border-teal-200 bg-success-bg px-4 py-3">
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" aria-hidden />
              <div>
                <p className="text-sm font-medium text-navy-900">
                  No active critical alerts
                </p>
                <p className="mt-1 text-sm text-muted">
                  Prior issues are resolved at this checkpoint. Audit history is listed below.
                </p>
              </div>
            </div>
          </div>
        ) : null}

        {active.map((alert) => (
          <AlertCard
            key={alert.id}
            alert={alert}
            emphasized={primary?.id === alert.id}
            onNavigate={onNavigate}
          />
        ))}

        {resolved.length > 0 ? (
          <div className="space-y-3 border-t border-border-subtle pt-4">
            <CardHeader
              title="Resolved at this checkpoint"
              subtitle="Preserved for audit — no longer blocking."
              className="mb-0"
            />
            {resolved.map((alert) => (
              <AlertCard
                key={alert.id}
                alert={alert}
                emphasized={false}
                onNavigate={onNavigate}
              />
            ))}
          </div>
        ) : null}
      </div>
    </Card>
  )
}

function AlertCard({
  alert,
  emphasized,
  onNavigate,
}: {
  alert: ProactiveAlert
  emphasized: boolean
  onNavigate: (section: WorkspaceSection) => void
}) {
  const resolved = alert.status === 'resolved'
  const critical = !resolved && alert.severity === 'critical'

  return (
    <article
      className={[
        'rounded-md border px-4 py-3.5',
        resolved
          ? 'border-border bg-slate-50/80'
          : critical
            ? 'border-red-200 bg-danger-bg/40 shadow-[0_1px_2px_rgba(185,28,28,0.08)]'
            : emphasized
              ? 'border-navy-200 bg-navy-50/50'
              : 'border-border bg-surface',
      ].join(' ')}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex min-w-0 items-start gap-2.5">
          {resolved ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" aria-hidden />
          ) : (
            <AlertTriangle
              className={`mt-0.5 h-4 w-4 shrink-0 ${critical ? 'text-danger' : 'text-warning'}`}
              aria-hidden
            />
          )}
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={resolved ? 'success' : severityTone(alert.severity)}>
                {resolved ? 'Resolved' : severityLabel(alert.severity)}
              </Badge>
              <h3 className="text-sm font-semibold text-navy-950">{alert.title}</h3>
            </div>
            <p className="mt-2 text-sm leading-relaxed text-navy-800">{alert.description}</p>
          </div>
        </div>
      </div>

      <dl className="mt-3 grid gap-2 text-xs sm:grid-cols-2 lg:grid-cols-3">
        {alert.deadlineLabel ? (
          <div className="rounded border border-border-subtle bg-surface/80 px-2.5 py-2">
            <dt className="flex items-center gap-1 font-semibold tracking-[0.06em] text-navy-600 uppercase">
              <Clock3 className="h-3 w-3" aria-hidden />
              Deadline
            </dt>
            <dd className="mt-1 text-sm text-navy-900">{alert.deadlineLabel}</dd>
          </div>
        ) : null}
        {alert.owner ? (
          <div className="rounded border border-border-subtle bg-surface/80 px-2.5 py-2">
            <dt className="flex items-center gap-1 font-semibold tracking-[0.06em] text-navy-600 uppercase">
              <UserRound className="h-3 w-3" aria-hidden />
              Owner
            </dt>
            <dd className="mt-1 text-sm text-navy-900">{alert.owner}</dd>
          </div>
        ) : (
          <div className="rounded border border-border-subtle bg-surface/80 px-2.5 py-2">
            <dt className="font-semibold tracking-[0.06em] text-navy-600 uppercase">Owner</dt>
            <dd className="mt-1 text-sm text-muted">not verified</dd>
          </div>
        )}
        <div className="rounded border border-border-subtle bg-surface/80 px-2.5 py-2 sm:col-span-2 lg:col-span-1">
          <dt className="font-semibold tracking-[0.06em] text-navy-600 uppercase">
            Recommended action
          </dt>
          <dd className="mt-1 text-sm text-navy-900">{alert.recommendedAction}</dd>
        </div>
      </dl>

      <p className="mt-3 text-xs leading-relaxed text-muted">
        <span className="font-medium text-navy-700">Impact:</span> {alert.businessImpact}
      </p>
      <p className="mt-1 text-xs leading-relaxed text-muted">
        <span className="font-medium text-navy-700">Why flagged:</span> {alert.reason}
      </p>

      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => onNavigate('evidence')}
        >
          <FileSearch className="h-3.5 w-3.5" aria-hidden />
          View Evidence
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => onNavigate('trace')}
        >
          <ListTree className="h-3.5 w-3.5" aria-hidden />
          View Decision Trace
        </Button>
      </div>
    </article>
  )
}
