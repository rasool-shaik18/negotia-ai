const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const err = await response.json();
      if (err?.detail) detail = err.detail;
    } catch {
      // keep default detail
    }
    throw new Error(detail);
  }
  return response.json();
}

export const checkHealth = () => request('/health');
export const fetchSessions = () => request('/sessions');
export const fetchSessionDetail = (sessionId) => request(`/sessions/${encodeURIComponent(sessionId)}`);

export const startNegotiation = (payload) =>
  request('/sessions/start', { method: 'POST', body: JSON.stringify(payload) });

export const stepNegotiation = (sessionId) =>
  request(`/sessions/${encodeURIComponent(sessionId)}/step`, { method: 'POST' });

export const sendHumanMove = (sessionId, payload) =>
  request(`/sessions/${encodeURIComponent(sessionId)}/human-move`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const endNegotiation = (sessionId, status = 'breakdown') =>
  request(`/sessions/${encodeURIComponent(sessionId)}/end`, {
    method: 'POST',
    body: JSON.stringify({ status }),
  });
  export async function transcribeAudio(audioBase64, mimeType = 'audio/webm') {
  const res = await fetch('http://127.0.0.1:8000/transcribe', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      audio_base64: audioBase64,
      mime_type: mimeType,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Transcription failed (${res.status})`);
  }
  return data.text || '';
}