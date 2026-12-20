const API_BASE = '/api';

async function handleResponse(res) {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = data.detail;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export async function fetchSamples() {
  const res = await fetch(`${API_BASE}/samples`);
  return handleResponse(res);
}

export async function loadSampleDataset(sampleId) {
  const res = await fetch(`${API_BASE}/load-sample/${sampleId}`, { method: 'POST' });
  return handleResponse(res);
}

export async function uploadDatasetFile(file) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API_BASE}/upload`, { method: 'POST', body: form });
  return handleResponse(res);
}

export async function runAnalysis({ sessionId, targetOverride, capOutliers, forecastHorizon }) {
  const res = await fetch(`${API_BASE}/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_id: sessionId,
      target_override: targetOverride || null,
      cap_outliers: capOutliers,
      forecast_horizon: forecastHorizon,
    }),
  });
  return handleResponse(res);
}

export async function runWhatIfSimulation({ sessionId, overrides }) {
  const res = await fetch(`${API_BASE}/simulate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, overrides }),
  });
  return handleResponse(res);
}

export function getDownloadUrl(artifact) {
  return `${API_BASE}/download/${artifact}`;
}
