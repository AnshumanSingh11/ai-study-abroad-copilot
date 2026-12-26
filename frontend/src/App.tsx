
import Recommendations from './pages/Recommendations'
import Copilot from './pages/Copilot'
import { useEffect, useMemo, useState } from 'react'

import Universities from './pages/Universities'
import Profile from './pages/Profile'

import {
  getProfiles,
  type StudentProfile,
} from './services/api'

import {
  LayoutDashboard,
  FolderKanban,
  Users,
  Sparkles,
  FileText,
  GraduationCap,
  Wallet,
  Search,
  CalendarDays,
  Settings,
  ChevronRight,
  Flame,
  BookOpen,
  Send,
  CheckCircle2,
  Bell,
  Menu,
  Compass,
  ClipboardList,
  X,
} from 'lucide-react'

const navigation = [
  { label: 'Dashboard', icon: LayoutDashboard },
  { label: 'My Work', icon: FolderKanban },
  { label: 'Find Mentors', icon: Users },
  { label: 'AI Tools', icon: Sparkles },
  { label: 'Essay Coach', icon: FileText, child: true },
  { label: 'SAT Prep', icon: BookOpen, child: true },
  { label: 'Financial Advisor', icon: Wallet, child: true },
  { label: 'College Search', icon: Search },
  { label: 'My Recommendations', icon: Sparkles },
  { label: 'Application Timeline', icon: CalendarDays },
  { label: 'Documents', icon: ClipboardList },
]

const initialTasks = [
  {
    id: 1,
    title: 'Complete your academic profile',
    category: 'PROFILE',
    done: false,
  },
  {
    id: 2,
    title: 'Explore your target universities',
    category: 'UNIVERSITY SEARCH',
    done: false,
  },
  {
    id: 3,
    title: 'Estimate your study abroad budget',
    category: 'FINANCIAL PLANNING',
    done: false,
  },
  {
    id: 4,
    title: 'Prepare your application documents',
    category: 'DOCUMENTS',
    done: false,
  },
]

function App() {
  const [activePage, setActivePage] = useState('Dashboard')
  const [tasks, setTasks] = useState(initialTasks)
  const [mobileOpen, setMobileOpen] = useState(false)

  const [studentProfile, setStudentProfile] =
    useState<StudentProfile | null>(null)

  const [profileLoading, setProfileLoading] = useState(true)
  const [profileError, setProfileError] = useState('')

  // Load the saved student profile when the application starts.
  useEffect(() => {
    let active = true

    async function loadStudentProfile() {
      try {
        const profiles = await getProfiles()

        if (!active) return

        setProfileError('')
        if (profiles.length > 0) {
          setStudentProfile(profiles[profiles.length - 1])
          setTasks(current =>
            current.map(task =>
              task.id === 1
                ? { ...task, done: true }
                : task
            )
          )
        }
      } catch (error) {
        if (!active) return
        setProfileError(
          error instanceof Error
            ? error.message
            : 'Unable to load student profile.'
        )
      } finally {
        if (active) {
          setProfileLoading(false)
        }
      }
    }

    loadStudentProfile()

    return () => {
      active = false
    }
  }, [])

  // Receive profile updates from the Profile component.
  const handleProfileSaved = (profile: StudentProfile) => {
    setStudentProfile(profile)
    setProfileError('')
    setTasks(current =>
      current.map(task =>
        task.id === 1
          ? { ...task, done: true }
          : task
      )
    )
  }

  const completed = tasks.filter(task => task.done).length

  const progress = Math.round(
    (completed / tasks.length) * 100
  )

  const activeTask = useMemo(
    () => tasks.find(task => !task.done),
    [tasks]
  )

  const toggleTask = (id: number) => {
    setTasks(current =>
      current.map(task =>
        task.id === id
          ? { ...task, done: !task.done }
          : task
      )
    )
  }

  const changePage = (page: string) => {
    setActivePage(page)
    setMobileOpen(false)
  }

  const sidebar = (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">A</div>
        <span className="brand-name">AurigaOS</span>
      </div>

      <div className="nav-label">WORKSPACE</div>

      {navigation.slice(0, 4).map(item => {
        const Icon = item.icon

        return (
          <button
            key={item.label}
            className={`nav-item ${
              activePage === item.label ? 'active' : ''
            }`}
            onClick={() => changePage(item.label)}
          >
            <Icon />
            {item.label}

            {item.label === 'My Work' && (
              <ChevronRight size={13} />
            )}
          </button>
        )
      })}

      <div className="nav-label">YOUR TOOLS</div>

      {navigation.slice(4).map(item => {
        const Icon = item.icon

        return (
          <button
            key={item.label}
            className={`nav-item ${
              item.child ? 'child' : ''
            } ${
              activePage === item.label ? 'active' : ''
            }`}
            onClick={() => changePage(item.label)}
          >
            <Icon />
            {item.label}
          </button>
        )
      })}

      <div className="nav-bottom">
        <button
          className={`nav-item ${
            activePage === 'Settings' ? 'active' : ''
          }`}
          onClick={() => changePage('Settings')}
        >
          <Settings />
          Settings
        </button>

        <button
          className="nav-item"
          onClick={() => changePage('My Profile')}
        >
          <div className="brand-mark">S</div>
          <span>
            {studentProfile?.full_name || 'Student Account'}
          </span>
        </button>
      </div>
    </aside>
  )

  return (
    <div className="app-shell">
      {sidebar}

      {mobileOpen && (
        <div className="mobile-overlay">
          <button
            className="icon-button close-menu"
            onClick={() => setMobileOpen(false)}
          >
            <X size={19} />
          </button>

          {sidebar}
        </div>
      )}

      <main className="workspace">
        <header className="topbar">
          <div>
            <button
              className="icon-button mobile-menu"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={19} />
            </button>

            <div className="greeting">
              Good Morning,{' '}
              {profileLoading
                ? 'Student'
                : studentProfile?.full_name || 'Student'}

              <span className="streak">
                <Flame size={12} />
                1 DAY STREAK
              </span>
            </div>

            <p className="muted">
              Your study abroad journey starts with one step.
              Let's make it count.
            </p>
          </div>

          <div className="top-actions">
            <button
              className="icon-button"
              aria-label="Notifications"
            >
              <Bell size={17} />
            </button>

            <button
              className="icon-button"
              aria-label="Profile"
              onClick={() => changePage('My Profile')}
            >
              <Users size={17} />
            </button>
          </div>
        </header>

        {profileError && (
          <div
            className="secondary-card"
            role="alert"
            style={{
              marginBottom: 18,
              borderColor: '#774747',
              color: '#ff947f',
            }}
          >
            Unable to connect to the backend API: {profileError}
          </div>
        )}

        {activePage === 'Dashboard' ? (
          <div className="dashboard-grid">
            <section className="main-column">
              <div className="priority-card">
                <div className="eyebrow">UP NEXT</div>

                <span className="status-pill">
                  {activeTask ? 'PENDING' : 'ALL COMPLETED'}
                </span>

                <div className="priority-content">
                  <div>
                    <h2>
                      {activeTask
                        ? activeTask.title
                        : 'Your initial tasks are complete!'}
                    </h2>

                    <p className="muted">
                      {activeTask
                        ? `Your next step · ${activeTask.category}`
                        : "You're ready for the next stage of your journey."}
                    </p>
                  </div>

                  <button
                    className="primary-button"
                    onClick={() =>
                      changePage(
                        activeTask?.id === 1
                          ? 'My Profile'
                          : activeTask?.id === 2
                            ? 'College Search'
                            : activeTask?.id === 3
                              ? 'Financial Advisor'
                              : activeTask?.id === 4
                                ? 'Documents'
                                : 'College Search'
                      )
                    }
                  >
                    {activeTask ? 'START NOW' : 'EXPLORE MORE'}
                    <ChevronRight size={13} />
                  </button>
                </div>
              </div>

              <div className="secondary-card">
                <div className="eyebrow">
                  PICK UP WHERE YOU LEFT OFF
                </div>

                <div className="resume-row">
                  <span>
                    Build your personalized study abroad roadmap
                  </span>
                  <ChevronRight size={15} />
                </div>
              </div>

              <div className="secondary-card">
                <div className="resume-row">
                  <div
                    style={{
                      display: 'flex',
                      gap: 12,
                      alignItems: 'center',
                    }}
                  >
                    <span className="profile-icon">
                      <BookOpen size={19} />
                    </span>

                    <div>
                      <strong>University Discovery</strong>
                      <p className="muted">
                        Explore universities that match your ambitions.
                      </p>
                    </div>
                  </div>

                  <button
                    className="icon-button"
                    aria-label="Open University Discovery"
                    onClick={() => changePage('College Search')}
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>

              <div className="secondary-card">
                <div className="resume-row">
                  <div
                    style={{
                      display: 'flex',
                      gap: 12,
                      alignItems: 'center',
                    }}
                  >
                    <span className="profile-icon">
                      <Sparkles size={19} />
                    </span>

                    <div>
                      <strong>AI Recommendations</strong>
                      <p className="muted">
                        Discover postgraduate programmes matched to your profile.
                      </p>
                    </div>
                  </div>

                  <button
                    className="icon-button"
                    aria-label="Open AI Recommendations"
                    onClick={() => changePage('My Recommendations')}
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>

              <div className="profile-card">
                <div className="profile-left">
                  <span className="profile-icon">
                    <GraduationCap size={20} />
                  </span>

                  <div>
                    <strong style={{ fontSize: 13 }}>
                      {studentProfile
                        ? 'Your student profile'
                        : 'Complete your profile'}
                    </strong>

                    <p className="muted">
                      {studentProfile
                        ? `${studentProfile.current_degree || 'Degree not specified'} · ${studentProfile.field_of_study || 'Field not specified'} · Graduation ${studentProfile.graduation_year || 'not specified'}`
                        : 'Add your academic details to personalize your recommendations.'}
                    </p>
                  </div>
                </div>

                <button
                  className="primary-button"
                  onClick={() => changePage('My Profile')}
                >
                  {studentProfile ? 'EDIT PROFILE' : 'OPEN PROFILE'}
                  <ChevronRight size={13} />
                </button>
              </div>

              <section>
                <div
                  className="resume-row"
                  style={{ marginBottom: 12 }}
                >
                  <h2
                    className="panel-title"
                    style={{ fontSize: 19 }}
                  >
                    Your Tasks
                  </h2>

                  <span className="muted">
                    {completed}/{tasks.length} completed
                  </span>
                </div>

                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{ width: `${progress}%` }}
                  />
                </div>

                <div className="task-list">
                  {tasks.map(task => (
                    <div
                      className="task-row"
                      key={task.id}
                    >
                      <input
                        className="task-check"
                        type="checkbox"
                        checked={task.done}
                        onChange={() => toggleTask(task.id)}
                        aria-label={`Complete ${task.title}`}
                      />

                      <div
                        className={`task-info ${
                          task.done ? 'task-done' : ''
                        }`}
                      >
                        <strong>{task.title}</strong>
                        <span>{task.category}</span>
                      </div>

                      <span className="task-status">
                        {task.done ? 'Completed' : 'Pending'}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            </section>

            <aside className="right-column">
              <div className="panel">
                <h3 className="panel-title">
                  My Study Journey
                </h3>

                <p className="muted">
                  Current focus: Explore
                </p>

                <p
                  className="eyebrow"
                  style={{ marginTop: 24 }}
                >
                  PHASE GOAL
                </p>

                <p className="muted">
                  Build an initial shortlist of 10–15 universities
                  across reach, match and safety categories.
                </p>

                <div className="journey-steps">
                  {[
                    { label: 'Explore', icon: Compass },
                    { label: 'Prepare', icon: BookOpen },
                    { label: 'Apply', icon: Send },
                    { label: 'Decide', icon: CheckCircle2 },
                  ].map((step, index) => {
                    const Icon = step.icon

                    return (
                      <div
                        className={`journey-step ${
                          index === 0 ? 'current' : ''
                        }`}
                        key={step.label}
                      >
                        <div className="journey-dot">
                          <Icon size={13} />
                        </div>

                        {step.label}
                      </div>
                    )
                  })}
                </div>

                <div className="stats-grid">
                  <div className="stat-box">
                    <strong>0</strong>
                    <span>COLLEGES</span>
                  </div>

                  <div className="stat-box">
                    <strong>0</strong>
                    <span>DEADLINES</span>
                  </div>

                  <div className="stat-box">
                    <strong>{completed}</strong>
                    <span>TASKS</span>
                  </div>
                </div>
              </div>

              <div className="panel">
                <div className="resume-row">
                  <h3 className="panel-title">Deadlines</h3>
                  <span className="muted">YOUR SCHEDULE</span>
                </div>

                <div className="deadline-empty">
                  <CalendarDays
                    size={23}
                    color="#99979e"
                  />

                  <p
                    className="muted"
                    style={{ fontWeight: 700 }}
                  >
                    NO UPCOMING DEADLINES
                  </p>

                  <button
                    className="text-button"
                    onClick={() =>
                      changePage('Application Timeline')
                    }
                  >
                    ADD DEADLINES →
                  </button>
                </div>
              </div>

              <div className="panel">
                <h3 className="panel-title">
                  Financial Snapshot
                </h3>

                {studentProfile?.budget ? (
                  <div>
                    <p className="muted">
                      Your planned total study budget
                    </p>

                    <h2 style={{ marginTop: 12 }}>
                      ₹{studentProfile.budget.toLocaleString('en-IN')}
                    </h2>

                    <p className="muted">
                      Funding: {studentProfile.funding_type || 'Not specified'}
                    </p>
                  </div>
                ) : (
                  <p className="muted">
                    Your estimated study abroad budget will appear here.
                  </p>
                )}

                <button
                  className="text-button"
                  onClick={() =>
                    changePage('Financial Advisor')
                  }
                >
                  OPEN FINANCIAL PLANNER →
                </button>
              </div>
            </aside>
          </div>
        ) : activePage === 'My Profile' ? (
          <Profile onSaved={handleProfileSaved} />
        ) : activePage === 'College Search' ? (
          <Universities />
        ) : activePage === 'AI Tools' ? (
          <Copilot
            profile={studentProfile}
            onOpenProfile={() => changePage('My Profile')}
          />
        ) : activePage === 'My Recommendations' ? (
          studentProfile ? (
            <Recommendations profileId={studentProfile.id} />
          ) : ( 
            <div className="panel" style={{ padding: 28 }}>
              <h2>Complete your profile first</h2>
              <p className="muted">
                We need your academic details and study preferences
                before generating personalised recommendations.
              </p>
              <button
                className="primary-button"
                onClick={() => changePage('My Profile')}
              >
                COMPLETE PROFILE
                <ChevronRight size={14} />
              </button>
            </div>
          )
        ) : (
        
        

          <div
            className="panel"
            style={{ minHeight: 300 }}
          >
            <div className="eyebrow">YOUR WORKSPACE</div>

            <h2>{activePage}</h2>

            <p className="muted">
              This module is part of the Study Abroad Copilot.
              We'll build its functionality in the upcoming
              development stages.
            </p>

            <button
              className="primary-button"
              onClick={() => changePage('Dashboard')}
            >
              BACK TO DASHBOARD
            </button>
          </div>
        )}
      </main>
    </div>
  )
}

export default App
