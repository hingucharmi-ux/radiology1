import json
import re
import textwrap
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response

from hf_client import (
    HFInferenceError,
    KEYWORD_MODEL_ID,
    extract_radiology_keywords_with_source,
    generate_text_with_source,
)
from hf_speech import speech_to_text

app = FastAPI(title="Radiology Unified API", version="1.0.0")

UPLOAD_DIR = Path("uploads")
REPORTS_DIR = Path("data") / "reports"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


WORKSPACE_JS = """
var mediaRecorder = null;
var audioChunks = [];
var recognition = null;
var liveFinalText = "";

function setStatus(msg) {
  var el = document.getElementById("status");
  if (el) { el.textContent = msg; }
}

function getRecent() {
  try {
    return JSON.parse(localStorage.getItem("recent_terms") || "[]");
  } catch (e) {
    return [];
  }
}

function saveRecent(entries) {
  localStorage.setItem("recent_terms", JSON.stringify(entries));
}

function renderRecent() {
  var list = document.getElementById("recentList");
  if (!list) return;
  var entries = getRecent();
  if (!entries.length) {
    list.textContent = "No recent entries yet.";
    return;
  }
  list.innerHTML = "";
  entries.forEach(function (item, idx) {
    var wrapper = document.createElement("div");
    wrapper.className = "recent-item";

    var meta = document.createElement("div");
    meta.className = "recent-meta";
    meta.textContent = item.time;

    var text = document.createElement("div");
    text.className = "recent-text";
    text.textContent = item.text || "-";

    var actions = document.createElement("div");
    actions.className = "recent-actions";

    var dl = document.createElement("button");
    dl.className = "ghost";
    dl.type = "button";
    dl.textContent = "Download PDF";
    dl.onclick = function () { downloadEntry(idx); };

    actions.appendChild(dl);
    wrapper.appendChild(meta);
    wrapper.appendChild(text);
    wrapper.appendChild(actions);
    list.appendChild(wrapper);
  });
}

function downloadEntry(index) {
  var entries = getRecent();
  var item = entries[index];
  if (!item) return;
  if (!item.pdf_url) {
    setStatus("PDF not ready for this entry.");
    return;
  }
  var link = document.createElement("a");
  link.href = item.pdf_url;
  link.target = "_blank";
  link.click();
}

function clearRecent() {
  saveRecent([]);
  renderRecent();
}

function addRecent(text, reportText, pdfUrl) {
  var entries = getRecent();
  var now = new Date();
  entries.unshift({
    time: now.toLocaleString(),
    text: text || "",
    report_text: reportText || "",
    pdf_url: pdfUrl || ""
  });
  var trimmed = entries.slice(0, 3);
  saveRecent(trimmed);
  renderRecent();
}

function startLiveCaption() {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    return;
  }
  recognition = new SR();
  recognition.lang = "en-US";
  recognition.continuous = true;
  recognition.interimResults = true;
  liveFinalText = "";
  recognition.onresult = function (event) {
    var interim = "";
    for (var i = event.resultIndex; i < event.results.length; i++) {
      var transcript = event.results[i][0].transcript;
      if (event.results[i].isFinal) {
        liveFinalText += transcript + " ";
      } else {
        interim += transcript;
      }
    }
    var preview = (liveFinalText + interim).trim();
    if (preview) {
      var rawOut = document.getElementById("rawOut");
      if (rawOut) rawOut.textContent = preview;
    }
  };
  recognition.onerror = function () {};
  recognition.start();
}

function stopLiveCaption() {
  if (recognition) {
    try { recognition.stop(); } catch (e) {}
    recognition = null;
  }
}

function postJson(url, body) {
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  }).then(function (res) {
    return res.json().then(function (data) {
      return { ok: res.ok, data: data };
    });
  });
}

function runPipelineFromBlob(blob, filename) {
  var startBtn = document.getElementById("startBtn");
  var stopBtn = document.getElementById("stopBtn");
  var runFileBtn = document.getElementById("runFileBtn");
  if (startBtn) startBtn.disabled = true;
  if (stopBtn) stopBtn.disabled = true;
  if (runFileBtn) runFileBtn.disabled = true;
  var pdfLink = document.getElementById("pdfLink");
  if (pdfLink) pdfLink.style.display = "none";

  var formData = new FormData();
  formData.append("audio", blob, filename);

  setStatus("Step 1/4: Transcribing speech...");
  fetch("/live-speech-to-text", { method: "POST", body: formData })
    .then(function (res) {
      return res.json().then(function (data) {
        return { ok: res.ok, data: data };
      });
    })
    .then(function (payload) {
      if (!payload.ok) throw new Error(payload.data.detail || "Transcription failed");
      var text = payload.data.raw_transcription || "";
      var rawOut = document.getElementById("rawOut");
      if (rawOut) rawOut.textContent = text || "-";

      setStatus("Step 2/4: Extracting radiology keywords...");
      return postJson("/extract-radiology-keywords", { text: text }).then(function (kw) {
        if (!kw.ok) throw new Error(kw.data.detail || "Keyword extraction failed");
        var kwOut = document.getElementById("keywordsOut");
        if (kwOut) kwOut.textContent = JSON.stringify(kw.data.radiology_keywords || {}, null, 2);
        return text;
      });
    })
    .then(function (text) {
      setStatus("Step 3/4: Generating medical report...");
      return postJson("/generate-medical-report", { text: text }).then(function (rep) {
        if (!rep.ok) throw new Error(rep.data.detail || "Report generation failed");
        var reportOut = document.getElementById("reportOut");
        if (reportOut) reportOut.textContent = rep.data.report_text || "-";

        var pdf = document.getElementById("pdfLink");
        if (pdf && rep.data.pdf_download_url) {
          pdf.href = rep.data.pdf_download_url;
          pdf.style.display = "inline-block";
        }
        addRecent(text, rep.data.report_text || "", rep.data.pdf_download_url || "");
      });
    })
    .then(function () {
      setStatus("Step 4/4: Done. PDF ready to download.");
    })
    .catch(function (e) {
      setStatus(String(e && e.message ? e.message : e));
    })
    .finally(function () {
      if (startBtn) startBtn.disabled = false;
      if (runFileBtn) runFileBtn.disabled = false;
    });
}

function startRecording() {
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setStatus("Microphone not supported in this browser.");
      return;
    }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
      audioChunks = [];
      mediaRecorder.ondataavailable = function (e) { audioChunks.push(e.data); };
      mediaRecorder.start();
      startLiveCaption();
      var startBtn = document.getElementById("startBtn");
      var stopBtn = document.getElementById("stopBtn");
      if (startBtn) startBtn.disabled = true;
      if (stopBtn) stopBtn.disabled = false;
      setStatus("Recording... live words are displaying.");
    }).catch(function () {
      setStatus("Microphone access denied or unavailable.");
    });
  } catch (e) {
    setStatus("Microphone access denied or unavailable.");
  }
}

function stopRecording() {
  if (!mediaRecorder) return;
  stopLiveCaption();
  mediaRecorder.stop();
  var stopBtn = document.getElementById("stopBtn");
  if (stopBtn) stopBtn.disabled = true;
  mediaRecorder.onstop = function () {
    var blob = new Blob(audioChunks, { type: "audio/webm" });
    runPipelineFromBlob(blob, "recording.webm");
  };
}

function runFromFile() {
  var fileInput = document.getElementById("audioFile");
  if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
    setStatus("Please choose an audio file first.");
    return;
  }
  var file = fileInput.files[0];
  runPipelineFromBlob(file, file.name || "audio.webm");
}

function bindUi() {
  var startBtn = document.getElementById("startBtn");
  var stopBtn = document.getElementById("stopBtn");
  var runFileBtn = document.getElementById("runFileBtn");
  var clearBtn = document.getElementById("clearRecentBtn");
  if (startBtn) startBtn.onclick = startRecording;
  if (stopBtn) stopBtn.onclick = stopRecording;
  if (runFileBtn) runFileBtn.onclick = runFromFile;
  if (clearBtn) clearBtn.onclick = clearRecent;
  renderRecent();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", bindUi);
} else {
  bindUi();
}
"""


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pdf_bytes(title: str, body: str) -> bytes:
    raw_lines = [title, ""] + body.splitlines()
    wrapped: list[str] = []
    for line in raw_lines:
        wrapped.extend(textwrap.wrap(line, width=95) if line.strip() else [""])

    lines_per_page = 48
    pages = [wrapped[i : i + lines_per_page] for i in range(0, len(wrapped), lines_per_page)] or [[""]]

    objects: dict[int, bytes] = {}
    next_id = 4
    font_id = 3
    page_ids: list[int] = []

    for page_lines in pages:
        content_lines = ["BT", "/F1 11 Tf", "50 780 Td", "14 TL"]
        for line in page_lines:
            content_lines.append(f"({_pdf_escape(line)}) Tj")
            content_lines.append("T*")
        content_lines.append("ET")
        stream_text = "\n".join(content_lines)
        stream_bytes = stream_text.encode("latin-1", errors="replace")

        content_id = next_id
        next_id += 1
        objects[content_id] = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n{stream_text}\nendstream".encode("latin-1")
        )

        page_id = next_id
        next_id += 1
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>".encode(
                "latin-1"
            )
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")
    objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    max_id = max(objects)
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0] * (max_id + 1)

    for obj_id in range(1, max_id + 1):
        offsets[obj_id] = len(out)
        out.extend(f"{obj_id} 0 obj\n".encode("latin-1"))
        out.extend(objects[obj_id])
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {max_id + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for obj_id in range(1, max_id + 1):
        out.extend(f"{offsets[obj_id]:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\n".encode("latin-1"))
    out.extend(f"startxref\n{xref_pos}\n%%EOF".encode("latin-1"))
    return bytes(out)


def _build_report_prompt(text: str, keywords: dict) -> tuple[str, str]:
    system_prompt = (
        "You are a senior radiology reporting assistant. "
        "Generate an exact 10-line patient-useful report from the input statement and extracted radiology keywords. "
        "Do not invent age, sex, history, symptoms, modality details, measurements, diagnosis, or follow-up. "
        "You may add short medical meaning for mentioned radiology terms, but only if consistent with the provided text. "
        "If information is missing, write exactly: Not provided."
    )
    user_prompt = (
        "Create a medical report in exactly 10 lines.\n"
        "Each line should be clear and useful for patient understanding.\n"
        "Each line must be based on radiology terms/keywords from the extracted keywords JSON.\n"
        "Keep the report grounded in the user's same statement.\n"
        "Include only information available in input and extracted keywords.\n"
        "Add concise useful context about listed terms without adding new patient facts.\n"
        "No markdown headings or bullet numbering.\n\n"
        f"Input Statement:\n{text}\n\n"
        f"Extracted Keywords (JSON):\n{json.dumps(keywords, ensure_ascii=False)}\n"
    )
    return system_prompt, user_prompt


def _force_ten_report_lines(report_text: str) -> str:
    lines = [ln.strip() for ln in report_text.splitlines() if ln.strip()]
    if len(lines) >= 10:
        return "\n".join(lines[:10])
    lines.extend(["Not provided."] * (10 - len(lines)))
    return "\n".join(lines)


async def _extract_text_from_request(request: Request) -> str:
    text = ""
    raw_body = (await request.body()).decode("utf-8", errors="ignore")
    if raw_body.strip():
        try:
            parsed = json.loads(raw_body)
            if isinstance(parsed, dict):
                text = str(parsed.get("text", ""))
            elif isinstance(parsed, str):
                text = parsed
        except Exception:
            match = re.search(r'"text"\s*:\s*"([\s\S]*)"\s*}', raw_body)
            if match:
                text = match.group(1).replace('\\"', '"')
            else:
                text = raw_body
    return text.strip()


def _create_report(text: str) -> dict:
    keywords, keyword_source = extract_radiology_keywords_with_source(text)
    system_prompt, user_prompt = _build_report_prompt(text, keywords)
    report_text, report_source = generate_text_with_source(
        system_prompt, user_prompt, max_tokens=1200, temperature=0.0
    )
    report_text = _force_ten_report_lines(report_text)

    report_id = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid4().hex[:8]}"
    pdf_path = REPORTS_DIR / f"{report_id}.pdf"
    title = f"Radiology Medical Report - {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC"
    pdf_path.write_bytes(_build_pdf_bytes(title=title, body=report_text))

    return {
        "report_id": report_id,
        "radiology_keywords": keywords,
        "report_text": report_text,
        "keyword_model": keyword_source,
        "report_model": report_source,
        "pdf_download_url": f"/download-medical-report/{report_id}",
    }


@app.get("/")
def health_check():
    return {"status": "Unified API running", "model": KEYWORD_MODEL_ID}


@app.get("/workspace.js")
def workspace_js():
    return Response(WORKSPACE_JS, media_type="application/javascript")


@app.get("/workspace", response_class=HTMLResponse)
def workspace():
    return """
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>Radiology Pipeline Workspace</title>
      <style>
        :root {
          --bg: #edf6f1;
          --panel: #ffffff;
          --line: #c8d8cf;
          --ink: #173026;
          --brand: #1c6f5b;
        }
        * { box-sizing: border-box; }
        body {
          margin: 0;
          font-family: "Segoe UI", Tahoma, sans-serif;
          color: var(--ink);
          background: radial-gradient(circle at top right, #dff2e8, var(--bg));
        }
        .wrap {
          max-width: 980px;
          margin: 20px auto;
          padding: 0 14px 20px;
        }
        .title {
          margin: 0 0 10px;
          font-size: 30px;
          font-weight: 800;
          letter-spacing: 0.2px;
        }
        .panel {
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: 12px;
          padding: 12px;
        }
        .layout {
          display: grid;
          grid-template-columns: 2fr 1fr;
          gap: 16px;
          align-items: start;
        }
        .toolbar {
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
          align-items: center;
          margin-bottom: 12px;
        }
        button {
          border: 0;
          background: var(--brand);
          color: #fff;
          border-radius: 10px;
          padding: 9px 14px;
          font-weight: 700;
          cursor: pointer;
        }
        button:disabled { opacity: 0.65; cursor: wait; }
        input[type=file] {
          padding: 6px;
          border: 1px solid #b7d1c2;
          border-radius: 8px;
          background: #fff;
        }
        .status { font-size: 13px; color: #365d4f; }
        .steps {
          font-size: 12px;
          color: #395f52;
          white-space: pre-wrap;
          margin-bottom: 8px;
        }
        .block {
          margin-top: 10px;
          border-top: 1px dashed #cadbce;
          padding-top: 10px;
        }
        h3 {
          margin: 0 0 10px;
          font-size: 20px;
        }
        pre {
          margin: 0;
          white-space: pre-wrap;
          line-height: 1.45;
          font-size: 14px;
          min-height: 72px;
        }
        .download {
          display: none;
          margin-top: 10px;
          font-weight: 700;
          color: #0f4f3f;
          text-decoration: none;
        }
        .side-panel h3 {
          margin: 0 0 8px;
          font-size: 18px;
        }
        .recent-list {
          display: flex;
          flex-direction: column;
          gap: 10px;
          max-height: 520px;
          overflow: auto;
          padding-right: 4px;
        }
        .recent-item {
          border: 1px solid var(--line);
          border-radius: 10px;
          padding: 8px;
          background: #f7fbf9;
        }
        .recent-meta {
          font-size: 11px;
          color: #3b5b4f;
          margin-bottom: 4px;
        }
        .recent-text {
          font-size: 13px;
          line-height: 1.4;
          margin-bottom: 6px;
          white-space: pre-wrap;
        }
        .recent-actions {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
        }
        .ghost {
          background: #e7f3ee;
          color: #1f4f41;
        }
        @media (max-width: 980px) {
          .layout { grid-template-columns: 1fr; }
        }
      </style>
    </head>
    <body>
      <div class="wrap">
        <h1 class="title">Speech to Medical Report Generation Platform</h1>
        <div class="layout">
          <div class="panel">
            <div class="toolbar">
              <button id="startBtn" type="button">Start Recording</button>
              <button id="stopBtn" type="button" disabled>Stop Recording</button>
              <input id="audioFile" type="file" accept="audio/*,.webm,.wav,.mp3,.m4a" />
              <button id="runFileBtn" type="button">Run Pipeline from File</button>
              <span id="status" class="status">Ready</span>
            </div>
            <div class="steps" id="steps">Pipeline steps:
1) Raw transcription
2) Extract radiology keywords
3) Generate medical report
4) Download PDF</div>

            <div class="block">
              <h3>1) Raw Transcription</h3>
              <pre id="rawOut">-</pre>
            </div>
            <div class="block">
              <h3>2) Extracted Radiology Keywords</h3>
              <pre id="keywordsOut">-</pre>
            </div>
            <div class="block">
              <h3>3) Generated Medical Report</h3>
              <pre id="reportOut">-</pre>
              <a id="pdfLink" class="download" href="#" target="_blank">4) Download Medical Report PDF</a>
            </div>
          </div>
          <div class="panel side-panel">
            <h3>Recent Statements</h3>
            <div class="recent-actions" style="margin-bottom:8px;">
              <button id="clearRecentBtn" class="ghost" type="button">Clear</button>
            </div>
            <div id="recentList" class="recent-list">No recent entries yet.</div>
          </div>
        </div>
      </div>

      <script src="/workspace.js"></script>
    </body>
    </html>
    """


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)


@app.post("/live-speech-to-text")
async def live_speech_to_text(audio: UploadFile = File(...)):
    file_path = UPLOAD_DIR / audio.filename
    contents = await audio.read()
    file_path.write_bytes(contents)

    transcription = speech_to_text(str(file_path))
    if not transcription or transcription.startswith("Whisper Error:") or transcription.startswith("Whisper Exception:"):
        raise HTTPException(status_code=502, detail=transcription or "speech transcription failed")

    return {"raw_transcription": transcription}


@app.post(
    "/extract-radiology-keywords",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
        }
    },
)
async def extract_keywords(request: Request):
    text = await _extract_text_from_request(request)
    if not text:
        raise HTTPException(status_code=400, detail="text cannot be empty")
    try:
        keywords, source = extract_radiology_keywords_with_source(text)
    except HFInferenceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    total_keywords = sum(len(v) for v in keywords.values())
    return {"radiology_keywords": keywords, "keyword_count": total_keywords, "model": source}


@app.post(
    "/generate-medical-report",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
        }
    },
)
async def generate_medical_report(request: Request):
    text = await _extract_text_from_request(request)
    if not text:
        raise HTTPException(status_code=400, detail="text cannot be empty")
    try:
        return _create_report(text)
    except HFInferenceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/speech-to-medical-report")
async def speech_to_medical_report(audio: UploadFile = File(...)):
    file_path = UPLOAD_DIR / audio.filename
    contents = await audio.read()
    file_path.write_bytes(contents)

    transcription = speech_to_text(str(file_path))
    if not transcription or transcription.startswith("Whisper Error:") or transcription.startswith("Whisper Exception:"):
        raise HTTPException(status_code=502, detail=transcription or "speech transcription failed")
    try:
        result = _create_report(transcription)
    except HFInferenceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    result["raw_transcription"] = transcription
    return result


@app.get("/download-medical-report/{report_id}")
def download_medical_report(report_id: str):
    if not report_id.replace("_", "").isalnum():
        raise HTTPException(status_code=400, detail="invalid report_id")
    pdf_path = REPORTS_DIR / f"{report_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="report pdf not found")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"medical_report_{report_id}.pdf",
    )
