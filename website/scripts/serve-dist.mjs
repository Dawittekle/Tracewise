#!/usr/bin/env node
/**
 * Minimal foreground static file + /api/signal-spins server for Playwright E2E checks against dist/.
 * Mirrors Vercel static hosting behavior (cleanUrls + 404.html + /api/* functions).
 */

import { existsSync, readFileSync, statSync } from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { GET as getSignalSpins, POST as postSignalSpins } from "../api/signal-spins.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.resolve(__dirname, "..", "dist");
const portIdx = process.argv.indexOf("--port");
const PORT = portIdx >= 0 ? Number(process.argv[portIdx + 1]) || 4399 : 4399;

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".woff2": "font/woff2",
  ".txt": "text/plain; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
};

function readNodeBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    req.on("error", reject);
  });
}

const server = http.createServer(async (req, res) => {
  const urlPath = (req.url || "/").split("?")[0];

  if (urlPath === "/api/signal-spins") {
    try {
      const origin = `http://127.0.0.1:${PORT}`;
      let webRes;
      if (req.method === "GET") {
        webRes = await getSignalSpins();
      } else if (req.method === "POST") {
        const body = await readNodeBody(req);
        const webReq = new Request(`${origin}${urlPath}`, {
          method: "POST",
          headers: { "Content-Type": req.headers["content-type"] || "application/json" },
          body,
        });
        webRes = await postSignalSpins(webReq);
      } else {
        res.writeHead(405, { "Content-Type": "application/json" }).end('{"error":"Method not allowed"}');
        return;
      }
      const text = await webRes.text();
      res.writeHead(webRes.status, Object.fromEntries(webRes.headers.entries())).end(text);
    } catch (err) {
      console.error("[serve-dist] API handler error:", err);
      res.writeHead(500, { "Content-Type": "application/json" }).end('{"error":"Internal error"}');
    }
    return;
  }

  let rel = decodeURIComponent(urlPath).replace(/^\/+/, "");
  if (!rel || rel.endsWith("/")) rel += "index.html";

  let filePath = path.resolve(DIST_DIR, rel);
  if (!filePath.startsWith(DIST_DIR)) {
    res.writeHead(403).end("Forbidden");
    return;
  }

  if (!existsSync(filePath) && !path.extname(filePath)) {
    const htmlCandidate = `${filePath}.html`;
    if (existsSync(htmlCandidate)) filePath = htmlCandidate;
  }

  if (existsSync(filePath) && statSync(filePath).isFile()) {
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
    res.end(readFileSync(filePath));
    return;
  }

  const notFoundPath = path.join(DIST_DIR, "404.html");
  res.writeHead(404, { "Content-Type": "text/html; charset=utf-8" });
  res.end(existsSync(notFoundPath) ? readFileSync(notFoundPath) : "Not found");
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`Serving website/dist on http://127.0.0.1:${PORT}`);
});
