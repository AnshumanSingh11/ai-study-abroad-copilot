
import { useEffect, useState } from 'react'
import {
  GraduationCap,
  ArrowRight,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react'

import {
  createProfile,
  getProfiles,
  updateProfile,
  type StudentProfile,
} from '../services/api'

const initialForm = {
  full_name: '',
  email: '',
  current_degree: 'Bachelors',
  field_of_study: '',
  university: '',
  graduation_year: 2027,
  cgpa: 0,
  target_degree: "Master's",
  target_country: 'USA',
  budget: 3500000,
  english_test: 'IELTS',
  english_score: '',
  funding_type: 'Education Loan',
}

function Profile({
  onSaved,
}: {
  onSaved: (profile: StudentProfile) => void
}) {
  const [form, setForm] = useState(initialForm)
  const [profileId, setProfileId] = useState<number | null>(null)
  const [loadingProfile, setLoadingProfile] = useState(true)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState<'success' | 'error'>('success')

  useEffect(() => {
    async function loadProfile() {
      try {
        const profiles = await getProfiles()

        if (profiles.length > 0) {
          const latest = profiles[profiles.length - 1]

          setProfileId(latest.id)

          setForm({
            full_name: latest.full_name || '',
            email: latest.email || '',
            current_degree: latest.current_degree || 'Bachelors',
            field_of_study: latest.field_of_study || '',
            university: latest.university || '',
            graduation_year: latest.graduation_year ?? 2027,
            cgpa: latest.cgpa ?? 0,
            target_degree: latest.target_degree || "Master's",
            target_country: latest.target_country || 'USA',
            budget: latest.budget ?? 3500000,
            english_test: latest.english_test || 'IELTS',
            english_score: latest.english_score || '',
            funding_type: latest.funding_type || 'Education Loan',
          })
        }
      } catch (error) {
        setMessage(
          error instanceof Error
            ? error.message
            : 'Unable to load your profile'
        )
        setMessageType('error')
      } finally {
        setLoadingProfile(false)
      }
    }

    loadProfile()
  }, [])

  const updateField = (
    key: keyof typeof initialForm,
    value: string | number
  ) => {
    setForm(current => ({
      ...current,
      [key]: value,
    }))
  }

  const submitProfile = async () => {
    setLoading(true)
    setMessage('')

    try {
      const savedProfile = profileId
        ? await updateProfile(profileId, form)
        : await createProfile(form)

      setProfileId(savedProfile.id)
      onSaved(savedProfile)

      setMessage('Your profile has been saved successfully!')
      setMessageType('success')
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : 'Something went wrong'
      )
      setMessageType('error')
    } finally {
      setLoading(false)
    }
  }

  const inputClass =
    'w-full rounded-lg border border-[#45434a] bg-[#202024] px-4 py-3 text-sm text-[#f3f1f0] outline-none focus:border-[#ff947f]'

  const labelClass =
    'mb-2 block text-xs font-semibold text-[#c5c2c6]'

  if (loadingProfile) {
    return (
      <div className="mx-auto max-w-4xl rounded-xl border border-[#38363d] bg-[#252529] p-8 text-[#99979e]">
        Loading your profile...
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-7">
        <div className="mb-3 flex items-center gap-2 text-[#ff947f]">
          <GraduationCap size={20} />
          <span className="text-xs font-bold tracking-widest">
            STUDENT PROFILE
          </span>
        </div>

        <h1 className="text-3xl font-bold tracking-tight">
          Let's get to know you.
        </h1>

        <p className="mt-2 text-sm text-[#99979e]">
          Tell us about your academic background and study abroad ambitions.
        </p>
      </div>

      <div className="space-y-6">
        <section className="rounded-xl border border-[#38363d] bg-[#252529] p-6">
          <h2 className="mb-5 font-bold">
            01. Personal Information
          </h2>

          <div className="grid gap-5 sm:grid-cols-2">
            <label>
              <span className={labelClass}>Full Name</span>
              <input
                className={inputClass}
                value={form.full_name}
                onChange={e =>
                  updateField('full_name', e.target.value)
                }
                placeholder="Your full name"
                required
              />
            </label>

            <label>
              <span className={labelClass}>Email Address</span>
              <input
                className={inputClass}
                type="email"
                value={form.email}
                onChange={e =>
                  updateField('email', e.target.value)
                }
                placeholder="you@example.com"
                required
              />
            </label>
          </div>
        </section>

        <section className="rounded-xl border border-[#38363d] bg-[#252529] p-6">
          <h2 className="mb-5 font-bold">
            02. Academic Background
          </h2>

          <div className="grid gap-5 sm:grid-cols-2">
            <label>
              <span className={labelClass}>Current Degree</span>
              <select
                className={inputClass}
                value={form.current_degree}
                onChange={e =>
                  updateField('current_degree', e.target.value)
                }
              >
                <option>Bachelors</option>
                <option>Masters</option>
                <option>Diploma</option>
                <option>Other</option>
              </select>
            </label>

            <label>
              <span className={labelClass}>Field of Study</span>
              <input
                className={inputClass}
                value={form.field_of_study}
                onChange={e =>
                  updateField('field_of_study', e.target.value)
                }
                placeholder="Computer Science, Biology, Economics..."
              />
            </label>

            <label>
              <span className={labelClass}>Current University</span>
              <input
                className={inputClass}
                value={form.university}
                onChange={e =>
                  updateField('university', e.target.value)
                }
                placeholder="University name"
              />
            </label>

            <label>
              <span className={labelClass}>Graduation Year</span>
              <input
                className={inputClass}
                type="number"
                value={form.graduation_year}
                onChange={e =>
                  updateField('graduation_year', Number(e.target.value))
                }
              />
            </label>

            <label>
              <span className={labelClass}>CGPA (out of 10)</span>
              <input
                className={inputClass}
                type="number"
                step="0.01"
                min="0"
                max="10"
                value={form.cgpa || ''}
                onChange={e =>
                  updateField('cgpa', Number(e.target.value))
                }
              />
            </label>
          </div>
        </section>

        <section className="rounded-xl border border-[#38363d] bg-[#252529] p-6">
          <h2 className="mb-5 font-bold">
            03. Study Abroad Goals
          </h2>

          <div className="grid gap-5 sm:grid-cols-2">
            <label>
              <span className={labelClass}>Target Degree</span>
              <select
                className={inputClass}
                value={form.target_degree}
                onChange={e =>
                  updateField('target_degree', e.target.value)
                }
              >
                <option>Master's</option>
                <option>MBA</option>
                <option>PhD</option>
                <option>Bachelors</option>
              </select>
            </label>

            <label>
              <span className={labelClass}>Preferred Country</span>
              <select
                className={inputClass}
                value={form.target_country}
                onChange={e =>
                  updateField('target_country', e.target.value)
                }
              >
                <option>USA</option>
                <option>United Kingdom</option>
                <option>Canada</option>
                <option>Germany</option>
                <option>Netherlands</option>
                <option>France</option>
                <option>Ireland</option>
                <option>Sweden</option>
                <option>Finland</option>
                <option>Australia</option>
              </select>
            </label>

            <label>
              <span className={labelClass}>Total Budget (INR)</span>
              <input
                className={inputClass}
                type="number"
                min="0"
                value={form.budget}
                onChange={e =>
                  updateField('budget', Number(e.target.value))
                }
              />
            </label>

            <label>
              <span className={labelClass}>Funding Preference</span>
              <select
                className={inputClass}
                value={form.funding_type}
                onChange={e =>
                  updateField('funding_type', e.target.value)
                }
              >
                <option>Education Loan</option>
                <option>Self Funded</option>
                <option>Scholarship</option>
                <option>Family Sponsored</option>
                <option>Mixed Funding</option>
              </select>
            </label>
          </div>
        </section>

        <section className="rounded-xl border border-[#38363d] bg-[#252529] p-6">
          <h2 className="mb-5 font-bold">
            04. English Proficiency
          </h2>

          <div className="grid gap-5 sm:grid-cols-2">
            <label>
              <span className={labelClass}>English Test</span>
              <select
                className={inputClass}
                value={form.english_test}
                onChange={e =>
                  updateField('english_test', e.target.value)
                }
              >
                <option>IELTS</option>
                <option>TOEFL</option>
                <option>PTE</option>
                <option>Duolingo</option>
                <option>Not Attempted</option>
              </select>
            </label>

            <label>
              <span className={labelClass}>Test Score</span>
              <input
                className={inputClass}
                value={form.english_score}
                onChange={e =>
                  updateField('english_score', e.target.value)
                }
                placeholder="e.g. 7.0"
              />
            </label>
          </div>
        </section>

        {message && (
          <div className="flex items-center gap-2 rounded-lg bg-[#303034] p-4 text-sm">
            {messageType === 'success' ? (
              <CheckCircle2 size={18} className="text-[#ff947f]" />
            ) : (
              <AlertCircle size={18} className="text-red-400" />
            )}

            <span className={messageType === 'success' ? 'text-[#ff947f]' : 'text-red-400'}>
              {message}
            </span>
          </div>
        )}

        <button
          onClick={submitProfile}
          disabled={
            loading ||
            !form.full_name.trim() ||
            !form.email.trim()
          }
          className="flex w-full items-center justify-center gap-2 rounded-full bg-[#f15a24] px-6 py-4 text-sm font-bold text-white transition hover:bg-[#ff7545] disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading
            ? 'Saving...'
            : profileId
              ? 'Update My Profile'
              : 'Save My Profile'}

          <ArrowRight size={17} />
        </button>
      </div>
    </div>
  )
}

export default Profile
