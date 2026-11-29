// Node.js 18 以上。fetch は標準で使える。
const BASE = "https://sandbox.api.kakeru.example/v2";
const RETRYABLE = new Set([429, 500, 503]);
const MAX_RETRIES = 5;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function kakeruRequest(method, path, { body, idempotencyKey } = {}) {
  const headers = { Authorization: `Bearer ${process.env.KAKERU_API_KEY}` };
  if (body) headers["Content-Type"] = "application/json";
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;

  for (let attempt = 0; ; attempt++) {
    let res;
    try {
      res = await fetch(`${BASE}${path}`, {
        method,
        headers,
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (networkError) {
      if (attempt >= MAX_RETRIES) throw networkError;
      await sleep(backoffMs(attempt));
      continue;
    }

    if (res.ok) return res.json();

    const payload = await res.json().catch(() => ({}));
    const error = payload.error ?? {};

    if (!RETRYABLE.has(res.status) || attempt >= MAX_RETRIES) {
      const err = new Error(`${res.status} ${error.code ?? "unknown"}`);
      err.status = res.status;
      err.code = error.code;
      err.requestId = error.request_id;
      throw err;
    }

    const retryAfter = Number(res.headers.get("Retry-After"));
    await sleep(retryAfter > 0 ? retryAfter * 1000 : backoffMs(attempt));
  }
}

// 1 秒、2 秒、4 秒…に、最大 1 秒のばらつきを足す。
function backoffMs(attempt) {
  return 1000 * 2 ** attempt + Math.random() * 1000;
}
