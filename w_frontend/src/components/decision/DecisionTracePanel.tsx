import { useState } from 'react'
import clsx from 'clsx'
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  FileSearch,
  HelpCircle,
  ListChecks,
  Shield,
} from 'lucide-react'
import type {
  DecisionTracePresentation,
  DecisionTraceStep,
} from '../../types'
import type { WorkspaceSection } from '../layout/WorkspaceNav'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card, CardHeader } from '../ui/Card'
import { EmptyState } from '../ui/EmptyState'
import { resolveStepPresentation } from './tracePresentation'

interface DecisionTracePanelProps {
  steps: DecisionTraceStep[] | undefined
  onNavigate?: (section: WorkspaceSection) => void
}

function statusTone(status: string) {
  switch (status) {
    case 'ok':
      return 'success' as const
    case 'blocked':
      return 'danger' as const
    case 'open':
      return 'warning' as const
    default:
      return 'neutral' as const
  }
}

function statusLabel(status: string) {
  switch (status) {
    case 'ok':
      return 'OK'
    case 'blocked':
      return 'Blocked'
    case 'open':
      return 'Open'
    default:
      return status
  }
}

export function DecisionTracePanel({
  steps,
  onNavigate,
}: DecisionTracePanelProps) {
  const [openStep, setOpenStep] = useState<number | null>(1)
  const [techOpen, setTechOpen] = useState<Record<number, boolean>>({})

  if (!steps || steps.length === 0) {
    return (
      <Card>
        <CardHeader
          title="Decision trace"
          subtitle="How the engine reached the recommendation"
        />
        <EmptyState
          title="No trace available"
          description="The API did not return a decision-trace for this snapshot."
        />
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader
        title="Decision trace"
        subtitle="Seven engine steps · human-readable results at this timestamp"
        action={<Badge tone="navy">Transparent</Badge>}
      />

      <ol className="space-y-2">
        {steps.map((step) => {
          const open = openStep === step.step
          const presentation = resolveStepPresentation(step)
          const showTech = Boolean(techOpen[step.step])
          return (
            <li
              key={step.step}
              className="overflow-hidden rounded-md border border-border"
            >
              <button
                type="button"
                className="flex w-full items-center gap-3 bg-slate-50 px-3 py-2.5 text-left hover:bg-navy-50/60"
                aria-expanded={open}
                onClick={() => setOpenStep(open ? null : step.step)}
              >
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-navy-900 text-[11px] font-semibold text-white">
                  {step.step}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium text-navy-900">
                    {step.title}
                  </span>
                  <span className="mt-0.5 block truncate text-xs text-muted">
                    {presentation?.outcome || step.explanation}
                  </span>
                </span>
                <Badge tone={statusTone(step.status)}>
                  {statusLabel(step.status)}
                </Badge>
                <ChevronDown
                  className={clsx(
                    'h-4 w-4 shrink-0 text-muted transition-transform',
                    open && 'rotate-180',
                  )}
                  aria-hidden
                />
              </button>
              {open ? (
                <div className="space-y-4 border-t border-border-subtle bg-surface px-3 py-3 sm:px-4">
                  {presentation ? (
                    <TracePresentation
                      presentation={presentation}
                      onNavigate={onNavigate}
                    />
                  ) : (
                    <p className="text-sm text-muted">
                      This step uses an unsupported schema. Inspect technical
                      engine output below.
                    </p>
                  )}

                  <div className="rounded-md border border-border-subtle">
                    <button
                      type="button"
                      className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs font-semibold tracking-wide text-muted uppercase hover:bg-slate-50"
                      aria-expanded={showTech}
                      onClick={() =>
                        setTechOpen((prev) => ({
                          ...prev,
                          [step.step]: !prev[step.step],
                        }))
                      }
                    >
                      Technical engine output
                      <ChevronDown
                        className={clsx(
                          'h-3.5 w-3.5 transition-transform',
                          showTech && 'rotate-180',
                        )}
                        aria-hidden
                      />
                    </button>
                    {showTech ? (
                      <div className="border-t border-border-subtle px-3 py-2.5">
                        {step.result == null ? (
                          <p className="text-sm text-muted">null</p>
                        ) : (
                          <pre className="overflow-x-auto rounded-md bg-navy-950/95 p-3 font-mono text-[11px] leading-relaxed text-navy-50">
                            {JSON.stringify(step.result, null, 2)}
                          </pre>
                        )}
                      </div>
                    ) : null}
                  </div>
                </div>
              ) : null}
            </li>
          )
        })}
      </ol>
    </Card>
  )
}

function TracePresentation({
  presentation,
  onNavigate,
}: {
  presentation: DecisionTracePresentation
  onNavigate?: (section: WorkspaceSection) => void
}) {
  return (
    <div className="space-y-3">
      <section className="rounded-md border border-navy-100 bg-navy-50/50 px-3 py-2.5">
        <p className="flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
          <ListChecks className="h-3.5 w-3.5" aria-hidden />
          What was checked
        </p>
        <p className="mt-1.5 text-sm leading-relaxed text-navy-900">
          {presentation.checked}
        </p>
      </section>

      <section className="rounded-md border border-border px-3 py-2.5">
        <p className="flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
          <Shield className="h-3.5 w-3.5" aria-hidden />
          Outcome
        </p>
        <p className="mt-1.5 text-sm font-medium text-navy-950">
          {presentation.outcome}
        </p>
      </section>

      <section>
        <p className="mb-2 text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
          What the engine found
        </p>
        <dl className="grid gap-2 sm:grid-cols-2">
          {presentation.findings.map((finding) => (
            <div
              key={finding.label}
              className={clsx(
                'rounded-md border px-3 py-2',
                finding.verified
                  ? 'border-border-subtle bg-slate-50/80'
                  : 'border-amber-200 bg-warning-bg/60',
              )}
            >
              <dt className="flex items-center justify-between gap-2 text-[11px] font-semibold tracking-wide text-navy-600 uppercase">
                <span>{finding.label}</span>
                {finding.verified ? (
                  <CheckCircle2
                    className="h-3.5 w-3.5 shrink-0 text-success"
                    aria-label="Verified"
                  />
                ) : (
                  <HelpCircle
                    className="h-3.5 w-3.5 shrink-0 text-warning"
                    aria-label="Not verified"
                  />
                )}
              </dt>
              <dd className="mt-1 break-words text-sm text-navy-900">
                {finding.value}
              </dd>
              {finding.note ? (
                <p className="mt-1 text-[11px] leading-relaxed text-muted">
                  {finding.note}
                </p>
              ) : null}
            </div>
          ))}
        </dl>
      </section>

      <section className="rounded-md border border-border-subtle px-3 py-2.5">
        <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
          Why this matters
        </p>
        <p className="mt-1.5 text-sm leading-relaxed text-navy-800">
          {presentation.whyItMatters}
        </p>
      </section>

      {presentation.warnings.length > 0 ? (
        <section className="rounded-md border border-amber-200 bg-warning-bg px-3 py-2.5">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.08em] text-warning uppercase">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
            Warnings
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-sm text-navy-900">
            {presentation.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </section>
      ) : null}

      <section>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
            Supporting evidence
          </p>
          {onNavigate ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onNavigate('evidence')}
            >
              <FileSearch className="h-3.5 w-3.5" aria-hidden />
              Open Evidence
            </Button>
          ) : null}
        </div>
        {presentation.evidence.length === 0 ? (
          <p className="text-sm text-muted">
            No evidence IDs attached to this step at this checkpoint.
          </p>
        ) : (
          <ul className="space-y-1.5">
            {presentation.evidence.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border-subtle bg-slate-50/80 px-3 py-2 text-sm"
              >
                <span className="min-w-0">
                  <span className="font-medium text-navy-900">{item.title}</span>
                  <span className="mt-0.5 block font-mono text-[11px] text-muted">
                    {item.id}
                  </span>
                </span>
                <Badge
                  tone={item.inEvidenceExplorer ? 'info' : 'neutral'}
                >
                  {item.inEvidenceExplorer
                    ? item.category || 'In explorer'
                    : 'Engine ID'}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
