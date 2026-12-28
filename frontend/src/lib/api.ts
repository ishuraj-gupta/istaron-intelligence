const API_BASE = '/api';

export function getStoredToken(): string | null {
  return localStorage.getItem('istaron_token');
}

export function setStoredToken(token: string | null) {
  if (token) {
    localStorage.setItem('istaron_token', token);
  } else {
    localStorage.removeItem('istaron_token');
  }
}

export function getStoredCsrfToken(): string | null {
  return localStorage.getItem('istaron_csrf_token');
}

export function setStoredCsrfToken(token: string | null) {
  if (token) {
    localStorage.setItem('istaron_csrf_token', token);
  } else {
    localStorage.removeItem('istaron_csrf_token');
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const csrf = getStoredCsrfToken();
  const method = (options.method || 'GET').toUpperCase();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (csrf && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    headers['X-CSRF-Token'] = csrf;
  }
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export function getReportDownloadUrl(reportId: string): string {
  const token = getStoredToken();
  return `${API_BASE}/reports/${reportId}/download${token ? `?token=${encodeURIComponent(token)}` : ''}`;
}
