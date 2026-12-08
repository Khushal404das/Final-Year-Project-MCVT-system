<?php
/*
 * MCVT Vehicle Tracking - save handler (POST, called with &no_layout=1)
 *
 *   action=save_settings  MCVT dashboard address, read-only partner key, vehicle log window
 *   action=save_cameras   the tracked university cameras, their route order and overlap groups
 */
if (!defined('NUTOMATE_MODULE_EXEC')) {
    die("Direct access not permitted.");
}
if (empty($verif['write'])) {
    die("Unauthorized.");
}

$back = "module.php?m=mcvt_tracker&page=view_mcvt_tracker&tab=settings";
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    header("Location: $back");
    exit();
}

$action = isset($_POST['action']) ? (string) $_POST['action'] : '';
$result = 'error';

function mcvt_tracker_save_setting($connection, string $key, string $value): void
{
    $st = mysqli_prepare($connection,
        "INSERT INTO nu_mcvt_tracker_settings (setting_key, setting_value) VALUES (?, ?)
         ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)");
    if ($st) {
        mysqli_stmt_bind_param($st, "ss", $key, $value);
        mysqli_stmt_execute($st);
        mysqli_stmt_close($st);
    }
}

if ($action === 'save_settings') {
    $url = rtrim(trim((string) ($_POST['mcvt_url'] ?? '')), '/');
    $key = trim((string) ($_POST['partner_key'] ?? ''));
    $window = (int) ($_POST['vehicle_window_minutes'] ?? 60);
    $urlOk = (bool) preg_match('#^https?://[A-Za-z0-9.\-]+(:\d{1,5})?(/[A-Za-z0-9._~\-/]*)?$#', $url);
    $keyOk = ($key === '' || preg_match('/^[A-Za-z0-9]{24,128}$/', $key));
    if ($urlOk && $keyOk && $window >= 5 && $window <= 1440) {
        mcvt_tracker_save_setting($connection, 'mcvt_url', $url);
        if ($key !== '') { // empty = keep the stored key
            mcvt_tracker_save_setting($connection, 'partner_key', $key);
        }
        mcvt_tracker_save_setting($connection, 'vehicle_window_minutes', (string) $window);
        $result = 'settings_saved';
    } else {
        $result = 'invalid_settings';
    }
} elseif ($action === 'save_cameras') {
    $codes = (array) ($_POST['camera_code'] ?? []);
    $names = (array) ($_POST['camera_name'] ?? []);
    $paths = (array) ($_POST['gateway_path'] ?? []);
    $orders = (array) ($_POST['route_order'] ?? []);
    $groups = (array) ($_POST['overlap_group'] ?? []);
    $tracked = (array) ($_POST['is_tracked'] ?? []);
    $rows = [];
    foreach ($codes as $i => $code) {
        $code = trim((string) $code);
        $name = trim((string) ($names[$i] ?? ''));
        $path = trim((string) ($paths[$i] ?? ''));
        $group = trim((string) ($groups[$i] ?? ''));
        if ($code === '' && $path === '') {
            continue; // empty row
        }
        if (!preg_match('/^[A-Za-z0-9_\-]{1,32}$/', $code) || !preg_match('/^[A-Za-z0-9_\-\/]{1,128}$/', $path)
            || strpos($path, '..') !== false || ($group !== '' && !preg_match('/^[A-Za-z0-9_\-]{1,32}$/', $group))) {
            $rows = null;
            break;
        }
        $rows[$code] = [$code, $name !== '' ? mb_substr($name, 0, 128) : $code, $path,
                        max(1, (int) ($orders[$i] ?? 1)), $group !== '' ? $group : null,
                        in_array((string) $code, array_map('strval', $tracked), true) ? 1 : 0];
    }
    if (is_array($rows)) {
        mysqli_begin_transaction($connection);
        mysqli_query($connection, "DELETE FROM nu_mcvt_tracker_cameras");
        $st = mysqli_prepare($connection,
            "INSERT INTO nu_mcvt_tracker_cameras (camera_code, camera_name, gateway_path, route_order, overlap_group, is_tracked)
             VALUES (?, ?, ?, ?, ?, ?)");
        foreach ($rows as $r) {
            mysqli_stmt_bind_param($st, "sssisi", $r[0], $r[1], $r[2], $r[3], $r[4], $r[5]);
            mysqli_stmt_execute($st);
        }
        mysqli_stmt_close($st);
        mysqli_commit($connection);
        $result = 'cameras_saved';
    } else {
        $result = 'invalid_cameras';
    }
}

if (($result === 'settings_saved' || $result === 'cameras_saved') && function_exists('send_message_on_bus')) {
    send_message_on_bus('role:admin',
        $result === 'cameras_saved'
            ? "The camera route of MCVT Vehicle Tracking was changed. Update the MCVT engine's config.live.yaml with the generated camera section."
            : "The connection settings of MCVT Vehicle Tracking were changed.",
        [
            'title' => 'MCVT Vehicle Tracking updated',
            'priority' => 'info',
            'action_url' => 'module.php?m=mcvt_tracker&page=view_mcvt_tracker&tab=settings',
            'sender_module' => 'mcvt_tracker',
        ]);
}

header("Location: $back&result=" . urlencode($result));
exit();
