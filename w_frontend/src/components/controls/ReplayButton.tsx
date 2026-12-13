import { RotateCcw } from 'lucide-react'
import { Button } from '../ui/Button'

interface ReplayButtonProps {
  onReplay: () => void
  loading?: boolean
}

export function ReplayButton({ onReplay, loading }: ReplayButtonProps) {
  return (
    <Button
      variant="secondary"
      size="sm"
      onClick={onReplay}
      loading={loading}
      title="Replay this timestamp without creating duplicate reminders"
      aria-label="Replay timestamp"
    >
      <RotateCcw className="h-3.5 w-3.5" />
      Replay
    </Button>
  )
}
