import { useEffect, useState } from 'react'
import { MessageSquareText, Sparkles, X } from 'lucide-react'
import type { DatasetSize, SimulatedTime, TimelineMode } from '../../types'
import { decisionApi } from '../../api/decisionApi'
import { demoLabelFor } from '../../constants/controls'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'

const SUGGESTED = [
  'Are our 12 buses secured?',
  'Why was this decision made?',
  'Which evidence matters most right now?',
  'What changed since the previous checkpoint?',
  'What remains unresolved before 5 PM?',
  'Has Finance approved the price?',
  'Who needs to act before 5 PM?',
  'Explain this situation in simple language.',
]

interface AskAIPanelProps {
  dataset: DatasetSize
  timestamp: SimulatedTime
  timelineMode?: TimelineMode
  variant?: 'panel' | 'inline'
  onClose?: () => void
}

interface AskResult {
  answer: string
  supporting_evidence_ids: string[]
  suggested_next_action: string | null
  ai_available: boolean
}

export function AskAIPanel({
  dataset,
  timestamp,
  timelineMode = 'demo',
  variant = 'inline',
  onClose,
}: AskAIPanelProps) {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<AskResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setResult(null)
    setError(null)
  }, [dataset, timestamp, timelineMode])

  async function submit(text: string) {
    const q = text.trim()
    if (!q || loading) return
    setLoading(true)
    setError(null)
    try {
      const response = await decisionApi.askAI({
        dataset,
        timestamp,
        timelineMode,
        question: q,
      })
      setResult(response)
      setQuestion(q)
    } catch (err) {
      setResult(null)
      setError(
        err instanceof Error
          ? err.message
          : 'AI assistant unavailable. The dashboard remains usable.',
      )
    } finally {
      setLoading(false)
    }
  }

  const showEmptyIntro = !loading && !error && !result

  const body = (
    <>
      <div className="border-b border-border px-4 py-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-navy-700" aria-hidden />
              <h2 className="text-sm font-semibold text-navy-950">Chief AI</h2>
              {/* <Badge tone="navy">Explanation only</Badge> */}
            </div>
            <p className="mt-1 text-xs text-muted">
              {demoLabelFor(timestamp)} · {timelineMode} · dataset{' '}
              {dataset.toLocaleString()}
            </p>
          </div>
          {variant === 'panel' && onClose ? (
            <button
              type="button"
              className="rounded-md p-1 text-muted hover:bg-slate-100 hover:text-navy-900 lg:hidden"
              aria-label="Close AI assistant"
              onClick={onClose}
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>
        {/* <p className="mt-2 text-xs leading-relaxed text-muted">
          Optional Gemini explanation of the deterministic engine snapshot. It cannot
          change reservation, price, approvals or reminders.
        </p> */}
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-3">
        {showEmptyIntro ? (
          <div className="rounded-md border border-border bg-slate-50 px-3 py-3">
            <p className="text-sm font-medium text-navy-950">
              Ask about this checkpoint
            </p>
            <p className="mt-1.5 text-xs leading-relaxed text-muted">
              I explain the current simulated time only — reservation (HOLD receipt),
              price comparison, Finance/VP sign-offs, ownership and the engine&apos;s
              next action. No questions are sent until you choose one.
            </p>
            <p className="mt-3 text-[11px] font-semibold tracking-wide text-navy-700 uppercase">
              Suggested questions
            </p>
            <div className="mt-2 flex flex-col gap-1.5">
              {SUGGESTED.map((item) => (
                <button
                  key={item}
                  type="button"
                  className="rounded-md border border-border bg-surface px-2.5 py-2 text-left text-xs text-navy-800 hover:border-navy-300 hover:bg-white disabled:opacity-50"
                  onClick={() => {
                    void submit(item)
                  }}
                  disabled={loading}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div>
            <p className="mb-2 text-[11px] font-semibold tracking-wide text-muted uppercase">
              Suggested questions
            </p>
            <div className="flex flex-col gap-1.5">
              {SUGGESTED.map((item) => (
                <button
                  key={item}
                  type="button"
                  className="rounded-md border border-border bg-slate-50 px-2.5 py-2 text-left text-xs text-navy-800 hover:border-navy-300 hover:bg-white disabled:opacity-50"
                  onClick={() => {
                    void submit(item)
                  }}
                  disabled={loading}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
        )}

        {loading ? (
          <div className="flex items-center gap-2 text-sm text-muted" role="status">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-navy-200 border-t-navy-800" />
            Preparing explanation from the current decision snapshot…
          </div>
        ) : null}

        {error ? (
          <div className="rounded-md border border-amber-200 bg-warning-bg px-3 py-3 text-sm text-navy-900">
            <p className="font-medium text-warning">AI assistant unavailable</p>
            <p className="mt-1 text-xs text-muted">{error}</p>
          </div>
        ) : null}

        {result ? (
          <div className="space-y-3 rounded-md border border-border bg-slate-50 p-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={result.ai_available ? 'success' : 'warning'}>
                {result.ai_available ? 'Gemini explanation' : 'AI unavailable'}
              </Badge>
              {result.suggested_next_action ? (
                <Badge tone="navy">Next: {result.suggested_next_action}</Badge>
              ) : null}
            </div>
            <p className="text-sm leading-relaxed whitespace-pre-wrap text-navy-900">
              {result.answer}
            </p>
            {result.supporting_evidence_ids.length > 0 ? (
              <div>
                <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">
                  Supporting evidence
                </p>
                <ul className="mt-1.5 flex flex-wrap gap-1.5">
                  {result.supporting_evidence_ids.map((id) => (
                    <li key={id}>
                      <span className="rounded border border-border bg-surface px-2 py-0.5 font-mono text-[11px] text-navy-800">
                        {id}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>

      <form
        className="border-t border-border bg-surface px-4 py-3"
        onSubmit={(e) => {
          e.preventDefault()
          void submit(question)
        }}
      >
        <label className="sr-only" htmlFor="ask-ai-input">
          Ask Chief AI
        </label>
        <div className="relative">
          <MessageSquareText className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-muted" />
          <textarea
            id="ask-ai-input"
            rows={2}
            className="w-full resize-none rounded-md border border-border bg-slate-50 py-2 pr-3 pl-9 text-sm text-navy-900 outline-none focus:border-navy-400 focus:bg-white focus:ring-2 focus:ring-navy-500/20"
            placeholder="Ask about HOLD receipt, price, Finance/VP or next action…"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={loading}
          />
        </div>
        <Button
          type="submit"
          variant="primary"
          loading={loading}
          disabled={!question.trim()}
          className="mt-2 w-full"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Ask Chief
        </Button>
      </form>
    </>
  )

  if (variant === 'panel') {
    return (
      <aside className="flex h-full min-h-0 flex-col border-l border-border bg-surface">
        {body}
      </aside>
    )
  }

  return (
    <section className="overflow-hidden rounded-md border border-border bg-surface shadow-[0_1px_2px_rgba(15,39,68,0.04)]">
      <div className="flex max-h-[640px] min-h-[420px] flex-col">{body}</div>
    </section>
  )
}
