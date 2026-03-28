import { useEffect, useRef, useState } from "react";
import { dashboardUrl } from "../config";

type RecentEntry = {
  time: string;
  text: string;
  report_text: string;
  pdf_url: string;
};

const RECENT_KEY = "recent_terms";

function normalizeBase(raw: string): string {
  if (!raw) return "";
  if (raw.endsWith("/workspace")) {
    return raw.slice(0, -"/workspace".length);
  }
  return raw;
}

function joinUrl(base: string, path: string): string {
  if (!base) return path;
  if (path.startsWith("/")) return `${base}${path}`;
  return `${base}/${path}`;
}

function loadRecent(): RecentEntry[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as RecentEntry[];
    if (!Array.isArray(parsed)) return [];
    return parsed;
  } catch {
    return [];
  }
}

function saveRecent(entries: RecentEntry[]) {
  localStorage.setItem(RECENT_KEY, JSON.stringify(entries));
}

export function DashboardPage() {
  const base = normalizeBase(dashboardUrl());
  const [status, setStatus] = useState("Ready");
  const [rawText, setRawText] = useState("-");
  const [keywordsText, setKeywordsText] = useState("-");
  const [reportText, setReportText] = useState("-");
  const [pdfUrl, setPdfUrl] = useState("");
  const [recent, setRecent] = useState<RecentEntry[]>([]);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [livePreview, setLivePreview] = useState("");
  const [editableText, setEditableText] = useState("");

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recognitionRef = useRef<any>(null);
  const liveFinalRef = useRef("");
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setRecent(loadRecent());
  }, []);

  useEffect(() => {
    if (rawText && rawText !== "-") {
      setEditableText(rawText);
    }
  }, [rawText]);

  function updateRecent(entries: RecentEntry[]) {
    saveRecent(entries);
    setRecent(entries);
  }

  function addRecentEntry(text: string, report: string, pdf: string) {
    const entry: RecentEntry = {
      time: new Date().toLocaleString(),
      text: text || "",
      report_text: report || "",
      pdf_url: pdf || "",
    };
    const next = [entry, ...recent].slice(0, 3);
    updateRecent(next);
  }

  function clearRecent() {
    updateRecent([]);
  }

  function startLiveCaption() {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.continuous = true;
    rec.interimResults = true;
    liveFinalRef.current = "";
    rec.onresult = (event: any) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          liveFinalRef.current += `${transcript} `;
        } else {
          interim += transcript;
        }
      }
      const preview = `${liveFinalRef.current}${interim}`.trim();
      if (preview) {
        setLivePreview(preview);
        setRawText(preview);
      }
    };
    rec.onerror = () => {};
    rec.start();
    recognitionRef.current = rec;
  }

  function stopLiveCaption() {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
  }

  async function runPipelineFromBlob(blob: Blob, filename: string) {
    setBusy(true);
    setPdfUrl("");
    setKeywordsText("-");
    setReportText("-");
    setLivePreview("");

    try {
      const formData = new FormData();
      formData.append("audio", blob, filename);

      setStatus("Step 1/4: Transcribing speech...");
      const speechRes = await fetch(joinUrl(base, "/live-speech-to-text"), {
        method: "POST",
        body: formData,
      });
      const speechData = (await speechRes.json()) as { raw_transcription?: string; detail?: string };
      if (!speechRes.ok) {
        throw new Error(speechData.detail || "Transcription failed");
      }

      const text = speechData.raw_transcription || "";
      setRawText(text || "-");
      setStatus("Step 1/4: Transcription ready. Edit and submit below.");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Something went wrong";
      setStatus(msg);
    } finally {
      setBusy(false);
      setRecording(false);
    }
  }

  async function runFromEditedText() {
    const text = (editableText || "").trim();
    if (!text) {
      setStatus("Please enter or edit the transcription first.");
      return;
    }

    setBusy(true);
    setPdfUrl("");
    setKeywordsText("-");
    setReportText("-");

    try {
      setStatus("Step 2/4: Extracting radiology keywords...");
      const kwRes = await fetch(joinUrl(base, "/extract-radiology-keywords"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const kwData = (await kwRes.json()) as { radiology_keywords?: Record<string, unknown>; detail?: string };
      if (!kwRes.ok) {
        throw new Error(kwData.detail || "Keyword extraction failed");
      }
      setKeywordsText(JSON.stringify(kwData.radiology_keywords || {}, null, 2));

      setStatus("Step 3/4: Generating medical report...");
      const reportRes = await fetch(joinUrl(base, "/generate-medical-report"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const reportData = (await reportRes.json()) as {
        report_text?: string;
        pdf_download_url?: string;
        detail?: string;
      };
      if (!reportRes.ok) {
        throw new Error(reportData.detail || "Report generation failed");
      }

      const report = reportData.report_text || "-";
      setReportText(report);

      const pdf = reportData.pdf_download_url ? joinUrl(base, reportData.pdf_download_url) : "";
      if (pdf) setPdfUrl(pdf);

      addRecentEntry(text, report, pdf);
      setStatus("Step 4/4: Done. PDF ready to download.");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Something went wrong";
      setStatus(msg);
    } finally {
      setBusy(false);
    }
  }

  async function startRecording() {
    if (busy || recording) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus("Microphone not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
      audioChunksRef.current = [];
      recorder.ondataavailable = (event) => {
        audioChunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        void runPipelineFromBlob(blob, "recording.webm");
      };
      recorder.start();
      mediaRecorderRef.current = recorder;
      setRecording(true);
      setStatus("Recording... live words are displaying.");
      startLiveCaption();
    } catch {
      setStatus("Microphone access denied or unavailable.");
    }
  }

  function stopRecording() {
    if (!mediaRecorderRef.current) return;
    stopLiveCaption();
    try {
      mediaRecorderRef.current.stop();
    } catch {
      // ignore
    }
  }

  function runFromFile() {
    if (!fileInputRef.current?.files || fileInputRef.current.files.length === 0) {
      setStatus("Please choose an audio file first.");
      return;
    }
    const file = fileInputRef.current.files[0];
    void runPipelineFromBlob(file, file.name || "audio.webm");
  }

  function downloadEntry(url: string) {
    if (!url) {
      setStatus("PDF not ready for this entry.");
      return;
    }
    window.open(url, "_blank", "noreferrer");
  }

  const canStart = !busy && !recording;
  const canStop = recording && !busy;
  const canSubmitText = !busy && editableText.trim().length > 0;

  if (!base) {
    return (
      <section className="panel dashboard-embed">
        <h2>Dashboard not configured</h2>
        <p className="muted">
          Set <code>VITE_DASHBOARD_URL</code> in the frontend environment to the base URL of the
          Radiology service, for example <code>http://localhost:8001</code>.
        </p>
      </section>
    );
  }

  return (
    <section className="dashboard-page">
      <div className="page-head">
        <div>
          <h1>Speech to Medical Report Generation Platform</h1>
          <p className="muted">Run live speech, extract keywords, and generate patient reports.</p>
        </div>
      </div>

      <div className="dashboard-grid">
        <div className="panel dashboard-panel">
          <div className="dashboard-toolbar">
            <div className="dashboard-actions">
              <button type="button" className="btn" onClick={startRecording} disabled={!canStart}>
                Start Recording
              </button>
              <button type="button" className="btn" onClick={stopRecording} disabled={!canStop}>
                Stop Recording
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept="audio/*,.webm,.wav,.mp3,.m4a"
                className="dashboard-file"
              />
              <button type="button" className="btn secondary" onClick={runFromFile} disabled={busy}>
                Run Pipeline from File
              </button>
            </div>
            <span className="status-pill">{status}</span>
          </div>

          <div className="dashboard-steps">
            Pipeline steps:
            <br />
            1) Raw transcription
            <br />
            2) Extract radiology keywords
            <br />
            3) Generate medical report
            <br />
            4) Download PDF
          </div>

          <div className="dashboard-block">
            <div className="dashboard-block-head">
              <h2>1) Raw Transcription (Editable)</h2>
              <button type="button" className="btn small" onClick={runFromEditedText} disabled={!canSubmitText}>
                Submit Edited Text
              </button>
            </div>
            <textarea
              className="dashboard-textarea"
              value={editableText}
              onChange={(event) => setEditableText(event.target.value)}
              placeholder="Transcription will appear here..."
            />
            {livePreview ? <p className="live-transcript">Live: {livePreview}</p> : null}
          </div>
          <div className="dashboard-block">
            <h2>2) Extracted Radiology Keywords</h2>
            <pre className="dashboard-pre">{keywordsText || "-"}</pre>
          </div>
          <div className="dashboard-block">
            <h2>3) Generated Medical Report</h2>
            <pre className="dashboard-pre">{reportText || "-"}</pre>
            {pdfUrl ? (
              <a className="btn secondary" href={pdfUrl} target="_blank" rel="noreferrer">
                Download Medical Report PDF
              </a>
            ) : null}
          </div>
        </div>

        <div className="panel dashboard-side">
          <div className="dashboard-side-head">
            <h2>Recent Statements</h2>
            <button type="button" className="btn ghost small" onClick={clearRecent}>
              Clear
            </button>
          </div>
          <div className="dashboard-recent">
            {recent.length === 0 ? (
              <p className="muted">No recent entries yet.</p>
            ) : (
              recent.map((item, idx) => (
                <div className="recent-item" key={`${item.time}-${idx}`}>
                  <div className="recent-meta">{item.time}</div>
                  <div className="recent-text">{item.text || "-"}</div>
                  <div className="recent-actions">
                    <button type="button" className="btn ghost small" onClick={() => downloadEntry(item.pdf_url)}>
                      Download PDF
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
