#!/usr/bin/env python3
"""Client for the bobble-uploads R2 gateway Worker (scripts/r2_gateway_worker.js).

Env:
  R2_GATEWAY_URL       e.g. https://bobble-uploads-gateway.<subdomain>.workers.dev
  R2_GATEWAY_KEY_FILE  file holding the upload password (never print it, never commit it)

Usage:
  python3 -I r2_gateway.py put <file> <key>        # key starts with uploads/ (auto-deleted after 1 day) or backups/
  python3 -I r2_gateway.py list [prefix]
  python3 -I r2_gateway.py delete <key>
put prints JSON with the public link for uploads/ keys (that is the URL to give upload_video).
"""
import json, os, sys, time, urllib.parse
import requests

PART = 50 * 1024 * 1024  # Worker request bodies are capped at 100 MB; R2 parts must be equal except the last


def cfg():
    base = os.environ["R2_GATEWAY_URL"].rstrip("/")
    with open(os.environ["R2_GATEWAY_KEY_FILE"]) as f:
        key = f.read().strip()
    return base, {"x-upload-key": key}


def call(method, url, headers, retries=4, **kw):
    for i in range(retries + 1):
        try:
            r = requests.request(method, url, headers=headers, timeout=600, **kw)
            if r.status_code < 500:
                if r.status_code >= 400:
                    sys.exit(f"{method} {url.split('?')[0]} -> {r.status_code}: {r.text[:300]}")
                return r
        except requests.RequestException as e:
            if i == retries:
                raise
            print(f"  retry {i + 1}: {e}", file=sys.stderr)
        time.sleep(2 ** i)
    sys.exit(f"{method} {url.split('?')[0]} failed after retries")


def put(path, key):
    base, h = cfg()
    size = os.path.getsize(path)
    ctype = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png", ".srt": "text/plain",
             ".gz": "application/gzip", ".json": "application/json", ".md": "text/markdown"}.get(
        os.path.splitext(path)[1].lower(), "application/octet-stream")
    q = lambda **p: urllib.parse.urlencode({"key": key, **p})
    if size <= PART:
        with open(path, "rb") as f:
            res = call("PUT", f"{base}/put?{q()}", {**h, "content-type": ctype}, data=f.read()).json()
    else:
        up = call("POST", f"{base}/mpu/create?{q(type=ctype)}", h).json()
        uid, parts = up["uploadId"], []
        try:
            with open(path, "rb") as f:
                n = 0
                while chunk := f.read(PART):
                    n += 1
                    parts.append(call("PUT", f"{base}/mpu/part?{q(uploadId=uid, part=n)}", h, data=chunk).json())
                    print(f"  part {n}/{-(-size // PART)} ok", file=sys.stderr)
            res = call("POST", f"{base}/mpu/complete?{q(uploadId=uid)}", {**h, "content-type": "application/json"},
                       data=json.dumps(parts)).json()
        except BaseException:
            requests.post(f"{base}/mpu/abort?{q(uploadId=uid)}", headers=h, timeout=60)
            raise
    if res.get("size") != size:
        sys.exit(f"size mismatch: local {size}, stored {res.get('size')}")
    if key.startswith("uploads/"):
        res["public_url"] = f"{base}/f/{urllib.parse.quote(key)}"
    print(json.dumps(res, indent=1))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "put" and len(sys.argv) == 4:
        put(sys.argv[2], sys.argv[3])
    elif cmd == "list":
        base, h = cfg()
        prefix = sys.argv[2] if len(sys.argv) > 2 else ""
        print(json.dumps(call("GET", f"{base}/list?{urllib.parse.urlencode({'prefix': prefix})}", h).json(), indent=1))
    elif cmd == "delete" and len(sys.argv) == 3:
        base, h = cfg()
        print(call("DELETE", f"{base}/delete?{urllib.parse.urlencode({'key': sys.argv[2]})}", h).text)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
