import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiFetch, parseError } from "../api/client";
import type { Report, Template } from "../api/types";
import { useVoiceRecorder } from "../hooks/useVoiceRecorder";
import { normalizeStructure } from "../utils/templateStructure";
import { IconMic, IconRecordPulse, IconStop } from "../components/RecordingIcons";

export function ReportEditorPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [report, setReport] = useState<Report | null>(null);
  const [template, setTemplate] = useState<Template | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState<Record<string, string>>({});
  const [transcript, setTranscript] = useState("");
  const [saving, setSaving] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);

  const voice = useVoiceRecorder();

  const load = useCallback(async () => {
    if (!id) return;
    setErr(null);
    const res = await apiFetch(`/api/reports/${id}`);
    if (!res.ok) {
      setErr(await parseError(res));
      setLoading(false);
      return;
    }
    const r = (await res.json()) as Report;
    setReport(r);
    setTitle(r.title);
    const c = r.content || {};
    const str: Record<string, string> = {};
    Object.keys(c).forEach((k) => {
      str[k] = typeof c[k] === "string" ? c[k] : JSON.stringify(c[k]);
    });
    setContent(str);
    setTranscript(r.raw_transcription ?? "");

    const tr = await apiFetch(`/api/templates/${r.template_id}`);
    if (tr.ok) {
      setTemplate((await tr.json()) as Template);
    }
    setLoading(false);
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function save(partial?: Partial<Report>) {
    if (!id) return;
    setSaving(true);
    setErr(null);
    setMsg(null);
    try {
      const body: Record<string, unknown> = {
        title,
        content: { ...content, ...(partial?.content as Record<string, string> | undefined) },
      };
      if (partial?.raw_transcription !== undefined) body.raw_transcription = partial.raw_transcription;
      const res = await apiFetch(`/api/reports/${id}`, {
        method: "PUT",
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error(await parseError(res));
      setReport(await res.json());
      setMsg("Saved.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function onSave(e: FormEvent) {
    e.preventDefault();
    await save();
  }

  async function onPopulate() {
    if (!id || !transcript.trim()) {
      setErr("Add transcript text first (dictate or type).");
      return;
    }
    setAiBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await apiFetch(`/api/reports/${id}/populate`, {
        method: "POST",
        body: JSON.stringify({ text: transcript }),
      });
      if (!res.ok) throw new Error(await parseError(res));
      const updated = (await res.json()) as Report;
      setReport(updated);
      const c = updated.content || {};
      const str: Record<string, string> = {};
      Object.keys(c).forEach((k) => {
        str[k] = typeof c[k] === "string" ? c[k] : JSON.stringify(c[k]);
      });
      setContent(str);
      setMsg("Template fields populated from transcript.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Populate failed");
    } finally {
      setAiBusy(false);
    }
  }

  async function onImpression() {
    if (!id) return;
    setAiBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await apiFetch(`/api/reports/${id}/generate-impression`, { method: "POST" });
      if (!res.ok) throw new Error(await parseError(res));
      setReport(await res.json());
      setMsg("Impression generated.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Impression failed");
    } finally {
      setAiBusy(false);
    }
  }

  async function onExport() {
    if (!id) return;
    setErr(null);
    try {
      const res = await apiFetch(`/api/reports/${id}/export`, { method: "POST" });
      if (!res.ok) throw new Error(await parseError(res));
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${title.replace(/\s+/g, "_") || "report"}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      setMsg("PDF downloaded.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Export failed");
    }
  }

  async function startVoice() {
    setErr(null);
    voice.reset();
    try {
      await voice.startRecording();
    } catch {
      setErr("Could not access microphone or start voice session.");
    }
  }

  async function stopVoice() {
    try {
      const text = await voice.stopRecording();
      if (text) {
        setTranscript((prev) => (prev ? `${prev}\n${text}` : text).trim());
        setMsg("Transcript updated. Save or run Populate.");
      }
    } catch {
      /* handled in hook */
    }
  }

  const fields = template ? normalizeStructure(template.structure) : [];

  if (loading || !report) {
    return <p className="muted">Loading report…</p>;
  }

  return (
    <div className="page report-editor">
      <div className="page-head">
        <div>
          <Link to="/reports" className="back-link">
            ← Reports
          </Link>
          <h1>Edit report</h1>
        </div>
      </div>

      {err && <div className="banner error">{err}</div>}
      {msg && <div className="banner success">{msg}</div>}

      <form onSubmit={onSave} className="form stack">
        <label>
          Title
          <input value={title} onChange={(e) => setTitle(e.target.value)} required />
        </label>

        <section className="panel">
          <h2>Findings & fields</h2>
          {fields.length === 0 ? (
            <p className="muted">No fields in template structure.</p>
          ) : (
            fields.map((f) => (
              <label key={f.name}>
                {f.name}
                {f.required ? " *" : ""}
                <textarea
                  rows={4}
                  value={content[f.name] ?? ""}
                  onChange={(e) => setContent((c) => ({ ...c, [f.name]: e.target.value }))}
                />
              </label>
            ))
          )}
        </section>

        <section className="panel">
          <h2>Transcript</h2>
          <p className="muted small">
            Record with the mic (LINEAR16 16 kHz to Cloud Speech-to-Text) or type. Use Populate to fill fields with
            Vertex AI (requires GCP_PROJECT_ID on the server).
          </p>
          <textarea
            rows={6}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Dictation or pasted text…"
          />
          {voice.status === "recording" && voice.liveText && (
            <p className="live-transcript">
              <strong>Live:</strong> {voice.liveText}
            </p>
          )}
          {voice.error && <p className="text-error">{voice.error}</p>}
          <div className="btn-row voice-actions">
            {voice.status === "recording" ? (
              <button
                type="button"
                className="btn warn btn-with-icon recording-active"
                onClick={() => void stopVoice()}
                disabled={aiBusy}
                title="Stop and append transcript"
                aria-label="Stop recording and append transcript"
              >
                <IconStop className="voice-icon" />
                <span>Stop</span>
              </button>
            ) : (
              <button
                type="button"
                className="btn primary btn-with-icon"
                onClick={() => void startVoice()}
                disabled={aiBusy || voice.status === "connecting"}
                title="Start microphone dictation"
                aria-label="Start recording"
              >
                {voice.status === "connecting" ? (
                  <IconRecordPulse className="voice-icon voice-icon-pulse" />
                ) : (
                  <IconMic className="voice-icon" />
                )}
                <span>{voice.status === "connecting" ? "Connecting…" : "Record"}</span>
              </button>
            )}
            <button
              type="button"
              className="btn secondary"
              onClick={() => void save({ raw_transcription: transcript })}
              disabled={saving}
            >
              Save transcript only
            </button>
          </div>
        </section>

        {report.impression && (
          <section className="panel">
            <h2>Impression</h2>
            <div className="impression-box">{report.impression}</div>
          </section>
        )}

        <section className="panel actions-panel">
          <h2>AI &amp; export</h2>
          <div className="btn-row wrap">
            <button type="button" className="btn secondary" onClick={() => void onPopulate()} disabled={aiBusy || saving}>
              {aiBusy ? "Working…" : "Populate from transcript"}
            </button>
            <button type="button" className="btn secondary" onClick={() => void onImpression()} disabled={aiBusy || saving}>
              Generate impression
            </button>
            <button type="button" className="btn ghost" onClick={() => void onExport()} disabled={saving}>
              Export PDF
            </button>
          </div>
        </section>

        <div className="form-actions">
          <button type="button" className="btn ghost" onClick={() => navigate("/reports")}>
            Back
          </button>
          <button type="submit" className="btn primary" disabled={saving}>
            {saving ? "Saving…" : "Save report"}
          </button>
        </div>
      </form>
    </div>
  );
}
