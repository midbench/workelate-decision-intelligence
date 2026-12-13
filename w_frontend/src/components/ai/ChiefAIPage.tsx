import { useEffect, useMemo, useRef, useState } from 'react'
import clsx from 'clsx'
import {
  History,
  LoaderCircle,
  Plus,
  SendHorizontal,
  Sparkles,
  PanelLeft,
} from 'lucide-react'
import { decisionApi } from '../../api/decisionApi'
import { demoLabelFor } from '../../constants/controls'
import {
  appendMessage,
  createConversation,
  historyForApi,
  loadConversations,
  type ChiefAiConversation,
  upsertConversation,
} from '../../lib/chiefAiStore'
import type { DashboardMeta, DatasetSize, SimulatedTime, TimelineMode } from '../../types'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'

interface ChiefAIPageProps {
  dataset: DatasetSize
  timestamp: SimulatedTime
  timelineMode: TimelineMode
  meta: DashboardMeta | null
  locationLabel?: string | null
  onOpenEvidence: (evidenceId: string) => void
}

function greetingForNow(actor: string | null | undefined): string {
  const hour = new Date().getHours()
  const part =
    hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
  const name = actor?.trim()
  return name ? `${part}, ${name.split(' ')[0]}.` : `${part}.`
}

function buildSuggestedPrompts(locationLabel: string | null | undefined): string[] {
  const place = locationLabel?.trim() || 'current'
  return [
    'Which decisions need my attention?',
    `Explain the ${place} bus reservation issue.`,
    'Who is responsible for pending decisions?',
    'Summarise organisational risks.',
    'What approvals are currently pending?',
  ]
}

export function ChiefAIPage({
  dataset,
  timestamp,
  timelineMode,
  meta,
  locationLabel,
  onOpenEvidence,
}: ChiefAIPageProps) {
  const [conversations, setConversations] = useState<ChiefAiConversation[]>(() =>
    loadConversations(),
  )
  const [activeId, setActiveId] = useState<string | null>(null)
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [status, setStatus] = useState<{
    ai_available: boolean
    model: string | null
    message: string
  } | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const active = useMemo(
    () => conversations.find((c) => c.id === activeId) ?? null,
    [conversations, activeId],
  )

  const suggested = useMemo(
    () => buildSuggestedPrompts(locationLabel ?? meta?.subtitle),
    [locationLabel, meta?.subtitle],
  )

  // Status only — never call Gemini ask on page load.
  useEffect(() => {
    let cancelled = false
    void decisionApi
      .aiStatus()
      .then((s) => {
        if (!cancelled) {
          setStatus(s)
          setStatusError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setStatus({
            ai_available: false,
            model: null,
            message: 'AI status unavailable',
          })
          setStatusError(
            err instanceof Error ? err.message : 'Could not reach AI status endpoint.',
          )
        }
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [active?.messages.length, loading])

  function startNewConversation() {
    const conv = createConversation({ dataset, timestamp, timelineMode })
    setConversations((prev) => upsertConversation(prev, conv))
    setActiveId(conv.id)
    setDraft('')
    setHistoryOpen(false)
    textareaRef.current?.focus()
  }

  function openConversation(id: string) {
    setActiveId(id)
    setHistoryOpen(false)
  }

  async function submit(text: string) {
    const q = text.trim()
    if (!q || loading) return

    let conv = active
    if (!conv) {
      conv = createConversation({ dataset, timestamp, timelineMode })
      setActiveId(conv.id)
    }

    // Bind conversation to current dashboard checkpoint context.
    conv = {
      ...conv,
      dataset,
      timestamp,
      timelineMode,
    }

    conv = appendMessage(conv, { role: 'user', content: q })
    setConversations((prev) => upsertConversation(prev, conv!))
    setDraft('')
    setLoading(true)

    try {
      const history = historyForApi(conv).slice(0, -1) // exclude the just-added user turn
      const response = await decisionApi.askAI({
        dataset,
        timestamp,
        timelineMode,
        question: q,
        history,
      })
      const next = appendMessage(conv, {
        role: 'assistant',
        content: response.answer,
        evidenceIds: response.supporting_evidence_ids,
        suggestedNextAction: response.suggested_next_action,
        aiAvailable: response.ai_available,
      })
      setConversations((prev) => upsertConversation(prev, next))
      setStatus((prev) =>
        prev
          ? { ...prev, ai_available: response.ai_available }
          : {
              ai_available: response.ai_available,
              model: null,
              message: response.ai_available
                ? 'Gemini explanation layer ready'
                : 'AI assistant unavailable',
            },
      )
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'AI assistant unavailable. The dashboard remains usable.'
      const next = appendMessage(conv, {
        role: 'assistant',
        content: message,
        error: true,
        aiAvailable: false,
      })
      setConversations((prev) => upsertConversation(prev, next))
    } finally {
      setLoading(false)
    }
  }

  const showWelcome = !active || active.messages.length === 0

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden bg-canvas">
      <header className="shrink-0 border-b border-border bg-surface">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5 lg:px-6">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Sparkles className="h-5 w-5 text-navy-700" aria-hidden />
              <h1 className="text-base font-semibold tracking-tight text-navy-950 sm:text-lg">
                Chief AI
              </h1>
              {status ? (
                <Badge tone={status.ai_available ? 'success' : 'warning'}>
                  {status.ai_available ? 'AI available' : 'AI unavailable'}
                </Badge>
              ) : (
                <Badge tone="neutral">Checking status…</Badge>
              )}
            </div>
            <p className="mt-1 text-xs text-muted sm:text-sm">
              {demoLabelFor(timestamp)} · {timelineMode} · dataset{' '}
              {dataset.toLocaleString()}
              {meta?.organization ? ` · ${meta.organization}` : ''}
              {status?.model ? ` · ${status.model}` : ''}
            </p>
            {statusError ? (
              <p className="mt-1 text-xs text-warning">{statusError}</p>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setHistoryOpen((v) => !v)}
            >
              <History className="h-3.5 w-3.5" aria-hidden />
              History
            </Button>
            <Button type="button" variant="primary" size="sm" onClick={startNewConversation}>
              <Plus className="h-3.5 w-3.5" aria-hidden />
              New conversation
            </Button>
          </div>
        </div>
      </header>

      <div className="flex min-h-0 flex-1 overflow-hidden">
        <aside
          className={clsx(
            'shrink-0 border-r border-border bg-surface',
            historyOpen ? 'flex w-64 flex-col' : 'hidden',
            'lg:flex lg:w-64 lg:flex-col',
          )}
        >
          <div className="border-b border-border-subtle px-3 py-2.5">
            <p className="text-[11px] font-semibold tracking-[0.08em] text-navy-600 uppercase">
              Conversations
            </p>
            <p className="mt-0.5 text-[11px] text-muted">
              Stored in this browser only — not server memory.
            </p>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-2">
            {conversations.length === 0 ? (
              <p className="px-2 py-4 text-xs text-muted">No saved conversations yet.</p>
            ) : (
              <ul className="space-y-1">
                {conversations.map((c) => (
                  <li key={c.id}>
                    <button
                      type="button"
                      onClick={() => openConversation(c.id)}
                      className={clsx(
                        'w-full rounded-md px-2.5 py-2 text-left transition-colors',
                        c.id === activeId
                          ? 'bg-navy-900 text-white'
                          : 'text-navy-800 hover:bg-slate-100',
                      )}
                    >
                      <span className="block truncate text-sm font-medium">{c.title}</span>
                      <span
                        className={clsx(
                          'mt-0.5 block text-[11px]',
                          c.id === activeId ? 'text-navy-200' : 'text-muted',
                        )}
                      >
                        {new Date(c.updatedAt).toLocaleString()}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <button
            type="button"
            className="flex items-center gap-2 border-t border-border px-3 py-2 text-xs text-muted lg:hidden"
            onClick={() => setHistoryOpen(false)}
          >
            <PanelLeft className="h-3.5 w-3.5" aria-hidden />
            Hide history
          </button>
        </aside>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6 lg:px-8">
            {showWelcome ? (
              <div className="mx-auto flex max-w-2xl flex-col items-stretch pt-6 sm:pt-10">
                <h2 className="text-2xl font-semibold tracking-tight text-navy-950 sm:text-3xl">
                  {greetingForNow(meta?.actor)}
                </h2>
                <p className="mt-2 text-sm text-muted sm:text-base">
                  What would you like to understand about your organisation?
                </p>
                <p className="mt-3 text-xs leading-relaxed text-muted">
                  Chief AI explains the deterministic engine snapshot for the selected
                  dataset and checkpoint. It cannot send email, change approvals, or
                  invent evidence.
                </p>

                <div className="mt-6 grid gap-2 sm:grid-cols-2">
                  {suggested.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      disabled={loading}
                      onClick={() => {
                        void submit(prompt)
                      }}
                      className="rounded-md border border-border bg-surface px-3 py-3 text-left text-sm text-navy-800 shadow-[0_1px_2px_rgba(15,39,68,0.04)] transition-colors hover:border-navy-300 hover:bg-navy-50/50 disabled:opacity-50"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="mx-auto max-w-3xl space-y-4 pb-6">
                {active?.messages.map((message) => (
                  <div
                    key={message.id}
                    className={clsx(
                      'rounded-md border px-4 py-3',
                      message.role === 'user'
                        ? 'ml-6 border-navy-200 bg-navy-50/60 sm:ml-16'
                        : message.error
                          ? 'mr-6 border-amber-200 bg-warning-bg sm:mr-16'
                          : 'mr-6 border-border bg-surface sm:mr-16',
                    )}
                  >
                    <p className="text-[11px] font-semibold tracking-wide text-navy-600 uppercase">
                      {message.role === 'user' ? 'You' : 'Chief AI'}
                    </p>
                    <p className="mt-1.5 text-sm leading-relaxed whitespace-pre-wrap text-navy-900">
                      {message.content}
                    </p>
                    {message.role === 'assistant' && !message.error ? (
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Badge tone={message.aiAvailable ? 'success' : 'warning'}>
                          {message.aiAvailable ? 'Gemini explanation' : 'Fallback / unavailable'}
                        </Badge>
                        {message.suggestedNextAction ? (
                          <Badge tone="navy">Next: {message.suggestedNextAction}</Badge>
                        ) : null}
                      </div>
                    ) : null}
                    {message.evidenceIds && message.evidenceIds.length > 0 ? (
                      <div className="mt-3">
                        <p className="text-[11px] font-semibold tracking-wide text-muted uppercase">
                          Supporting evidence
                        </p>
                        <ul className="mt-1.5 flex flex-wrap gap-1.5">
                          {message.evidenceIds.map((id) => (
                            <li key={id}>
                              <button
                                type="button"
                                onClick={() => onOpenEvidence(id)}
                                className="rounded border border-border bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-navy-800 hover:border-navy-400 hover:bg-white"
                              >
                                {id}
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                    {message.error ? (
                      <div className="mt-3">
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          disabled={loading}
                          onClick={() => {
                            const prior = active?.messages
                              .slice()
                              .reverse()
                              .find((m) => m.role === 'user' && !m.error)
                            if (prior) void submit(prior.content)
                          }}
                        >
                          Retry
                        </Button>
                      </div>
                    ) : null}
                  </div>
                ))}
                {loading ? (
                  <div
                    className="mr-6 flex items-center gap-2 rounded-md border border-border bg-surface px-4 py-3 text-sm text-muted sm:mr-16"
                    role="status"
                  >
                    <LoaderCircle className="h-4 w-4 animate-spin text-navy-700" aria-hidden />
                    Preparing explanation from the current decision snapshot…
                  </div>
                ) : null}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          <form
            className="shrink-0 border-t border-border bg-surface px-4 py-3 sm:px-6 lg:px-8"
            onSubmit={(e) => {
              e.preventDefault()
              void submit(draft)
            }}
          >
            <div className="mx-auto max-w-3xl">
              <label className="sr-only" htmlFor="chief-ai-composer">
                Message Chief AI
              </label>
              <div className="rounded-md border border-border bg-slate-50 focus-within:border-navy-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-navy-500/20">
                <textarea
                  id="chief-ai-composer"
                  ref={textareaRef}
                  rows={3}
                  className="w-full resize-none bg-transparent px-3 py-3 text-sm text-navy-900 outline-none"
                  placeholder="Ask about decisions, reservation security, approvals, ownership or risks…"
                  value={draft}
                  disabled={loading}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault()
                      void submit(draft)
                    }
                  }}
                />
                <div className="flex items-center justify-between gap-2 border-t border-border-subtle px-3 py-2">
                  <p className="text-[11px] text-muted">
                    Enter to send · Shift+Enter for newline
                  </p>
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    loading={loading}
                    disabled={!draft.trim()}
                  >
                    <SendHorizontal className="h-3.5 w-3.5" aria-hidden />
                    Send
                  </Button>
                </div>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
