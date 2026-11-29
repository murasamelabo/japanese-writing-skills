import express from "express";
import crypto from "node:crypto";

const app = express();
const SECRET = process.env.KAKERU_WEBHOOK_SECRET; // whsec_ で始まる値
const TOLERANCE_SECONDS = 5 * 60;

export function verifySignature(rawBody, header, secret, nowSeconds) {
  const parts = Object.fromEntries(
    String(header ?? "").split(",").map((part) => part.trim().split("=")),
  );
  const t = Number(parts.t);
  if (!Number.isFinite(t) || !parts.v1) return false;
  if (Math.abs(nowSeconds - t) > TOLERANCE_SECONDS) return false;

  const expected = crypto
    .createHmac("sha256", secret)
    .update(`${t}.`)
    .update(rawBody)
    .digest("hex");

  const a = Buffer.from(expected);
  const b = Buffer.from(parts.v1);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

app.post("/webhooks/kakeru", express.raw({ type: "application/json" }), (req, res) => {
  const ok = verifySignature(
    req.body, // Buffer（生のリクエストボディ）
    req.get("Kakeru-Signature"),
    SECRET,
    Math.floor(Date.now() / 1000),
  );
  if (!ok) return res.sendStatus(400);

  const event = JSON.parse(req.body.toString("utf8"));
  // 処理は後ろのキューに任せ、先に 2xx を返す（6.5 節）
  enqueue(event);
  res.sendStatus(200);
});
