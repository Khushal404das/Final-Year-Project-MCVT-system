-- MCVT Vehicle Tracking module: installation schema and seed data

-- Module settings (key/value): where the MCVT dashboard runs and its read-only partner key
CREATE TABLE IF NOT EXISTS `nu_mcvt_tracker_settings` (
  `setting_key` VARCHAR(64) NOT NULL PRIMARY KEY,
  `setting_value` TEXT,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- University cameras tracked by MCVT, in the order a vehicle passes them (the route)
CREATE TABLE IF NOT EXISTS `nu_mcvt_tracker_cameras` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `camera_code` VARCHAR(32) NOT NULL,
  `camera_name` VARCHAR(128) NOT NULL,
  `gateway_path` VARCHAR(128) NOT NULL,
  `route_order` INT NOT NULL DEFAULT 1,
  `overlap_group` VARCHAR(32) DEFAULT NULL,
  `is_tracked` TINYINT(1) NOT NULL DEFAULT 1,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY `uq_mcvt_tracker_camera_code` (`camera_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO `nu_mcvt_tracker_settings` (`setting_key`, `setting_value`) VALUES
  ('mcvt_url', 'http://127.0.0.1:8081'),
  ('partner_key', ''),
  ('vehicle_window_minutes', '60')
ON DUPLICATE KEY UPDATE `setting_key` = `setting_key`;

-- The two Main Gate cameras of CCTV Manager: road side first, then the barrier
INSERT INTO `nu_mcvt_tracker_cameras` (`camera_code`, `camera_name`, `gateway_path`, `route_order`, `overlap_group`, `is_tracked`) VALUES
  ('C2', 'Gate C2 - main gate road', 'nvr_ch3', 1, 'main_gate', 1),
  ('C3', 'Gate C3 - main gate barrier', 'nvr_ch2', 2, 'main_gate', 1)
ON DUPLICATE KEY UPDATE `camera_code` = `camera_code`;
