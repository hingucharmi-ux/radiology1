import { useEffect, useRef, useState } from 'react'
import {
  Activity,
  AudioLines,
  Brain,
  Download,
  FileAudio,
  FileText,
  HeartPulse,
  LoaderCircle,
  LogIn,
  Mic,
  MicOff,
  ScanSearch,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  TestTubeDiagonal,
  Waves,
} from 'lucide-react'

const SpeechRecognitionApi = window.SpeechRecognition || window.webkitSpeechRecognition

const SERVICE_CONFIG = [
  {
    key: 'intelligence',
    label: 'Radiology Intelligence Backend',
    url: import.meta.env.VITE_INTELLIGENCE_URL || 'http://127.0.0.1:8030',
    proxyBase: '/svc/intelligence',
    healthPath: '/health',
  },
]

const INITIAL_HEALTH = Object.fromEntries(
  SERVICE_CONFIG.map((service) => [service.key, { status: 'idle', detail: 'Not checked yet' }]),
)

const INITIAL_LOADING = {
  health: false,
  asr: false,
  extract: false,
  pipeline: false,
  intelligenceAuth: false,
  intelligenceTemplates: false,
  intelligenceCreateReport: false,
  intelligencePopulate: false,
  intelligenceImpression: false,
  intelligenceExport: false,
}

const DEFAULT_FORM = {
  authMode: 'login',
  name: 'MicUI Doctor',
  email: '',
  password: '',
  reportTitle: `Radiology Case ${new Date().toLocaleDateString()}`,
}

function getService(key) {
  return SERVICE_CONFIG.find((service) => service.key === key)
}

async function parseResponse(response) {
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return response.json()
  }
  return response.text()
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, options)
  const data = await parseResponse(response)

  if (!response.ok) {
    const detail =
      typeof data === 'string'
        ? data
        : data?.detail || data?.message || `Request failed with status ${response.status}`
    throw new Error(detail)
  }

  return data
}

function toKeywordPayload(value) {
  if (!value.trim()) {
    return []
  }

  try {
    return JSON.parse(value)
  } catch {
    return value
  }
}

function prettyJson(value) {
  return JSON.stringify(value, null, 2)
}

function HealthBadge({ item }) {
  return (
    <span className={`service-pill service-pill-${item.status}`}>
      <span className="service-pill-dot" />
      {item.status}
    </span>
  )
}

function ActionButton({ icon: Icon, label, onClick, disabled = false, busy = false, tone = 'blue' }) {
  return (
    <button type="button" className={`action-btn tone-${tone}`} onClick={onClick} disabled={disabled || busy}>
      {busy ? <LoaderCircle size={16} className="spin" /> : <Icon size={16} />}
      {label}
    </button>
  )
}

function SpeechUI() {
  const [transcript, setTranscript] = useState('')
  const [keywords, setKeywords] = useState('{}')
  const [report, setReport] = useState('')
  const [templateId, setTemplateId] = useState('')
  const [selectedFile, setSelectedFile] = useState(null)
  const [statusMessage, setStatusMessage] = useState('MicUI is ready. Check services, then start dictating or upload audio.')
  const [isListening, setIsListening] = useState(false)
  const [isBrowserMicSupported, setIsBrowserMicSupported] = useState(Boolean(SpeechRecognitionApi))
  const [serviceHealth, setServiceHealth] = useState(INITIAL_HEALTH)
  const [loading, setLoading] = useState(INITIAL_LOADING)
  const [intelligenceAuth, setIntelligenceAuth] = useState({ accessToken: '', refreshToken: '', user: null })
  const [intelligenceTemplates, setIntelligenceTemplates] = useState([])
  const [intelligenceReportId, setIntelligenceReportId] = useState('')
  const [intelligencePdfName, setIntelligencePdfName] = useState('')
  const [form, setForm] = useState(DEFAULT_FORM)

  const recognitionRef = useRef(null)

  useEffect(() => {
    if (!SpeechRecognitionApi) {
      setIsBrowserMicSupported(false)
      return
    }

    const recognition = new SpeechRecognitionApi()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = 'en-US'

    recognition.onresult = (event) => {
      let liveText = ''

      for (let index = 0; index < event.results.length; index += 1) {
        liveText += event.results[index][0].transcript
      }

      setTranscript(liveText.trim())
    }

    recognition.onstart = () => {
      setIsListening(true)
      setStatusMessage('Browser microphone transcription is running.')
    }

    recognition.onend = () => {
      setIsListening(false)
      setStatusMessage('Browser microphone transcription stopped.')
    }

    recognition.onerror = (event) => {
      setIsListening(false)
      setStatusMessage(`Microphone error: ${event.error || 'Unknown browser speech error'}`)
    }

    recognitionRef.current = recognition

    return () => {
      recognition.stop()
      recognitionRef.current = null
    }
  }, [])

  const updateLoading = (key, value) => {
    setLoading((current) => ({ ...current, [key]: value }))
  }

  const setFormValue = (key, value) => {
    setForm((current) => ({ ...current, [key]: value }))
  }

  const getAuthHeaders = () => {
    if (!intelligenceAuth.accessToken) {
      throw new Error('Radiology Intelligence token missing. Login or register first.')
    }

    return {
      Authorization: `Bearer ${intelligenceAuth.accessToken}`,
      'Content-Type': 'application/json',
    }
  }

  const checkAllServices = async () => {
    updateLoading('health', true)
    setStatusMessage('Checking backend services...')

    try {
      const results = await Promise.all(
        SERVICE_CONFIG.map(async (service) => {
          try {
            const response = await fetch(`${service.proxyBase}${service.healthPath}`)
            if (!response.ok) {
              return [service.key, { status: 'down', detail: `HTTP ${response.status}` }]
            }

            return [service.key, { status: 'up', detail: 'Reachable through MicUI proxy' }]
          } catch (error) {
            return [service.key, { status: 'down', detail: error.message }]
          }
        }),
      )

      setServiceHealth(Object.fromEntries(results))
      setStatusMessage('Service health check complete.')
    } finally {
      updateLoading('health', false)
    }
  }

  const startMic = () => {
    if (!recognitionRef.current) {
      setStatusMessage('Browser speech recognition is not available in this browser.')
      return
    }

    recognitionRef.current.start()
  }

  const stopMic = () => {
    if (!recognitionRef.current) {
      return
    }

    recognitionRef.current.stop()
  }

  const requireAudioFile = () => {
    if (!selectedFile) {
      throw new Error('Choose an audio file first.')
    }

    return selectedFile
  }

  const uploadToAsr = async () => {
    const file = requireAudioFile()
    updateLoading('asr', true)
    setStatusMessage('Sending audio to ASR service...')

    try {
      const formData = new FormData()
      formData.append('file', file)

      const data = await requestJson(`${getService('intelligence').proxyBase}/api/ai/transcribe-upload`, {
        method: 'POST',
        body: formData,
      })

      setTranscript(data.text || '')
      setStatusMessage('Transcription completed through radiology-intelligence using MedASR.')
    } finally {
      updateLoading('asr', false)
    }
  }

  const extractKeywords = async () => {
    if (!transcript.trim()) {
      throw new Error('Transcript is empty. Transcribe or type findings first.')
    }

    updateLoading('extract', true)
    setStatusMessage('Extracting keywords...')

    try {
      const data = await requestJson(`${getService('intelligence').proxyBase}/api/ai/extract-keywords`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: transcript }),
      })

      setKeywords(prettyJson(data))
      setStatusMessage('Keyword extraction completed through radiology-intelligence using llama fallback.')
    } finally {
      updateLoading('extract', false)
    }
  }

  const detectTemplate = async () => {
    if (!intelligenceTemplates.length) {
      throw new Error('Load templates from the radiology-intelligence backend first.')
    }
    if (!templateId) {
      setTemplateId(intelligenceTemplates[0].id)
    }
    setStatusMessage('Template selection is driven by radiology-intelligence templates.')
  }

  const generateTemplateReport = async () => {
    throw new Error('Use Create Report, Populate Fields, and Generate Impression with the radiology-intelligence backend.')
  }

  const runFullPipeline = async () => {
    updateLoading('pipeline', true)
    setStatusMessage('Running the radiology-intelligence backend flow...')

    try {
      await uploadToAsr()
      await extractKeywords()
      setStatusMessage('Transcription and keyword extraction completed through radiology-intelligence.')
    } finally {
      updateLoading('pipeline', false)
    }
  }

  const handleIntelligenceAuth = async () => {
    updateLoading('intelligenceAuth', true)
    setStatusMessage(`Submitting ${form.authMode} request to Radiology Intelligence...`)

    try {
      const endpoint = form.authMode === 'register' ? '/api/auth/register' : '/api/auth/login'
      const body =
        form.authMode === 'register'
          ? {
              email: form.email,
              password: form.password,
              name: form.name,
              role: 'doctor',
            }
          : {
              email: form.email,
              password: form.password,
            }

      const data = await requestJson(`${getService('intelligence').proxyBase}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })

      setIntelligenceAuth({
        accessToken: data.access_token || '',
        refreshToken: data.refresh_token || '',
        user: data.user || null,
      })
      setStatusMessage(`Radiology Intelligence ${form.authMode} succeeded.`)
    } finally {
      updateLoading('intelligenceAuth', false)
    }
  }

  const loadIntelligenceTemplates = async () => {
    updateLoading('intelligenceTemplates', true)
    setStatusMessage('Loading Radiology Intelligence templates...')

    try {
      const data = await requestJson(`${getService('intelligence').proxyBase}/api/templates`, {
        headers: getAuthHeaders(),
      })

      setIntelligenceTemplates(Array.isArray(data) ? data : [])
      setStatusMessage('Templates loaded.')
    } finally {
      updateLoading('intelligenceTemplates', false)
    }
  }

  const createIntelligenceReport = async () => {
    if (!templateId.trim()) {
      throw new Error('Template ID is empty. Detect or choose a template first.')
    }

    updateLoading('intelligenceCreateReport', true)
    setStatusMessage('Creating report in Radiology Intelligence...')

    try {
      const parsedKeywords = toKeywordPayload(keywords)
      const content = typeof parsedKeywords === 'object' && !Array.isArray(parsedKeywords) ? parsedKeywords : {}

      const data = await requestJson(`${getService('intelligence').proxyBase}/api/reports`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          template_id: templateId,
          title: form.reportTitle,
          content,
        }),
      })

      setIntelligenceReportId(data.id || '')
      setStatusMessage('Radiology Intelligence report created.')
    } finally {
      updateLoading('intelligenceCreateReport', false)
    }
  }

  const populateIntelligenceReport = async () => {
    if (!intelligenceReportId) {
      throw new Error('Create or select a Radiology Intelligence report first.')
    }

    updateLoading('intelligencePopulate', true)
    setStatusMessage('Populating AI template fields from transcript...')

    try {
      const data = await requestJson(
        `${getService('intelligence').proxyBase}/api/reports/${intelligenceReportId}/populate`,
        {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ text: transcript }),
        },
      )

      setReport(prettyJson(data.content || {}))
      setStatusMessage('AI field population completed.')
    } finally {
      updateLoading('intelligencePopulate', false)
    }
  }

  const generateIntelligenceImpression = async () => {
    if (!intelligenceReportId) {
      throw new Error('Create a Radiology Intelligence report first.')
    }

    updateLoading('intelligenceImpression', true)
    setStatusMessage('Generating impression from Radiology Intelligence...')

    try {
      const data = await requestJson(
        `${getService('intelligence').proxyBase}/api/reports/${intelligenceReportId}/generate-impression`,
        {
          method: 'POST',
          headers: getAuthHeaders(),
        },
      )

      setReport((current) => {
        const nextParts = [current.trim(), data.impression || ''].filter(Boolean)
        return nextParts.join('\n\nImpression:\n')
      })
      setStatusMessage('Impression generated.')
    } finally {
      updateLoading('intelligenceImpression', false)
    }
  }

  const exportIntelligencePdf = async () => {
    if (!intelligenceReportId) {
      throw new Error('Create a Radiology Intelligence report first.')
    }

    updateLoading('intelligenceExport', true)
    setStatusMessage('Exporting report PDF...')

    try {
      const response = await fetch(
        `${getService('intelligence').proxyBase}/api/reports/${intelligenceReportId}/export`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${intelligenceAuth.accessToken}`,
          },
        },
      )

      if (!response.ok) {
        const text = await response.text()
        throw new Error(text || `Export failed with status ${response.status}`)
      }

      const blob = await response.blob()
      const fileName = `radiology-report-${intelligenceReportId}.pdf`
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = fileName
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      setIntelligencePdfName(fileName)
      setStatusMessage('PDF exported.')
    } finally {
      updateLoading('intelligenceExport', false)
    }
  }

  const downloadReport = () => {
    const reportBody = report.trim() || transcript.trim() || 'No report content available.'
    const blob = new Blob([reportBody], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'report.txt'
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  const handleAction = async (action) => {
    try {
      await action()
    } catch (error) {
      setStatusMessage(error.message || 'Something went wrong.')
    }
  }

  return (
    <main className="page-shell">
      <section className="hero-card">
        <div className="hero-copy">
          <span className="eyebrow">MicUI connected workspace</span>
          <h1>MicUI routed through the radiology-intelligence backend.</h1>
          <p>
            The frontend now uses the backend inside `radiology-intelligence` as the main API
            surface. That backend can call MedASR for transcription and fall back to llama-2 for
            LLM tasks when the existing cloud models are unavailable.
          </p>
        </div>

        <div className="hero-status">
          <div className={`live-chip ${isListening ? 'active' : ''}`}>
            <span className="status-dot" />
            {isListening ? 'Browser mic listening' : 'Browser mic idle'}
          </div>
          <div className="status-banner">
            <HeartPulse size={18} />
            <span>{statusMessage}</span>
          </div>
          <ActionButton
            icon={ShieldCheck}
            label="Check Services"
            onClick={() => handleAction(checkAllServices)}
            busy={loading.health}
            tone="slate"
          />
        </div>
      </section>

      <section className="service-grid">
        {SERVICE_CONFIG.map((service) => (
          <article key={service.key} className="service-card">
            <div className="service-header">
              <div>
                <p className="service-title">{service.label}</p>
                <p className="service-url">{service.url}</p>
              </div>
              <HealthBadge item={serviceHealth[service.key]} />
            </div>
            <p className="service-detail">{serviceHealth[service.key].detail}</p>
          </article>
        ))}
      </section>

      <section className="workspace-grid">
        <article className="panel panel-primary">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Audio + Findings</span>
              <h2>Dictate, upload, and build findings</h2>
            </div>
            <div className="mic-actions">
              <ActionButton
                icon={Mic}
                label="Start Mic"
                onClick={() => handleAction(async () => startMic())}
                disabled={!isBrowserMicSupported}
                tone="green"
              />
              <ActionButton
                icon={MicOff}
                label="Stop Mic"
                onClick={() => handleAction(async () => stopMic())}
                disabled={!isBrowserMicSupported}
                tone="red"
              />
            </div>
          </div>

          <label className="field-label" htmlFor="audioUpload">
            Upload audio for backend services
          </label>
          <div className="upload-row">
            <label className="file-picker" htmlFor="audioUpload">
              <FileAudio size={18} />
              <span>{selectedFile ? selectedFile.name : 'Choose audio file'}</span>
            </label>
            <input
              id="audioUpload"
              className="hidden-input"
              type="file"
              accept="audio/*"
              onChange={(event) => setSelectedFile(event.target.files?.[0] || null)}
            />
            <span className="file-meta">{selectedFile ? `${Math.round(selectedFile.size / 1024)} KB` : 'No file selected'}</span>
          </div>

          <textarea
            className="editor editor-large"
            value={transcript}
            onChange={(event) => setTranscript(event.target.value)}
            placeholder="Live browser dictation or backend transcription will appear here."
            rows={12}
          />

          <div className="action-grid">
            <ActionButton
              icon={AudioLines}
              label="Transcribe via Backend"
              onClick={() => handleAction(uploadToAsr)}
              busy={loading.asr}
              tone="green"
            />
            <ActionButton
              icon={ScanSearch}
              label="Extract via llama-2"
              onClick={() => handleAction(extractKeywords)}
              busy={loading.extract}
              tone="amber"
            />
            <ActionButton
              icon={Sparkles}
              label="Run Backend Flow"
              onClick={() => handleAction(runFullPipeline)}
              busy={loading.pipeline}
              tone="blue"
            />
          </div>
        </article>

        <article className="panel">
          <div className="panel-head">
            <div>
              <span className="panel-kicker">Templates + Report Output</span>
              <h2>Drive the standalone report services</h2>
            </div>
            <ActionButton icon={Download} label="Download TXT" onClick={downloadReport} tone="slate" />
          </div>

          <label className="field-label" htmlFor="keywordsBox">
            Extracted keywords payload
          </label>
          <textarea
            id="keywordsBox"
            className="editor"
            value={keywords}
            onChange={(event) => setKeywords(event.target.value)}
            placeholder='{"anatomy": [], "findings": []}'
            rows={8}
          />

          <div className="compact-row">
            <div className="input-stack">
              <label className="field-label" htmlFor="templateId">
                Template ID or modality label
              </label>
              <input
                id="templateId"
                className="text-input"
                value={templateId}
                onChange={(event) => setTemplateId(event.target.value)}
                placeholder="Will be filled by template detection"
              />
            </div>
            <div className="action-stack">
              <ActionButton
                icon={TestTubeDiagonal}
                label="Use Loaded Template"
                onClick={() => handleAction(detectTemplate)}
                tone="amber"
              />
              <ActionButton
                icon={FileText}
                label="Backend Report Flow"
                onClick={() => handleAction(generateTemplateReport)}
                tone="blue"
              />
            </div>
          </div>

          <label className="field-label" htmlFor="reportBox">
            Final report
          </label>
          <textarea
            id="reportBox"
            className="editor editor-report"
            value={report}
            onChange={(event) => setReport(event.target.value)}
            placeholder="Report output from the template service, pipeline, or intelligence backend."
            rows={11}
          />
        </article>
      </section>

      <section className="panel intelligence-panel">
        <div className="panel-head">
          <div>
            <span className="panel-kicker">Radiology Intelligence</span>
            <h2>Protected app integration</h2>
          </div>
          <div className="segmented-toggle">
            <button
              type="button"
              className={form.authMode === 'login' ? 'active' : ''}
              onClick={() => setFormValue('authMode', 'login')}
            >
              Login
            </button>
            <button
              type="button"
              className={form.authMode === 'register' ? 'active' : ''}
              onClick={() => setFormValue('authMode', 'register')}
            >
              Register
            </button>
          </div>
        </div>

        <div className="intelligence-grid">
          <div className="auth-card">
            <div className="triple-grid">
              <div className="input-stack">
                <label className="field-label" htmlFor="riName">
                  Name
                </label>
                <input
                  id="riName"
                  className="text-input"
                  value={form.name}
                  onChange={(event) => setFormValue('name', event.target.value)}
                />
              </div>
              <div className="input-stack">
                <label className="field-label" htmlFor="riEmail">
                  Email
                </label>
                <input
                  id="riEmail"
                  className="text-input"
                  type="email"
                  value={form.email}
                  onChange={(event) => setFormValue('email', event.target.value)}
                  placeholder="doctor@example.com"
                />
              </div>
              <div className="input-stack">
                <label className="field-label" htmlFor="riPassword">
                  Password
                </label>
                <input
                  id="riPassword"
                  className="text-input"
                  type="password"
                  value={form.password}
                  onChange={(event) => setFormValue('password', event.target.value)}
                  placeholder="Minimum 8 characters"
                />
              </div>
            </div>

            <div className="action-grid">
              <ActionButton
                icon={LogIn}
                label={form.authMode === 'register' ? 'Register User' : 'Login'}
                onClick={() => handleAction(handleIntelligenceAuth)}
                busy={loading.intelligenceAuth}
                tone="slate"
              />
              <ActionButton
                icon={Stethoscope}
                label="Load Templates"
                onClick={() => handleAction(loadIntelligenceTemplates)}
                busy={loading.intelligenceTemplates}
                disabled={!intelligenceAuth.accessToken}
                tone="amber"
              />
            </div>

            <div className="token-card">
              <p className="field-label">Authenticated user</p>
              <p>{intelligenceAuth.user ? `${intelligenceAuth.user.name} (${intelligenceAuth.user.email})` : 'Not authenticated yet'}</p>
              <p className="tiny-copy">
                Access token stored in UI state only. This is enough for local testing against
                `/api/templates`, `/api/reports`, `/populate`, `/generate-impression`, and `/export`.
              </p>
            </div>
          </div>

          <div className="flow-card">
            <div className="double-grid">
              <div className="input-stack">
                <label className="field-label" htmlFor="riTemplateSelect">
                  Detected or loaded template
                </label>
                <select
                  id="riTemplateSelect"
                  className="text-input"
                  value={templateId}
                  onChange={(event) => setTemplateId(event.target.value)}
                >
                  <option value="">Select template</option>
                  {intelligenceTemplates.map((template) => (
                    <option key={template.id} value={template.id}>
                      {template.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="input-stack">
                <label className="field-label" htmlFor="riReportTitle">
                  Intelligence report title
                </label>
                <input
                  id="riReportTitle"
                  className="text-input"
                  value={form.reportTitle}
                  onChange={(event) => setFormValue('reportTitle', event.target.value)}
                />
              </div>
            </div>

            <div className="action-grid">
              <ActionButton
                icon={Sparkles}
                label="Create Report"
                onClick={() => handleAction(createIntelligenceReport)}
                busy={loading.intelligenceCreateReport}
                disabled={!intelligenceAuth.accessToken}
                tone="blue"
              />
              <ActionButton
                icon={Brain}
                label="Populate Fields"
                onClick={() => handleAction(populateIntelligenceReport)}
                busy={loading.intelligencePopulate}
                disabled={!intelligenceReportId}
                tone="amber"
              />
              <ActionButton
                icon={Activity}
                label="Generate Impression"
                onClick={() => handleAction(generateIntelligenceImpression)}
                busy={loading.intelligenceImpression}
                disabled={!intelligenceReportId}
                tone="green"
              />
              <ActionButton
                icon={Download}
                label="Export PDF"
                onClick={() => handleAction(exportIntelligencePdf)}
                busy={loading.intelligenceExport}
                disabled={!intelligenceReportId}
                tone="red"
              />
            </div>

            <div className="result-strip">
              <span>Report ID: {intelligenceReportId || 'Not created yet'}</span>
              <span>Last PDF: {intelligencePdfName || 'Not exported yet'}</span>
            </div>
          </div>
        </div>
      </section>
    </main>
  )
}

export default SpeechUI
