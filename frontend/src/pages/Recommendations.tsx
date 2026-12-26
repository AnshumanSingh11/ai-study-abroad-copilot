
import ReactMarkdown from 'react-markdown'
import { useCallback, useEffect, useState } from 'react'
import {
  ArrowUpRight,
  BookOpen,
  BrainCircuit,
  CalendarDays,
  CheckCircle2,
  Clock3,
  GraduationCap,
  MapPin,
  RefreshCw,
  Wallet,
  AlertCircle,
  ExternalLink,
} from 'lucide-react'

import {
  getRecommendations,
  getRecommendationAnalysis,
  type RecommendationResponse,
  type ProgrammeRecommendation,
} from '../services/api'

interface RecommendationsProps {
  profileId: number
}

// --------------------------------------------------
// Formatting helpers
// --------------------------------------------------

function formatAmount(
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

function formatDuration(months: number | null) {
  if (months === null) return 'Not provided'

  const years = Math.floor(months / 12)
  const remainingMonths = months % 12

  if (years && remainingMonths) {
    return `${years} year(s), ${remainingMonths} month(s)`
  }

  if (years) return `${years} year(s)`

  return `${months} month(s)`
}

// --------------------------------------------------
// Profile fit assessment
// --------------------------------------------------

function FitAssessment({
  programme,
}: {
  programme: ProgrammeRecommendation
}) {
  const overallAvailable = programme.overall_fit_score !== null
  const relevance = programme.programme_relevance
  const relevanceAvailable = relevance?.score !== null && relevance?.score !== undefined
  const academic = programme.academic_eligibility_evidence
  const financial = programme.financial_suitability

  const dimensions = [
    {
      label: 'Field relevance',
      score: programme.field_fit_score,
      explanation: programme.score_breakdown.field,
    },
    {
      label: 'Degree compatibility',
      score: programme.degree_fit_score,
      explanation: programme.score_breakdown.degree,
    },
    {
      label: 'Academic eligibility evidence',
      score: academic?.academic_fit_score ?? programme.academic_fit_score,
      explanation: academic?.explanation ?? programme.score_breakdown.academic,
    },
  ]

  const scoreColour = (score: number | null) => {
    if (score === null) return '#99979e'
    if (score >= 80) return '#65C99A'
    if (score >= 60) return '#E5B65C'
    return '#FF947F'
  }

  return (
    <div
      style={{
        marginTop: 20,
        padding: 18,
        background: '#303034',
        border: '1px solid #414147',
        borderRadius: 12,
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: 15,
          flexWrap: 'wrap',
        }}
      >
        <div>
          <div className="eyebrow">PROFILE FIT &amp; RELEVANCE ASSESSMENT</div>

          <h3 style={{ margin: '9px 0 5px', fontSize: 17 }}>
            {relevance?.label || programme.fit_label}
          </h3>

          <p className="muted" style={{ fontSize: 12 }}>
            Not an admission prediction. Based strictly on available catalogue data.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <div
            style={{
              textAlign: 'center',
              minWidth: 105,
              padding: '10px 14px',
              background: '#252529',
              borderRadius: 10,
            }}
          >
            <div
              style={{
                fontSize: 22,
                fontWeight: 700,
                color: relevanceAvailable
                  ? scoreColour(relevance.score)
                  : '#99979e',
              }}
            >
              {relevanceAvailable ? `${relevance.score}/100` : 'N/A'}
            </div>
            <div className="eyebrow">RELEVANCE</div>
          </div>

          <div
            style={{
              textAlign: 'center',
              minWidth: 105,
              padding: '10px 14px',
              background: '#252529',
              borderRadius: 10,
            }}
          >
            <div
              style={{
                fontSize: 22,
                fontWeight: 700,
                color: overallAvailable
                  ? scoreColour(programme.overall_fit_score)
                  : '#99979e',
              }}
            >
              {overallAvailable ? `${programme.overall_fit_score}/100` : 'N/A'}
            </div>
            <div className="eyebrow">OVERALL FIT</div>
          </div>
        </div>
      </div>

      <div
        style={{
          marginTop: 18,
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 12,
        }}
      >
        {dimensions.map(dimension => (
          <div
            key={dimension.label}
            style={{
              padding: 13,
              background: '#252529',
              borderRadius: 9,
            }}
          >
            <div
              style={{
                fontSize: 11,
                color: '#99979e',
                marginBottom: 8,
              }}
            >
              {dimension.label}
            </div>

            <div
              style={{
                fontSize: 17,
                fontWeight: 700,
                color: scoreColour(dimension.score),
                marginBottom: 7,
              }}
            >
              {dimension.score !== null
                ? `${dimension.score}/100`
                : 'Not evaluated'}
            </div>

            <div
              style={{
                fontSize: 11,
                color: '#B7B5B8',
                lineHeight: 1.5,
              }}
            >
              {dimension.explanation}
            </div>
          </div>
        ))}
      </div>

      {financial && (
        <div
          style={{
            marginTop: 14,
            padding: 12,
            background: '#252529',
            borderRadius: 9,
            fontSize: 12,
            color: '#D1CFCD',
            lineHeight: 1.6,
          }}
        >
          <div className="eyebrow" style={{ marginBottom: 6 }}>
            FINANCIAL COMPARISON STATUS
          </div>
          {financial.explanation}
        </div>
      )}

      {programme.recommendation_reasons && programme.recommendation_reasons.length > 0 && (
        <div style={{ marginTop: 14 }}>
          <div className="eyebrow" style={{ marginBottom: 8 }}>
            WHY THIS PROGRAMME WAS RECOMMENDED
          </div>
          <ul
            style={{
              margin: 0,
              paddingLeft: 18,
              fontSize: 12,
              color: '#D1CFCD',
              lineHeight: 1.65,
            }}
          >
            {programme.recommendation_reasons.map(reason => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      <div style={{ marginTop: 17 }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            gap: 10,
            fontSize: 12,
            marginBottom: 8,
          }}
        >
          <span style={{ color: '#B7B5B8' }}>
            Overall scoring criteria coverage
            {programme.available_scoring_criteria?.length
              ? ` (${programme.available_scoring_criteria.map(c => c.replace(/_/g, ' ')).join(', ')})`
              : ''}
          </span>

          <strong style={{ color: '#F3F1F0' }}>
            {programme.score_coverage}%
          </strong>
        </div>

        <div
          style={{
            height: 7,
            background: '#48484d',
            borderRadius: 10,
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${Math.min(
                100,
                Math.max(0, programme.score_coverage)
              )}%`,
              height: '100%',
              background: '#F15A24',
              borderRadius: 10,
            }}
          />
        </div>
      </div>

      <div
        style={{
          marginTop: 14,
          display: 'flex',
          flexWrap: 'wrap',
          gap: 8,
          alignItems: 'center',
        }}
      >
        <span
          style={{
            background: '#252529',
            borderRadius: 6,
            padding: '6px 9px',
            fontSize: 11,
            color: '#D1CFCD',
          }}
        >
          Data confidence: {programme.score_confidence}
        </span>

        <span
          style={{
            fontSize: 11,
            color: '#99979e',
          }}
        >
          Confidence reflects data availability, not admission chances.
        </span>
      </div>

      {programme.missing_information && programme.missing_information.length > 0 && (
        <div
          style={{
            marginTop: 13,
            paddingTop: 12,
            borderTop: '1px solid #414147',
          }}
        >
          <div className="eyebrow" style={{ marginBottom: 8 }}>
            MISSING INFORMATION TO VERIFY
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {programme.missing_information.map(item => (
              <span
                key={item}
                style={{
                  background: '#252529',
                  border: '1px solid #414147',
                  borderRadius: 6,
                  padding: '4px 8px',
                  fontSize: 11,
                  color: '#B7B5B8',
                }}
              >
                {item}
              </span>
            ))}
          </div>
        </div>
      )}

      {!overallAvailable && (
        <p
          style={{
            marginTop: 13,
            paddingTop: 12,
            borderTop: '1px solid #414147',
            color: '#B7B5B8',
            fontSize: 12,
            lineHeight: 1.6,
          }}
        >
          An overall compatibility score is unavailable because
          the catalogue does not contain enough information to
          assess all required dimensions (minimum 75% coverage).
          This does not mean you are unsuitable for this programme.
        </p>
      )}
    </div>
  )
}

// --------------------------------------------------
// Information item
// --------------------------------------------------

function InfoItem({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode
  label: string
  value: string
}) {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'flex-start',
        gap: 11,
        padding: '13px 0',
        borderBottom: '1px solid #38383d',
      }}
    >
      <span style={{ color: '#F15A24', marginTop: 2 }}>
        {icon}
      </span>

      <div>
        <div
          style={{
            color: '#99979e',
            fontSize: 11,
            marginBottom: 5,
          }}
        >
          {label}
        </div>

        <div
          style={{
            color: '#F3F1F0',
            fontSize: 13,
            lineHeight: 1.6,
          }}
        >
          {value}
        </div>
      </div>
    </div>
  )
}

// --------------------------------------------------
// Recommendations page
// --------------------------------------------------

function Recommendations({ profileId }: RecommendationsProps) {
  const [data, setData] = useState<RecommendationResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [analysis, setAnalysis] = useState('')
  const [analysisLoading, setAnalysisLoading] = useState(false)
  const [analysisError, setAnalysisError] = useState('')

  const loadRecommendations = useCallback(async () => {
    try {
      setLoading(true)
      setError('')
      setAnalysis('')
      setAnalysisError('')

      const result = await getRecommendations(profileId)
      setData(result)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load recommendations.'
      )
    } finally {
      setLoading(false)
    }
  }, [profileId])

  useEffect(() => {
    let active = true

    getRecommendations(profileId)
      .then(result => {
        if (!active) return
        setError('')
        setAnalysis('')
        setAnalysisError('')
        setData(result)
      })
      .catch(err => {
        if (!active) return
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load recommendations.'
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
  }, [profileId])

  const recommendations = data?.recommendations || []

  const generateAnalysis = async () => {
    try {
      setAnalysisLoading(true)
      setAnalysisError('')

      const result = await getRecommendationAnalysis(profileId)
      setAnalysis(result.analysis)
    } catch (err) {
      setAnalysisError(
        err instanceof Error
          ? err.message
          : 'Unable to generate AI analysis.'
      )
    } finally {
      setAnalysisLoading(false)
    }
  }

  // Loading state
  if (loading) {
    return (
      <div
        className="panel"
        style={{ padding: 35, textAlign: 'center' }}
      >
        <RefreshCw
          size={25}
          color="#F15A24"
          style={{ animation: 'spin 1s linear infinite' }}
        />

        <h2 style={{ marginTop: 15 }}>
          Finding your programmes...
        </h2>

        <p className="muted">
          Reviewing the available university catalogue against your profile.
        </p>
      </div>
    )
  }

  // Error state
  if (error) {
    return (
      <div className="panel" style={{ padding: 28 }}>
        <AlertCircle color="#FF947F" size={25} />

        <h2 style={{ marginTop: 12 }}>
          Unable to load recommendations
        </h2>

        <p className="muted">{error}</p>

        <button
          className="primary-button"
          onClick={loadRecommendations}
        >
          <RefreshCw size={14} /> TRY AGAIN
        </button>
      </div>
    )
  }

  if (!data) return null

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 22,
      }}
    >
      {/* Page heading */}

      <div>
        <div className="eyebrow">
          AI STUDY ABROAD COPILOT
        </div>

        <h1 style={{ fontSize: 27, margin: '10px 0 7px' }}>
          Your Recommendations
        </h1>

        <p className="muted">
          Programmes discovered using your academic profile and study
          preferences.
        </p>
      </div>

      {/* Search profile */}

      <div
        className="panel"
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 18,
        }}
      >
        <div>
          <div className="eyebrow">
            YOUR SEARCH PROFILE
          </div>

          <h3 style={{ margin: '9px 0' }}>
            {data.target_degree || 'Postgraduate programmes'}
          </h3>

          <p className="muted">
            {data.field_of_study || 'Any field'} ·{' '}
            {data.target_country || 'Any destination'}
          </p>
        </div>

        <div
          style={{
            background: '#303034',
            padding: '14px 20px',
            borderRadius: 12,
            textAlign: 'center',
          }}
        >
          <div
            style={{
              fontSize: 25,
              fontWeight: 700,
              color: '#F15A24',
            }}
          >
            {recommendations.length}
          </div>

          <div className="eyebrow">
            PROGRAMMES FOUND
          </div>
        </div>
      </div>

      {/* Programme recommendations */}

      {recommendations.length === 0 ? (
        <div className="panel" style={{ padding: 28 }}>
          <GraduationCap size={30} color="#F15A24" />

          <h3 style={{ marginTop: 12 }}>
            No matching programmes found
          </h3>

          <p className="muted">
            Try adjusting your target country, degree or field in your
            student profile.
          </p>
        </div>
      ) : (
        recommendations.map((programme, index) => (
          <div
            className="panel"
            key={programme.programme_id}
            style={{ padding: 23 }}
          >
            {/* Programme heading */}

            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                gap: 15,
                flexWrap: 'wrap',
              }}
            >
              <div style={{ flex: 1 }}>
                <div className="eyebrow">
                  RECOMMENDATION{' '}
                  {String(index + 1).padStart(2, '0')}
                </div>

                <h2
                  style={{
                    fontSize: 20,
                    lineHeight: 1.4,
                    margin: '10px 0 7px',
                  }}
                >
                  {programme.programme}
                </h2>

                <div
                  style={{
                    display: 'flex',
                    gap: 8,
                    alignItems: 'center',
                    color: '#F3F1F0',
                    fontSize: 13,
                  }}
                >
                  <GraduationCap size={15} color="#F15A24" />
                  {programme.university}
                </div>

                <div
                  style={{
                    display: 'flex',
                    gap: 7,
                    alignItems: 'center',
                    marginTop: 9,
                    color: '#99979e',
                    fontSize: 12,
                  }}
                >
                  <MapPin size={13} />

                  {[programme.city, programme.country]
                    .filter(Boolean)
                    .join(', ')}
                </div>
              </div>

              <span
                style={{
                  alignSelf: 'flex-start',
                  background: '#38302b',
                  color: '#FF947F',
                  borderRadius: 7,
                  padding: '7px 10px',
                  fontSize: 11,
                  fontWeight: 700,
                }}
              >
                {programme.degree_level}
              </span>
            </div>

            {/* Profile fit assessment */}

            <FitAssessment programme={programme} />

            {/* Programme information */}

            <div
              style={{
                display: 'grid',
                gridTemplateColumns:
                  'repeat(auto-fit, minmax(190px, 1fr))',
                gap: '0 20px',
                marginTop: 20,
                borderTop: '1px solid #38383d',
              }}
            >
              <InfoItem
                icon={<BookOpen size={16} />}
                label="FIELD OF STUDY"
                value={programme.field_of_study || 'Not provided'}
              />

              <InfoItem
                icon={<Clock3 size={16} />}
                label="PROGRAMME DURATION"
                value={formatDuration(programme.duration_months)}
              />

              <InfoItem
                icon={<Wallet size={16} />}
                label="TUITION"
                value={formatAmount(
                  programme.tuition_amount,
                  programme.tuition_currency,
                  programme.tuition_period
                )}
              />

              <InfoItem
                icon={<Wallet size={16} />}
                label="ESTIMATED LIVING COST"
                value={formatAmount(
                  programme.living_cost_amount,
                  programme.living_cost_currency,
                  programme.living_cost_period
                )}
              />

              <InfoItem
                icon={<GraduationCap size={16} />}
                label="MINIMUM GPA"
                value={
                  programme.minimum_gpa !== null
                    ? String(programme.minimum_gpa)
                    : 'Not provided'
                }
              />

              <InfoItem
                icon={<CalendarDays size={16} />}
                label="INTAKE"
                value={programme.intake || 'Not provided'}
              />

              <InfoItem
                icon={<CalendarDays size={16} />}
                label="APPLICATION DEADLINE"
                value={
                  programme.application_deadline || 'Not provided'
                }
              />

              <InfoItem
                icon={<BookOpen size={16} />}
                label="LANGUAGE TEST"
                value={
                  programme.language_test
                    ? `${programme.language_test}${
                        programme.language_minimum_score
                          ? ` · Minimum ${programme.language_minimum_score}`
                          : ''
                      }`
                    : 'Not provided'
                }
              />
            </div>

            {/* Academic requirements */}

            <div
              style={{
                marginTop: 19,
                padding: 15,
                background: '#303034',
                borderRadius: 10,
              }}
            >
              <div className="eyebrow">
                ACADEMIC REQUIREMENTS
              </div>

              <p
                style={{
                  fontSize: 13,
                  color: '#D1CFCD',
                  lineHeight: 1.7,
                  marginTop: 9,
                }}
              >
                {programme.academic_requirements ||
                  programme.language_requirements ||
                  'Detailed admission requirements are not currently available in the catalogue.'}
              </p>
            </div>

            {/* Official links */}

            <div
              style={{
                display: 'flex',
                gap: 12,
                flexWrap: 'wrap',
                marginTop: 19,
              }}
            >
              {programme.official_program_url && (
                <a
                  href={programme.official_program_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="primary-button"
                  style={{ textDecoration: 'none' }}
                >
                  OFFICIAL PROGRAMME PAGE
                  <ExternalLink size={14} />
                </a>
              )}

              {programme.source_url && (
                <a
                  href={programme.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-button"
                  style={{ textDecoration: 'none' }}
                >
                  VIEW SOURCE <ArrowUpRight size={14} />
                </a>
              )}
            </div>

            {/* Verification information */}

            <div
              style={{
                marginTop: 17,
                color: '#99979e',
                fontSize: 11,
              }}
            >
              Last verified:{' '}
              {programme.last_verified_at ||
                'Verification date unavailable'}
            </div>
          </div>
        ))
      )}

      {/* AI recommendation analysis */}

      {recommendations.length > 0 && (
        <div className="panel" style={{ padding: 23 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 11,
              marginBottom: 12,
            }}
          >
            <BrainCircuit color="#F15A24" size={23} />

            <div>
              <h3 style={{ margin: 0 }}>
                AI Recommendation Analysis
              </h3>

              <p
                className="muted"
                style={{ fontSize: 12, marginTop: 4 }}
              >
                Understand your results with an AI-generated explanation.
              </p>
            </div>
          </div>

          {!analysis && (
            <button
              className="primary-button"
              onClick={generateAnalysis}
              disabled={analysisLoading}
            >
              {analysisLoading ? (
                <>
                  <RefreshCw size={14} />
                  GENERATING ANALYSIS...
                </>
              ) : (
                <>
                  <BrainCircuit size={14} />
                  ANALYSE MY RECOMMENDATIONS
                </>
              )}
            </button>
          )}

          {analysisError && (
            <p
              style={{
                color: '#FF947F',
                fontSize: 13,
                marginTop: 12,
              }}
            >
              {analysisError}
            </p>
          )}

          {analysis && (
            <div
              style={{
                background: '#303034',
                borderRadius: 10,
                padding: 20,
                marginTop: 12,
                lineHeight: 1.8,
                fontSize: 13,
                color: '#F3F1F0',
              }}
            >
              <ReactMarkdown
                components={{
                  h1: ({ children }) => (
                    <h2
                      style={{
                        fontSize: 20,
                        margin: '18px 0 10px',
                      }}
                    >
                      {children}
                    </h2>
                  ),

                  h2: ({ children }) => (
                    <h3
                      style={{
                        fontSize: 17,
                        margin: '18px 0 10px',
                      }}
                    >
                      {children}
                    </h3>
                  ),

                  h3: ({ children }) => (
                    <h4
                      style={{
                        fontSize: 15,
                        margin: '15px 0 8px',
                      }}
                    >
                      {children}
                    </h4>
                  ),

                  p: ({ children }) => (
                    <p
                      style={{
                        margin: '9px 0',
                        color: '#D1CFCD',
                      }}
                    >
                      {children}
                    </p>
                  ),

                  li: ({ children }) => (
                    <li
                      style={{
                        marginBottom: 7,
                        color: '#D1CFCD',
                      }}
                    >
                      {children}
                    </li>
                  ),

                  ul: ({ children }) => (
                    <ul
                      style={{
                        paddingLeft: 22,
                        margin: '10px 0',
                      }}
                    >
                      {children}
                    </ul>
                  ),

                  ol: ({ children }) => (
                    <ol
                      style={{
                        paddingLeft: 22,
                        margin: '10px 0',
                      }}
                    >
                      {children}
                    </ol>
                  ),

                  a: ({ href, children }) => (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{
                        color: '#FF947F',
                        textDecoration: 'underline',
                      }}
                    >
                      {children}
                    </a>
                  ),

                  hr: () => (
                    <hr
                      style={{
                        border: 0,
                        borderTop: '1px solid #48484d',
                        margin: '18px 0',
                      }}
                    />
                  ),
                }}
              >
                {analysis}
              </ReactMarkdown>
            </div>
          )}
        </div>
      )}

      {/* Disclaimer */}

      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 10,
          color: '#99979e',
          fontSize: 12,
          lineHeight: 1.6,
        }}
      >
        <CheckCircle2 size={16} color="#F15A24" />

        <span>
          These recommendations are based on available catalogue data.
          They are not admission predictions. Always verify programme
          requirements, fees and deadlines with the university.
        </span>
      </div>
    </div>
  )
}

export default Recommendations
