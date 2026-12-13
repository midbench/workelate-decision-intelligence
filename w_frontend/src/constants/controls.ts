import type { DatasetSize, SimulatedTime, TimelineMode } from '../types'

/** Official Pune demo checkpoints (HH:MM keys map to ISO on the backend). */
export const DEMO_PRESETS: { value: SimulatedTime; label: string; iso: string }[] =
  [
    { value: '16:12', label: '4:12 PM', iso: '2026-12-14T16:12+05:30' },
    { value: '16:24', label: '4:24 PM', iso: '2026-12-14T16:24+05:30' },
    { value: '16:36', label: '4:36 PM', iso: '2026-12-14T16:36+05:30' },
    { value: '16:43', label: '4:43 PM', iso: '2026-12-14T16:43+05:30' },
    { value: '16:48', label: '4:48 PM', iso: '2026-12-14T16:48+05:30' },
    { value: '17:01', label: '5:01 PM', iso: '2026-12-14T17:01+05:30' },
  ]

/** @deprecated Prefer DEMO_PRESETS or API timeline.checkpoints */
export const SIMULATED_TIMES = DEMO_PRESETS

export const TIMELINE_MODE_OPTIONS: { value: TimelineMode; label: string }[] = [
  { value: 'demo', label: 'Demo timeline' },
  { value: 'dynamic', label: 'Dynamic timeline' },
]

export const DATASET_OPTIONS: { value: DatasetSize; label: string }[] = [
  { value: 1000, label: '1,000 participants' },
  { value: 10000, label: '10,000 participants' },
]

export function demoLabelFor(timestamp: string): string {
  const hit = DEMO_PRESETS.find(
    (p) => p.value === timestamp || p.iso === timestamp,
  )
  return hit?.label ?? timestamp
}
