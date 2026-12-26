import { useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  AlertCircle,
  BrainCircuit,
  ExternalLink,
  GraduationCap,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react'

import {
  sendCopilotMessage,
  type CopilotMessage,
  type CopilotProgrammeReference,
  type StudentProfile,
} from '../services/api'

interface CopilotProps {
  profile: StudentProfile | null
  onOpenProfile: () => void
}

interface ChatEntry extends CopilotMessage {
  id: number
  references?: CopilotProgrammeReference[]
  contextNote?: string
}

const SUGGESTED_QUESTIONS = [
  'Which countries should I consider for my profile?',
  "Find affordable master's programmes related to my field.",
  'Explain my current recommendations.',
  'What information am I missing before applying?',
]

function formatTuition(ref: CopilotProgrammeReference) {
  if (ref.tuition_amount === null || !ref.tuition_currency) {
    return 'Tuition unavailable'
  }
  const formatted = new Intl.NumberFormat('en-US', {
    maximumFractionDigits: 2,
  }).format(ref.tuition_amount)
  return `${ref.tuition_currency} ${formatted}${ref.tuition_period ? ` / ${ref.tuition_period}` : ''}`
}

function Copilot({ profile, onOpenProfile }: CopilotProps) {
  const [messages, setMessages] = useState<ChatEntry[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [lastFailedMessage, setLastFailedMessage] = useState('')
  const nextId = useRef(1)

  const submitQuestion = async (rawText: string) => {
    const question = rawText.trim()
    if (!question || loading) return

    setError('')
    setLastFailedMessage('')
    setInput('')

    const historyForRequest: CopilotMessage[] = messages
      .slice(-10)
      .map(({ role, content }) => ({ role, content }))

    const userEntry: ChatEntry = {
      id: nextId.current++,
      role: 'user',
      content: question,
    }

    setMessages(current => [...current, userEntry])
    setLoading(true)

    try {
      const response = await sendCopilotMessage({
        profile_id: profile?.id ?? null,
        message: question,
        history: historyForRequest,
      })

      const assistantEntry: ChatEntry = {
        id: nextId.current++,
        role: 'assistant',
        content: response.reply,
        references: response.programme_references,
        contextNote: response.context_summary.profile_used
          ? `Grounded in ${response.context_summary.programmes_retrieved} catalogue programme(s) and your saved profile.`
          : `Grounded in ${response.context_summary.programmes_retrieved} catalogue programme(s) (no saved profile attached).`,
      }

      setMessages(current => [...current, assistantEntry])
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to get a response from AI Copilot.'
      )
      setLastFailedMessage(question)
    } finally {
      setLoading(false)
    }
  }

  const clearChat = () => {
    setMessages([])
    setError('')
    setLastFailedMessage('')
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[#ff947f]">
            <BrainCircuit size={19} />
            <span className="text-xs font-bold tracking-widest">
              AI STUDY ABROAD COPILOT
            </span>
          </div>
          <h1 className="text-3xl font-bold tracking-tight">
            Ask your study abroad copilot
          </h1>
          <p className="mt-2 text-sm text-[#99979e]">
            Get guidance grounded in your saved profile and verified catalogue records.
          </p>
        </div>

        {messages.length > 0 && (
          <button
            onClick={clearChat}
            className="flex items-center gap-2 rounded-lg border border-[#45434a] bg-[#252529] px-4 py-2.5 text-xs text-[#d5d2d8] transition hover:border-[#ff947f] hover:text-[#ff947f]"
          >
            <Trash2 size={14} />
            Clear chat
          </button>
        )}
      </header>

      {!profile && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#775047] bg-[#292326] p-4 text-sm">
          <div className="flex items-center gap-3">
            <GraduationCap size={20} className="shrink-0 text-[#ff947f]" />
            <span className="text-[#d5d2d8]">
              Complete your student profile to get personalized programme and country guidance.
            </span>
          </div>
          <button
            onClick={onOpenProfile}
            className="primary-button"
          >
            COMPLETE PROFILE
          </button>
        </div>
      )}

      {/* Suggested questions */}
      <section className="rounded-xl border border-[#38363d] bg-[#252529] p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-bold tracking-widest text-[#ff947f]">
          <Sparkles size={14} />
          SUGGESTED QUESTIONS
        </div>
        <div className="flex flex-wrap gap-2">
          {SUGGESTED_QUESTIONS.map(question => (
            <button
              key={question}
              disabled={loading}
              onClick={() => submitQuestion(question)}
              className="rounded-full border border-[#45434a] bg-[#202024] px-3.5 py-2 text-xs text-[#d5d2d8] transition hover:border-[#ff947f] hover:text-[#ff947f] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {question}
            </button>
          ))}
        </div>
      </section>

      {/* Conversation panel */}
      <section className="flex min-h-[380px] flex-col gap-4 rounded-xl border border-[#38363d] bg-[#252529] p-5">
        {messages.length === 0 ? (
          <div className="my-auto py-12 text-center">
            <BrainCircuit size={32} className="mx-auto mb-3 text-[#ff947f]" />
            <h2 className="text-lg font-bold">Start a conversation</h2>
            <p className="mx-auto mt-2 max-w-md text-xs leading-6 text-[#99979e]">
              Ask about countries, postgraduate programmes, tuition and living costs,
              missing admission requirements, or next steps. Responses distinguish
              catalogue facts from general guidance.
            </p>
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            {messages.map(entry => (
              <div
                key={entry.id}
                className={
                  entry.role === 'user'
                    ? 'ml-auto max-w-[85%] rounded-2xl border border-[#775047] bg-[#382b27] px-4 py-3 text-sm text-[#f3f1f0]'
                    : 'max-w-[95%] rounded-2xl border border-[#414147] bg-[#303034] px-5 py-4 text-sm text-[#f3f1f0]'
                }
              >
                <div className="mb-1.5 text-[10px] font-bold tracking-widest text-[#ff947f]">
                  {entry.role === 'user' ? 'YOU' : 'AI COPILOT'}
                </div>

                {entry.role === 'user' ? (
                  <p className="whitespace-pre-wrap leading-6">{entry.content}</p>
                ) : (
                  <div className="space-y-3 text-sm leading-7 text-[#e4e1df]">
                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={{
                        h1: ({ children }) => <h2 className="mt-3 text-lg font-bold text-white">{children}</h2>,
                        h2: ({ children }) => <h3 className="mt-3 text-base font-bold text-white">{children}</h3>,
                        h3: ({ children }) => <h4 className="mt-2 text-sm font-bold text-white">{children}</h4>,
                        p: ({ children }) => <p className="my-1.5 text-[#d5d2d8]">{children}</p>,
                        ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5 text-[#d5d2d8]">{children}</ul>,
                        ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 pl-5 text-[#d5d2d8]">{children}</ol>,
                        a: ({ href, children }) => (
                          <a
                            href={href}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-[#ff947f] underline hover:text-[#ffae9e]"
                          >
                            {children}
                          </a>
                        ),
                        strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
                      }}
                    >
                      {entry.content}
                    </ReactMarkdown>

                    {entry.contextNote && (
                      <p className="border-t border-[#414147] pt-2 text-[11px] text-[#99979e]">
                        {entry.contextNote}
                      </p>
                    )}

                    {entry.references && entry.references.length > 0 && (
                      <div className="pt-2">
                        <div className="mb-2 text-[10px] font-bold tracking-widest text-[#ff947f]">
                          REFERENCED CATALOGUE PROGRAMMES
                        </div>
                        <div className="grid gap-2 sm:grid-cols-2">
                          {entry.references.slice(0, 6).map(ref => (
                            <div
                              key={ref.programme_id}
                              className="rounded-lg border border-[#414147] bg-[#252529] p-3 text-xs"
                            >
                              <div className="font-semibold text-[#f3f1f0]">
                                {ref.programme}
                              </div>
                              <div className="mt-0.5 text-[#99979e]">
                                {ref.university} · {ref.country}
                              </div>
                              <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#c5c2c6]">
                                <span>{formatTuition(ref)}</span>
                                {ref.official_program_url && (
                                  <a
                                    href={ref.official_program_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex items-center gap-1 text-[#ff947f] hover:underline"
                                  >
                                    Official link
                                    <ExternalLink size={11} />
                                  </a>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex max-w-[60%] items-center gap-3 rounded-2xl border border-[#414147] bg-[#303034] px-4 py-3 text-xs text-[#d5d2d8]">
                <RefreshCw size={15} className="animate-spin text-[#ff947f]" />
                Reviewing your profile and catalogue data...
              </div>
            )}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-3.5 text-xs text-red-300"
          >
            <div className="flex items-center gap-2">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
            {lastFailedMessage && (
              <button
                onClick={() => submitQuestion(lastFailedMessage)}
                disabled={loading}
                className="rounded-lg border border-red-400/40 px-3 py-1.5 text-xs text-red-200 hover:bg-red-500/20"
              >
                Retry
              </button>
            )}
          </div>
        )}

        {/* Message composer */}
        <form
          onSubmit={event => {
            event.preventDefault()
            submitQuestion(input)
          }}
          className="mt-auto flex gap-3 border-t border-[#38363d] pt-4"
        >
          <input
            type="text"
            value={input}
            onChange={event => setInput(event.target.value)}
            placeholder="Ask about countries, programmes, fees, requirements, or next steps..."
            maxLength={2000}
            disabled={loading}
            className="flex-1 rounded-xl border border-[#45434a] bg-[#202024] px-4 py-3 text-sm text-[#f3f1f0] outline-none placeholder:text-[#77747d] focus:border-[#ff947f]"
          />
          <button
            type="submit"
            disabled={loading || input.trim().length < 2}
            className="inline-flex items-center gap-2 rounded-xl bg-[#f15a24] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#ff7545] disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send size={15} />
            Send
          </button>
        </form>
      </section>

      <p className="text-xs leading-6 text-[#77747d]">
        AI Copilot uses only your saved profile and current catalogue records for factual claims.
        It does not predict admission chances or replace official university guidance. Always verify
        tuition, requirements, and deadlines directly with each university.
      </p>
    </div>
  )
}

export default Copilot
