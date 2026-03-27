import { useEffect, useMemo, useState } from 'react'
import MicPanel from './components/MicPanel'
import Sidebar from './components/Sidebar'

const API_BASE = '/svc/intelligence'
const AUTH_STORAGE_KEY = 'auth_token'
const USER_STORAGE_KEY = 'auth_user_id'
const REFRESH_STORAGE_KEY = 'auth_refresh_token'

function navigateTo(pathname, replace = false) {
  const method = replace ? 'replaceState' : 'pushState'
  window.history[method]({}, '', pathname)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

function getStoredAuth() {
  return {
    token: window.localStorage.getItem(AUTH_STORAGE_KEY) || '',
    userId: window.localStorage.getItem(USER_STORAGE_KEY) || '',
    refreshToken: window.localStorage.getItem(REFRESH_STORAGE_KEY) || '',
  }
}

async function parseResponse(response) {
  const contentType = response.headers.get('content-type') || ''

  if (contentType.includes('application/json')) {
    return response.json()
  }

  return response.text()
}

async function request(endpoint, options = {}) {
  const response = await fetch(`${API_BASE}${endpoint}`, options)
  const payload = await parseResponse(response)

  if (!response.ok) {
    const message =
      typeof payload === 'string'
        ? payload
        : payload?.detail || payload?.message || `Request failed with status ${response.status}`
    throw new Error(message)
  }

  return payload
}

function formatReportPreview(report) {
  if (report.raw_transcription?.trim()) {
    return report.raw_transcription
  }

  const contentLines = Object.entries(report.content || {}).map(([key, value]) => `${key}: ${value ?? ''}`)
  if (report.impression) {
    contentLines.push(`Impression: ${report.impression}`)
  }

  return contentLines.join('\n')
}

function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="page auth-page">
      <div className="card auth-card">
        <h1>{title}</h1>
        <p className="subtitle">{subtitle}</p>
        <div className="form">{children}</div>
        {footer}
      </div>
    </div>
  )
}

function LoginScreen({ onLogin }) {
  const [loginId, setLoginId] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState({ loading: false, message: '' })

  const validate = () => {
    const nextErrors = {}
    if (!loginId.trim()) {
      nextErrors.loginId = 'Login ID is required.'
    }
    if (!password) {
      nextErrors.password = 'Password is required.'
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setStatus({ loading: true, message: '' })

    if (!validate()) {
      setStatus({ loading: false, message: '' })
      return
    }

    try {
      await onLogin({ loginId, password })
    } catch (error) {
      setStatus({ loading: false, message: error.message || 'Login failed. Please try again.' })
      return
    }

    setStatus({ loading: false, message: 'Login successful.' })
  }

  return (
    <AuthLayout
      title="Login Page"
      subtitle="Radiology AI Platform"
      footer={
        <>
          <p className="link-row">
            <button type="button" className="text-link" onClick={() => navigateTo('/register')}>
              Click here for Register
            </button>
          </p>
          {status.message ? <p className="status">{status.message}</p> : null}
        </>
      }
    >
      <form onSubmit={handleSubmit} className="auth-form">
        <label>
          Login ID
          <input
            type="text"
            value={loginId}
            onChange={(event) => setLoginId(event.target.value)}
            placeholder="Enter your email"
            autoComplete="username"
          />
          {errors.loginId ? <span className="error">{errors.loginId}</span> : null}
        </label>

        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Enter your password"
            autoComplete="current-password"
          />
          {errors.password ? <span className="error">{errors.password}</span> : null}
        </label>

        <button type="submit" className="primary auth-submit" disabled={status.loading}>
          {status.loading ? 'Signing in...' : 'Submit'}
        </button>
      </form>
    </AuthLayout>
  )
}

function RegisterScreen({ onRegister }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState({ loading: false, message: '' })

  const validate = () => {
    const nextErrors = {}
    if (!email.trim()) {
      nextErrors.email = 'Email is required.'
    }
    if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      nextErrors.email = 'Enter a valid email address.'
    }
    if (!password) {
      nextErrors.password = 'Password is required.'
    }
    if (password && password.length < 8) {
      nextErrors.password = 'Minimum 8 characters.'
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setStatus({ loading: true, message: '' })

    if (!validate()) {
      setStatus({ loading: false, message: '' })
      return
    }

    try {
      await onRegister({ email, password })
    } catch (error) {
      setStatus({ loading: false, message: error.message || 'Registration failed. Please try again.' })
      return
    }

    setStatus({ loading: false, message: 'Registration successful. Please log in.' })
    window.setTimeout(() => {
      navigateTo('/login', true)
    }, 900)
  }

  return (
    <AuthLayout
      title="Register Page"
      subtitle="Create your Radiology AI account"
      footer={
        <>
          <p className="link-row">
            <button type="button" className="text-link" onClick={() => navigateTo('/login')}>
              Back to Login
            </button>
          </p>
          {status.message ? <p className="status">{status.message}</p> : null}
        </>
      }
    >
      <form onSubmit={handleSubmit} className="auth-form">
        <label>
          Email ID
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@hospital.com"
            autoComplete="email"
          />
          {errors.email ? <span className="error">{errors.email}</span> : null}
        </label>

        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Create a password"
            autoComplete="new-password"
          />
          {errors.password ? <span className="error">{errors.password}</span> : null}
        </label>

        <button type="submit" className="primary auth-submit" disabled={status.loading}>
          {status.loading ? 'Submitting...' : 'Submit'}
        </button>
      </form>
    </AuthLayout>
  )
}

function ReportWorkspace({ authToken, onLogout }) {
  const [templates, setTemplates] = useState([])
  const [reports, setReports] = useState([])
  const [selectedReportId, setSelectedReportId] = useState('')
  const [transcript, setTranscript] = useState('')
  const [statusMessage, setStatusMessage] = useState('Ready to dictate and save reports.')
  const [isLoadingReports, setIsLoadingReports] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [isDownloading, setIsDownloading] = useState(false)
  const [sidebarError, setSidebarError] = useState('')
  const [panelError, setPanelError] = useState('')

  const authHeaders = useMemo(
    () => ({
      Authorization: `Bearer ${authToken}`,
      'Content-Type': 'application/json',
    }),
    [authToken],
  )

  const selectedReport = reports.find((report) => report.id === selectedReportId) || null

  const handleUnauthorized = () => {
    onLogout()
    navigateTo('/login', true)
  }

  const loadTemplates = async () => {
    try {
      const templateList = await request('/api/templates', {
        headers: authHeaders,
      })
      setTemplates(Array.isArray(templateList) ? templateList : [])
    } catch (error) {
      if (error.message === 'Not authenticated') {
        handleUnauthorized()
        return
      }
      throw error
    }
  }

  const loadReports = async () => {
    setIsLoadingReports(true)
    setSidebarError('')

    try {
      const data = await request('/api/reports?page=1&page_size=100', {
        headers: authHeaders,
      })
      setReports(Array.isArray(data?.items) ? data.items : [])
    } catch (error) {
      if (error.message === 'Not authenticated') {
        handleUnauthorized()
        return
      }
      setSidebarError(error.message || 'Failed to load reports.')
    } finally {
      setIsLoadingReports(false)
    }
  }

  useEffect(() => {
    const bootstrap = async () => {
      try {
        await Promise.all([loadTemplates(), loadReports()])
      } catch (error) {
        setStatusMessage(error.message || 'Unable to connect to the backend.')
      }
    }

    bootstrap()
  }, [authHeaders])

  const handleSelectReport = async (reportId) => {
    setSidebarError('')
    setStatusMessage('Loading report...')

    try {
      const report = await request(`/api/reports/${reportId}`, {
        headers: authHeaders,
      })
      setSelectedReportId(report.id)
      setTranscript(formatReportPreview(report))
      setReports((current) => current.map((item) => (item.id === report.id ? report : item)))
      setStatusMessage('Report loaded into the editor.')
    } catch (error) {
      if (error.message === 'Not authenticated') {
        handleUnauthorized()
        return
      }
      setSidebarError(error.message || 'Failed to load the selected report.')
      setStatusMessage('Unable to load report.')
    }
  }

  const handleSave = async () => {
    const cleanedTranscript = transcript.trim()
    if (!cleanedTranscript) {
      throw new Error('Transcription is empty.')
    }

    setIsSaving(true)
    setPanelError('')

    try {
      let report = selectedReport

      if (!report) {
        const templateId = templates[0]?.id
        if (!templateId) {
          throw new Error('No template available. The backend requires at least one template to create a report.')
        }

        report = await request('/api/reports', {
          method: 'POST',
          headers: authHeaders,
          body: JSON.stringify({
            template_id: templateId,
            title: `Radiology Report ${new Date().toLocaleString()}`,
            content: {},
          }),
        })
      }

      const updatedReport = await request(`/api/reports/${report.id}`, {
        method: 'PUT',
        headers: authHeaders,
        body: JSON.stringify({
          title: report.title,
          content: report.content || {},
          raw_transcription: cleanedTranscript,
          status: report.status || 'draft',
        }),
      })

      setSelectedReportId(updatedReport.id)
      setReports((current) => {
        const exists = current.some((item) => item.id === updatedReport.id)
        if (!exists) {
          return [updatedReport, ...current]
        }

        return current.map((item) => (item.id === updatedReport.id ? updatedReport : item))
      })
      setStatusMessage('Report saved to the backend.')
      return updatedReport
    } catch (error) {
      if (error.message === 'Not authenticated') {
        handleUnauthorized()
        return null
      }
      setPanelError(error.message || 'Failed to save report.')
      setStatusMessage('Save failed.')
      throw error
    } finally {
      setIsSaving(false)
    }
  }

  const handleDownload = async () => {
    setIsDownloading(true)
    setPanelError('')

    try {
      const report = selectedReport || (await handleSave())
      if (!report) {
        return
      }

      const response = await fetch(`${API_BASE}/api/reports/${report.id}/export`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
        },
      })

      if (response.status === 401) {
        handleUnauthorized()
        return
      }

      if (!response.ok) {
        const detail = await response.text()
        throw new Error(detail || `Export failed with status ${response.status}`)
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `report-${report.id}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
      setStatusMessage('PDF download started.')
    } catch (error) {
      setPanelError(error.message || 'Failed to export PDF.')
      setStatusMessage('PDF export failed.')
    } finally {
      setIsDownloading(false)
    }
  }

  return (
    <main className="report-app-shell">
      <section className="report-app-header">
        <div>
          <p className="app-kicker">Speech to Radiology Report</p>
          <h1>Clinical dictation workspace</h1>
          <p className="app-subtitle">
            Log in, dictate findings, save the report to the existing backend, and reload past
            studies from the sidebar.
          </p>
        </div>
        <div className="status-card">
          <div>
            <p className="status-label">Backend session</p>
            <p className="status-copy">{statusMessage}</p>
          </div>
          <button type="button" className="icon-button logout-button" onClick={onLogout}>
            Logout
          </button>
        </div>
      </section>

      <section className="report-app-layout">
        <MicPanel
          transcript={transcript}
          onTranscriptChange={setTranscript}
          onSave={handleSave}
          onDownload={handleDownload}
          isSaving={isSaving}
          isDownloading={isDownloading}
          error={panelError}
          selectedReport={selectedReport}
        />
        <Sidebar
          reports={reports}
          selectedReportId={selectedReportId}
          onSelectReport={handleSelectReport}
          onRefresh={loadReports}
          isLoading={isLoadingReports}
          error={sidebarError}
        />
      </section>
    </main>
  )
}

function App() {
  const [route, setRoute] = useState(window.location.pathname || '/login')
  const [auth, setAuth] = useState(() => getStoredAuth())

  useEffect(() => {
    const handleRouteChange = () => {
      setRoute(window.location.pathname || '/login')
    }

    window.addEventListener('popstate', handleRouteChange)
    return () => window.removeEventListener('popstate', handleRouteChange)
  }, [])

  useEffect(() => {
    const currentPath = window.location.pathname

    if (!auth.token && currentPath === '/app') {
      navigateTo('/login', true)
      return
    }

    if (auth.token && (currentPath === '/' || currentPath === '/login')) {
      navigateTo('/app', true)
    }
  }, [auth.token])

  const persistAuth = (payload) => {
    const nextAuth = {
      token: payload.access_token || '',
      userId: payload.user?.id || '',
      refreshToken: payload.refresh_token || '',
    }

    window.localStorage.setItem(AUTH_STORAGE_KEY, nextAuth.token)
    window.localStorage.setItem(USER_STORAGE_KEY, nextAuth.userId)
    window.localStorage.setItem(REFRESH_STORAGE_KEY, nextAuth.refreshToken)
    setAuth(nextAuth)
  }

  const handleLogout = () => {
    window.localStorage.removeItem(AUTH_STORAGE_KEY)
    window.localStorage.removeItem(USER_STORAGE_KEY)
    window.localStorage.removeItem(REFRESH_STORAGE_KEY)
    setAuth({ token: '', userId: '', refreshToken: '' })
    navigateTo('/login', true)
  }

  const handleLogin = async ({ loginId, password }) => {
    const payload = await request('/api/auth/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        email: loginId,
        password,
      }),
    })

    persistAuth(payload)
    navigateTo('/app', true)
  }

  const handleRegister = async ({ email, password }) => {
    const defaultName = email.split('@')[0] || 'doctor'

    return request('/api/auth/register', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        email,
        password,
        name: defaultName,
        role: 'doctor',
      }),
    })
  }

  if (route === '/' || route === '/login') {
    return <LoginScreen onLogin={handleLogin} />
  }

  if (route === '/register') {
    return <RegisterScreen onRegister={handleRegister} />
  }

  if (route === '/app' && auth.token) {
    return <ReportWorkspace authToken={auth.token} onLogout={handleLogout} />
  }

  navigateTo(auth.token ? '/app' : '/login', true)
  return null
}

export default App
