# Design notes - `mcvt_tracker`

## 1. Use-case specification

**Actors:** Security Operator (read permission), IT Admin (write permission), MCVT Engine (system),
NUtomate CCTV Gateway (system).

| ID | Use case | Actor | Pre-condition | Main flow | Post-condition / alternatives |
|---|---|---|---|---|---|
| UC1 | View live tracking | Operator | MCVT running, partner key set | Open module; page polls `status` + `vehicles` every 3 s; shows cameras and vehicles in view | MCVT unreachable -> red message "Cannot reach MCVT"; wrong key -> "MCVT refused the partner key" |
| UC2 | Open full dashboard | Operator | as UC1 | Click *Open live tracking dashboard*; MCVT opens in new tab, user logs in | - |
| UC3 | Browse vehicle log | Operator | as UC1 | Vehicle Log tab, choose window | Empty window -> "No vehicles in this window" |
| UC4 | View a vehicle's journey | Operator | UC3 | Click a row; `vehicle&gid=` -> list of camera visits with times and gaps | Merged vehicle -> journey of the final vehicle |
| UC5 | Configure connection | Admin | write permission | Enter MCVT URL, partner key, window; Save | Invalid -> `invalid_settings` message, nothing saved |
| UC6 | Import cameras from CCTV Manager | Admin | CCTV Manager read permission | Click Import; Gateway HLS feeds not yet listed are added as rows | No new feeds -> message; no permission -> message |
| UC7 | Save tracked cameras | Admin | write permission | Edit route order / overlap groups / tracked; Save | Invalid code/path -> `invalid_cameras`, nothing saved (transaction) |
| UC8 | Apply cameras to MCVT | Admin | UC7 | Copy/download generated YAML into `config.live.yaml`, restart container | - |
| UC9 | Read camera stream | MCVT Engine | gateway secret in `.env` | Sign path -> open HLS -> reopen before token expiry | Gateway down -> camera offline, retried |

```mermaid
flowchart LR
    Op([Security Operator]) --- UC1[View live tracking]
    Op --- UC2[Open full dashboard]
    Op --- UC3[Browse vehicle log]
    UC3 -. include .-> UC4[View vehicle journey]
    Ad([IT Admin]) --- UC5[Configure connection]
    Ad --- UC6[Import cameras from CCTV Manager]
    Ad --- UC7[Save tracked cameras]
    Ad --- UC8[Apply cameras to MCVT]
    Ad -. inherits .-> Op
    En([MCVT Engine]) --- UC9[Read camera stream]
    UC9 --- Gw([CCTV Gateway])
```

## 2. Sequence - live tracking and camera reading

```mermaid
sequenceDiagram
    participant E as MCVT Engine
    participant G as MediaMTX gateway
    participant A as NUtomate mediamtx_auth
    participant DB as MCVT SQLite
    participant B as Operator browser
    participant N as NUtomate (module)
    participant P as MCVT partner.php

    E->>E: token = HMAC(secret, path|expiry|nonce)
    E->>G: GET /cctv-hls/nvr_ch3/index.m3u8?cctv_token=...
    G->>A: auth(path, token)
    A-->>G: 200 OK
    G-->>E: HLS playlist + segments
    loop every analysed frame
        E->>E: YOLOv8 + ByteTrack + ReID
        E->>DB: vehicles, sightings, thumbs
    end
    Note over E: after 780 s reopen with new token

    B->>N: module.php?m=mcvt_tracker&page=view_mcvt_tracker
    N-->>B: page + MCVT URL + partner key (read permission checked)
    loop every 3 s
        B->>P: OPTIONS (CORS + Private Network preflight)
        P-->>B: 204 allow origin pwr.nu.edu.pk
        B->>P: GET status / vehicles (Bearer key)
        P->>DB: read-only queries
        P-->>B: JSON
    end
    B->>P: GET thumb&gid=VH-024
    P-->>B: JPEG
```

## 3. Swimlane - adding a university camera to tracking

```mermaid
flowchart TB
    subgraph Admin[IT Admin]
        a1[Open Camera Settings] --> a2[Click Import from CCTV Manager]
        a5[Set route order and overlap group] --> a6[Save cameras]
        a9[Copy generated YAML into config.live.yaml] --> a10[docker compose up -d --build]
    end
    subgraph Module[mcvt_tracker module]
        m1[Read CCTV Manager list_feeds in browser] --> m2[Add rows for new GATEWAY_HLS feeds]
        m3[edit_mcvt_tracker: validate, transaction] --> m4[Redirect with result]
        m4 --> m5[api engine_yaml generates camera section]
    end
    subgraph CCTV[CCTV Manager]
        c1[Camera directory with gateway_stream_path]
    end
    subgraph MCVT[MCVT container]
        e1[Load cameras] --> e2[Sign token, open HLS] --> e3[Track vehicles]
    end
    a2 --> m1
    m1 --> c1
    c1 --> m2 --> a5
    a6 --> m3
    m5 --> a9
    a10 --> e1
```

## 4. Class diagram

```mermaid
classDiagram
    class CameraSpec {
        +id: str
        +name: str
        +source: str  "gateway:nvr_ch3"
        +is_file: bool
        +extra: dict  "gateway: hls_base, ttl, reopen"
    }
    class Camera {
        -spec: CameraSpec
        -_reopen_after: float
        -_restart_reason: str
        +probe() dict
        +read_source() str
        -_resolve(src) str
        -_read_loop()
        -_run()
    }
    class gateway {
        <<module>>
        +PREFIX = "gateway:"
        +is_gateway(source) bool
        +make_token(path, secret, ttl, now) str
        +signed_url(source, hls_base, ttl, playlist) str
        +redact(url) str
    }
    class Config {
        +cameras() list~CameraSpec~
        +get(key)
    }
    class PartnerApi {
        <<partner.php>>
        +status()
        +vehicles(minutes)
        +vehicle(gid)
        +thumb(gid)
    }
    class TrackerSettings {
        <<nu_mcvt_tracker_settings>>
        +setting_key
        +setting_value
    }
    class TrackerCamera {
        <<nu_mcvt_tracker_cameras>>
        +camera_code
        +camera_name
        +gateway_path
        +route_order
        +overlap_group
        +is_tracked
    }
    Config --> CameraSpec : creates
    Camera --> CameraSpec
    Camera ..> gateway : signs URL
    TrackerCamera ..> CameraSpec : engine_yaml -> config
    PartnerApi ..> TrackerSettings : key checked against MCVT_PARTNER_KEY
```

## 5. Data-flow diagram (level 1)

```mermaid
flowchart LR
    CAM[(University IP cameras / NVR)] -->|RTSP| MTX[MediaMTX gateway]
    SEC[/.env: gateway secret/] --> P1
    MTX -->|HLS + token| P1((1 Read and sign streams))
    P1 -->|frames| P2((2 Detect, track, re-identify))
    P2 -->|vehicles, sightings, thumbs| D1[(MCVT SQLite + storage)]
    D1 --> P3((3 Partner API))
    P3 -->|JSON, JPEG| P4((4 Module pages))
    D2[(nu_mcvt_tracker_settings / cameras)] --> P4
    CCTV[(CCTV Manager feeds)] -->|import| P5((5 Camera settings))
    P5 --> D2
    D2 -->|engine_yaml| P1
    P4 --> USR([Operator / Admin])
    USR --> P5
```

## 6. Architecture

```mermaid
flowchart TB
    subgraph Uni[University server pwr.nu.edu.pk - unchanged]
        NVR[NVR / IP cameras] --> MTX[mediamtx_nuces_cctv :8554 / :8089 HLS]
        NGINX[HTTPS /cctv-hls proxy] --> MTX
        MTX -->|auth hook| AUTH[NUtomate cctv_manager mediamtx_auth]
        NUT[NUtomate PHP + MySQL]
        NUT --- MOD[module mcvt_tracker]
        NUT --- CM[module cctv_manager]
    end
    subgraph Host[MCVT host - Docker, CPU]
        subgraph C[container mcvt_live]
            ENG[Python engine: YOLOv8, ByteTrack, ReID]
            HUB[WebSocket hub :8090]
            WEB[PHP web :8081 dashboard + api/partner.php]
            ENG --> HUB
            ENG --> DB[(SQLite, thumbs - volume mcvt_storage)]
            WEB --> DB
        end
        MODELS[(engine/models read-only)] --> ENG
    end
    ENG -->|HTTPS HLS + cctv_token| NGINX
    BR[Operator browser] -->|HTTPS| NUT
    BR -->|fetch Bearer key, CORS + PNA| WEB
    BR -->|dashboard tab| WEB
    BR <-->|live updates| HUB
```
