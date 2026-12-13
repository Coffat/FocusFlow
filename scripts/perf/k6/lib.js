// Shared helpers for FocusFlow k6 performance tests (M2.11).
// Accounts are created through the real 2-step Email OTP flow (Mailpit in the
// local/E2E stack), then each VU reuses an HttpOnly access_token cookie.
import http from 'k6/http';
import { check, sleep, fail } from 'k6';

export const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:3000';
export const API = `${BASE_URL}/api/v1`;
export const MAILPIT_API = __ENV.MAILPIT_API_URL || 'http://127.0.0.1:8025/api/v1';
export const ORIGIN = __ENV.ORIGIN || BASE_URL;
export const PASSWORD = __ENV.K6_TEST_PASSWORD || 'K6-Load-Test-1a!';

const JSON_HEADERS = { 'Content-Type': 'application/json', Origin: ORIGIN };

function otpFromMailpit(email) {
  for (let attempt = 0; attempt < 40; attempt++) {
    const list = http.get(`${MAILPIT_API}/search?query=${encodeURIComponent('to:' + email)}&limit=5`, {
      tags: { name: 'mailpit' },
    });
    if (list.status === 200) {
      const msgs = list.json('messages') || [];
      if (msgs.length > 0) {
        const detail = http.get(`${MAILPIT_API}/message/${msgs[0].ID}`, { tags: { name: 'mailpit' } });
        const text = `${detail.json('Text') || ''} ${detail.json('HTML') || ''}`;
        const m = text.match(/\b\d{6}\b/);
        if (m) return m[0];
      }
    }
    sleep(0.5);
  }
  fail(`OTP for ${email} not found in Mailpit`);
}

/** Register one learner via OTP and return its access_token cookie value. */
export function registerLearner(email) {
  const jar = http.cookieJar();
  const req = http.post(
    `${API}/auth/register/request-otp`,
    JSON.stringify({ full_name: 'K6 Load Learner', email, password: PASSWORD }),
    { headers: JSON_HEADERS, tags: { name: 'setup' } },
  );
  check(req, { 'request-otp 2xx': (r) => r.status >= 200 && r.status < 300 }) ||
    fail(`request-otp failed ${req.status}: ${req.body}`);
  const otp = otpFromMailpit(email);
  const ver = http.post(
    `${API}/auth/register/verify-otp`,
    JSON.stringify({ email, otp_code: otp }),
    { headers: JSON_HEADERS, tags: { name: 'setup' } },
  );
  check(ver, { 'verify-otp 2xx': (r) => r.status >= 200 && r.status < 300 }) ||
    fail(`verify-otp failed ${ver.status}`);
  const cookies = jar.cookiesForURL(`${BASE_URL}/`);
  const token = (cookies.access_token || [])[0];
  if (!token) fail('access_token cookie missing after verify-otp');
  jar.clear(`${BASE_URL}/`);
  return token;
}

/** Log in an existing learner and return a fresh access_token. */
export function login(email) {
  const jar = http.cookieJar();
  const res = http.post(
    `${API}/auth/login`,
    JSON.stringify({ email, password: PASSWORD, remember_me: false }),
    { headers: JSON_HEADERS, tags: { name: 'POST /auth/login', type: 'auth' } },
  );
  check(res, { 'login 200': (r) => r.status === 200 });
  const token = (jar.cookiesForURL(`${BASE_URL}/`).access_token || [])[0];
  return token;
}

export function useToken(token) {
  http.cookieJar().set(`${BASE_URL}/`, 'access_token', token, { path: '/' });
}

/** Provision N learner accounts (shared by every scenario's setup()). */
export function provisionLearners(count) {
  const runId = `${Date.now()}`;
  const users = [];
  for (let i = 0; i < count; i++) {
    const email = `k6.${runId}.${i}@focusflow.vn`;
    users.push({ email, token: registerLearner(email) });
  }
  return users;
}

// "API thường nhật": read endpoints a learner hits when opening the app each day.
export const DAILY_ENDPOINTS = [
  '/auth/me',
  '/account/profile',
  '/account/quota',
  '/account/notifications',
  '/availabilities/me',
  '/roadmaps',
  '/tasks/schedule/week',
  '/sessions/today-focus',
  '/evaluation/dashboard-summary',
  '/analytics/summary',
];

/** One "open the app" journey: dashboard reads with think time. */
export function dailyJourney() {
  for (const path of DAILY_ENDPOINTS) {
    const res = http.get(`${API}${path}`, { tags: { name: `GET ${path}`, type: 'daily' } });
    check(res, { [`GET ${path} 200`]: (r) => r.status === 200 });
  }
  sleep(1 + Math.random());
}
