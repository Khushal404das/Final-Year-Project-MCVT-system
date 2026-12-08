<?php
/*
 * MCVT Vehicle Tracking - main page
 *
 *   Live Tracking   cameras of the MCVT engine and the vehicles in view right now
 *   Vehicle Log     vehicles seen in the chosen window, and each vehicle's journey across cameras
 *   Camera Settings MCVT address / partner key, and the university cameras MCVT tracks (route)
 *
 * Vehicle data comes from the MCVT dashboard's read-only partner API (api/partner.php), called
 * from the operator's browser with the partner key: MCVT may run on a machine the NUtomate
 * server cannot reach (for example the operator's own PC), but the browser can.
 */
if (!defined('NUTOMATE_MODULE_EXEC')) {
    die("Direct access not permitted.");
}

$breadcrumb = [
    'title' => 'MCVT Vehicle Tracking',
    'breads' => ['IT', 'CCTV'],
    'buttons' => [
        ['module.php?m=cctv_manager&page=view_cctv_manager', 'CCTV Manager', 'fa fa-video-camera', 'btn-secondary'],
    ],
];

$settings = [];
$res = mysqli_query($connection, "SELECT setting_key, setting_value FROM nu_mcvt_tracker_settings");
while ($res && ($r = mysqli_fetch_assoc($res))) {
    $settings[$r['setting_key']] = (string) $r['setting_value'];
}
$mcvtUrl = $settings['mcvt_url'] ?? 'http://127.0.0.1:8081';
$partnerKey = $settings['partner_key'] ?? '';
$window = (int) ($settings['vehicle_window_minutes'] ?? 60);

$cameras = [];
$res = mysqli_query($connection, "SELECT camera_code, camera_name, gateway_path, route_order, overlap_group, is_tracked
                                  FROM nu_mcvt_tracker_cameras ORDER BY route_order, camera_code");
while ($res && ($r = mysqli_fetch_assoc($res))) {
    $cameras[] = $r;
}

$canWrite = !empty($verif['write']);
$tab = isset($_GET['tab']) && in_array($_GET['tab'], ['live', 'log', 'settings'], true) ? $_GET['tab'] : 'live';
$result = isset($_GET['result']) ? (string) $_GET['result'] : '';
$messages = [
    'settings_saved' => ['success', 'Connection settings saved.'],
    'cameras_saved' => ['success', 'Cameras saved. Copy the generated camera section into the MCVT engine configuration.'],
    'invalid_settings' => ['danger', 'Settings not saved: check the MCVT address (http(s)://host:port) and the partner key (24-128 letters and digits).'],
    'invalid_cameras' => ['danger', 'Cameras not saved: codes, paths and groups may only contain letters, digits, "-" and "_".'],
];
$h = function ($s) { return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8'); };
?>
<style>
    .mcvt-note { color: #5f6b7a; font-size: .9rem; }
    .mcvt-cam { border: 1px solid #e3e8ef; border-radius: 6px; padding: 12px 14px; }
    .mcvt-dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }
    .mcvt-veh { border: 1px solid #e3e8ef; border-radius: 6px; padding: 10px; display: flex; gap: 12px; align-items: center; }
    .mcvt-veh img { width: 96px; height: 64px; object-fit: cover; border-radius: 4px; background: #eef1f5; }
    .mcvt-gid { font-weight: 700; color: #004274; }
    .mcvt-chip { display: inline-block; padding: 1px 8px; border-radius: 10px; background: #e8f1fb; color: #004274; font-size: .8rem; margin-right: 4px; }
    .mcvt-row { cursor: pointer; }
    .mcvt-step { border-left: 3px solid #0084ff; padding: 6px 12px; margin-bottom: 8px; }
    pre.mcvt-yaml { background: #f6f8fa; border: 1px solid #e3e8ef; padding: 12px; font-size: .85rem; max-height: 320px; overflow: auto; }
</style>

<div class="row">
    <div class="col-12">
        <?php if (isset($messages[$result])): ?>
            <div class="alert alert-<?php echo $messages[$result][0]; ?>"><?php echo $h($messages[$result][1]); ?></div>
        <?php endif; ?>
        <div class="alert alert-danger" id="mcvtError" style="display:none"></div>

        <div class="card shadow-sm border-0">
            <div class="card-body">
                <div class="d-flex justify-content-between align-items-center flex-wrap mb-3">
                    <h4 class="card-title text-dark font-weight-bold mb-2">MCVT Vehicle Tracking</h4>
                    <a class="btn btn-primary mb-2" href="<?php echo $h($mcvtUrl); ?>" target="_blank" rel="noopener">
                        <i class="fa fa-external-link"></i> Open live tracking dashboard
                    </a>
                </div>

                <ul class="nav nav-tabs" role="tablist">
                    <li class="nav-item"><a class="nav-link <?php echo $tab === 'live' ? 'active' : ''; ?>" data-toggle="tab" href="#mcvtLive" role="tab">Live Tracking</a></li>
                    <li class="nav-item"><a class="nav-link <?php echo $tab === 'log' ? 'active' : ''; ?>" data-toggle="tab" href="#mcvtLog" role="tab">Vehicle Log</a></li>
                    <li class="nav-item"><a class="nav-link <?php echo $tab === 'settings' ? 'active' : ''; ?>" data-toggle="tab" href="#mcvtSettings" role="tab">Camera Settings</a></li>
                </ul>

                <div class="tab-content pt-3">
                    <!-- ============================================================ LIVE -->
                    <div class="tab-pane fade <?php echo $tab === 'live' ? 'show active' : ''; ?>" id="mcvtLive" role="tabpanel">
                        <p class="mcvt-note">Cameras analysed by the MCVT engine and the vehicles it sees right now. The full dashboard (live video, camera switching, journey videos) opens with the button above.</p>
                        <div class="row" id="mcvtCams"></div>
                        <h5 class="font-weight-bold mt-3">Vehicles in view <small id="mcvtLiveTime"></small></h5>
                        <div class="row" id="mcvtLiveList"><div class="col-12 mcvt-note">Loading...</div></div>
                    </div>

                    <!-- ============================================================ LOG -->
                    <div class="tab-pane fade <?php echo $tab === 'log' ? 'show active' : ''; ?>" id="mcvtLog" role="tabpanel">
                        <div class="form-inline mb-3">
                            <label class="mr-2" for="mcvtWindow">Vehicles seen in the last</label>
                            <select class="form-control mr-2" id="mcvtWindow">
                                <?php foreach ([15, 60, 180, 720, 1440] as $m): ?>
                                    <option value="<?php echo $m; ?>" <?php echo $m === $window ? 'selected' : ''; ?>>
                                        <?php echo $m < 60 ? "$m minutes" : ($m / 60) . ' hour' . ($m > 60 ? 's' : ''); ?>
                                    </option>
                                <?php endforeach; ?>
                            </select>
                            <button class="btn btn-secondary" id="mcvtReload"><i class="fa fa-refresh"></i> Reload</button>
                        </div>
                        <div class="row">
                            <div class="col-lg-7">
                                <div class="table-responsive">
                                    <table class="table table-hover">
                                        <thead><tr><th>Vehicle</th><th>Type / colour</th><th>Cameras</th><th>First seen</th><th>Last seen</th></tr></thead>
                                        <tbody id="mcvtLogRows"><tr><td colspan="5">Loading...</td></tr></tbody>
                                    </table>
                                </div>
                            </div>
                            <div class="col-lg-5">
                                <div class="mcvt-cam" id="mcvtJourney">
                                    <span class="mcvt-note">Click a vehicle to see its journey across the cameras.</span>
                                </div>
                            </div>
                        </div>
                    </div>

                    <!-- ============================================================ SETTINGS -->
                    <div class="tab-pane fade <?php echo $tab === 'settings' ? 'show active' : ''; ?>" id="mcvtSettings" role="tabpanel">
                        <h5 class="font-weight-bold">Connection to MCVT</h5>
                        <form action="module.php?m=mcvt_tracker&page=edit_mcvt_tracker&no_layout=1" method="POST" class="mb-4">
                            <input type="hidden" name="action" value="save_settings">
                            <div class="form-row">
                                <div class="form-group col-md-5">
                                    <label for="mcvtUrlInput">MCVT dashboard address</label>
                                    <input type="text" class="form-control" id="mcvtUrlInput" name="mcvt_url" value="<?php echo $h($mcvtUrl); ?>" required <?php echo ROCheck($verif); ?>>
                                </div>
                                <div class="form-group col-md-4">
                                    <label for="mcvtKeyInput">Partner key (MCVT_PARTNER_KEY)</label>
                                    <input type="password" class="form-control" id="mcvtKeyInput" name="partner_key" placeholder="<?php echo $partnerKey !== '' ? 'saved - leave empty to keep' : 'not set'; ?>" autocomplete="off" <?php echo ROCheck($verif); ?>>
                                </div>
                                <div class="form-group col-md-3">
                                    <label for="mcvtWinInput">Vehicle log window (minutes)</label>
                                    <input type="number" min="5" max="1440" class="form-control" id="mcvtWinInput" name="vehicle_window_minutes" value="<?php echo $window; ?>" <?php echo ROCheck($verif); ?>>
                                </div>
                            </div>
                            <?php writeRightsButton($verif, 'save_settings_btn', 'Save connection'); ?>
                        </form>

                        <h5 class="font-weight-bold">University cameras tracked by MCVT</h5>
                        <p class="mcvt-note">Cameras are listed in the order a vehicle passes them (route). Cameras that watch the same place get the same overlap group. "Import from CCTV Manager" adds every Gateway HLS camera of the Camera Directory.</p>
                        <form action="module.php?m=mcvt_tracker&page=edit_mcvt_tracker&no_layout=1" method="POST">
                            <input type="hidden" name="action" value="save_cameras">
                            <div class="table-responsive">
                                <table class="table table-sm">
                                    <thead><tr><th>Route order</th><th>Code</th><th>Name</th><th>Gateway path</th><th>Overlap group</th><th>Tracked</th></tr></thead>
                                    <tbody id="mcvtCamRows">
                                    <?php foreach ($cameras as $c): ?>
                                        <tr>
                                            <td><input type="number" min="1" class="form-control" name="route_order[]" value="<?php echo (int) $c['route_order']; ?>" <?php echo ROCheck($verif); ?>></td>
                                            <td><input type="text" class="form-control" name="camera_code[]" value="<?php echo $h($c['camera_code']); ?>" <?php echo ROCheck($verif); ?>></td>
                                            <td><input type="text" class="form-control" name="camera_name[]" value="<?php echo $h($c['camera_name']); ?>" <?php echo ROCheck($verif); ?>></td>
                                            <td><input type="text" class="form-control" name="gateway_path[]" value="<?php echo $h($c['gateway_path']); ?>" <?php echo ROCheck($verif); ?>></td>
                                            <td><input type="text" class="form-control" name="overlap_group[]" value="<?php echo $h($c['overlap_group']); ?>" <?php echo ROCheck($verif); ?>></td>
                                            <td><input type="checkbox" name="is_tracked[]" value="<?php echo $h($c['camera_code']); ?>" <?php echo $c['is_tracked'] ? 'checked' : ''; ?> <?php echo DisableCheck($verif); ?>></td>
                                        </tr>
                                    <?php endforeach; ?>
                                    </tbody>
                                </table>
                            </div>
                            <?php if ($canWrite): ?>
                                <button type="button" class="btn btn-secondary mb-2" id="mcvtImport"><i class="fa fa-download"></i> Import from CCTV Manager</button>
                                <button type="button" class="btn btn-secondary mb-2" id="mcvtAddRow"><i class="fa fa-plus"></i> Add camera</button>
                            <?php endif; ?>
                            <?php writeRightsButton($verif, 'save_cameras_btn', 'Save cameras'); ?>
                        </form>

                        <h5 class="font-weight-bold mt-4">Camera section for the MCVT engine</h5>
                        <p class="mcvt-note">Generated from the saved cameras. Copy it into <code>config.live.yaml</code> of the MCVT engine and restart it.
                            <a href="module.php?m=mcvt_tracker&page=api_mcvt_tracker&no_layout=1&action=engine_yaml&download=1">Download</a></p>
                        <pre class="mcvt-yaml" id="mcvtYaml">Loading...</pre>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<script>
(function () {
    var MCVT = {
        url: <?php echo json_encode(rtrim($mcvtUrl, '/')); ?>,
        key: <?php echo json_encode($partnerKey); ?>,
        cameras: <?php echo json_encode($cameras); ?>,
        canWrite: <?php echo $canWrite ? 'true' : 'false'; ?>
    };
    var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
        return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
    var fmt = function (ts) { return ts ? new Date(ts * 1000).toLocaleString() : '-'; };
    var camName = {};
    MCVT.cameras.forEach(function (c) { camName[c.camera_code] = c.camera_name; });

    function showError(msg) {
        var el = document.getElementById('mcvtError');
        el.textContent = msg; el.style.display = msg ? '' : 'none';
    }
    function partner(action, params) {
        if (!MCVT.key) { return Promise.reject(new Error('The MCVT partner key is not set (Camera Settings).')); }
        var q = new URLSearchParams(Object.assign({action: action}, params || {}));
        return fetch(MCVT.url + '/api/partner.php?' + q.toString(), {headers: {'Authorization': 'Bearer ' + MCVT.key}})
            .then(function (r) {
                if (r.status === 401) { throw new Error('MCVT refused the partner key - check it in Camera Settings.'); }
                if (!r.ok) { throw new Error('MCVT answered ' + r.status + '.'); }
                return action === 'thumb' ? r.blob() : r.json();
            });
    }
    var thumbCache = {};
    function loadThumb(img, gid) {
        if (thumbCache[gid]) { img.src = thumbCache[gid]; return; }
        partner('thumb', {gid: gid}).then(function (b) { thumbCache[gid] = URL.createObjectURL(b); img.src = thumbCache[gid]; })
            .catch(function () { /* no photo yet */ });
    }
    function chips(list) { return (list || []).map(function (c) { return '<span class="mcvt-chip">' + esc(c) + '</span>'; }).join(''); }

    // ---------------------------------------------------------------- live
    function refreshLive() {
        partner('status').then(function (s) {
            showError('');
            document.getElementById('mcvtCams').innerHTML = (s.cameras || []).map(function (c) {
                var on = c.status === 'online';
                return '<div class="col-md-4 mb-2"><div class="mcvt-cam"><span class="mcvt-dot" style="background:' + (on ? '#2ecc71' : '#e74c3c') + '"></span>'
                    + '<strong>' + esc(c.id) + '</strong> ' + esc(c.name) + '<br><span class="mcvt-note">' + esc(c.status) + ' - '
                    + esc(c.width) + 'x' + esc(c.height) + ' @ ' + esc(Math.round(c.fps)) + ' FPS</span></div></div>';
            }).join('') || '<div class="col-12 mcvt-note">The MCVT engine reports no cameras.</div>';
            return partner('vehicles', {minutes: 2}).then(function (v) {
                var now = s.server_time, inView = (v.items || []).filter(function (x) { return now - x.last_seen <= 20; });
                document.getElementById('mcvtLiveTime').textContent = '(' + new Date(now * 1000).toLocaleTimeString() + ')';
                var box = document.getElementById('mcvtLiveList');
                box.innerHTML = inView.length ? inView.map(function (x) {
                    return '<div class="col-md-6 col-xl-4 mb-2"><div class="mcvt-veh"><img alt="" data-gid="' + esc(x.gid) + '">'
                        + '<div><div class="mcvt-gid">' + esc(x.gid) + '</div><div>' + esc([x.color, x.vclass].filter(Boolean).join(' ') || 'vehicle')
                        + '</div><div>' + chips(x.cameras) + '</div></div></div></div>';
                }).join('') : '<div class="col-12 mcvt-note">No moving vehicle in view right now.</div>';
                box.querySelectorAll('img[data-gid]').forEach(function (img) { loadThumb(img, img.getAttribute('data-gid')); });
            });
        }).catch(function (e) {
            showError('Cannot reach MCVT at ' + MCVT.url + ': ' + e.message + ' Is the MCVT engine running?');
        });
    }

    // ---------------------------------------------------------------- log
    function loadLog() {
        var minutes = document.getElementById('mcvtWindow').value;
        partner('vehicles', {minutes: minutes}).then(function (v) {
            var rows = (v.items || []).map(function (x) {
                return '<tr class="mcvt-row" data-gid="' + esc(x.gid) + '"><td class="mcvt-gid">' + esc(x.gid) + '</td><td>'
                    + esc([x.color, x.vclass].filter(Boolean).join(' ')) + '</td><td>' + chips(x.cameras) + '</td><td>'
                    + esc(fmt(x.first_seen)) + '</td><td>' + esc(fmt(x.last_seen)) + '</td></tr>';
            });
            document.getElementById('mcvtLogRows').innerHTML = rows.join('') || '<tr><td colspan="5">No vehicles in this window.</td></tr>';
        }).catch(function (e) {
            document.getElementById('mcvtLogRows').innerHTML = '<tr><td colspan="5">' + esc(e.message) + '</td></tr>';
        });
    }
    function showJourney(gid) {
        var box = document.getElementById('mcvtJourney');
        box.innerHTML = 'Loading ' + esc(gid) + '...';
        partner('vehicle', {gid: gid}).then(function (d) {
            var v = d.vehicle, steps = d.journey || [];
            box.innerHTML = '<div class="d-flex" style="gap:12px"><img alt="" id="mcvtJImg" style="width:120px;height:80px;object-fit:cover;border-radius:4px;background:#eef1f5">'
                + '<div><div class="mcvt-gid">' + esc(v.gid) + '</div><div>' + esc([v.color, v.vclass].filter(Boolean).join(' '))
                + '</div><div class="mcvt-note">' + steps.length + ' camera visit' + (steps.length === 1 ? '' : 's') + '</div></div></div><hr>'
                + steps.map(function (s, i) {
                    var gap = i ? Math.round(s.start_ts - steps[i - 1].end_ts) : null;
                    return (gap !== null ? '<div class="mcvt-note mb-1">' + (gap < 0 ? 'same moment, another camera' : gap + ' s later') + '</div>' : '')
                        + '<div class="mcvt-step"><strong>' + esc(s.camera_id) + '</strong> ' + esc(s.camera_name || camName[s.camera_id] || '')
                        + '<br>' + esc(new Date(s.start_ts * 1000).toLocaleTimeString()) + ' - ' + esc(new Date(s.end_ts * 1000).toLocaleTimeString())
                        + ' (' + Math.max(0, Math.round(s.end_ts - s.start_ts)) + ' s)</div>';
                }).join('');
            loadThumb(document.getElementById('mcvtJImg'), v.gid);
        }).catch(function (e) { box.textContent = e.message; });
    }
    document.getElementById('mcvtLogRows').addEventListener('click', function (e) {
        var tr = e.target.closest('tr[data-gid]');
        if (tr) { showJourney(tr.getAttribute('data-gid')); }
    });
    document.getElementById('mcvtReload').addEventListener('click', loadLog);
    document.getElementById('mcvtWindow').addEventListener('change', loadLog);

    // ---------------------------------------------------------------- settings
    function addRow(c) {
        var tr = document.createElement('tr'), n = document.querySelectorAll('#mcvtCamRows tr').length + 1;
        tr.innerHTML = '<td><input type="number" min="1" class="form-control" name="route_order[]" value="' + esc(c.order || n) + '"></td>'
            + '<td><input type="text" class="form-control" name="camera_code[]" value="' + esc(c.code || '') + '"></td>'
            + '<td><input type="text" class="form-control" name="camera_name[]" value="' + esc(c.name || '') + '"></td>'
            + '<td><input type="text" class="form-control" name="gateway_path[]" value="' + esc(c.path || '') + '"></td>'
            + '<td><input type="text" class="form-control" name="overlap_group[]" value="' + esc(c.group || '') + '"></td>'
            + '<td><input type="checkbox" class="mcvt-track" checked></td>';
        document.getElementById('mcvtCamRows').appendChild(tr);
        var code = tr.querySelector('input[name="camera_code[]"]'), box = tr.querySelector('.mcvt-track');
        var sync = function () { box.name = 'is_tracked[]'; box.value = code.value; };
        code.addEventListener('input', sync); sync();
    }
    if (MCVT.canWrite) {
        document.getElementById('mcvtAddRow').addEventListener('click', function () { addRow({}); });
        document.getElementById('mcvtImport').addEventListener('click', function () {
            // the Camera Directory of CCTV Manager, read with the operator's own NUtomate session
            fetch('module.php?m=cctv_manager&page=api_cctv_manager&no_layout=1&action=list_feeds', {credentials: 'same-origin'})
                .then(function (r) { return r.json(); })
                .then(function (d) {
                    var have = {};
                    document.querySelectorAll('#mcvtCamRows input[name="gateway_path[]"]').forEach(function (i) { have[i.value] = true; });
                    var added = 0;
                    (d.feeds || []).forEach(function (f) {
                        if (f.stream_type === 'GATEWAY_HLS' && f.gateway_stream_path && !have[f.gateway_stream_path]) {
                            addRow({code: f.feed_code, name: (f.feed_name || f.feed_code) + (f.location_primary ? ' - ' + f.location_primary : ''),
                                    path: f.gateway_stream_path});
                            added++;
                        }
                    });
                    alert(added ? added + ' camera(s) added - set their route order and overlap group, then Save cameras.'
                        : 'No new Gateway HLS cameras found in CCTV Manager.');
                })
                .catch(function () { alert('Could not read the CCTV Manager camera directory (permission needed).'); });
        });
    }
    fetch('module.php?m=mcvt_tracker&page=api_mcvt_tracker&no_layout=1&action=engine_yaml', {credentials: 'same-origin'})
        .then(function (r) { return r.text(); })
        .then(function (t) { document.getElementById('mcvtYaml').textContent = t; });

    refreshLive();
    setInterval(refreshLive, 3000);
    loadLog();
})();
</script>
