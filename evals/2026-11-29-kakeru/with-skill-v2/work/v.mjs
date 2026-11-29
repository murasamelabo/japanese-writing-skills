import crypto from "node:crypto";
const TOLERANCE_SECONDS=300;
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


const body=Buffer.from('{"a":1}');const t=1795000000;
const v1=crypto.createHmac("sha256","whsec_x").update(`${t}.`).update(body).digest("hex");
console.log(verifySignature(body,`t=${t},v1=${v1}`,"whsec_x",t+10), verifySignature(body,`t=${t},v1=${v1}`,"whsec_x",t+400), verifySignature(body,`t=${t},v1=00`,"whsec_x",t));
