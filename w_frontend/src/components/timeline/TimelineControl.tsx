import clsx from 'clsx'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { DEMO_PRESETS, TIMELINE_MODE_OPTIONS } from '../../constants/controls'
import type { SimulatedTime, TimelineCheckpoint, TimelineMode } from '../../types'

interface TimelineControlProps {
  value: SimulatedTime
  mode: TimelineMode
  checkpoints?: TimelineCheckpoint[]
  onChange: (value: SimulatedTime) => void
  onModeChange: (mode: TimelineMode) => void
}

export function TimelineControl({
  value,
  mode,
  checkpoints,
  onChange,
  onModeChange,
}: TimelineControlProps) {
  const slots: TimelineCheckpoint[] =
    checkpoints && checkpoints.length > 0
      ? checkpoints
      : DEMO_PRESETS.map((p) => ({
          value: mode === 'demo' ? p.value : p.iso,
          key: p.value,
          label: p.label,
          kind: 'demo',
        }))

  const activeIndex = slots.findIndex(
    (slot) =>
      slot.value === value ||
      slot.key === value ||
      (typeof slot.key === 'string' && DEMO_PRESETS.some((d) => d.value === value && d.iso === slot.value)),
  )

  return (
    <div className="rounded-md border border-border bg-slate-50 px-3 py-2.5">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-[11px] font-semibold tracking-[0.1em] text-navy-700 uppercase">
          Simulated timeline
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <div
            className="inline-flex rounded-md border border-border bg-surface p-0.5"
            role="group"
            aria-label="Timeline mode"
          >
            {TIMELINE_MODE_OPTIONS.map((option) => {
              const active = mode === option.value
              return (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => onModeChange(option.value)}
                  className={clsx(
                    'rounded px-2 py-1 text-[11px] font-medium transition-colors',
                    active
                      ? 'bg-navy-900 text-white'
                      : 'text-navy-700 hover:bg-navy-50',
                  )}
                >
                  {option.label}
                </button>
              )
            })}
          </div>
          <p className="text-[11px] text-muted">
            {activeIndex >= 0 ? activeIndex + 1 : '—'} / {slots.length}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button
          type="button"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-navy-800 hover:bg-navy-50 disabled:opacity-35"
          disabled={activeIndex <= 0}
          aria-label="Previous checkpoint"
          onClick={() => {
            if (activeIndex > 0) onChange(slots[activeIndex - 1].value)
          }}
        >
          <ChevronLeft className="h-4 w-4" />
        </button>

        <div
          className="flex min-w-0 flex-1 gap-1.5 overflow-x-auto pb-0.5"
          role="tablist"
          aria-label="Simulated decision times"
        >
          {slots.map((slot, index) => {
            const active =
              slot.value === value ||
              slot.key === value ||
              (activeIndex === index && activeIndex >= 0)
            return (
              <button
                key={`${slot.value}-${index}`}
                type="button"
                role="tab"
                aria-selected={active}
                title={slot.value}
                onClick={() => onChange(slot.value)}
                className={clsx(
                  'inline-flex shrink-0 items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors sm:text-sm',
                  active
                    ? 'border-navy-900 bg-navy-900 text-white'
                    : 'border-border bg-surface text-navy-800 hover:border-navy-300 hover:bg-white',
                )}
              >
                <span
                  className={clsx(
                    'inline-flex h-4 min-w-4 items-center justify-center rounded-full px-0.5 text-[10px]',
                    active ? 'bg-white/15 text-white' : 'bg-slate-100 text-muted',
                  )}
                >
                  {index + 1}
                </span>
                {slot.label}
                {slot.kind === 'cutoff' ? (
                  <span className={clsx('text-[10px]', active ? 'text-navy-100' : 'text-warning')}>
                    cut-off
                  </span>
                ) : null}
              </button>
            )
          })}
        </div>

        <button
          type="button"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-navy-800 hover:bg-navy-50 disabled:opacity-35"
          disabled={activeIndex < 0 || activeIndex >= slots.length - 1}
          aria-label="Next checkpoint"
          onClick={() => {
            if (activeIndex >= 0 && activeIndex < slots.length - 1) {
              onChange(slots[activeIndex + 1].value)
            }
          }}
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}
