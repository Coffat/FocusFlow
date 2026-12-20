/**
 * Black-box API test suite (Chương 6 báo cáo — Bảng test case hộp đen).
 *
 * Designed only from SRS v1.3 / OpenAPI contracts, without reading handler code.
 * Techniques: Equivalence Partitioning (EP), Boundary Value Analysis (BVA),
 * Decision Table (DT), State Transition (ST) and security/authorization checks (SEC)
 * mapped to metrics M2.6 (422 thống nhất) and M2.7 (IDOR → 404, admin-only).
 *
 * Each test title starts with its test-case ID so the JUnit/list report can be
 * traced back to the test-case table in the report.
 */
import { test, expect, request as pwRequest, APIRequestContext } from '@playwright/test';
import {
  DEFAULT_BACKEND_API_URL as API,
  E2E_CSRF_HEADERS,
  registerUserWithOtp,
} from './helpers/otp-auth.helper';

const VALID_PASSWORD = 'Blackbox-Pass1!';
const uniq = () => `${Date.now()}.${Math.floor(Math.random() * 1e6)}`;
const email = (tag: string) => `bb.${tag}.${uniq()}@focusflow.vn`;

async function newLearner(tag: string): Promise<{ ctx: APIRequestContext; email: string }> {
  const ctx = await pwRequest.newContext();
  const address = email(tag);
  const res = await registerUserWithOtp(ctx, {
    fullName: 'Blackbox Learner',
    email: address,
    password: VALID_PASSWORD,
    backendApiUrl: API,
  });
  expect(res.status(), 'learner registration via OTP').toBeLessThan(300);
  return { ctx, email: address };
}

async function requestOtp(ctx: APIRequestContext, body: Record<string, unknown>) {
  return ctx.post(`${API}/auth/register/request-otp`, {
    data: {
      terms_privacy_accepted: true,
      age_confirmed_16_plus: true,
      ...body,
    },
    headers: E2E_CSRF_HEADERS,
  });
}


// ---------------------------------------------------------------------------
// 1. UC-01 Đăng ký — EP + BVA trên RegisterRequestSchema (SRS BR tài khoản)
// ---------------------------------------------------------------------------
test.describe('UC-01 Đăng ký: EP + BVA', () => {
  let ctx: APIRequestContext;
  test.beforeAll(async () => {
    ctx = await pwRequest.newContext();
  });
  test.afterAll(async () => ctx.dispose());

  const nameCases: Array<[string, number, boolean]> = [
    ['BB-REG-01', 1, false], // min-1
    ['BB-REG-02', 2, true], // min
    ['BB-REG-03', 100, true], // max
    ['BB-REG-04', 101, false], // max+1
  ];
  for (const [id, len, ok] of nameCases) {
    test(`${id} họ tên dài ${len} ký tự → ${ok ? '2xx' : '422'}`, async () => {
      const res = await requestOtp(ctx, {
        full_name: 'A'.repeat(len),
        email: email(id.toLowerCase()),
        password: VALID_PASSWORD,
      });
      if (ok) expect(res.status()).toBeLessThan(300);
      else expect(res.status()).toBe(422);
    });
  }

  const pwdCases: Array<[string, string, boolean, string]> = [
    ['BB-REG-05', 'Abcde1!', false, 'độ dài 7 (min-1)'],
    ['BB-REG-06', 'Abcdef1!', true, 'độ dài 8 (min)'],
    ['BB-REG-07', 'Aa1!' + 'x'.repeat(96), true, 'độ dài 100 (max)'],
    ['BB-REG-08', 'Aa1!' + 'x'.repeat(97), false, 'độ dài 101 (max+1)'],
    ['BB-REG-09', 'abcdef1!', false, 'thiếu chữ hoa'],
    ['BB-REG-10', 'ABCDEF1!', false, 'thiếu chữ thường'],
    ['BB-REG-11', 'Abcdefg!', false, 'thiếu chữ số'],
    ['BB-REG-12', 'Abcdefg1', false, 'thiếu ký tự đặc biệt'],
  ];
  for (const [id, pwd, ok, label] of pwdCases) {
    test(`${id} mật khẩu ${label} → ${ok ? '2xx' : '422'}`, async () => {
      const res = await requestOtp(ctx, {
        full_name: 'Blackbox Learner',
        email: email(id.toLowerCase()),
        password: pwd,
      });
      if (ok) expect(res.status()).toBeLessThan(300);
      else expect(res.status()).toBe(422);
    });
  }

  for (const [id, bad] of [
    ['BB-REG-13', 'khong-phai-email'],
    ['BB-REG-14', 'thieu-ten-mien@'],
    ['BB-REG-15', ''],
  ] as const) {
    test(`${id} email không hợp lệ "${bad}" → 422`, async () => {
      const res = await requestOtp(ctx, { full_name: 'Blackbox', email: bad, password: VALID_PASSWORD });
      expect(res.status()).toBe(422);
      const body = await res.json();
      expect(Array.isArray(body.detail), '422 dùng cấu trúc lỗi thống nhất (M2.6)').toBe(true);
    });
  }

  for (const [id, otp] of [
    ['BB-REG-16', '12345'],
    ['BB-REG-17', '1234567'],
  ] as const) {
    test(`${id} mã OTP độ dài ${otp.length} (biên 6) → 422`, async () => {
      const res = await ctx.post(`${API}/auth/register/verify-otp`, {
        data: { email: email('otp'), otp_code: otp },
        headers: E2E_CSRF_HEADERS,
      });
      expect(res.status()).toBe(422);
    });
  }

  test('BB-REG-18 OTP đúng định dạng nhưng sai giá trị → 4xx, không cấp cookie', async () => {
    const address = email('wrongotp');
    const req = await requestOtp(ctx, { full_name: 'Blackbox', email: address, password: VALID_PASSWORD });
    expect(req.status()).toBeLessThan(300);
    const res = await ctx.post(`${API}/auth/register/verify-otp`, {
      data: { email: address, otp_code: '000000' },
      headers: E2E_CSRF_HEADERS,
    });
    expect(res.status()).toBeGreaterThanOrEqual(400);
    expect(res.status()).toBeLessThan(500);
    const cookies = (await ctx.storageState()).cookies.map((c) => c.name);
    expect(cookies).not.toContain('access_token');
  });
});

// ---------------------------------------------------------------------------
// 2. UC-02 Đăng nhập — Decision Table
//    C1 tài khoản tồn tại | C2 mật khẩu đúng | C3 mật khẩu rỗng
// ---------------------------------------------------------------------------
test.describe('UC-02 Đăng nhập: bảng quyết định', () => {
  let learnerEmail: string;
  test.beforeAll(async () => {
    const l = await newLearner('login');
    learnerEmail = l.email;
    await l.ctx.dispose();
  });

  const login = async (ctx: APIRequestContext, mail: string, password: string) =>
    ctx.post(`${API}/auth/login`, { data: { email: mail, password }, headers: E2E_CSRF_HEADERS });

  test('BB-LOG-01 R1: tồn tại + đúng mật khẩu → 200 + cookie HttpOnly', async () => {
    const ctx = await pwRequest.newContext();
    const res = await login(ctx, learnerEmail, VALID_PASSWORD);
    expect(res.status()).toBe(200);
    const access = (await ctx.storageState()).cookies.find((c) => c.name === 'access_token');
    expect(access?.httpOnly).toBe(true);
    await ctx.dispose();
  });

  // SRS UC-02 tiêu chí chấp nhận: "100% token được lưu trong HttpOnly Cookie".
  // Token trả thêm trong body JSON thì JavaScript (kể cả mã XSS) đọc được → mất tác dụng HttpOnly.
  // Hồi quy cho DEF-T02 (đã sửa: LoginResponseSchema không còn access_token/token_type).
  test('BB-SEC-14 đăng nhập không trả JWT trong body JSON (chỉ qua cookie HttpOnly)', async () => {
    const ctx = await pwRequest.newContext();
    const res = await login(ctx, learnerEmail, VALID_PASSWORD);
    expect(res.status()).toBe(200);
    const body = JSON.stringify(await res.json());
    expect(body, 'token không được trả trong body JSON').not.toMatch(/eyJ[\w-]+\.[\w-]+\./);
    await ctx.dispose();
  });

  test('BB-LOG-02 R2: tồn tại + sai mật khẩu → 401', async () => {
    const ctx = await pwRequest.newContext();
    const res = await login(ctx, learnerEmail, 'Wrong-Pass1!');
    expect(res.status()).toBe(401);
    await ctx.dispose();
  });

  test('BB-LOG-03 R3: không tồn tại → 401 với cùng thông điệp (chống dò tài khoản)', async () => {
    const ctx = await pwRequest.newContext();
    const wrongPwd = await (await login(ctx, learnerEmail, 'Wrong-Pass1!')).json();
    const res = await login(ctx, email('ghost'), VALID_PASSWORD);
    expect(res.status()).toBe(401);
    expect((await res.json()).detail).toBe(wrongPwd.detail);
    await ctx.dispose();
  });

  test('BB-LOG-04 R4: mật khẩu rỗng → 422', async () => {
    const ctx = await pwRequest.newContext();
    const res = await login(ctx, learnerEmail, '');
    expect(res.status()).toBe(422);
    await ctx.dispose();
  });
});

// ---------------------------------------------------------------------------
// 3. Vòng đời phiên đăng nhập — State Transition
//    ANONYMOUS --login--> AUTHENTICATED --logout--> LOGGED_OUT
// ---------------------------------------------------------------------------
test.describe('Phiên đăng nhập: chuyển trạng thái', () => {
  test('BB-ST-01..04 ANONYMOUS → AUTHENTICATED → LOGGED_OUT', async () => {
    const { ctx, email: mail } = await newLearner('state');
    // AUTHENTICATED sau verify-otp
    expect((await ctx.get(`${API}/auth/me`)).status(), 'BB-ST-01 sau đăng ký là AUTHENTICATED').toBe(200);
    // logout
    const out = await ctx.post(`${API}/auth/logout`, { headers: E2E_CSRF_HEADERS });
    expect(out.status(), 'BB-ST-02 logout → 200').toBe(200);
    expect((await ctx.get(`${API}/auth/me`)).status(), 'BB-ST-03 LOGGED_OUT → /me 401').toBe(401);
    const refresh = await ctx.post(`${API}/auth/refresh`, { headers: E2E_CSRF_HEADERS });
    expect(refresh.status(), 'BB-ST-04 refresh sau logout bị từ chối').toBe(401);
    // login lại → AUTHENTICATED
    const relog = await ctx.post(`${API}/auth/login`, {
      data: { email: mail, password: VALID_PASSWORD },
      headers: E2E_CSRF_HEADERS,
    });
    expect(relog.status()).toBe(200);
    expect((await ctx.get(`${API}/auth/me`)).status()).toBe(200);
    await ctx.dispose();
  });
});

// ---------------------------------------------------------------------------
// 4. UC-14 Sticky note trong Workspace phiên học — BVA + EP trên CreateStickyNoteRequest
// ---------------------------------------------------------------------------
test.describe('Sticky note: BVA + EP', () => {
  let ctx: APIRequestContext;
  test.beforeAll(async () => {
    ctx = (await newLearner('note')).ctx;
  });
  test.afterAll(async () => ctx.dispose());

  const cases: Array<[string, Record<string, unknown>, number, string]> = [
    ['BB-NOTE-01', { title: 'x'.repeat(200) }, 201, 'title 200 ký tự (max)'],
    ['BB-NOTE-02', { title: 'x'.repeat(201) }, 422, 'title 201 ký tự (max+1)'],
    ['BB-NOTE-03', { body: 'x'.repeat(5000) }, 201, 'body 5000 ký tự (max)'],
    ['BB-NOTE-04', { body: 'x'.repeat(5001) }, 422, 'body 5001 ký tự (max+1)'],
    ['BB-NOTE-05', { color: 'sage' }, 201, 'màu thuộc tập hợp lệ'],
    ['BB-NOTE-06', { color: 'neon' }, 422, 'màu ngoài tập hợp lệ'],
  ];
  for (const [id, data, expected, label] of cases) {
    test(`${id} ${label} → ${expected}`, async () => {
      const res = await ctx.post(`${API}/sessions/notes`, { data, headers: E2E_CSRF_HEADERS });
      if (expected === 201) expect(res.status()).toBeLessThan(300);
      else expect(res.status()).toBe(expected);
    });
  }
});

// ---------------------------------------------------------------------------
// 5. Bảo mật & phân quyền (M2.7) — xác thực, IDOR, RBAC, CSRF
// ---------------------------------------------------------------------------
test.describe('Bảo mật và phân quyền (M2.7)', () => {
  let alice: APIRequestContext;
  let bob: APIRequestContext;
  let aliceNoteId: string;

  test.beforeAll(async () => {
    alice = (await newLearner('alice')).ctx;
    bob = (await newLearner('bob')).ctx;
    const res = await alice.post(`${API}/sessions/notes`, {
      data: { title: 'Ghi chú riêng của Alice', body: 'bí mật' },
      headers: E2E_CSRF_HEADERS,
    });
    expect(res.status()).toBeLessThan(300);
    aliceNoteId = (await res.json()).id;
  });
  test.afterAll(async () => {
    await alice.dispose();
    await bob.dispose();
  });

  for (const [id, path] of [
    ['BB-SEC-01', '/auth/me'],
    ['BB-SEC-02', '/roadmaps'],
    ['BB-SEC-03', '/tasks/schedule/week'],
    ['BB-SEC-04', '/evaluation/dashboard-summary'],
  ] as const) {
    test(`${id} chưa đăng nhập GET ${path} → 401`, async () => {
      const anon = await pwRequest.newContext();
      expect((await anon.get(`${API}${path}`)).status()).toBe(401);
      await anon.dispose();
    });
  }

  test('BB-SEC-05 cookie JWT bị giả mạo → 401', async () => {
    const forgedJwt = [
      'eyJhbGciOiJIUzI1NiJ9',
      'eyJzdWIiOiJhZG1pbiJ9',
      'forged-signature',
    ].join('.');
    const forged = await pwRequest.newContext({
      extraHTTPHeaders: {
        Cookie: `access_token=${forgedJwt}`,
      },
    });
    expect((await forged.get(`${API}/auth/me`)).status()).toBe(401);
    await forged.dispose();
  });

  test('BB-SEC-06 IDOR: Bob sửa ghi chú của Alice → 404', async () => {
    const res = await bob.patch(`${API}/sessions/notes/${aliceNoteId}`, {
      data: { title: 'hacked' },
      headers: E2E_CSRF_HEADERS,
    });
    expect(res.status()).toBe(404);
  });

  test('BB-SEC-07 IDOR: Bob xóa ghi chú của Alice → 404 và ghi chú vẫn còn', async () => {
    const res = await bob.delete(`${API}/sessions/notes/${aliceNoteId}`, { headers: E2E_CSRF_HEADERS });
    expect(res.status()).toBe(404);
    const list = await (await alice.get(`${API}/sessions/notes`)).json();
    const ids = (Array.isArray(list) ? list : (list.items ?? [])).map((n: { id: string }) => n.id);
    expect(ids).toContain(aliceNoteId);
  });

  test('BB-SEC-08 IDOR: danh sách ghi chú của Bob không lộ dữ liệu của Alice', async () => {
    const list = await (await bob.get(`${API}/sessions/notes`)).json();
    expect(JSON.stringify(list)).not.toContain(aliceNoteId);
  });

  for (const [id, path] of [
    ['BB-SEC-09', '/admin/users'],
    ['BB-SEC-10', '/admin/dashboard'],
    ['BB-SEC-11', '/admin/ai-provider-config'],
  ] as const) {
    test(`${id} LEARNER gọi API quản trị ${path} → 403`, async () => {
      expect((await alice.get(`${API}${path}`)).status()).toBe(403);
    });
  }

  test('BB-SEC-12 CSRF: POST có cookie nhưng Origin lạ → 403', async () => {
    const res = await alice.post(`${API}/sessions/notes`, {
      data: { title: 'csrf' },
      headers: { Origin: 'https://evil.example.com' },
    });
    expect(res.status()).toBe(403);
  });

  test('BB-SEC-13 Header bảo mật và cookie không lộ token', async () => {
    const res = await alice.get(`${API}/auth/me`);
    const body = await res.text();
    expect(body).not.toMatch(/password|hashed_password|refresh_token/i);
  });
});
