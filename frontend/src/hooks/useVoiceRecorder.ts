import { useCallback, useRef, useState } from "react";
import { getAccessToken } from "../api/client";
import { apiBase, wsBase } from "../config";

const TARGET_RATE = 16000;

function resample(
  input: Float32Array,
  inputSampleRate: number,
  outputSampleRate: number
): Float32Array {
  if (inputSampleRate === outputSampleRate) return input;
  const outLen = Math.max(1, Math.round((input.length * outputSampleRate) / inputSampleRate));
  const out = new Float32Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const srcPos = (i * inputSampleRate) / outputSampleRate;
    const idx = Math.floor(srcPos);
    const frac = srcPos - idx;
    const s0 = input[idx] ?? 0;
    const s1 = input[idx + 1] ?? s0;
    out[i] = s0 + frac * (s1 - s0);
  }
  return out;
}

function floatTo16BitPCM(float32: Float32Array): ArrayBuffer {
  const buf = new ArrayBuffer(float32.length * 2);
  const view = new DataView(buf);
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    view.setInt16(i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return buf;
}

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

export type VoiceStatus = "idle" | "connecting" | "recording" | "error";

export function useVoiceRecorder() {
  const [status, setStatus] = useState<VoiceStatus>("idle");
  const [liveText, setLiveText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const sessionIdRef = useRef<string | null>(null);

  const cleanupAudio = useCallback(() => {
    processorRef.current?.disconnect();
    processorRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    void audioCtxRef.current?.close();
    audioCtxRef.current = null;
  }, []);

  const stopRecording = useCallback(async (): Promise<string> => {
    return new Promise((resolve, reject) => {
      const ws = wsRef.current;
      if (!ws || ws.readyState !== WebSocket.OPEN) {
        cleanupAudio();
        setStatus("idle");
        resolve("");
        return;
      }

      const t = window.setTimeout(() => {
        ws.removeEventListener("message", onMessage);
        cleanupAudio();
        setStatus("idle");
        wsRef.current = null;
        resolve("");
      }, 35000);

      function onMessage(ev: MessageEvent) {
        try {
          const data = JSON.parse(String(ev.data)) as {
            type?: string;
            text?: string;
            message?: string;
          };
          if (data.type === "transcription_complete") {
            clearTimeout(t);
            ws.removeEventListener("message", onMessage);
            cleanupAudio();
            setStatus("idle");
            wsRef.current = null;
            sessionIdRef.current = null;
            resolve(data.text ?? "");
          } else if (data.type === "error") {
            clearTimeout(t);
            ws.removeEventListener("message", onMessage);
            cleanupAudio();
            setStatus("error");
            setError(data.message ?? "Voice error");
            wsRef.current = null;
            reject(new Error(data.message));
          }
        } catch {
          /* ignore */
        }
      }

      ws.addEventListener("message", onMessage);
      ws.send(JSON.stringify({ type: "stop_recording" }));
    });
  }, [cleanupAudio]);

  const startRecording = useCallback(async () => {
    setError(null);
    setLiveText("");
    setStatus("connecting");

    const token = getAccessToken();
    if (!token) {
      setError("Not signed in");
      setStatus("error");
      return;
    }

    const startRes = await fetch(`${apiBase()}/api/voice/start-session`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!startRes.ok) {
      setError("Could not start voice session");
      setStatus("error");
      return;
    }
    const { session_id: sessionId } = (await startRes.json()) as { session_id: string };
    sessionIdRef.current = sessionId;

    const wsUrl = `${wsBase()}/ws/voice/${sessionId}?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(wsUrl);

    await new Promise<void>((resolve, reject) => {
      ws.onopen = () => resolve();
      ws.onerror = () => reject(new Error("WebSocket failed"));
    });

    wsRef.current = ws;

    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(String(ev.data)) as {
          type?: string;
          text?: string;
          is_final?: boolean;
          message?: string;
        };
        if (data.type === "transcription_update" && data.text) {
          setLiveText((prev) => (data.is_final ? `${prev} ${data.text}`.trim() : data.text ?? prev));
        }
        if (data.type === "error" && data.message) {
          setError(data.message);
        }
      } catch {
        /* ignore */
      }
    };

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    streamRef.current = stream;

    const audioContext = new AudioContext();
    audioCtxRef.current = audioContext;
    const source = audioContext.createMediaStreamSource(stream);
    const inputRate = audioContext.sampleRate;

    const processor = audioContext.createScriptProcessor(4096, 1, 1);
    processorRef.current = processor;

    processor.onaudioprocess = (e) => {
      if (ws.readyState !== WebSocket.OPEN) return;
      const input = e.inputBuffer.getChannelData(0);
      const resampled = resample(input, inputRate, TARGET_RATE);
      const pcm = floatTo16BitPCM(resampled);
      const b64 = arrayBufferToBase64(pcm);
      ws.send(JSON.stringify({ type: "audio_chunk", data: b64 }));
    };

    const silent = audioContext.createGain();
    silent.gain.value = 0;
    source.connect(processor);
    processor.connect(silent);
    silent.connect(audioContext.destination);

    ws.send(JSON.stringify({ type: "start_recording" }));
    setStatus("recording");
  }, []);

  const reset = useCallback(() => {
    setLiveText("");
    setError(null);
    setStatus("idle");
  }, []);

  return {
    status,
    liveText,
    error,
    startRecording,
    stopRecording,
    reset,
  };
}
