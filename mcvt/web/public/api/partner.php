<?php
declare(strict_types=1);

// Read-only API for partner systems (the NUtomate "MCVT Vehicle Tracking" module).
//
//   GET api/partner.php?action=status                 cameras and their state
//   GET api/partner.php?action=vehicles&minutes=60     vehicles seen recently, newest first
//   GET api/partner.php?action=vehicle&gid=VH-001      one vehicle and its camera journey
//   GET api/partner.php?action=thumb&gid=VH-001        the vehicle's photo (JPEG)
//
// Auth: "Authorization: Bearer <MCVT_PARTNER_KEY>" (set in .env). No cookies are used, so the
// NUtomate page can call it from the operator's browser. Only the origins listed in
// server.partner_origins (config.yaml) may read the answers (CORS), and the Private Network
// Access preflight is answered so an https site may reach a dashboard on the local network.
require dirname(__DIR__, 2) . '/bootstrap.php';

use Mcvt\App;

$origins = (array) App::config('server.partner_origins', []);
$origin = (string) ($_SERVER['HTTP_ORIGIN'] ?? '');
if ($origin !== '' && in_array($origin, $origins, true)) {
    header('Access-Control-Allow-Origin: ' . $origin);
    header('Vary: Origin');
    header('Access-Control-Allow-Headers: Authorization');
    header('Access-Control-Allow-Methods: GET, OPTIONS');
    header('Access-Control-Max-Age: 600');
    if (($_SERVER['HTTP_ACCESS_CONTROL_REQUEST_PRIVATE_NETWORK'] ?? '') === 'true') {
        header('Access-Control-Allow-Private-Network: true');
    }
}
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$key = (string) (getenv('MCVT_PARTNER_KEY') ?: '');
$auth = (string) ($_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '');
$given = str_starts_with($auth, 'Bearer ') ? substr($auth, 7) : '';
if ($key === '' || strlen($key) < 24 || !hash_equals($key, $given)) {
    App::json(['error' => 'Missing or wrong partner key.'], 401);
}

$db = App::db();
$action = (string) ($_GET['action'] ?? 'status');

/** Follow merges to the vehicle's final id. */
function final_gid(PDO $db, string $gid): string
{
    for ($i = 0; $i < 10; $i++) {
        $st = $db->prepare('SELECT merged_into FROM vehicles WHERE gid = ?');
        $st->execute([$gid]);
        $m = $st->fetchColumn();
        if (!$m) {
            break;
        }
        $gid = (string) $m;
    }
    return $gid;
}

switch ($action) {
    case 'status':
        // only the cameras of the engine that runs now (it registers all of them together at start);
        // rows left by earlier runs, e.g. the recorded-video cameras, are not reported
        $cams = $db->query(
            'SELECT id, name, width, height, fps, status, updated_at FROM cameras
             WHERE updated_at >= (SELECT MAX(updated_at) FROM cameras) - 120 ORDER BY id'
        )->fetchAll();
        App::json(['cameras' => $cams, 'server_time' => microtime(true)]);

    case 'vehicles':
        $minutes = max(1, min(24 * 60, (int) ($_GET['minutes'] ?? 60)));
        $since = microtime(true) - $minutes * 60;
        $st = $db->prepare(
            "SELECT v.gid, v.vclass, v.color, v.motion, v.first_seen, v.last_seen, v.first_camera, v.last_camera,
                    (v.thumb_path IS NOT NULL) AS has_thumb,
                    (SELECT GROUP_CONCAT(DISTINCT camera_id) FROM sightings s WHERE s.gid = v.gid) AS cameras
             FROM vehicles v
             WHERE v.merged_into IS NULL AND v.last_seen >= ? AND COALESCE(v.motion, 'moving') = 'moving'
             ORDER BY v.last_seen DESC LIMIT 200"
        );
        $st->execute([$since]);
        $rows = $st->fetchAll();
        foreach ($rows as &$r) {
            $r['cameras'] = $r['cameras'] ? explode(',', (string) $r['cameras']) : [];
            $r['has_thumb'] = (bool) $r['has_thumb'];
        }
        App::json(['items' => $rows, 'minutes' => $minutes, 'server_time' => microtime(true)]);

    case 'vehicle':
        $gid = (string) ($_GET['gid'] ?? '');
        if (!preg_match('/^[A-Za-z0-9_-]{1,32}$/', $gid)) {
            App::json(['error' => 'Invalid vehicle id.'], 400);
        }
        $gid = final_gid($db, $gid);
        $st = $db->prepare('SELECT gid, vclass, color, motion, first_seen, last_seen, first_camera, last_camera FROM vehicles WHERE gid = ?');
        $st->execute([$gid]);
        $v = $st->fetch();
        if (!$v) {
            App::json(['error' => "Vehicle $gid was not found."], 404);
        }
        $st = $db->prepare(
            'SELECT s.camera_id, c.name AS camera_name, s.start_ts, s.end_ts, s.frames, s.visibility
             FROM sightings s LEFT JOIN cameras c ON c.id = s.camera_id WHERE s.gid = ? ORDER BY s.start_ts'
        );
        $st->execute([$gid]);
        App::json(['vehicle' => $v, 'journey' => $st->fetchAll()]);

    case 'thumb':
        $gid = (string) ($_GET['gid'] ?? '');
        if (!preg_match('/^[A-Za-z0-9_-]{1,32}$/', $gid)) {
            App::json(['error' => 'Invalid vehicle id.'], 400);
        }
        $storage = realpath(App::path('paths.storage', 'storage'));
        $file = $storage ? realpath($storage . DIRECTORY_SEPARATOR . 'thumbs' . DIRECTORY_SEPARATOR . final_gid($db, $gid) . '.jpg') : false;
        if (!$file || !str_starts_with($file, $storage) || !is_file($file)) {
            App::json(['error' => 'No photo.'], 404);
        }
        header('Content-Type: image/jpeg');
        header('Cache-Control: private, max-age=5');
        readfile($file);
        exit;

    default:
        App::json(['error' => 'Unknown action.'], 400);
}
