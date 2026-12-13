// FocusFlow performance test — M2.11 "API thường nhật p95 ≤ 200 ms với 20 người dùng đồng thời".
//
// Profiles (env PROFILE):
//   smoke  : 1 VU, 30 s — script sanity check
//   load   : ramp to 20 VUs, hold 3 min — the committed M2.11 target
//   stress : ramp 20 → 50 → 100 VUs — find the degradation point
//   spike  : 5 VUs, jump to 80 VUs for 30 s, back down — burst resilience
//
// Run (stack from docker-compose.yml + docker-compose.e2e.yml):
//   k6 run -e PROFILE=load --summary-export=artifacts/perf/load-summary.json scripts/perf/k6/focusflow-load.js
import { provisionLearners, useToken, dailyJourney } from './lib.js';

const PROFILE = __ENV.PROFILE || 'smoke';
const USERS = Number(__ENV.USERS || 20);

const profiles = {
  smoke: { executor: 'constant-vus', vus: 1, duration: '30s' },
  load: {
    executor: 'ramping-vus',
    startVUs: 0,
    stages: [
      { duration: '30s', target: 20 },
      { duration: '3m', target: 20 },
      { duration: '15s', target: 0 },
    ],
    gracefulRampDown: '10s',
  },
  stress: {
    executor: 'ramping-vus',
    startVUs: 0,
    stages: [
      { duration: '30s', target: 20 },
      { duration: '1m', target: 20 },
      { duration: '30s', target: 50 },
      { duration: '1m', target: 50 },
      { duration: '30s', target: 100 },
      { duration: '1m', target: 100 },
      { duration: '30s', target: 0 },
    ],
    gracefulRampDown: '10s',
  },
  spike: {
    executor: 'ramping-vus',
    startVUs: 5,
    stages: [
      { duration: '30s', target: 5 },
      { duration: '5s', target: 80 },
      { duration: '30s', target: 80 },
      { duration: '5s', target: 5 },
      { duration: '30s', target: 5 },
    ],
    gracefulRampDown: '10s',
  },
};

export const options = {
  scenarios: { [PROFILE]: profiles[PROFILE] },
  setupTimeout: '5m',
  noCookiesReset: true, // keep the HttpOnly access_token across iterations
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
  thresholds: {
    // M2.11 — only enforced as pass/fail for smoke/load; stress/spike are exploratory.
    'http_req_duration{type:daily}': PROFILE === 'load' || PROFILE === 'smoke' ? ['p(95)<200'] : ['p(95)<2000'],
    'http_req_failed{type:daily}': ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

export function setup() {
  return { users: provisionLearners(USERS) };
}

export default function (data) {
  const user = data.users[(__VU - 1) % data.users.length];
  if (__ITER === 0) useToken(user.token);
  dailyJourney();
}
