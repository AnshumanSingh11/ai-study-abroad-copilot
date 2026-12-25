
const API_URL = 'http://localhost:8000'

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

  // Profile-fit scoring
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

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'AI analysis failed')
  }

  return data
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
  language_minimum_score: number | null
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

async function fetchCatalogue<T>(endpoint: string): Promise<T[]> {
  const allRecords: T[] = []
  const pageSize = 100
  let skip = 0

  while (true) {
    const separator = endpoint.includes('?') ? '&' : '?'

    const response = await fetch(
      `${API_URL}${endpoint}${separator}skip=${skip}&limit=${pageSize}`
    )

    const data = await response.json().catch(() => null)

    if (!response.ok) {
      const detail = data?.detail

      const message =
        typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
            ? detail
                .map(
                  (item: { msg?: string }) =>
                    item.msg || JSON.stringify(item)
                )
                .join(', ')
            : JSON.stringify(
                detail || data || 'Unknown API error'
              )

      throw new Error(
        `Catalogue API error (${response.status}): ${message}`
      )
    }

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
  return fetchCatalogue<CatalogueUniversity>(
    '/api/catalog/universities?skip=0&limit=5000'
  )
}

export async function getCatalogueProgrammes() {
  return fetchCatalogue<CatalogueProgramme>(
    '/api/catalog/programmes?skip=0&limit=5000'
  )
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
