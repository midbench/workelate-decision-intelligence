import { Inbox } from 'lucide-react'

interface EmptyStateProps {
  title?: string
  description?: string
}

export function EmptyState({
  title = 'No data available',
  description = 'Nothing to display for this selection yet.',
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 text-center">
      <Inbox className="h-8 w-8 text-navy-100" strokeWidth={1.5} />
      <p className="text-sm font-medium text-navy-800">{title}</p>
      <p className="max-w-sm text-sm text-muted">{description}</p>
    </div>
  )
}
