import type {
  DashboardPayload,
  DashboardQuery,
  ReminderActivitySnapshot,
  ReminderSnapshot,
  ReplayResult,
  SimulatedTime,
} from '../types'
import { buildMockDashboard } from '../data/mockPresentation'
import { USE_MOCK_API, apiFetch, delay } from './client'

export interface AskAIHistoryTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface AskAIRequest {
  dataset: number
  timestamp: SimulatedTime | string
  question: string
  timelineMode?: 'demo' | 'dynamic'
  /** Prior turns in this browser conversation thread (optional). */
  history?: AskAIHistoryTurn[]
}

export interface AskAIResponse {
  answer: string
  supporting_evidence_ids: string[]
  suggested_next_action: string | null
  ai_available: boolean
}

async function mockLatency(): Promise<void> {
  await delay(280 + Math.floor(Math.random() * 220))
}

function datasetPath(dataset: number): '1000' | '10000' {
  return dataset === 10000 ? '10000' : '1000'
}

/**
 * Decision-support API surface.
 * When VITE_USE_MOCK_API=false, calls FastAPI (same engine as CLI/checker).
 */
export const decisionApi = {
  async getDashboard(query: DashboardQuery): Promise<DashboardPayload> {
    if (USE_MOCK_API) {
      await mockLatency()
      return buildMockDashboard(query)
    }
    const mode = query.timelineMode ?? 'demo'
    const payload = await apiFetch<DashboardPayload & { engine?: unknown }>(
      `/dashboard?dataset=${datasetPath(query.dataset)}&timestamp=${encodeURIComponent(query.timestamp)}&timelineMode=${encodeURIComponent(mode)}`,
    )
    return payload
  },

  /**
   * Replays the current timestamp context without creating duplicate reminders.
   * Does not send email or perform external side effects.
   */
  async replayTimestamp(query: DashboardQuery): Promise<ReplayResult> {
    if (USE_MOCK_API) {
      await mockLatency()
      const reminder = buildMockDashboard(query).reminder
      return {
        success: true,
        message: 'Replay complete. Reminder state refreshed without duplicates.',
        reminder: { ...reminder, replaySafe: true },
        duplicatesCreated: false,
      }
    }
    const result = await apiFetch<{
      success: boolean
      message: string
      duplicatesCreated: boolean
      reminder?: ReminderSnapshot
      dashboard?: DashboardPayload
      reminderActivity?: ReminderActivitySnapshot
      idempotency?: ReplayResult['idempotency']
    }>('/replay', {
      method: 'POST',
      body: JSON.stringify({
        dataset: datasetPath(query.dataset),
        timestamp: query.timestamp,
        timelineMode: query.timelineMode ?? 'demo',
      }),
    })

    const reminder =
      result.reminder ??
      result.dashboard?.reminder ??
      ({
        action: 'keep',
        statusLabel: 'Replay',
        recipient: '',
        subject: '',
        rationale: result.message,
        replaySafe: true,
      } satisfies ReminderSnapshot)

    return {
      success: result.success,
      message: result.message,
      reminder: { ...reminder, replaySafe: true },
      duplicatesCreated: Boolean(result.duplicatesCreated),
      reminderActivity:
        result.reminderActivity ?? result.dashboard?.reminderActivity,
      idempotency: result.idempotency,
    }
  },

  async askAI(body: AskAIRequest): Promise<AskAIResponse> {
    if (USE_MOCK_API) {
      await mockLatency()
      return {
        answer:
          'AI assistant unavailable in mock mode. Start the FastAPI backend with GEMINI_API_KEY to enable explanations.',
        supporting_evidence_ids: [],
        suggested_next_action: null,
        ai_available: false,
      }
    }
    return apiFetch<AskAIResponse>('/ai/ask', {
      method: 'POST',
      body: JSON.stringify({
        dataset: datasetPath(body.dataset),
        timestamp: body.timestamp,
        timelineMode: body.timelineMode ?? 'demo',
        question: body.question,
        history: body.history ?? [],
      }),
    })
  },

  async aiStatus(): Promise<{ ai_available: boolean; model: string | null; message: string }> {
    if (USE_MOCK_API) {
      return {
        ai_available: false,
        model: null,
        message: 'Mock mode — Gemini is backend-only',
      }
    }
    return apiFetch('/ai/status')
  },
}
