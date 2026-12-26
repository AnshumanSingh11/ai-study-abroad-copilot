
const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

async function parseErrorMessage(response: Response, fallback: string): Promise<string> {
  const data = await response.json().catch(() => null)
  const detail = data?.detail

  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item: { msg?: string }) => item.msg || JSON.stringify(item))
      .join(', ')
  }
  if (detail && typeof detail === 'object') {
    return JSON.stringify(detail)
  }

  return fallback
}

// --------------------------------------------------
// Student profiles
// --------------------------------------------------

export interface StudentProfile {
  id: number
  full_name: string
  email: string
  current_degree: string | null
  field_of_study: string | null
  university: string | null
  graduation_year: number | null
  cgpa: number | null
  target_degree: string | null
  target_country: string | null
  budget: number | null
  english_test: string | null
  english_score: string | null
  funding_type: string | null
}

export async function createProfile(
  profile: Record<string, unknown>
): Promise<StudentProfile> {
  const response = await fetch(`${API_URL}/api/profiles/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(profile),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to save profile')
  }

  return data
}

export async function getProfiles(): Promise<StudentProfile[]> {
  const response = await fetch(`${API_URL}/api/profiles/`)

  if (!response.ok) {
    throw new Error('Failed to fetch profiles')
  }

  return response.json()
}

export async function updateProfile(
  profileId: number,
  profile: Record<string, unknown>
): Promise<StudentProfile> {
  const response = await fetch(
    `${API_URL}/api/profiles/${profileId}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(profile),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to update profile')
  }

  return data
}

// --------------------------------------------------
// Programme recommendations
// --------------------------------------------------


export interface ProgrammeRecommendation {
  programme_id: number
  university_id: number

  programme: string
  degree_level: string
  field_of_study: string | null
  duration_months: number | null

  university: string
  country: string
  city: string | null

  tuition_amount: number | null
  tuition_currency: string | null
  tuition_period: string | null

  living_cost_amount: number | null
  living_cost_currency: string | null
  living_cost_period: string | null

  minimum_gpa: number | null
  academic_requirements: string | null

  language_test: string | null
  language_minimum_score: string | null
  language_requirements: string | null

  intake: string | null
  application_deadline: string | null

  official_program_url: string | null
  source_url: string | null
  last_verified_at: string | null

  // Profile-fit scoring (null when insufficient data coverage)
  overall_fit_score: number | null
  academic_fit_score: number | null
  field_fit_score: number | null
  degree_fit_score: number | null
  score_coverage: number
  score_confidence: 'High' | 'Moderate' | 'Limited'
  fit_label: string
  score_breakdown: {
    degree: string
    field: string
    academic: string
  }

  // Explainable recommendation breakdown
  available_scoring_criteria: string[]
  programme_relevance: {
    score: number | null
    label: string
    match_type: string
    coverage: number
    confidence: 'High' | 'Moderate' | 'Limited'
    degree_fit_score: number | null
    field_fit_score: number | null
    explanation: string
  }
  academic_eligibility_evidence: {
    status: string
    academic_fit_score: number | null
    minimum_gpa: number | null
    academic_requirements: string | null
    language_test: string | null
    language_minimum_score: string | null
    language_requirements: string | null
    explanation: string
  }
  financial_suitability: {
    status: string
    comparison_available: boolean
    tuition_amount: number | null
    tuition_currency: string | null
    tuition_period: string | null
    living_cost_amount: number | null
    living_cost_currency: string | null
    living_cost_period: string | null
    student_budget_amount: number | null
    student_budget_currency: string | null
    explanation: string
  }
  missing_information: string[]
  recommendation_reasons: string[]

  // Other recommendation information
  academic_fit: string
  financial_fit: string
  financial_comparison_available: boolean
  demo_data: boolean
}


export interface RecommendationResponse {
  student: string
  target_country: string
  target_degree: string | null
  field_of_study: string | null
  recommendation_count: number
  recommendations: ProgrammeRecommendation[]
  notice?: string
}

export interface RecommendationAnalysisResponse {
  analysis: string
}

export async function getRecommendations(
  profileId: number
): Promise<RecommendationResponse> {
  const response = await fetch(
    `${API_URL}/api/recommendations/${profileId}`
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to fetch recommendations')
  }

  return data
}

export async function getRecommendationAnalysis(
  profileId: number
): Promise<RecommendationAnalysisResponse> {
  const response = await fetch(
    `${API_URL}/api/recommendations/${profileId}/analysis`
  )

  if (!response.ok) {
    const message = await parseErrorMessage(response, 'AI analysis failed')
    throw new Error(message)
  }

  return response.json()
}

// --------------------------------------------------
// AI Study Abroad Copilot
// --------------------------------------------------

export interface CopilotMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface CopilotProgrammeReference {
  programme_id: number
  university_id: number
  programme: string
  university: string
  country: string
  degree_level: string
  field_of_study: string | null
  tuition_amount: number | null
  tuition_currency: string | null
  tuition_period: string | null
  application_deadline: string | null
  official_program_url: string | null
  last_verified_at: string | null
}

export interface CopilotChatResponse {
  status: string
  reply: string
  model: string
  programme_references: CopilotProgrammeReference[]
  context_summary: {
    profile_used: boolean
    student_name: string | null
    programmes_retrieved: number
    catalogue_active_programmes: number
  }
  notice: string
}

export async function sendCopilotMessage(payload: {
  profile_id: number | null
  message: string
  history: CopilotMessage[]
}): Promise<CopilotChatResponse> {
  const response = await fetch(`${API_URL}/api/ai/copilot/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  if (!response.ok) {
    const message = await parseErrorMessage(
      response,
      'Unable to reach AI Copilot. Please try again.'
    )
    throw new Error(message)
  }

  return response.json()
}

// --------------------------------------------------
// Shortlist & Financial Planning
// --------------------------------------------------

export interface FinancialSummary {
  tuition_amount: number | null
  tuition_currency: string | null
  tuition_period: string | null

  living_cost_amount: number | null
  living_cost_currency: string | null
  living_cost_period: string | null

  combined_catalogue_cost: number | null
  combined_currency: string | null
  combined_period: string | null
  compatibility_status: string
  explanation: string

  custom_cost_label: string | null
  custom_cost_amount: number | null
  custom_cost_currency: string | null
  custom_cost_period: string | null
  custom_cost_source: string

  student_budget_amount: number | null
  student_budget_currency: string | null
  student_budget_comparison_available: boolean
  student_budget_note: string

  missing_items: string[]
}

export interface ShortlistItem {
  id: number
  profile_id: number
  programme_id: number
  notes: string | null
  custom_cost_label: string | null
  custom_cost_amount: number | null
  custom_cost_currency: string | null
  custom_cost_period: string | null
  created_at: string
  updated_at: string
  programme: {
    id: number
    name: string
    degree_level: string
    field_of_study: string | null
    duration_months: number | null
    intake: string | null
    application_deadline: string | null
    official_program_url: string | null
    source_url: string | null
    last_verified_at: string | null
    university_id: number
    university_name: string
    country: string
    city: string | null
  }
  financial_summary: FinancialSummary
}

export async function getShortlist(profileId: number): Promise<ShortlistItem[]> {
  const response = await fetch(`${API_URL}/api/shortlist/${profileId}`)
  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Failed to load shortlist')
    throw new Error(message)
  }
  return response.json()
}

export async function addToShortlist(payload: {
  profile_id: number
  programme_id: number
  notes?: string | null
}): Promise<ShortlistItem> {
  const response = await fetch(`${API_URL}/api/shortlist/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Failed to save programme')
    throw new Error(message)
  }
  return response.json()
}

export async function updateShortlistItem(
  shortlistId: number,
  payload: {
    notes?: string | null
    custom_cost_label?: string | null
    custom_cost_amount?: number | null
    custom_cost_currency?: string | null
    custom_cost_period?: string | null
  }
): Promise<ShortlistItem> {
  const response = await fetch(`${API_URL}/api/shortlist/${shortlistId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Failed to update shortlist item')
    throw new Error(message)
  }
  return response.json()
}

export async function removeFromShortlist(shortlistId: number): Promise<void> {
  const response = await fetch(`${API_URL}/api/shortlist/${shortlistId}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Failed to remove programme')
    throw new Error(message)
  }
}

// --------------------------------------------------
// Real university catalogue
// --------------------------------------------------

export interface CatalogueUniversity {
  id: number
  name: string
  country: string
  country_code: string
  city: string | null
  state: string | null
  institution_type: string | null
  website_url: string | null
  official_source_url: string | null
  last_verified_at: string | null
  is_active: boolean
}

export interface CatalogueProgramme {
  id: number
  university_id: number
  name: string
  degree_level: string
  field_of_study: string | null
  duration_months: number | null

  tuition_amount: number | string | null
  tuition_currency: string | null
  tuition_period: string | null

  estimated_living_cost_amount: number | string | null
  living_cost_currency: string | null
  living_cost_period: string | null

  minimum_gpa: number | null
  academic_requirements: string | null

  language_test: string | null
  language_minimum_score: string | null
  language_requirements: string | null

  intake: string | null
  application_deadline: string | null

  official_program_url: string | null
  source_url: string | null
  last_verified_at: string | null
  is_active: boolean
}

export interface DiscoveryProgramme extends CatalogueProgramme {
  university: CatalogueUniversity
}

export interface PaginatedDiscoveryResponse {
  items: DiscoveryProgramme[]
  total: number
  skip: number
  limit: number
  total_programmes: number
  total_universities: number
  filters: {
    countries: string[]
    degree_levels: string[]
    currencies: string[]
  }
}

export interface DiscoverySearchParams {
  search?: string
  country?: string
  university?: string
  programme?: string
  degree_level?: string
  field_of_study?: string
  tuition_currency?: string
  min_tuition?: number
  max_tuition?: number
  has_verified_requirements?: boolean
  skip?: number
  limit?: number
}

export async function searchDiscoveryProgrammes(
  params: DiscoverySearchParams = {}
): Promise<PaginatedDiscoveryResponse> {
  const query = new URLSearchParams()

  if (params.search?.trim()) query.set('search', params.search.trim())
  if (params.country && params.country !== 'All') query.set('country', params.country)
  if (params.university?.trim()) query.set('university', params.university.trim())
  if (params.programme?.trim()) query.set('programme', params.programme.trim())
  if (params.degree_level && params.degree_level !== 'All') {
    query.set('degree_level', params.degree_level)
  }
  if (params.field_of_study?.trim()) {
    query.set('field_of_study', params.field_of_study.trim())
  }
  if (params.tuition_currency && params.tuition_currency !== 'All') {
    query.set('tuition_currency', params.tuition_currency)
  }
  if (params.min_tuition !== undefined && Number.isFinite(params.min_tuition)) {
    query.set('min_tuition', String(params.min_tuition))
  }
  if (params.max_tuition !== undefined && Number.isFinite(params.max_tuition)) {
    query.set('max_tuition', String(params.max_tuition))
  }
  if (params.has_verified_requirements !== undefined) {
    query.set('has_verified_requirements', String(params.has_verified_requirements))
  }

  const limit = Math.min(Math.max(params.limit ?? 20, 1), 100)
  const skip = Math.max(params.skip ?? 0, 0)

  query.set('skip', String(skip))
  query.set('limit', String(limit))

  const response = await fetch(`${API_URL}/api/catalog/programmes/search?${query.toString()}`)

  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Failed to load university catalogue')
    throw new Error(`Catalogue API error (${response.status}): ${message}`)
  }

  return response.json()
}

async function fetchCatalogue<T>(endpoint: string): Promise<T[]> {
  const allRecords: T[] = []
  const pageSize = 100
  let skip = 0

  while (true) {
    const url = new URL(`${API_URL}${endpoint}`)
    url.searchParams.set('skip', String(skip))
    url.searchParams.set('limit', String(pageSize))

    const response = await fetch(url.toString())

    if (!response.ok) {
      const message = await parseErrorMessage(response, 'Unknown API error')
      throw new Error(`Catalogue API error (${response.status}): ${message}`)
    }

    const data = await response.json().catch(() => null)

    if (!Array.isArray(data)) {
      throw new Error('Unexpected catalogue response format')
    }

    allRecords.push(...(data as T[]))

    if (data.length < pageSize) {
      break
    }

    skip += pageSize
  }

  return allRecords
}

export async function getCatalogueUniversities() {
  return fetchCatalogue<CatalogueUniversity>('/api/catalog/universities')
}

export async function getCatalogueProgrammes() {
  return fetchCatalogue<CatalogueProgramme>('/api/catalog/programmes')
}

export async function getDiscoveryProgrammes(): Promise<
  DiscoveryProgramme[]
> {
  const [universities, programmes] = await Promise.all([
    getCatalogueUniversities(),
    getCatalogueProgrammes(),
  ])

  const universityMap = new Map(
    universities.map(university => [
      university.id,
      university,
    ])
  )

  return programmes
    .filter(programme => programme.is_active)
    .map(programme => {
      const university = universityMap.get(
        programme.university_id
      )

      if (!university) return null

      return {
        ...programme,
        university,
      }
    })
    .filter(
      (programme): programme is DiscoveryProgramme =>
        programme !== null
    )
}
