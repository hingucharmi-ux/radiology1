# from fastapi import FastAPI, UploadFile, File
# from fastapi.responses import HTMLResponse
# import shutil
# import os

# from hf_speech import speech_to_text
# # from llm_radiology import extract_radiology_keywords

# app = FastAPI()

# UPLOAD_FOLDER = "uploads"
# os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# @app.get("/")
# def home():
#     return {"status": "Radiology AI Live Voice System Running"}


# # -----------------------------
# # 🎤 LIVE RECORDING PAGE
# # -----------------------------
# @app.get("/record", response_class=HTMLResponse)
# def record_page():
#     return """
#     <!DOCTYPE html>
#     <html>
#     <head>
#         <title>Radiology Voice Recorder</title>
#     </head>
#     <body style="text-align:center; font-family:Arial; margin-top:50px;">

#         <h2>🎤 Voice to Text + Radiology Keywords</h2>

#         <button onclick="startRecording()">Start Recording</button>
#         <button onclick="stopRecording()">Stop Recording</button>

#         <p id="status"></p>

#         <h3>Raw Transcription:</h3>
#         <div id="raw" style="border:1px solid gray;padding:10px;"></div>

#         <h3>Extracted Radiology Keywords:</h3>
#         <div id="keywords" style="border:1px solid gray;padding:10px;"></div>

#         <script>
#             let mediaRecorder;
#             let audioChunks = [];

#             async function startRecording() {
#                 const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
#                 mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });

#                 audioChunks = [];

#                 mediaRecorder.ondataavailable = event => {
#                     audioChunks.push(event.data);
#                 };

#                 mediaRecorder.start();
#                 document.getElementById("status").innerText = "🔴 Recording...";
#             }

#             function stopRecording() {
#                 mediaRecorder.stop();
#                 document.getElementById("status").innerText = "⏳ Processing...";

#                 mediaRecorder.onstop = async () => {
#                     const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
#                     const formData = new FormData();
#                     formData.append("audio", audioBlob, "recording.webm");

#                     const response = await fetch("/live-speech-to-text", {
#                         method: "POST",
#                         body: formData
#                     });

#                     const result = await response.json();

#                     document.getElementById("raw").innerText = result.raw_transcription;
#                     document.getElementById("keywords").innerText = result.radiology_keywords;

#                     document.getElementById("status").innerText = "✅ Done";
#                 };
#             }
#         </script>

#     </body>
#     </html>
#     """


# # ---------------------------------
# # 🎤 Backend Processing
# # ---------------------------------
# @app.post("/live-speech-to-text")
# async def live_speech_to_text(audio: UploadFile = File(...)):

#     file_path = os.path.join(UPLOAD_FOLDER, audio.filename)

#     with open(file_path, "wb") as buffer:
#         shutil.copyfileobj(audio.file, buffer)

#     # Step 1 → Speech to Text
#     transcription = speech_to_text(file_path)

#     # # Step 2 → LLM Keyword Extraction
#     # keywords = extract_radiology_keywords(transcription)

#     return {
#         "raw_transcription": transcription,
#         # "radiology_keywords": keywords
#     }


