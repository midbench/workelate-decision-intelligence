import { Building2, Clock3, MapPin, Menu } from 'lucide-react'
import { demoLabelFor } from '../../constants/controls'
import type {
  DashboardMeta,
  DatasetSize,
  SimulatedTime,
  TimelineCheckpoint,
  TimelineMode,
} from '../../types'
import { DatasetSelector } from '../controls/DatasetSelector'
import { ReplayButton } from '../controls/ReplayButton'
import { TimelineControl } from '../timeline/TimelineControl'

interface HeaderProps {
  meta: DashboardMeta | null
  timestamp: SimulatedTime
  timelineMode: TimelineMode
  checkpoints?: TimelineCheckpoint[]
  dataset: DatasetSize
  onTimestampChange: (value: SimulatedTime) => void
  onTimelineModeChange: (mode: TimelineMode) => void
  onDatasetChange: (value: DatasetSize) => void
  onReplay: () => void
  isReplaying: boolean
  /** Opens the mobile navigation drawer (lg and below). */
  onMenuClick?: () => void
}

export function Header({
  meta,
  timestamp,
  timelineMode,
  checkpoints,
  dataset,
  onTimestampChange,
  onTimelineModeChange,
  onDatasetChange,
  onReplay,
  isReplaying,
  onMenuClick,
}: HeaderProps) {
  const title = meta?.title ?? 'The 5 PM Decision'
  const locationCase = meta?.subtitle ?? 'Pune Night Shift'
  const currentTime =
    checkpoints?.find((c) => c.value === timestamp || c.key === timestamp)?.label ??
    demoLabelFor(timestamp)
  const supplierDeadline = meta?.supplierDeadlineLabel
  const decisionDate = meta?.decisionDate
  const organization = meta?.organization
  const actor = meta?.actor

  return (
    <header className="border-b border-border bg-surface">
      <div className="flex flex-col gap-3 px-4 py-3 sm:px-5 lg:px-6">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              {onMenuClick ? (
                <button
                  type="button"
                  onClick={onMenuClick}
                  className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-navy-800 transition-colors hover:bg-slate-50 sm:hidden"
                  aria-label="Open navigation menu"
                >
                  <Menu className="h-4 w-4" aria-hidden />
                </button>
              ) : null}
              <h1 className="text-base font-semibold tracking-tight text-navy-950 sm:text-lg">
                {title}
              </h1>
              <span className="hidden h-4 w-px bg-border sm:block" aria-hidden />
              <p className="text-xs font-medium tracking-[0.08em] text-navy-600 uppercase">
                Decision workspace
              </p>
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted sm:text-sm">
              <span className="inline-flex items-center gap-1 text-navy-800">
                <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden />
                {locationCase}
              </span>
              <span className="inline-flex items-center gap-1 text-navy-800">
                <Clock3 className="h-3.5 w-3.5 shrink-0" aria-hidden />
                {currentTime}
              </span>
              {supplierDeadline ? (
                <span className="inline-flex items-center gap-1 rounded border border-amber-200 bg-warning-bg px-1.5 py-0.5 text-warning">
                  Supplier cut-off {supplierDeadline}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded border border-border bg-slate-50 px-1.5 py-0.5 text-muted">
                  Supplier cut-off unavailable
                </span>
              )}
              {decisionDate ? <span>Date {decisionDate}</span> : null}
              {organization || actor ? (
                <span className="inline-flex items-center gap-1">
                  <Building2 className="h-3.5 w-3.5 shrink-0" aria-hidden />
                  {[organization, actor].filter(Boolean).join(' · ')}
                </span>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <DatasetSelector value={dataset} onChange={onDatasetChange} />
            <ReplayButton onReplay={onReplay} loading={isReplaying} />
          </div>
        </div>

        <TimelineControl
          value={timestamp}
          mode={timelineMode}
          checkpoints={checkpoints}
          onChange={onTimestampChange}
          onModeChange={onTimelineModeChange}
        />
      </div>
    </header>
  )
}
