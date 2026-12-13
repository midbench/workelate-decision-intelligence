import { AlertTriangle } from 'lucide-react'
import { Button } from './Button'

interface ErrorStateProps {
  message: string
  onRetry?: () => void
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-lg border border-red-200 bg-danger-bg px-6 py-12 text-center">
      <AlertTriangle className="h-7 w-7 text-danger" strokeWidth={1.5} />
      <div>
        <p className="text-sm font-semibold text-danger">Unable to load</p>
        <p className="mt-1 max-w-md text-sm text-navy-800">{message}</p>
      </div>
      {onRetry ? (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  )
}
