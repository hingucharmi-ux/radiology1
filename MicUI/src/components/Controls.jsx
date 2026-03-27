import { useRef, useState } from 'react'
import { LoaderCircle, Mic, MicOff } from 'lucide-react'

const API_BASE = '/svc/intelligence'

function Controls({ onTranscriptAppend, onStatusChange }) {
  const mediaRecorderRef = useRef(null)
  const streamRef = useRef(null)
  const chunksRef = useRef([])
  const [isRecording, setIsRecording] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [isSupported] = useState(
    typeof window !== 'undefined' &&
      Boolean(window.MediaRecorder) &&
      Boolean(navigator.mediaDevices?.getUserMedia),
  )

  const uploadAudio = async (blob) => {
    const formData = new FormData()
    formData.append('file', blob, 'dictation.webm')

    const response = await fetch(`${API_BASE}/api/ai/transcribe-upload`, {
      method: 'POST',
      body: formData,
    })

    const contentType = response.headers.get('content-type') || ''
    const payload = contentType.includes('application/json') ? await response.json() : await response.text()

    if (!response.ok) {
      throw new Error(
        typeof payload === 'string'
          ? payload
          : payload?.detail || payload?.message || `Transcription failed with status ${response.status}`,
      )
    }

    return typeof payload === 'string' ? payload : payload?.text || ''
  }

  const startListening = async () => {
    if (isRecording || isUploading) {
      return
    }

    if (!isSupported) {
      onStatusChange?.('MediaRecorder is not available in this browser.')
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new window.MediaRecorder(stream)
      chunksRef.current = []
      streamRef.current = stream
      mediaRecorderRef.current = recorder

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data)
        }
      }

      recorder.onstart = () => {
        setIsRecording(true)
        onStatusChange?.('Recording audio for MedASR transcription...')
      }

      recorder.onstop = async () => {
        setIsRecording(false)
        setIsUploading(true)
        onStatusChange?.('Uploading audio to MedASR...')

        try {
          const audioBlob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' })
          const transcript = await uploadAudio(audioBlob)
          if (transcript.trim()) {
            onTranscriptAppend(transcript.trim())
            onStatusChange?.('MedASR transcription completed.')
          } else {
            onStatusChange?.('MedASR returned empty transcription.')
          }
        } catch (error) {
          onStatusChange?.(error.message || 'Transcription failed.')
        } finally {
          chunksRef.current = []
          setIsUploading(false)
          stream.getTracks().forEach((track) => track.stop())
          streamRef.current = null
          mediaRecorderRef.current = null
        }
      }

      recorder.start()
    } catch (error) {
      onStatusChange?.(error.message || 'Could not access microphone.')
    }
  }

  const stopListening = () => {
    if (!mediaRecorderRef.current || !isRecording) {
      return
    }

    mediaRecorderRef.current.stop()
  }

  return (
    <div className="controls-row">
      <button
        type="button"
        className="action-button start"
        onClick={startListening}
        disabled={!isSupported || isRecording || isUploading}
      >
        {isRecording || isUploading ? <LoaderCircle size={18} className="spin" /> : <Mic size={18} />}
        {isUploading ? 'Transcribing...' : 'Start Speaking'}
      </button>
      <button
        type="button"
        className="action-button stop"
        onClick={stopListening}
        disabled={!isSupported || !isRecording}
      >
        <MicOff size={18} />
        Stop Speaking
      </button>
    </div>
  )
}

export default Controls
