/*
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

const STORAGE_KEYS = {
  ACCESS: "ts_access_token",
  REFRESH: "ts_refresh_token",
  USER: "ts_user",
};

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredAuth() {
  try {
    const rawUser = localStorage.getItem(STORAGE_KEYS.USER);
    return {
      accessToken: localStorage.getItem(STORAGE_KEYS.ACCESS),
      refreshToken: localStorage.getItem(STORAGE_KEYS.REFRESH),
      user: rawUser ? JSON.parse(rawUser) : null,
    };
  } catch {
    return { accessToken: null, refreshToken: null, user: null };
  }
}

export function saveAuthSession({ access_token, refresh_token, user }) {
  if (access_token) localStorage.setItem(STORAGE_KEYS.ACCESS, access_token);
  if (refresh_token) localStorage.setItem(STORAGE_KEYS.REFRESH, refresh_token);
  if (user) localStorage.setItem(STORAGE_KEYS.USER, JSON.stringify(user));
}

export function clearAuthSession() {
  localStorage.removeItem(STORAGE_KEYS.ACCESS);
  localStorage.removeItem(STORAGE_KEYS.REFRESH);
  localStorage.removeItem(STORAGE_KEYS.USER);
}

function extractErrorMessage(data, fallbackText) {
  if (!data) return fallbackText;
  const detail = data.detail || fallbackText;
  if (Array.isArray(detail)) {
    return detail.map((err) => err.msg || String(err)).join("; ");
  }
  return String(detail);
}

async function tryRefreshToken() {
  const { refreshToken } = getStoredAuth();
  if (!refreshToken) return false;

  try {
    const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!res.ok) return false;

    const data = await res.json();
    saveAuthSession(data);
    return true;
  } catch {
    return false;
  }
}

export async function apiRequest(
  method,
  endpoint,
  { payload = null, params = null, authenticated = true } = {}
) {
  let url = `${API_BASE_URL}/${endpoint.replace(/^\/+/, "")}`;

  if (params) {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        query.append(k, String(v));
      }
    });
    const qs = query.toString();
    if (qs) url += `?${qs}`;
  }

  const buildHeaders = () => {
    const headers = { "Content-Type": "application/json" };
    if (authenticated) {
      const { accessToken } = getStoredAuth();
      if (accessToken) {
        headers.Authorization = `Bearer ${accessToken}`;
      }
    }
    return headers;
  };

  let response;
  try {
    response = await fetch(url, {
      method: method.toUpperCase(),
      headers: buildHeaders(),
      body: payload ? JSON.stringify(payload) : undefined,
    });
  } catch (err) {
    throw new ApiError(0, `Cannot reach server: ${err.message}`);
  }

  // Silent single refresh-token retry on 401
  if (response.status === 401 && authenticated) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      response = await fetch(url, {
        method: method.toUpperCase(),
        headers: buildHeaders(),
        body: payload ? JSON.stringify(payload) : undefined,
      });
    }
  }

  if (response.status === 204) return null;

  let data = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && authenticated) {
      clearAuthSession();
      window.dispatchEvent(new Event("auth:expired"));
    }
    throw new ApiError(
      response.status,
      extractErrorMessage(data, text || `HTTP ${response.status}`)
    );
  }

  return data;
}
*/


import axios from "axios";

// const API_BASE_URL = (
//   import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
// ).replace(/\/+$/, "");

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

let accessToken = null; // in memory

export function setAccessToken(token) {
  accessToken = token;
}

export function clearAccessToken() {
  accessToken = null;
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

function normalizeError(error){
    if(!error.response){
        return new ApiError(0, `Cannot reach server: ${error.message}`);
    }
    const { status, data } = error.response;
    const detail = data?.detail || error.response.statusText || `HTTP ${status}`;
    const message = Array.isArray(detail)
        ? detail.map((err) => err.msg || String(err)).join("; ")
        : String(detail);

    return new ApiError(status, message);
}

// Silent session bootstrap used on browser reload
let bootstrapPromise = null;

export async function bootstrapSession() {
  if (!bootstrapPromise) {
    bootstrapPromise = axios
      .post(`${API_BASE_URL}/auth/refresh`, {}, { withCredentials: true })
      .then(({ data }) => {
        setAccessToken(data.access_token);
        return data.user;
      })
      .catch(() => {
        clearAccessToken();
        return null;
      })
      .finally(() => {
        bootstrapPromise = null;
      });
  }
  return bootstrapPromise;
}

// Main Axios instance (withCredentials sends/receives HttpOnly cookies)
const api = axios.create({
    baseURL: API_BASE_URL,
    withCredentials: true,
    headers: {
        "Content-Type": "application/json",
    },
    timeout: 15000,
});

// 1. Request Interceptor: Attach in-memory Bearer token automatically
api.interceptors.request.use(
    (config) => {
        if(accessToken && !config.skipAuth){
            config.headers.Authorization = `Bearer ${accessToken}`;
        }
        return config;
    },
    (error) => Promise.reject(error)
)

// 2. Response Interceptor: Auto-refresh on 401 via HttpOnly cookie
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const req = error.config;

    if (error.response?.status === 401 && !req?._retry && !req?.skipAuth) {
      req._retry = true;
      const user = await bootstrapSession();
      if (user) return api(req); // Request interceptor attaches the new token automatically

      window.dispatchEvent(new Event("auth:expired"));
    }

    return Promise.reject(normalizeError(error));
  }
);



export async function apiRequest(
  method,
  endpoint,
  { payload = null, params = null, authenticated = true } = {}
) {
  const response = await api.request({
    method: method.toUpperCase(),
    url: endpoint.replace(/^\/+/, ""),
    data: payload,
    params,
    skipAuth: !authenticated,
  });
  return response.data;
}
