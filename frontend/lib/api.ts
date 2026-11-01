export const API_URL = "http://127.0.0.1:8000";

function redirectToLogin() {
  localStorage.removeItem("access_token");

  if (window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
}

/**
 * fetch mot backend med inloggningstoken.
 * Saknas token, eller svarar backend 401, loggas användaren ut och skickas till /login.
 * Returnerar null i de fallen.
 */
export async function apiFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response | null> {
  const token = localStorage.getItem("access_token");

  if (!token) {
    redirectToLogin();
    return null;
  }

  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...init.headers,
      Authorization: `Bearer ${token}`,
    },
  });

  if (res.status === 401) {
    redirectToLogin();
    return null;
  }

  return res;
}
