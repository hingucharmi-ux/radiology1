import { useEffect, useRef, useState } from 'react'
import { Download, Save } from 'lucide-react'
import Controls from './Controls'

function MicPanel({
  transcript,
  onTranscriptChange,
  onSave,
  onDownload,
  isSaving,
  isDownloading,
  error,
  selectedReport,
}) {
  const textareaRef = useRef(null)
  const [micStatus, setMicStatus] = useState('Microphone idle.')

  useEffect(() => {
    const node = textareaRef.current
    if (!node) {
      return
    }

    node.scrollTop = node.scrollHeight
  }, [transcript])

  const handleTranscriptAppend = (chunk) => {
    onTranscriptChange((current) => `${current}${current.trim() ? ' ' : ''}${chunk}`.trimStart())
  }

  return (
    <section className="panel mic-panel">
      <div className="panel-heading">
        <div>
          <p className="panel-kicker">Live Dictation</p>
          <h2>Capture and refine the transcription</h2>
        </div>
        <div className="report-chip">{selectedReport ? selectedReport.title : 'New report draft'}</div>
      </div>

      <Controls onTranscriptAppend={handleTranscriptAppend} onStatusChange={setMicStatus} />

      <div className="panel-meta">
        <span>{micStatus}</span>
        <span>{transcript.length} characters</span>
      </div>

      <textarea
        ref={textareaRef}
        className="transcript-textarea"
        value={transcript}
        onChange={(event) => onTranscriptChange(event.target.value)}
        placeholder="Start dictating or type the radiology transcription here."
      />

      {error ? <p className="panel-error">{error}</p> : null}

      <div className="action-row">
        <button type="button" className="action-button primary" onClick={onSave} disabled={isSaving}>
          <Save size={18} />
          {isSaving ? 'Saving...' : 'Save'}
        </button>
        <button
          type="button"
          className="action-button info"
          onClick={onDownload}
          disabled={isDownloading}
        >
          <Download size={18} />
          {isDownloading ? 'Preparing PDF...' : 'Download PDF'}
        </button>
      </div>
    </section>
  )
}

export default MicPanel
