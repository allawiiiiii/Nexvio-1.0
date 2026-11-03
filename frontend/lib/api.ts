// I produktion ligger API:t på samma adress under /api
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

function redirectToLogin() {
  localStorage.removeItem("access_token");

  if (window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
}

export function logout() {
  localStorage.removeItem("access_token");
  window.location.href = "/login";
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

/**
 * Öppnar en skyddad fil (t.ex. en fakturas original) i en ny flik.
 * Filen hämtas med inloggningstoken, så en vanlig länk räcker inte.
 */
export async function openFile(path: string): Promise<boolean> {
  // Fliken öppnas direkt så att webbläsaren inte blockerar den som popup
  const tab = window.open("", "_blank");
  const res = await apiFetch(path);

  if (!res?.ok) {
    tab?.close();
    return false;
  }

  const url = URL.createObjectURL(await res.blob());

  if (tab) {
    tab.location.href = url;
  } else {
    window.location.href = url;
  }

  return true;
}
