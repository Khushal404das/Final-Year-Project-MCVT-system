# Implementation notes - `mcvt_tracker`

## 1. Constraints found during implementation (not documented anywhere)

| # | Constraint | How it was found | Consequence |
|---|---|---|---|
| C1 | The MediaMTX gateway publishes **only HLS** to the outside (`https://pwr.nu.edu.pk/cctv-hls/<path>/index.m3u8`). Port 8554 (RTSP) is not reachable from outside the server. | Requests from the laptop; container port list `8554/tcp, 0.0.0.0:8089->8888`. | MCVT reads HLS through FFmpeg/OpenCV. HLS adds 2-6 s delay; acceptable for tracking. |
| C2 | Every HLS request needs `?cctv_token=`; without it MediaMTX answers `401 Basic realm="mediamtx"` and calls NUtomate `mediamtx_auth`. | `curl` without token. | MCVT must make its own tokens. |
| C3 | Token format (read from the tokens CCTV Manager issues, checked by recomputing the HMAC in the browser): `<unix expiry>.<16 hex nonce>.<hex HMAC-SHA256(secret, "<path>\|<expiry>\|<nonce>")>`, TTL 900 s. | `list_feeds` returns `gateway_token` + `gateway_token_ttl`; HMAC recomputed for both feeds and matched. | `engine/mcvt/gateway.py` copies this exactly. Secret is UTF-8 text, separator is `\|`. |
| C4 | The token is checked when a segment/playlist is requested, so a long open stream fails after the TTL. | Stream stopped after ~15 min in the first test. | The camera reader reopens the stream with a fresh token every 780 s (`reopen_seconds`), without marking the camera offline. |
| C5 | The OpenCV FFmpeg wheel has its own OpenSSL with `OPENSSLDIR=/ffmpeg_build`; in a slim Docker image it finds no CA certificates (`certificate verify failed`). `SSL_CERT_FILE` is ignored. | Container log: `[tls] certificate verify failed`. | Dockerfile links `/ffmpeg_build/cert.pem` and `/ffmpeg_build/certs` to the system CA store. TLS verification stays on. |
| C6 | The MCVT login cookie is `SameSite=Strict`, so the dashboard cannot work inside an iframe on `pwr.nu.edu.pk`. | Iframe showed the login page in a loop. | Module shows data through a read-only API and opens the full dashboard in a new tab. |
| C7 | MCVT may run on a PC the NUtomate server cannot reach, but the operator's browser can. A public HTTPS page calling `http://127.0.0.1` / a LAN address triggers Chrome's Private Network Access preflight. | Design of the deployment ("run locally on this machine"). | API calls are made **from the browser**; `partner.php` answers CORS for `https://pwr.nu.edu.pk` and sends `Access-Control-Allow-Private-Network: true`. |
| C8 | Module rules: PHP file prefixes define the permission, `NUTOMATE_MODULE_EXEC` guard, `no_layout=1` for POST/API, no `exec/eval/ini_set`, no `../`, no `text-muted` on div/span/p. | hello_world README. | All files follow them; no shell calls, MCVT is reached over HTTP only. |
| C9 | CCTV Manager feed list is reachable only with the user's NUtomate session (`api_cctv_manager&action=list_feeds`). | Module API. | *Import from CCTV Manager* runs in the browser with `credentials: same-origin`; no cross-module PHP include. |

## 2. Trade-offs

| Decision | Chosen | Rejected | Reason |
|---|---|---|---|
| Where tokens are made | MCVT signs its own tokens with the gateway secret (env var) | Ask NUtomate for a token each time | No change to NUtomate needed ("don't change anything"); the secret already exists. Cost: secret must be kept on the MCVT host (`.env`, git-ignored, `.dockerignore`). |
| Who calls MCVT | Operator's browser (fetch + Bearer key) | NUtomate PHP server (curl) | Works when MCVT is on a laptop/LAN; no outbound access from the university server needed. Cost: the read-only key is visible to read users. |
| Partner key exposure | Accepted: key is read-only, gives vehicle list/photos only, can be rotated in `.env` + settings | Per-user signed tokens | Simpler; data shown is the same data the module shows anyway. |
| Dashboard in module | Summary + "open dashboard" button | Iframe | C6. |
| Camera list storage | Module tables + generated YAML for MCVT | MCVT reads NUtomate DB | Keeps the systems loosely coupled; MCVT still runs alone with its YAML. |
| Saving cameras | Delete all + insert in one transaction | Row-level diff | List is short (< 50 rows); simplest correct approach. |
| Live recording | Not recorded | Record HLS to disk | Disk and CPU cost on a CPU-only machine; privacy. |

## 3. Refactoring choices in MCVT

* `CameraSpec.source` accepts `gateway:<path>`; `config.py` creates it from `gateway_path:` and
  attaches the `cameras.gateway` block to `spec.extra`. All other sources (files, RTSP) unchanged.
* `Camera._resolve()` is the single place where a source becomes an openable URL; `probe()` and
  `read_source()` both use it, so the token logic lives in one function.
* Token-expiry reopen uses the existing restart loop with a new reason `"token"` instead of a
  second thread.
* `gateway.redact()` removes the token from every log line.
* `partner.php` is separate from the dashboard API: it has no session, its own auth (Bearer,
  `hash_equals`), read-only queries, and the thumbnail path is resolved with `realpath` inside
  `storage/thumbs`.

## 4. Data structures

### Module tables

```sql
nu_mcvt_tracker_settings (setting_key VARCHAR(64) PK, setting_value TEXT, updated_at)
    -- mcvt_url, partner_key, vehicle_window_minutes
nu_mcvt_tracker_cameras  (id PK, camera_code UNIQUE, camera_name, gateway_path,
                          route_order INT, overlap_group VARCHAR(64), is_tracked TINYINT, updated_at)
```

### MCVT engine camera config (generated by `api_mcvt_tracker&action=engine_yaml`)

```yaml
cameras:
  gateway: {hls_base: https://pwr.nu.edu.pk/cctv-hls, token_ttl_seconds: 900, reopen_seconds: 780}
  sources:
    - {id: C2, name: "Gate C2", gateway_path: nvr_ch3}
    - {id: C3, name: "Gate C3", gateway_path: nvr_ch2}
reid:
  overlapping_cameras: [[C2, C3]]   # same overlap_group
  route: [C2, C3]                    # route_order
```

### Partner API (`mcvt/web/public/api/partner.php`, Bearer key)

| Action | Returns |
|---|---|
| `status` | `{server_time, cameras:[{id,name,status,width,height,fps}]}` |
| `vehicles&minutes=N` | `{items:[{gid,color,vclass,cameras[],first_seen,last_seen}]}` (moving, not merged) |
| `vehicle&gid=` | `{vehicle, journey:[{camera_id,camera_name,start_ts,end_ts,frames,visibility}]}` (follows merges) |
| `thumb&gid=` | JPEG |

### Token

`expiry.nonce.hmac` - see C3.
