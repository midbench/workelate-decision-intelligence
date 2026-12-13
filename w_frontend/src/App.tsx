import { useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import { Header } from './components/layout/Header'
import {
  WorkspaceNav,
  type WorkspaceSection,
} from './components/layout/WorkspaceNav'
import { SectionFrame } from './components/layout/SectionFrame'
import { ProactiveAlertsPanel } from './components/alerts/ProactiveAlertsPanel'
import { DecisionCard } from './components/decision/DecisionCard'
import { DecisionTracePanel } from './components/decision/DecisionTracePanel'
import { FinancialComparison } from './components/financial/FinancialComparison'
import { ApprovalPanel } from './components/approvals/ApprovalPanel'
import { EvidenceExplorer } from './components/evidence/EvidenceExplorer'
import { ResponsibilityPanel } from './components/responsibility/ResponsibilityPanel'
import { ReminderPanel } from './components/reminders/ReminderPanel'
import { ReminderActivityPanel } from './components/reminders/ReminderActivityPanel'
import { DraftPanel } from './components/drafts/DraftPanel'
import { WhatChangedPanel } from './components/timeline/WhatChangedPanel'
import { ChiefAIPage } from './components/ai/ChiefAIPage'
import { Spinner } from './components/ui/Spinner'
import { ErrorState } from './components/ui/ErrorState'
import { EmptyState } from './components/ui/EmptyState'
import { useDashboard } from './hooks/useDashboard'
import type { DatasetSize, SimulatedTime, TimelineMode } from './types'

export default function App() {
  const [timestamp, setTimestamp] = useState<SimulatedTime>('16:12')
  const [timelineMode, setTimelineMode] = useState<TimelineMode>('demo')
  const [dataset, setDataset] = useState<DatasetSize>(1000)
  const [section, setSection] = useState<WorkspaceSection>('overview')
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [focusEvidenceId, setFocusEvidenceId] = useState<string | null>(null)
  const mainRef = useRef<HTMLElement>(null)

  const { loadState, data, error, replayMessage, isReplaying, reload, replay } =
    useDashboard(timestamp, dataset, timelineMode)

  useEffect(() => {
    const checkpoints = data?.timeline?.checkpoints
    if (!checkpoints?.length) return
    const match = checkpoints.some(
      (c) => c.value === timestamp || c.key === timestamp,
    )
    if (!match) {
      setTimestamp(checkpoints[0].value)
    }
  }, [data?.timeline, timestamp])

  function scrollToSection(id: string) {
    const el = document.getElementById(id)
    const main =
      mainRef.current ??
      document.querySelector<HTMLElement>('main.workspace-scroll')
    if (!el || !main) return
    const elRect = el.getBoundingClientRect()
    const mainRect = main.getBoundingClientRect()
    const top = main.scrollTop + (elRect.top - mainRect.top) - 8
    main.scrollTop = Math.max(0, top)
  }

  function handleNav(next: WorkspaceSection) {
    setSection(next)
    setMobileNavOpen(false)
    if (next === 'ai') {
      return
    }
    // Sections are already mounted when dashboard data is loaded.
    requestAnimationFrame(() => scrollToSection(`section-${next}`))
  }

  function openEvidence(evidenceId: string) {
    setFocusEvidenceId(evidenceId)
    setSection('evidence')
    requestAnimationFrame(() => scrollToSection('section-evidence'))
  }

  const showChiefAi = section === 'ai'

  return (
    <div className="flex h-dvh max-h-dvh flex-col overflow-hidden bg-canvas">
      <div className="shrink-0">
        <Header
          meta={data?.meta ?? null}
          timestamp={timestamp}
          timelineMode={timelineMode}
          checkpoints={data?.timeline?.checkpoints}
          dataset={dataset}
          onTimestampChange={setTimestamp}
          onTimelineModeChange={(mode) => {
            setTimelineMode(mode)
            if (mode === 'demo') setTimestamp('16:12')
          }}
          onDatasetChange={setDataset}
          onReplay={() => {
            void replay()
          }}
          isReplaying={isReplaying}
          onMenuClick={() => setMobileNavOpen(true)}
        />
      </div>

      <div className="flex min-h-0 w-full flex-1 overflow-hidden">
        <WorkspaceNav active={section} onChange={handleNav} variant="sidebar" />

        {showChiefAi ? (
          <div className="min-h-0 min-w-0 flex-1 overflow-hidden">
            <ChiefAIPage
              dataset={dataset}
              timestamp={timestamp}
              timelineMode={timelineMode}
              meta={data?.meta ?? null}
              locationLabel={data?.decision?.location ?? data?.meta?.subtitle}
              onOpenEvidence={openEvidence}
            />
          </div>
        ) : (
          <div className="mx-auto flex min-h-0 min-w-0 flex-1 overflow-hidden">
            <div className="flex min-h-0 min-w-0 flex-1 flex-col">
              <main
                ref={mainRef}
                className="workspace-scroll min-h-0 flex-1 overflow-x-hidden overflow-y-auto px-4 py-5 sm:px-5 lg:px-6"
              >
                {loadState === 'loading' ? (
                  <Spinner label="Loading decision context…" />
                ) : null}

                {loadState === 'error' && error ? (
                  <ErrorState
                    message={error}
                    onRetry={() => {
                      void reload()
                    }}
                  />
                ) : null}

                {loadState === 'empty' ? (
                  <EmptyState
                    title="No decision data"
                    description="The API returned an empty payload for this timestamp and dataset."
                  />
                ) : null}

                {loadState === 'success' && data ? (
                  <div className="space-y-8 pb-10">
                    <SectionFrame
                      id="section-overview"
                      title="Overview"
                      description="Reservation, recommended action, owner, supplier cut-off and price impact at this checkpoint."
                    >
                      <DecisionCard
                        decision={data.decision}
                        financials={data.financials}
                      />
                      <div className="grid gap-4 lg:grid-cols-2">
                        <ReminderPanel
                          reminder={data.reminder}
                          replayMessage={replayMessage}
                        />
                        <div className="rounded-md border border-border bg-surface p-5 text-sm text-muted shadow-[0_1px_2px_rgba(15,39,68,0.04)]">
                          <p className="text-xs font-semibold tracking-[0.08em] text-navy-700 uppercase">
                            Operating notes
                          </p>
                          <ul className="mt-3 list-disc space-y-2 pl-4 text-xs leading-relaxed sm:text-sm">
                            <li>
                              Timeline diffs and evidence intelligence come from
                              timestamp-filtered engine snapshots — never invented events.
                            </li>
                            <li>
                              Chief AI explains the current checkpoint only; it cannot change
                              bookings, prices, approvals or reminders.
                            </li>
                            <li>
                              Reminder actions are advisory. Replay refreshes state without
                              creating duplicate reminders or sending mail.
                            </li>
                          </ul>
                        </div>
                      </div>
                      <ReminderActivityPanel
                        activity={data.reminderActivity}
                        replayMessage={replayMessage}
                      />
                      <ProactiveAlertsPanel
                        alerts={data.alerts}
                        onNavigate={handleNav}
                      />
                      <div className="grid gap-4 lg:grid-cols-2">
                        <ApprovalPanel approvals={data.approvals} />
                        <ResponsibilityPanel responsibility={data.responsibility} />
                      </div>
                      <DraftPanel drafts={data.drafts} />
                    </SectionFrame>

                    <SectionFrame
                      id="section-timeline"
                      title="Timeline intelligence"
                      description="What changed between simulated checkpoints — engine field diffs only."
                    >
                      <WhatChangedPanel whatChanged={data.intelligence?.whatChanged} />
                    </SectionFrame>

                    <SectionFrame
                      id="section-financial"
                      title="Financial analysis"
                      description="Annualised cost comparison from the deterministic price engine."
                    >
                      <FinancialComparison financials={data.financials} />
                    </SectionFrame>

                    <SectionFrame
                      id="section-trace"
                      title="Decision trace"
                      description="Transparent seven-step explanation of how the engine reached its recommendation."
                    >
                      <DecisionTracePanel
                        steps={data.intelligence?.decisionTrace}
                        onNavigate={handleNav}
                      />
                    </SectionFrame>

                    <SectionFrame
                      id="section-evidence"
                      title="Evidence"
                      description="Expandable records with accept/reject intelligence linked to real source IDs."
                    >
                      <EvidenceExplorer
                        evidence={data.evidence}
                        insights={data.intelligence?.evidenceInsights}
                        focusRecordId={focusEvidenceId}
                      />
                    </SectionFrame>
                  </div>
                ) : null}
              </main>
            </div>
          </div>
        )}
      </div>

      {mobileNavOpen ? (
        <div className="fixed inset-0 z-50 sm:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-navy-950/40"
            aria-label="Dismiss navigation"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="absolute inset-y-0 left-0 flex w-[min(100%,16rem)] flex-col bg-surface shadow-xl">
            <div className="flex items-center justify-between border-b border-border px-3 py-2.5">
              <p className="text-sm font-semibold text-navy-900">Navigation</p>
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-md text-muted hover:bg-slate-100 hover:text-navy-900"
                aria-label="Close navigation"
              >
                <X className="h-4 w-4" aria-hidden />
              </button>
            </div>
            <WorkspaceNav
              active={section}
              onChange={handleNav}
              variant="drawer"
              className="min-h-0 flex-1 overflow-y-auto"
            />
          </div>
        </div>
      ) : null}
    </div>
  )
}
