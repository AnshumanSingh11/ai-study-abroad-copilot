
import { useCallback, useEffect, useState } from 'react'

import {
  Search,
  GraduationCap,
  MapPin,
  Clock,
  RefreshCw,
  AlertCircle,
  ExternalLink,
  BookOpen,
  Wallet,
  Globe,
  X,
  CalendarDays,
  Languages,
  Building2,
  FileText,
  Info,
} from 'lucide-react'

import {
  searchDiscoveryProgrammes,
  type DiscoveryProgramme,
} from '../services/api'

const PAGE_SIZE = 20

function Universities() {
  const [programmes, setProgrammes] = useState<DiscoveryProgramme[]>([])
  const [totalMatches, setTotalMatches] = useState(0)
  const [totalProgrammes, setTotalProgrammes] = useState(0)
  const [totalUniversities, setTotalUniversities] = useState(0)
  const [countries, setCountries] = useState<string[]>([])
  const [degrees, setDegrees] = useState<string[]>([])
  const [currencies, setCurrencies] = useState<string[]>([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [countryFilter, setCountryFilter] = useState('All')
  const [degreeFilter, setDegreeFilter] = useState('All')
  const [currencyFilter, setCurrencyFilter] = useState('All')
  const [minTuition, setMinTuition] = useState('')
  const [maxTuition, setMaxTuition] = useState('')
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const [page, setPage] = useState(0)

  const [selectedProgramme, setSelectedProgramme] =
    useState<DiscoveryProgramme | null>(null)

  const parsedMinTuition = minTuition.trim() === '' ? undefined : Number(minTuition)
  const parsedMaxTuition = maxTuition.trim() === '' ? undefined : Number(maxTuition)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(search)
      setPage(0)
    }, 250)

    return () => window.clearTimeout(timer)
  }, [search])

  const loadProgrammes = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const data = await searchDiscoveryProgrammes({
        search: debouncedSearch,
        country: countryFilter,
        degree_level: degreeFilter,
        tuition_currency: currencyFilter,
        min_tuition: Number.isFinite(parsedMinTuition) ? parsedMinTuition : undefined,
        max_tuition: Number.isFinite(parsedMaxTuition) ? parsedMaxTuition : undefined,
        has_verified_requirements: verifiedOnly ? true : undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      })

      setProgrammes(data.items)
      setTotalMatches(data.total)
      setTotalProgrammes(data.total_programmes)
      setTotalUniversities(data.total_universities)
      setCountries(data.filters.countries)
      setDegrees(data.filters.degree_levels)
      setCurrencies(data.filters.currencies || [])
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load university catalogue'
      )
    } finally {
      setLoading(false)
    }
  }, [
    debouncedSearch,
    countryFilter,
    degreeFilter,
    currencyFilter,
    parsedMinTuition,
    parsedMaxTuition,
    verifiedOnly,
    page,
  ])

  useEffect(() => {
    let active = true

    searchDiscoveryProgrammes({
      search: debouncedSearch,
      country: countryFilter,
      degree_level: degreeFilter,
      tuition_currency: currencyFilter,
      min_tuition: Number.isFinite(parsedMinTuition) ? parsedMinTuition : undefined,
      max_tuition: Number.isFinite(parsedMaxTuition) ? parsedMaxTuition : undefined,
      has_verified_requirements: verifiedOnly ? true : undefined,
      skip: page * PAGE_SIZE,
      limit: PAGE_SIZE,
    })
      .then(data => {
        if (!active) return
        setError('')
        setProgrammes(data.items)
        setTotalMatches(data.total)
        setTotalProgrammes(data.total_programmes)
        setTotalUniversities(data.total_universities)
        setCountries(data.filters.countries)
        setDegrees(data.filters.degree_levels)
        setCurrencies(data.filters.currencies || [])
      })
      .catch(err => {
        if (!active) return
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load university catalogue'
        )
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [
    debouncedSearch,
    countryFilter,
    degreeFilter,
    currencyFilter,
    parsedMinTuition,
    parsedMaxTuition,
    verifiedOnly,
    page,
  ])

  // Close the details panel using the Escape key.
  useEffect(() => {
    if (!selectedProgramme) return

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedProgramme(null)
      }
    }

    window.addEventListener('keydown', handleKeyDown)

    return () => {
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [selectedProgramme])

  const filteredProgrammes = programmes
  const totalPages = Math.max(1, Math.ceil(totalMatches / PAGE_SIZE))
  const uniqueUniversities = new Set(
    filteredProgrammes.map(p => p.university.id)
  ).size

  const formatTuition = (programme: DiscoveryProgramme) => {
    if (
      programme.tuition_amount === null ||
      programme.tuition_amount === undefined ||
      !programme.tuition_currency
    ) {
      return 'Not provided'
    }

    const amount = Number(programme.tuition_amount)

    if (!Number.isFinite(amount)) return 'Not provided'

    const formatted = new Intl.NumberFormat('en', {
      maximumFractionDigits: 2,
    }).format(amount)

    return `${programme.tuition_currency} ${formatted}${
      programme.tuition_period
        ? ` / ${programme.tuition_period}`
        : ''
    }`
  }

  const formatLivingCost = (programme: DiscoveryProgramme) => {
    if (
      programme.estimated_living_cost_amount === null ||
      programme.estimated_living_cost_amount === undefined ||
      !programme.living_cost_currency
    ) {
      return 'Not provided'
    }

    const amount = Number(programme.estimated_living_cost_amount)

    if (!Number.isFinite(amount)) return 'Not provided'

    const formatted = new Intl.NumberFormat('en', {
      maximumFractionDigits: 2,
    }).format(amount)

    return `${programme.living_cost_currency} ${formatted}${
      programme.living_cost_period
        ? ` / ${programme.living_cost_period}`
        : ''
    }`
  }

  const formatDuration = (months: number | null) => {
    if (!months) return 'Not provided'

    const years = Math.floor(months / 12)
    const remainingMonths = months % 12

    if (years && remainingMonths) {
      return `${years} year(s), ${remainingMonths} month(s)`
    }

    if (years) return `${years} year(s)`

    return `${months} month(s)`
  }

  const formatDate = (date: string | null) => {
    if (!date) return 'Not provided'

    const parsed = new Date(`${date}T00:00:00`)

    if (Number.isNaN(parsed.getTime())) return date

    return parsed.toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    })
  }

  const officialUrl = (programme: DiscoveryProgramme) =>
    programme.official_program_url?.trim() ||
    programme.source_url?.trim() ||
    programme.university.website_url?.trim() ||
    ''

  const detailRow = (
    label: string,
    value: string | null | undefined
  ) => (
    <div className="flex flex-col gap-1 border-b border-[#38363d] py-3 last:border-0">
      <span className="text-xs text-[#99979e]">{label}</span>
      <span className="break-words text-sm text-[#f3f1f0]">
        {value || 'Not provided'}
      </span>
    </div>
  )

  return (
    <>
      <div className="mx-auto max-w-6xl space-y-7">

        {/* Page heading */}
        <header>
          <div className="mb-3 flex items-center gap-2 text-[#ff947f]">
            <GraduationCap size={20} />
            <span className="text-xs font-bold tracking-widest">
              UNIVERSITY DISCOVERY
            </span>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-3xl font-bold">
                Find your next university.
              </h1>

              <p className="mt-2 text-sm text-[#99979e]">
                Discover universities and postgraduate programmes around the world.
              </p>
            </div>

            <button
              onClick={loadProgrammes}
              disabled={loading}
              className="flex items-center gap-2 rounded-lg border border-[#45434a] bg-[#252529] px-4 py-3 text-sm transition hover:border-[#ff947f] disabled:opacity-50"
            >
              <RefreshCw
                size={15}
                className={loading ? 'animate-spin' : ''}
              />
              Refresh
            </button>
          </div>
        </header>

        {/* Error */}
        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
            <AlertCircle size={18} />
            {error}
          </div>
        )}

        {/* Loading */}
        {loading ? (
          <div className="rounded-xl border border-[#38363d] bg-[#252529] p-12 text-center">
            <RefreshCw className="mx-auto mb-3 animate-spin text-[#ff947f]" />
            <p className="text-sm text-[#99979e]">
              Loading universities and programmes...
            </p>
          </div>
        ) : (
          <>
            {/* Summary cards */}
            <section className="grid gap-4 sm:grid-cols-3">

              <div className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <BookOpen className="mb-3 text-[#ff947f]" />
                <p className="text-2xl font-bold">
                  {totalProgrammes}
                </p>
                <p className="mt-1 text-xs text-[#99979e]">
                  Active programmes
                </p>
              </div>

              <div className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <GraduationCap className="mb-3 text-[#ff947f]" />
                <p className="text-2xl font-bold">
                  {totalUniversities}
                </p>
                <p className="mt-1 text-xs text-[#99979e]">
                  Universities represented
                </p>
              </div>

              <div className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <Globe className="mb-3 text-[#ff947f]" />
                <p className="text-2xl font-bold">
                  {countries.length}
                </p>
                <p className="mt-1 text-xs text-[#99979e]">
                  Countries represented
                </p>
              </div>

            </section>

            {/* Search and filters */}
            <section className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
              <h2 className="mb-4 font-bold">
                Explore programmes
              </h2>

              <div className="grid gap-3 md:grid-cols-3">

                <div className="relative">
                  <Search
                    size={17}
                    className="absolute left-3 top-1/2 -translate-y-1/2 text-[#99979e]"
                  />

                  <input
                    type="text"
                    value={search}
                    onChange={event => setSearch(event.target.value)}
                    placeholder="Search university or subject..."
                    className="w-full rounded-lg border border-[#45434a] bg-[#202024] py-3 pl-10 pr-3 text-sm text-white outline-none placeholder:text-[#77747d] focus:border-[#ff947f]"
                  />
                </div>

                <select
                  value={countryFilter}
                  onChange={event => {
                    setCountryFilter(event.target.value)
                    setPage(0)
                  }}
                  className="rounded-lg border border-[#45434a] bg-[#202024] px-3 py-3 text-sm text-white outline-none focus:border-[#ff947f]"
                >
                  <option value="All">All countries</option>
                  {countries.map(country => (
                    <option key={country} value={country}>
                      {country}
                    </option>
                  ))}
                </select>

                <select
                  value={degreeFilter}
                  onChange={event => {
                    setDegreeFilter(event.target.value)
                    setPage(0)
                  }}
                  className="rounded-lg border border-[#45434a] bg-[#202024] px-3 py-3 text-sm text-white outline-none focus:border-[#ff947f]"
                >
                  <option value="All">All degree types</option>
                  {degrees.map(degree => (
                    <option key={degree} value={degree}>
                      {degree}
                    </option>
                  ))}
                </select>

              </div>

              <div className="mt-3 grid gap-3 md:grid-cols-4">
                <select
                  value={currencyFilter}
                  onChange={event => {
                    setCurrencyFilter(event.target.value)
                    setPage(0)
                  }}
                  aria-label="Filter by tuition currency"
                  className="rounded-lg border border-[#45434a] bg-[#202024] px-3 py-2.5 text-sm text-white outline-none focus:border-[#ff947f]"
                >
                  <option value="All">All currencies</option>
                  {currencies.map(currency => (
                    <option key={currency} value={currency}>
                      {currency}
                    </option>
                  ))}
                </select>

                <input
                  type="number"
                  min="0"
                  value={minTuition}
                  onChange={event => {
                    setMinTuition(event.target.value)
                    setPage(0)
                  }}
                  placeholder="Min tuition"
                  aria-label="Minimum tuition"
                  className="rounded-lg border border-[#45434a] bg-[#202024] px-3 py-2.5 text-sm text-white outline-none placeholder:text-[#77747d] focus:border-[#ff947f]"
                />

                <input
                  type="number"
                  min="0"
                  value={maxTuition}
                  onChange={event => {
                    setMaxTuition(event.target.value)
                    setPage(0)
                  }}
                  placeholder="Max tuition"
                  aria-label="Maximum tuition"
                  className="rounded-lg border border-[#45434a] bg-[#202024] px-3 py-2.5 text-sm text-white outline-none placeholder:text-[#77747d] focus:border-[#ff947f]"
                />

                <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-[#45434a] bg-[#202024] px-3 py-2.5 text-xs text-[#d5d2d8]">
                  <input
                    type="checkbox"
                    checked={verifiedOnly}
                    onChange={event => {
                      setVerifiedOnly(event.target.checked)
                      setPage(0)
                    }}
                    className="accent-[#f15a24]"
                  />
                  Verified requirements only
                </label>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-[#99979e]">
                <span>
                  Showing {filteredProgrammes.length} of {totalMatches} matching programmes ({uniqueUniversities} universities on this page)
                </span>

                <button
                  onClick={() => {
                    setSearch('')
                    setDebouncedSearch('')
                    setCountryFilter('All')
                    setDegreeFilter('All')
                    setCurrencyFilter('All')
                    setMinTuition('')
                    setMaxTuition('')
                    setVerifiedOnly(false)
                    setPage(0)
                  }}
                  className="text-[#ff947f] hover:underline"
                >
                  Clear filters
                </button>
              </div>
            </section>

            {/* Programme cards */}
            <section>
              <div className="mb-5">
                <h2 className="text-xl font-bold">
                  Available programmes
                </h2>
                <p className="mt-1 text-xs text-[#99979e]">
                  Programme information is displayed from your catalogue database.
                </p>
              </div>

              {filteredProgrammes.length > 0 ? (
                <div className="grid gap-4 lg:grid-cols-2">

                  {filteredProgrammes.map(programme => {
                    const university = programme.university
                    const url = officialUrl(programme)

                    return (
                      <article
                        key={programme.id}
                        className="rounded-xl border border-[#38363d] bg-[#252529] p-5 transition hover:border-[#ff947f]/50"
                      >

                        <div className="mb-4 flex items-start justify-between gap-3">
                          <div>
                            <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-[#99979e]">
                              <MapPin size={13} />
                              {university.city
                                ? `${university.city}, `
                                : ''}
                              {university.country}
                            </div>

                            <h3 className="text-lg font-bold">
                              {university.name}
                            </h3>

                            <p className="mt-2 text-sm font-medium text-[#ff947f]">
                              {programme.name}
                            </p>
                          </div>

                          <span className="shrink-0 rounded-full border border-[#ff947f]/30 bg-[#ff947f]/10 px-3 py-1 text-xs text-[#ff947f]">
                            {programme.degree_level}
                          </span>
                        </div>

                        <div className="mb-4 rounded-lg bg-[#202024] p-3">
                          <p className="text-xs text-[#99979e]">
                            Field of study
                          </p>
                          <p className="mt-1 text-sm">
                            {programme.field_of_study || 'Not provided'}
                          </p>
                        </div>

                        <div className="space-y-3 border-t border-[#45434a] pt-4 text-sm">

                          <div className="flex items-start justify-between gap-4">
                            <span className="flex items-center gap-2 text-[#99979e]">
                              <Wallet size={14} />
                              Tuition
                            </span>
                            <span className="max-w-[65%] text-right">
                              {formatTuition(programme)}
                            </span>
                          </div>

                          <div className="flex items-center justify-between gap-4">
                            <span className="flex items-center gap-2 text-[#99979e]">
                              <Clock size={14} />
                              Duration
                            </span>
                            <span>
                              {formatDuration(programme.duration_months)}
                            </span>
                          </div>

                          <div className="flex items-center justify-between gap-4">
                            <span className="text-[#99979e]">
                              Intake
                            </span>
                            <span>
                              {programme.intake || 'Not provided'}
                            </span>
                          </div>

                          <div className="flex items-center justify-between gap-4">
                            <span className="text-[#99979e]">
                              Application deadline
                            </span>
                            <span className="text-right">
                              {formatDate(programme.application_deadline)}
                            </span>
                          </div>

                        </div>

                        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#45434a] pt-4">

                          <span className="text-xs text-[#99979e]">
                            {programme.last_verified_at
                              ? `Last verified: ${formatDate(programme.last_verified_at)}`
                              : 'Verification date unavailable'}
                          </span>

                          <button
                            onClick={() => setSelectedProgramme(programme)}
                            className="rounded-lg border border-[#ff947f]/40 px-4 py-2 text-xs font-semibold text-[#ff947f] transition hover:bg-[#ff947f]/10"
                          >
                            View details
                          </button>

                        </div>

                        {url && (
                          <a
                            href={url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-3 inline-flex items-center gap-2 text-xs text-[#99979e] transition hover:text-[#ff947f]"
                          >
                            Official programme website
                            <ExternalLink size={12} />
                          </a>
                        )}

                      </article>
                    )
                  })}

                </div>
              ) : (
                <div className="rounded-xl border border-[#38363d] bg-[#252529] p-10 text-center">
                  <Search className="mx-auto mb-3 text-[#99979e]" size={25} />

                  <h3 className="font-semibold">
                    No programmes found
                  </h3>

                  <p className="mt-2 text-sm text-[#99979e]">
                    Try changing your search or filters.
                  </p>
                </div>
              )}

              {totalPages > 1 && (
                <div className="mt-6 flex items-center justify-between rounded-xl border border-[#38363d] bg-[#252529] px-5 py-3 text-xs text-[#99979e]">
                  <span>
                    Page {page + 1} of {totalPages}
                  </span>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setPage(current => Math.max(0, current - 1))}
                      disabled={page === 0 || loading}
                      className="rounded-lg border border-[#45434a] px-3 py-1.5 text-xs text-[#f3f1f0] transition hover:border-[#ff947f] disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      Previous
                    </button>

                    <button
                      onClick={() => setPage(current => Math.min(totalPages - 1, current + 1))}
                      disabled={page + 1 >= totalPages || loading}
                      className="rounded-lg border border-[#45434a] px-3 py-1.5 text-xs text-[#f3f1f0] transition hover:border-[#ff947f] disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </section>

            <p className="text-xs leading-6 text-[#77747d]">
              Information is based on the current catalogue records. Tuition,
              deadlines and admission requirements may change. Always confirm
              details with the university's official website before applying.
            </p>
          </>
        )}
      </div>

      {/* Programme details drawer */}
      {selectedProgramme && (
        <div className="fixed inset-0 z-50">

          {/* Backdrop */}
          <button
            aria-label="Close programme details"
            onClick={() => setSelectedProgramme(null)}
            className="absolute inset-0 h-full w-full cursor-default bg-black/65 backdrop-blur-[2px]"
          />

          {/* Drawer */}
          <aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="programme-detail-title"
            className="absolute right-0 top-0 flex h-full w-full max-w-[620px] flex-col border-l border-[#45434a] bg-[#19191d] shadow-2xl"
          >

            {/* Drawer header */}
            <div className="flex items-center justify-between border-b border-[#38363d] bg-[#252529] px-6 py-5">
              <div>
                <div className="flex items-center gap-2 text-[#ff947f]">
                  <GraduationCap size={17} />
                  <span className="text-xs font-bold tracking-widest">
                    PROGRAMME DETAILS
                  </span>
                </div>

                <p className="mt-1 text-xs text-[#99979e]">
                  University discovery
                </p>
              </div>

              <button
                onClick={() => setSelectedProgramme(null)}
                aria-label="Close details panel"
                className="rounded-lg border border-[#45434a] bg-[#303034] p-2 text-[#d5d2d8] transition hover:border-[#ff947f] hover:text-[#ff947f]"
              >
                <X size={19} />
              </button>
            </div>

            {/* Drawer content */}
            <div className="flex-1 space-y-6 overflow-y-auto px-6 py-6">

              {/* Programme title */}
              <section>
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <span className="rounded-full border border-[#ff947f]/30 bg-[#ff947f]/10 px-3 py-1 text-xs font-medium text-[#ff947f]">
                    {selectedProgramme.degree_level}
                  </span>

                  {selectedProgramme.intake && (
                    <span className="rounded-full border border-[#45434a] px-3 py-1 text-xs text-[#aaa7ae]">
                      {selectedProgramme.intake}
                    </span>
                  )}
                </div>

                <h2
                  id="programme-detail-title"
                  className="text-2xl font-bold leading-tight"
                >
                  {selectedProgramme.name}
                </h2>

                <p className="mt-3 flex items-center gap-2 text-sm text-[#99979e]">
                  <Building2 size={15} />
                  {selectedProgramme.university.name}
                </p>

                <p className="mt-2 flex items-center gap-2 text-sm text-[#99979e]">
                  <MapPin size={15} />
                  {selectedProgramme.university.city
                    ? `${selectedProgramme.university.city}, `
                    : ''}
                  {selectedProgramme.university.country}
                </p>
              </section>

              {/* Quick overview */}
              <section className="grid grid-cols-2 gap-3">

                <div className="rounded-xl border border-[#38363d] bg-[#252529] p-4">
                  <Wallet size={18} className="mb-3 text-[#ff947f]" />
                  <p className="text-xs text-[#99979e]">
                    Tuition
                  </p>
                  <p className="mt-1 break-words text-sm font-semibold">
                    {formatTuition(selectedProgramme)}
                  </p>
                </div>

                <div className="rounded-xl border border-[#38363d] bg-[#252529] p-4">
                  <Clock size={18} className="mb-3 text-[#ff947f]" />
                  <p className="text-xs text-[#99979e]">
                    Duration
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {formatDuration(selectedProgramme.duration_months)}
                  </p>
                </div>

                <div className="rounded-xl border border-[#38363d] bg-[#252529] p-4">
                  <CalendarDays size={18} className="mb-3 text-[#ff947f]" />
                  <p className="text-xs text-[#99979e]">
                    Application deadline
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {formatDate(selectedProgramme.application_deadline)}
                  </p>
                </div>

                <div className="rounded-xl border border-[#38363d] bg-[#252529] p-4">
                  <BookOpen size={18} className="mb-3 text-[#ff947f]" />
                  <p className="text-xs text-[#99979e]">
                    Field of study
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {selectedProgramme.field_of_study || 'Not provided'}
                  </p>
                </div>

              </section>

              {/* Programme information */}
              <section className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <div className="mb-2 flex items-center gap-2">
                  <Info size={17} className="text-[#ff947f]" />
                  <h3 className="font-semibold">
                    Programme information
                  </h3>
                </div>

                {detailRow(
                  'Programme name',
                  selectedProgramme.name
                )}

                {detailRow(
                  'Degree qualification',
                  selectedProgramme.degree_level
                )}

                {detailRow(
                  'Field of study',
                  selectedProgramme.field_of_study
                )}

                {detailRow(
                  'Duration',
                  formatDuration(selectedProgramme.duration_months)
                )}

                {detailRow(
                  'Intake',
                  selectedProgramme.intake
                )}

                {detailRow(
                  'Tuition fee',
                  formatTuition(selectedProgramme)
                )}

                {detailRow(
                  'Estimated living cost',
                  formatLivingCost(selectedProgramme)
                )}
              </section>

              {/* Academic eligibility */}
              <section className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <div className="mb-3 flex items-center gap-2">
                  <GraduationCap size={17} className="text-[#ff947f]" />
                  <h3 className="font-semibold">
                    Academic eligibility
                  </h3>
                </div>

                {detailRow(
                  'Minimum GPA',
                  selectedProgramme.minimum_gpa !== null &&
                  selectedProgramme.minimum_gpa !== undefined
                    ? String(selectedProgramme.minimum_gpa)
                    : null
                )}

                <div className="pt-3">
                  <p className="mb-2 text-xs text-[#99979e]">
                    Academic requirements and prerequisites
                  </p>

                  <p className="whitespace-pre-wrap text-sm leading-6 text-[#d5d2d8]">
                    {selectedProgramme.academic_requirements ||
                      'Academic requirements have not been added to the catalogue. Please consult the official university website.'}
                  </p>
                </div>
              </section>

              {/* Language requirements */}
              <section className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <div className="mb-3 flex items-center gap-2">
                  <Languages size={17} className="text-[#ff947f]" />
                  <h3 className="font-semibold">
                    Language requirements
                  </h3>
                </div>

                {detailRow(
                  'Language test',
                  selectedProgramme.language_test
                )}

                {detailRow(
                  'Minimum score',
                  selectedProgramme.language_minimum_score !== null &&
                  selectedProgramme.language_minimum_score !== undefined
                    ? String(selectedProgramme.language_minimum_score)
                    : null
                )}

                <div className="pt-3">
                  <p className="mb-2 text-xs text-[#99979e]">
                    Additional language information
                  </p>

                  <p className="whitespace-pre-wrap text-sm leading-6 text-[#d5d2d8]">
                    {selectedProgramme.language_requirements ||
                      'Language requirements have not been added to the catalogue.'}
                  </p>
                </div>
              </section>

              {/* Application information */}
              <section className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <div className="mb-3 flex items-center gap-2">
                  <FileText size={17} className="text-[#ff947f]" />
                  <h3 className="font-semibold">
                    Application information
                  </h3>
                </div>

                {detailRow(
                  'Application deadline',
                  formatDate(selectedProgramme.application_deadline)
                )}

                {detailRow(
                  'Admission intake',
                  selectedProgramme.intake
                )}

                {detailRow(
                  'Last verified',
                  formatDate(selectedProgramme.last_verified_at)
                )}
              </section>

              {/* University information */}
              <section className="rounded-xl border border-[#38363d] bg-[#252529] p-5">
                <div className="mb-3 flex items-center gap-2">
                  <Building2 size={17} className="text-[#ff947f]" />
                  <h3 className="font-semibold">
                    University information
                  </h3>
                </div>

                {detailRow(
                  'University',
                  selectedProgramme.university.name
                )}

                {detailRow(
                  'Country',
                  selectedProgramme.university.country
                )}

                {detailRow(
                  'City',
                  selectedProgramme.university.city
                )}

                {detailRow(
                  'Institution type',
                  selectedProgramme.university.institution_type
                )}
              </section>

              {/* Data notice */}
              <div className="flex gap-3 rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
                <Info
                  size={18}
                  className="mt-0.5 shrink-0 text-amber-400"
                />

                <p className="text-xs leading-5 text-[#c5b99e]">
                  Information is based on the current catalogue record.
                  Missing details have not been estimated or invented.
                  Confirm tuition, eligibility and deadlines directly
                  with the university before applying.
                </p>
              </div>

            </div>

            {/* Drawer footer */}
            <div className="flex flex-wrap items-center gap-3 border-t border-[#38363d] bg-[#252529] px-6 py-4">

              {officialUrl(selectedProgramme) ? (
                <a
                  href={officialUrl(selectedProgramme)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#f15a24] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#ff7545]"
                >
                  Visit official programme
                  <ExternalLink size={15} />
                </a>
              ) : (
                <span className="flex-1 text-xs text-[#99979e]">
                  Official programme link unavailable.
                </span>
              )}

              <button
                onClick={() => setSelectedProgramme(null)}
                className="rounded-lg border border-[#45434a] px-4 py-3 text-sm text-[#d5d2d8] transition hover:border-[#ff947f]"
              >
                Close
              </button>

            </div>

          </aside>
        </div>
      )}
    </>
  )
}

export default Universities
