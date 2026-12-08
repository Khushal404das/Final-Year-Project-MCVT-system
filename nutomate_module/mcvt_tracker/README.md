# MCVT Vehicle Tracking (`mcvt_tracker`)

A NUtomate module that links the **MCVT multi-camera vehicle tracking** system (FYP) to the
university CCTV cameras that are already published by the NUtomate MediaMTX gateway
(`mediamtx_nuces_cctv`, managed by the **CCTV Manager** module).

Nothing on the university side is changed: MCVT reads the same HLS streams the CCTV Manager
viewer uses, with the same short-lived `cctv_token`, and this module only shows MCVT results.

## What the module does

| Tab | Purpose |
|---|---|
| **Live Tracking** | Status of each camera MCVT analyses, and the vehicles in view now (photo, colour, type, cameras). Button to open the full MCVT dashboard (live video, camera switching, journey video). |
| **Vehicle Log** | Vehicles seen in the last 15 min to 24 h. Click a vehicle to see its journey: which cameras, when, how long, gap between cameras. |
| **Camera Settings** | MCVT address and partner key; the list of university cameras MCVT tracks (route order, overlap group). *Import from CCTV Manager* fills it from the Camera Directory. Generates the camera section of the MCVT engine configuration. |

## Parts

```
University CCTV  -->  MediaMTX (mediamtx_nuces_cctv)  --HLS + cctv_token-->  MCVT container (mcvt_live)
                                                                               |  engine: YOLOv8 + ByteTrack + ReID
                                                                               |  web:    dashboard + api/partner.php
NUtomate  --  module mcvt_tracker  <--- browser fetch (Bearer partner key) ----+
```

* `mcvt/Dockerfile`, `mcvt/docker-compose.yml`, `mcvt/docker/entrypoint.sh` - the MCVT container.
* `mcvt/engine/mcvt/gateway.py` - signs gateway paths the same way NUtomate does.
* `mcvt/web/public/api/partner.php` - read-only API this module reads.
* `nutomate_module/mcvt_tracker/` - this module.

## Files of the module

| File | Permission | Role |
|---|---|---|
| `manifest.json` | - | key, menu (group IT), permission `mcvt_tracker` |
| `mcvt_tracker.sql` | - | tables `nu_mcvt_tracker_settings`, `nu_mcvt_tracker_cameras` + seed (Gate C2, Gate C3) |
| `mcvt_tracker_uninstall.sql` | - | drops both tables |
| `view_mcvt_tracker.php` | read | the three tabs |
| `edit_mcvt_tracker.php` | write | saves connection settings and the camera list (POST, `no_layout=1`) |
| `api_mcvt_tracker.php` | read | `action=config` (JSON), `action=engine_yaml` (camera section for MCVT) |

## Install

### 1. Run MCVT (Docker)

On the machine that will run the AI (the operator PC or a server):

```
cd mcvt
copy .env.example .env      # then fill in the values below
docker compose up -d --build
```

`.env` (never commit it):

| Variable | Value |
|---|---|
| `MCVT_GATEWAY_SECRET` | `gateway_auth_secret` of CCTV Manager (signs `cctv_token`) |
| `MCVT_PARTNER_KEY` | any random 24-128 letters/digits; also entered in this module |
| `MCVT_ADMIN_USER`, `MCVT_ADMIN_PASSWORD` | dashboard login created at first start |

The ReID weights `engine/models/mcvt_reid_e2e.pth` are mounted read-only from the host.
Dashboard: `http://<host>:8081`, WebSocket `:8090`.

### 2. Install the module

Zip the folder `mcvt_tracker` and upload it in NUtomate's module installer. Give the
permission **View & Manage MCVT Vehicle Tracking** (read for viewers, write for admins).

### 3. Connect

*Camera Settings* tab:

1. MCVT dashboard address, for example `http://127.0.0.1:8081` (the address as seen from the
   operator's browser), and the partner key from `.env`. Save connection.
2. *Import from CCTV Manager*, set route order and overlap groups, Save cameras.
3. Copy the generated camera section into `mcvt/config.live.yaml`, rebuild/restart the container.

## Limits

* MCVT runs on CPU here: about 1 analysed frame every few seconds per camera. A GPU host is
  needed for every-frame analysis of many cameras.
* Live streams are analysed, not recorded, so there is no journey video replay for live
  cameras (the journey list and photos are kept).
* Anyone with read permission can see the partner key in the page source (it is only a
  read-only key; see `implementation-notes.md`).
