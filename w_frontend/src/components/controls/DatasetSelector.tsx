import { DATASET_OPTIONS } from '../../constants/controls'
import type { DatasetSize } from '../../types'

interface DatasetSelectorProps {
  value: DatasetSize
  onChange: (value: DatasetSize) => void
}

export function DatasetSelector({ value, onChange }: DatasetSelectorProps) {
  return (
    <label className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm">
      <span className="text-xs font-medium tracking-wide text-muted uppercase">
        Dataset
      </span>
      <select
        className="bg-transparent text-sm font-medium text-navy-900 outline-none"
        value={value}
        onChange={(e) => onChange(Number(e.target.value) as DatasetSize)}
        aria-label="Dataset size"
      >
        {DATASET_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}
