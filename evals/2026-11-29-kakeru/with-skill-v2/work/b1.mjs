import { randomUUID } from "node:crypto";

// 再送のたびに新しいキーを作らないよう、リクエストの前に 1 回だけ作る。
const idempotencyKey = randomUUID();

const reservation = await kakeruRequest("POST", "/reservations", {
  idempotencyKey,
  body: {
    space_id: "spc_example01",
    slot_ids: ["slt_example01", "slt_example02"],
    customer: { name: "サンプル株式会社 予約担当", email: "reserve@example.com" },
    attendees: 4,
  },
});
