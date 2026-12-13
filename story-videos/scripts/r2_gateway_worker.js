// Upload gateway for the bobble-uploads R2 bucket.
// Deployed as a Cloudflare Worker with:
//   BUCKET              R2 binding to the bucket
//   UPLOAD_KEY_SHA256   secret: hex SHA-256 of the upload password (the password itself is never stored)
//
// Public (no password), so YouTube can fetch the video:
//   GET/HEAD /f/uploads/<key>          download (Range supported); only the uploads/ prefix
// Password (header x-upload-key):
//   GET  /list?prefix=uploads/
//   GET  /b/<key>                      download any allowed key (backups/ too)
//   PUT  /put?key=K                    single upload (< 100 MB request body)
//   POST /mpu/create?key=K&type=video/mp4
//   PUT  /mpu/part?key=K&uploadId=U&part=N    (all parts the same size except the last)
//   POST /mpu/complete?key=K&uploadId=U        body: [{partNumber, etag}, ...]
//   POST /mpu/abort?key=K&uploadId=U
//   DELETE /delete?key=K
// Keys must start with uploads/ (auto-deleted after 1 day by a bucket lifecycle rule) or backups/ (kept).

const ALLOWED = ["uploads/", "backups/"];
const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((x) => x.toString(16).padStart(2, "0")).join("");
const json = (o, status = 200) =>
  new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
const okKey = (k) => !!k && ALLOWED.some((p) => k.startsWith(p)) && !k.includes("..") && k.length < 512;

async function authed(req, env) {
  const k = req.headers.get("x-upload-key") || "";
  if (!k || !env.UPLOAD_KEY_SHA256) return false;
  const a = enc.encode(hex(await crypto.subtle.digest("SHA-256", enc.encode(k))));
  const b = enc.encode(String(env.UPLOAD_KEY_SHA256).toLowerCase());
  return a.byteLength === b.byteLength && crypto.subtle.timingSafeEqual(a, b);
}

async function serve(req, env, key) {
  const head = await env.BUCKET.head(key);
  if (!head) return new Response("Not found", { status: 404 });
  const h = new Headers();
  head.writeHttpMetadata(h);
  h.set("etag", head.httpEtag);
  h.set("accept-ranges", "bytes");
  h.set("cache-control", "no-store");
  const size = head.size;
  const m = /^bytes=(\d*)-(\d*)$/.exec(req.headers.get("range") || "");
  let offset = 0, length = size, status = 200;
  if (m && (m[1] !== "" || m[2] !== "")) {
    if (m[1] === "") { length = Math.min(Number(m[2]), size); offset = size - length; }
    else { offset = Number(m[1]); const end = m[2] === "" ? size - 1 : Math.min(Number(m[2]), size - 1); length = end - offset + 1; }
    if (offset >= size || length <= 0) {
      return new Response(null, { status: 416, headers: { "content-range": `bytes */${size}` } });
    }
    status = 206;
    h.set("content-range", `bytes ${offset}-${offset + length - 1}/${size}`);
  }
  h.set("content-length", String(length));
  if (req.method === "HEAD") return new Response(null, { status, headers: h });
  const obj = await env.BUCKET.get(key, status === 206 ? { range: { offset, length } } : undefined);
  if (!obj) return new Response("Not found", { status: 404 });
  return new Response(obj.body, { status, headers: h });
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const p = url.pathname;
    const read = req.method === "GET" || req.method === "HEAD";

    if (read && p.startsWith("/f/")) {
      const key = decodeURIComponent(p.slice(3));
      if (!key.startsWith("uploads/") || !okKey(key)) return new Response("Not found", { status: 404 });
      return serve(req, env, key);
    }
    if (!(await authed(req, env))) return new Response("Unauthorized", { status: 401 });

    if (read && p === "/list") {
      const r = await env.BUCKET.list({ prefix: url.searchParams.get("prefix") || "", limit: 1000 });
      return json(r.objects.map((o) => ({ key: o.key, size: o.size, uploaded: o.uploaded })));
    }
    if (read && p.startsWith("/b/")) {
      const key = decodeURIComponent(p.slice(3));
      if (!okKey(key)) return new Response("Not found", { status: 404 });
      return serve(req, env, key);
    }

    const key = url.searchParams.get("key");
    if (!okKey(key)) return json({ error: "key must start with uploads/ or backups/" }, 400);
    const uploadId = url.searchParams.get("uploadId");

    if (req.method === "PUT" && p === "/put") {
      const o = await env.BUCKET.put(key, req.body, {
        httpMetadata: { contentType: req.headers.get("content-type") || "application/octet-stream" },
      });
      return json({ key: o.key, size: o.size, etag: o.etag });
    }
    if (req.method === "POST" && p === "/mpu/create") {
      const m = await env.BUCKET.createMultipartUpload(key, {
        httpMetadata: { contentType: url.searchParams.get("type") || "application/octet-stream" },
      });
      return json({ key: m.key, uploadId: m.uploadId });
    }
    if (req.method === "PUT" && p === "/mpu/part") {
      const n = Number(url.searchParams.get("part"));
      if (!uploadId || !(n >= 1 && n <= 10000)) return json({ error: "uploadId and part 1..10000 needed" }, 400);
      const part = await env.BUCKET.resumeMultipartUpload(key, uploadId).uploadPart(n, req.body);
      return json(part);
    }
    if (req.method === "POST" && p === "/mpu/complete") {
      if (!uploadId) return json({ error: "uploadId needed" }, 400);
      const o = await env.BUCKET.resumeMultipartUpload(key, uploadId).complete(await req.json());
      return json({ key: o.key, size: o.size, etag: o.httpEtag });
    }
    if (req.method === "POST" && p === "/mpu/abort") {
      if (!uploadId) return json({ error: "uploadId needed" }, 400);
      await env.BUCKET.resumeMultipartUpload(key, uploadId).abort();
      return json({ aborted: key });
    }
    if (req.method === "DELETE" && p === "/delete") {
      await env.BUCKET.delete(key);
      return json({ deleted: key });
    }
    return new Response("Not found", { status: 404 });
  },
};
