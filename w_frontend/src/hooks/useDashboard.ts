import { useCallback, useEffect, useRef, useState } from 'react'
import { decisionApi, ApiClientError } from '../api'
import type {
  DashboardPayload,
  DatasetSize,
  LoadState,
  ReminderSnapshot,
  SimulatedTime,
  TimelineMode,
} from '../types'

interface DashboardState {
  loadState: LoadState
  data: DashboardPayload | null
  error: string | null
  replayMessage: string | null
  isReplaying: boolean
}

export function useDashboard(
  timestamp: SimulatedTime,
  dataset: DatasetSize,
  timelineMode: TimelineMode = 'demo',
) {
  const [state, setState] = useState<DashboardState>({
    loadState: 'loading',
    data: null,
    error: null,
    replayMessage: null,
    isReplaying: false,
  })

  const requestId = useRef(0)

  const load = useCallback(async () => {
    const id = ++requestId.current
    setState((prev) => ({
      ...prev,
      loadState: 'loading',
      error: null,
      replayMessage: null,
    }))

    try {
      const data = await decisionApi.getDashboard({
        timestamp,
        dataset,
        timelineMode,
      })
      if (id !== requestId.current) return

      const empty =
        data.evidence.records.length === 0 && !data.decision.recommendedAction

      setState({
        loadState: empty ? 'empty' : 'success',
        data,
        error: null,
        replayMessage: null,
        isReplaying: false,
      })
    } catch (err) {
      if (id !== requestId.current) return
      const message =
        err instanceof ApiClientError
          ? err.message
          : 'Failed to load decision dashboard.'
      setState({
        loadState: 'error',
        data: null,
        error: message,
        replayMessage: null,
        isReplaying: false,
      })
    }
  }, [timestamp, dataset, timelineMode])

  useEffect(() => {
    void load()
  }, [load])

  const replay = useCallback(async () => {
    setState((prev) => ({
      ...prev,
      isReplaying: true,
      replayMessage: null,
    }))

    try {
      const result = await decisionApi.replayTimestamp({
        timestamp,
        dataset,
        timelineMode,
      })
      setState((prev) => {
        if (!prev.data) {
          return {
            ...prev,
            isReplaying: false,
            replayMessage: result.message,
          }
        }
        const reminder: ReminderSnapshot = result.reminder
        return {
          ...prev,
          isReplaying: false,
          replayMessage: result.message,
          data: {
            ...prev.data,
            reminder,
            reminderActivity:
              result.reminderActivity ?? prev.data.reminderActivity,
          },
        }
      })
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : 'Replay failed. No reminders were created.'
      setState((prev) => ({
        ...prev,
        isReplaying: false,
        replayMessage: message,
      }))
    }
  }, [timestamp, dataset, timelineMode])

  return {
    ...state,
    reload: load,
    replay,
  }
}
