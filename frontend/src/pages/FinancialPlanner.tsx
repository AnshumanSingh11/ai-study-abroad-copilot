import { useState } from 'react'
import {
  AlertCircle,
  Bookmark,
  CheckCircle2,
  ExternalLink,
  MapPin,
  Save,
  Trash2,
  Wallet,
} from 'lucide-react'

import {
  removeFromShortlist,
  updateShortlistItem,
  type ShortlistItem,
  type StudentProfile,
} from '../services/api'

interface FinancialPlannerProps {
  profile: StudentProfile | null
  items: ShortlistItem[]
  onUpdated: (item: ShortlistItem) => void
  onRemoved: (shortlistId: number) => void
  onOpenProfile: () => void
  onOpenSearch: () => void
}

function formatMoney(
  amount: number | null,
  currency: string | null,
  period: string | null
) {
  if (amount === null || !currency) return 'Not provided'
  const formatted = new Intl.NumberFormat('en-US', {
    maximumFractionDigits: 2,
  }).format(amount)
  return `${currency} ${formatted}${period ? ` / ${period}` : ''}`
}

function ShortlistCard({
  item,
  onUpdated,
  onRemoved,
}: {
  item: ShortlistItem
  onUpdated: (updated: ShortlistItem) => void
  onRemoved: (shortlistId: number) => void
}) {
  const [notes, setNotes] = useState(item.notes || '')
  const [customLabel, setCustomLabel] = useState(item.custom_cost_label || '')
  const [customAmount, setCustomAmount] = useState(
    item.custom_cost_amount !== null ? String(item.custom_cost_amount) : ''
  )
  const [customCurrency, setCustomCurrency] = useState(
    item.custom_cost_currency || item.financial_summary.tuition_currency || 'EUR'
  )
  const [customPeriod, setCustomPeriod] = useState(item.custom_cost_period || '')

  const [saving, setSaving] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')

  const fin = item.financial_summary

  const saveChanges = async () => {
    setSaving(true)
    setError('')
    setFeedback('')

    const amountTrimmed = customAmount.trim()
    const parsedAmount = amountTrimmed === '' ? null : Number(amountTrimmed)

    if (parsedAmount !== null && (!Number.isFinite(parsedAmount) || parsedAmount < 0)) {
      setError('Additional estimated cost must be a valid non-negative number.')
      setSaving(false)
      return
    }

    try {
      const updated = await updateShortlistItem(item.id, {
        notes: notes.trim() || null,
        custom_cost_label: customLabel.trim() || null,
        custom_cost_amount: parsedAmount,
        custom_cost_currency: parsedAmount !== null ? customCurrency.trim().toUpperCase() : null,
        custom_cost_period: parsedAmount !== null ? customPeriod.trim() || null : null,
      })
      onUpdated(updated)
      setFeedback('Saved notes and cost estimate.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save changes.')
    } finally {
      setSaving(false)
    }
  }

  const handleRemove = async () => {
    setRemoving(true)
    setError('')
    try {
      await removeFromShortlist(item.id)
      onRemoved(item.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove programme.')
      setRemoving(false)
    }
  }

  return (
    <article className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-1.5 flex items-center gap-2 text-xs text-[#99979e]">
            <MapPin size={13} />
            {[item.programme.city, item.programme.country].filter(Boolean).join(', ')}
          </div>
          <h3 className="text-lg font-bold text-[#f3f1f0]">{item.programme.name}</h3>
          <p className="mt-1 text-sm text-[#c5c2c6]">
            {item.programme.university_name} · {item.programme.degree_level}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {item.programme.official_program_url && (
            <a
              href={item.programme.official_program_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#45434a] px-3 py-2 text-xs text-[#d5d2d8] hover:border-[#ff947f] hover:text-[#ff947f]"
            >
              Official page
              <ExternalLink size={12} />
            </a>
          )}
          <button
            onClick={handleRemove}
            disabled={removing}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/30 px-3 py-2 text-xs text-red-300 hover:bg-red-500/10 disabled:opacity-50"
          >
            <Trash2 size={13} />
            {removing ? 'Removing...' : 'Remove'}
          </button>
        </div>
      </div>

      {/* Catalogue cost breakdown */}
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg bg-[#202024] p-3">
          <div className="text-[11px] text-[#99979e]">Catalogue Tuition</div>
          <div className="mt-1 text-sm font-semibold text-[#f3f1f0]">
            {formatMoney(fin.tuition_amount, fin.tuition_currency, fin.tuition_period)}
          </div>
        </div>

        <div className="rounded-lg bg-[#202024] p-3">
          <div className="text-[11px] text-[#99979e]">Catalogue Living Cost</div>
          <div className="mt-1 text-sm font-semibold text-[#f3f1f0]">
            {formatMoney(fin.living_cost_amount, fin.living_cost_currency, fin.living_cost_period)}
          </div>
        </div>

        <div className="rounded-lg bg-[#202024] p-3">
          <div className="text-[11px] text-[#99979e]">Combined Catalogue Cost</div>
          <div className="mt-1 text-sm font-semibold text-[#ff947f]">
            {fin.combined_catalogue_cost !== null
              ? formatMoney(fin.combined_catalogue_cost, fin.combined_currency, fin.combined_period)
              : 'Not combinable'}
          </div>
        </div>
      </div>

      <p className="mt-3 text-xs leading-5 text-[#b7b5b8]">{fin.explanation}</p>
      <p className="mt-1 text-xs leading-5 text-[#99979e]">{fin.student_budget_note}</p>

      {fin.missing_items.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {fin.missing_items.map(missing => (
            <span
              key={missing}
              className="rounded-md border border-[#414147] bg-[#303034] px-2 py-1 text-[11px] text-[#b7b5b8]"
            >
              Missing: {missing}
            </span>
          ))}
        </div>
      )}

      {/* Notes + user-entered additional cost estimate */}
      <div className="mt-5 grid gap-4 border-t border-[#38363d] pt-4 lg:grid-cols-2">
        <label className="block">
          <span className="mb-1.5 block text-xs font-semibold text-[#c5c2c6]">
            Personal Notes
          </span>
          <textarea
            value={notes}
            onChange={e => setNotes(e.target.value)}
            rows={3}
            placeholder="Track scholarship links, questions for admissions, or reminders..."
            className="w-full rounded-lg border border-[#45434a] bg-[#202024] p-3 text-xs text-[#f3f1f0] outline-none placeholder:text-[#77747d] focus:border-[#ff947f]"
          />
        </label>

        <div className="rounded-lg border border-[#414147] bg-[#202024] p-3">
          <div className="mb-2 flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-[#c5c2c6]">
              Your Additional Estimate
            </span>
            <span className="rounded bg-[#38302b] px-2 py-0.5 text-[10px] font-semibold text-[#ff947f]">
              Personal estimate (not catalogue data)
            </span>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            <input
              value={customLabel}
              onChange={e => setCustomLabel(e.target.value)}
              placeholder="Label (e.g. Visa & travel)"
              className="rounded-lg border border-[#45434a] bg-[#252529] px-2.5 py-2 text-xs text-[#f3f1f0] outline-none focus:border-[#ff947f]"
            />
            <input
              type="number"
              min="0"
              step="0.01"
              value={customAmount}
              onChange={e => setCustomAmount(e.target.value)}
              placeholder="Amount"
              className="rounded-lg border border-[#45434a] bg-[#252529] px-2.5 py-2 text-xs text-[#f3f1f0] outline-none focus:border-[#ff947f]"
            />
            <input
              value={customCurrency}
              onChange={e => setCustomCurrency(e.target.value.toUpperCase())}
              maxLength={3}
              placeholder="Currency (EUR, USD...)"
              className="rounded-lg border border-[#45434a] bg-[#252529] px-2.5 py-2 text-xs text-[#f3f1f0] outline-none focus:border-[#ff947f]"
            />
            <input
              value={customPeriod}
              onChange={e => setCustomPeriod(e.target.value)}
              placeholder="Period (e.g. one-time)"
              className="rounded-lg border border-[#45434a] bg-[#252529] px-2.5 py-2 text-xs text-[#f3f1f0] outline-none focus:border-[#ff947f]"
            />
          </div>
        </div>
      </div>

      {error && (
        <div className="mt-3 flex items-center gap-2 text-xs text-red-300">
          <AlertCircle size={14} />
          {error}
        </div>
      )}

      {feedback && (
        <div className="mt-3 flex items-center gap-2 text-xs text-[#65C99A]">
          <CheckCircle2 size={14} />
          {feedback}
        </div>
      )}

      <div className="mt-4 flex justify-end">
        <button
          onClick={saveChanges}
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-lg bg-[#f15a24] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#ff7545] disabled:opacity-50"
        >
          <Save size={13} />
          {saving ? 'Saving...' : 'Save Notes & Estimate'}
        </button>
      </div>
    </article>
  )
}

function FinancialPlanner({
  profile,
  items,
  onUpdated,
  onRemoved,
  onOpenProfile,
  onOpenSearch,
}: FinancialPlannerProps) {
  if (!profile) {
    return (
      <div className="panel" style={{ padding: 28 }}>
        <h2>Complete your profile first</h2>
        <p className="muted" style={{ marginTop: 8 }}>
          Create your student profile to save shortlisted programmes and plan your finances.
        </p>
        <button className="primary-button" onClick={onOpenProfile} style={{ marginTop: 14 }}>
          COMPLETE PROFILE
        </button>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <div className="mb-2 flex items-center gap-2 text-[#ff947f]">
          <Wallet size={19} />
          <span className="text-xs font-bold tracking-widest">
            SHORTLIST &amp; FINANCIAL PLANNER
          </span>
        </div>
        <h1 className="text-3xl font-bold tracking-tight">
          Your saved programmes &amp; costs
        </h1>
        <p className="mt-2 text-sm text-[#99979e]">
          Original currencies and periods are preserved. Costs are combined only when compatible.
        </p>
      </header>

      <section className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
          <div className="text-xs text-[#99979e]">Saved Programmes</div>
          <div className="mt-2 text-2xl font-bold text-[#f3f1f0]">{items.length}</div>
        </div>

        <div className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
          <div className="text-xs text-[#99979e]">Your Planned Budget (INR)</div>
          <div className="mt-2 text-2xl font-bold text-[#ff947f]">
            {profile.budget !== null
              ? `₹${profile.budget.toLocaleString('en-IN')}`
              : 'Not provided'}
          </div>
          <p className="mt-1 text-[11px] text-[#99979e]">
            Foreign-currency costs are not converted automatically without a documented exchange rate.
          </p>
        </div>
      </section>

      {items.length === 0 ? (
        <div className="rounded-xl border border-[#38363d] bg-[#252529] p-10 text-center">
          <Bookmark size={28} className="mx-auto mb-3 text-[#ff947f]" />
          <h2 className="text-lg font-bold">No programmes shortlisted yet</h2>
          <p className="mx-auto mt-2 max-w-md text-xs leading-6 text-[#99979e]">
            Save programmes from College Search or My Recommendations to compare available tuition,
            living costs, notes, and personal estimates here.
          </p>
          <button className="primary-button" onClick={onOpenSearch} style={{ marginTop: 16 }}>
            EXPLORE PROGRAMMES
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map(item => (
            <ShortlistCard
              key={item.id}
              item={item}
              onUpdated={onUpdated}
              onRemoved={onRemoved}
            />
          ))}
        </div>
      )}
    </div>
  )
}

export default FinancialPlanner
