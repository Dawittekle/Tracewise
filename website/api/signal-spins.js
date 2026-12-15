/**
 * Vercel Function: /api/signal-spins
 * Persists the footer Signal Star rotation count in Upstash Redis (via Vercel Marketplace)
 * so counts are real and shared globally across all visitors and sessions.
 *
 * When Upstash Redis environment variables are not provisioned yet, returns
 * { spins: null, persistent: false } so the client gracefully keeps local session counts
 * without throwing errors.
 */

const REDIS_KEY = "tracewise:signal_spins";
const MAX_DELTA_PER_POST = 30;
const MAX_BODY_BYTES = 256;

const NO_STORE_HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "Cache-Control": "no-store, max-age=0",
};

// Local-only test store enabled explicitly by Playwright/preview server via env flag.
let devMemoryTotal = 0;

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: NO_STORE_HEADERS,
  });
}

function getUpstashConfig() {
  const url = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL || "";
  const token = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN || "";
  if (!url || !token) return null;
  return { url: url.replace(/\/+$/, ""), token };
}

async function runUpstashCommand(config, command) {
  const res = await fetch(config.url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${config.token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(command),
  });

  if (!res.ok) {
    throw new Error(`Upstash REST returned HTTP ${res.status}`);
  }

  const data = await res.json();
  if (data.error) {
    throw new Error(`Upstash REST error: ${data.error}`);
  }
  return data.result;
}

export async function GET() {
  const config = getUpstashConfig();
  if (!config) {
    if (process.env.TRACEWISE_DEV_MEMORY_STORE === "1") {
      return jsonResponse({ spins: devMemoryTotal, persistent: true });
    }
    return jsonResponse({ spins: null, persistent: false });
  }

  try {
    const raw = await runUpstashCommand(config, ["GET", REDIS_KEY]);
    const spins = raw === null || raw === undefined ? 0 : Math.max(0, Number.parseInt(String(raw), 10) || 0);
    return jsonResponse({ spins, persistent: true });
  } catch (err) {
    console.error("[signal-spins] GET failed:", err);
    return jsonResponse({ error: "Storage unavailable", persistent: false }, 502);
  }
}

export async function POST(request) {
  let rawText = "";
  try {
    rawText = await request.text();
  } catch (err) {
    console.error("[signal-spins] Failed reading body:", err);
    return jsonResponse({ error: "Invalid request body" }, 400);
  }

  if (rawText.length > MAX_BODY_BYTES) {
    return jsonResponse({ error: "Payload too large" }, 413);
  }

  let parsed;
  try {
    parsed = JSON.parse(rawText || "{}");
  } catch {
    return jsonResponse({ error: "Malformed JSON" }, 400);
  }

  const delta = Number(parsed?.spins);
  if (!Number.isInteger(delta) || delta < 1 || delta > MAX_DELTA_PER_POST) {
    return jsonResponse(
      { error: `spins must be an integer between 1 and ${MAX_DELTA_PER_POST}` },
      400
    );
  }

  const config = getUpstashConfig();
  if (!config) {
    if (process.env.TRACEWISE_DEV_MEMORY_STORE === "1") {
      devMemoryTotal += delta;
      return jsonResponse({ spins: devMemoryTotal, persistent: true });
    }
    return jsonResponse({ spins: null, persistent: false });
  }

  try {
    const raw = await runUpstashCommand(config, ["INCRBY", REDIS_KEY, delta]);
    const spins = Math.max(0, Number.parseInt(String(raw), 10) || 0);
    return jsonResponse({ spins, persistent: true });
  } catch (err) {
    console.error("[signal-spins] POST failed:", err);
    return jsonResponse({ error: "Storage unavailable", persistent: false }, 502);
  }
}
