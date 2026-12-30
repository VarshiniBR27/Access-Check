-- AccessCheck - MySQL 8 schema
-- Usage:
--   mysql -u root -p < backend/sql/schema_mysql.sql
-- Then either run the Python seeder (recommended, creates accounts + verified demo data):
--   set DATABASE_URL=mysql+pymysql://accesscheck:YourPassword@127.0.0.1:3306/accesscheck
--   pip install pymysql
--   flask --app run seed
-- or insert your own reference rows and create the first admin with the seed script.

CREATE DATABASE IF NOT EXISTS accesscheck
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE accesscheck;

CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(80) NOT NULL,
  email VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  bio VARCHAR(300) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admins (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_admins_user (user_id),
  CONSTRAINT fk_admins_user FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS categories (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(80) NOT NULL,
  slug VARCHAR(80) NOT NULL,
  description VARCHAR(255) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_categories_name (name),
  UNIQUE KEY uq_categories_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS accessibility_features (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  code VARCHAR(60) NOT NULL,
  label VARCHAR(120) NOT NULL,
  description VARCHAR(255) NULL,
  weight INT NOT NULL DEFAULT 10,
  sort_order INT NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uq_features_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS public_places (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(160) NOT NULL,
  category_id INT UNSIGNED NOT NULL,
  address VARCHAR(255) NOT NULL,
  city VARCHAR(120) NOT NULL,
  description TEXT NULL,
  latitude DECIMAL(10, 7) NOT NULL,
  longitude DECIMAL(10, 7) NOT NULL,
  status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  source ENUM('seed', 'user', 'admin') NOT NULL DEFAULT 'user',
  rejection_reason VARCHAR(255) NULL,
  created_by INT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  approved_at DATETIME NULL,
  PRIMARY KEY (id),
  KEY ix_places_category (category_id),
  KEY ix_places_city (city),
  KEY ix_places_status (status),
  KEY ix_places_name (name),
  CONSTRAINT fk_places_category FOREIGN KEY (category_id) REFERENCES categories (id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_places_creator FOREIGN KEY (created_by) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_places_latitude CHECK (latitude BETWEEN -90 AND 90),
  CONSTRAINT chk_places_longitude CHECK (longitude BETWEEN -180 AND 180)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_reports (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  feature_id INT UNSIGNED NULL,
  observed_status ENUM('present', 'absent') NULL,
  comment TEXT NOT NULL,
  status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_at DATETIME NULL,
  PRIMARY KEY (id),
  KEY ix_reports_place (place_id),
  KEY ix_reports_user (user_id),
  KEY ix_reports_status (status),
  CONSTRAINT fk_reports_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_reports_user FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_reports_feature FOREIGN KEY (feature_id) REFERENCES accessibility_features (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS place_feature_observations (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  feature_id INT UNSIGNED NOT NULL,
  status ENUM('present', 'absent') NOT NULL,
  verified TINYINT(1) NOT NULL DEFAULT 0,
  last_report_id INT UNSIGNED NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_place_feature (place_id, feature_id),
  CONSTRAINT fk_obs_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_obs_feature FOREIGN KEY (feature_id) REFERENCES accessibility_features (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_obs_report FOREIGN KEY (last_report_id) REFERENCES user_reports (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS accessibility_scores (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  score DECIMAL(5, 1) NULL,
  rating VARCHAR(40) NOT NULL DEFAULT 'Unverified',
  present_weight INT NOT NULL DEFAULT 0,
  evaluated_weight INT NOT NULL DEFAULT 0,
  total_weight INT NOT NULL DEFAULT 0,
  verified_feature_count INT NOT NULL DEFAULT 0,
  feature_count INT NOT NULL DEFAULT 0,
  computed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_scores_place (place_id),
  CONSTRAINT fk_scores_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT chk_scores_range CHECK (score IS NULL OR (score >= 0 AND score <= 100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reviews (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  rating TINYINT NOT NULL,
  comment TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_review_place_user (place_id, user_id),
  CONSTRAINT fk_reviews_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_reviews_user FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT chk_reviews_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS uploaded_images (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  place_id INT UNSIGNED NULL,
  report_id INT UNSIGNED NULL,
  purpose VARCHAR(20) NOT NULL DEFAULT 'report',
  filename VARCHAR(255) NOT NULL,
  original_name VARCHAR(255) NULL,
  content_type VARCHAR(80) NULL,
  size INT NULL,
  ai_analysis JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_images_user (user_id),
  KEY ix_images_place (place_id),
  CONSTRAINT fk_images_user FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_images_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_images_report FOREIGN KEY (report_id) REFERENCES user_reports (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS report_verifications (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  report_id INT UNSIGNED NOT NULL,
  admin_id INT UNSIGNED NOT NULL,
  decision ENUM('approved', 'rejected') NOT NULL,
  notes VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_verification_report (report_id),
  CONSTRAINT fk_verification_report FOREIGN KEY (report_id) REFERENCES user_reports (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_verification_admin FOREIGN KEY (admin_id) REFERENCES users (id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS lift_details (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  available TINYINT(1) NOT NULL DEFAULT 0,
  lift_count INT NOT NULL DEFAULT 0,
  wheelchair_accessible TINYINT(1) NOT NULL DEFAULT 0,
  dimensions VARCHAR(80) NULL,
  capacity_kg INT NULL,
  braille_buttons TINYINT(1) NOT NULL DEFAULT 0,
  audio_announcements TINYINT(1) NOT NULL DEFAULT 0,
  emergency_alarm TINYINT(1) NOT NULL DEFAULT 0,
  visual_indicators TINYINT(1) NOT NULL DEFAULT 0,
  status ENUM('working', 'under_maintenance', 'out_of_service', 'unknown') NOT NULL DEFAULT 'unknown',
  location VARCHAR(255) NULL,
  alternative_route TEXT NULL,
  notes TEXT NULL,
  updated_by INT UNSIGNED NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_lift_place (place_id),
  CONSTRAINT fk_lift_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_lift_user FOREIGN KEY (updated_by) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_lift_count CHECK (lift_count >= 0),
  CONSTRAINT chk_lift_capacity CHECK (capacity_kg IS NULL OR capacity_kg >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS emergency_facilities (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  accessible_exits TINYINT(1) NOT NULL DEFAULT 0,
  evacuation_routes_wheelchair TINYINT(1) NOT NULL DEFAULT 0,
  emergency_ramps TINYINT(1) NOT NULL DEFAULT 0,
  stair_evacuation_support TINYINT(1) NOT NULL DEFAULT 0,
  visual_fire_alarms TINYINT(1) NOT NULL DEFAULT 0,
  audio_fire_alarms TINYINT(1) NOT NULL DEFAULT 0,
  emergency_call_buttons TINYINT(1) NOT NULL DEFAULT 0,
  first_aid TINYINT(1) NOT NULL DEFAULT 0,
  nearby_medical TINYINT(1) NOT NULL DEFAULT 0,
  assembly_point VARCHAR(255) NULL,
  assistance_staff TINYINT(1) NOT NULL DEFAULT 0,
  evac_assistance_elderly TINYINT(1) NOT NULL DEFAULT 0,
  notes TEXT NULL,
  updated_by INT UNSIGNED NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_emergency_place (place_id),
  CONSTRAINT fk_emergency_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_emergency_user FOREIGN KEY (updated_by) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS emergency_contacts (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  name VARCHAR(120) NOT NULL,
  role VARCHAR(120) NULL,
  phone VARCHAR(40) NOT NULL,
  is_primary TINYINT(1) NOT NULL DEFAULT 0,
  sort_order INT NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_contacts_place (place_id),
  CONSTRAINT fk_contacts_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS accessible_routes (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  name VARCHAR(160) NOT NULL,
  from_location VARCHAR(160) NOT NULL,
  to_location VARCHAR(160) NOT NULL,
  step_free TINYINT(1) NOT NULL DEFAULT 1,
  blocked TINYINT(1) NOT NULL DEFAULT 0,
  notes TEXT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_routes_place (place_id),
  CONSTRAINT fk_routes_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS facility_statuses (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  facility_type VARCHAR(40) NOT NULL,
  label VARCHAR(120) NULL,
  status ENUM('available', 'unavailable', 'under_maintenance', 'blocked', 'out_of_service', 'unknown') NOT NULL DEFAULT 'unknown',
  notes TEXT NULL,
  updated_by INT UNSIGNED NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_place_facility_status (place_id, facility_type),
  CONSTRAINT fk_status_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_status_user FOREIGN KEY (updated_by) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS facility_status_history (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  facility_type VARCHAR(40) NOT NULL,
  status VARCHAR(30) NOT NULL,
  notes TEXT NULL,
  changed_by INT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_status_history_place (place_id),
  CONSTRAINT fk_status_history_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_status_history_user FOREIGN KEY (changed_by) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sos_requests (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  emergency_type ENUM('medical', 'mobility', 'fire', 'evacuation', 'other') NOT NULL DEFAULT 'other',
  message TEXT NULL,
  contact_number VARCHAR(40) NULL,
  location_note VARCHAR(255) NULL,
  status ENUM('pending', 'accepted', 'assistance_provided', 'resolved', 'cancelled') NOT NULL DEFAULT 'pending',
  handled_by INT UNSIGNED NULL,
  handled_at DATETIME NULL,
  resolved_at DATETIME NULL,
  response_note TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_sos_place (place_id),
  KEY ix_sos_user (user_id),
  KEY ix_sos_status (status),
  CONSTRAINT fk_sos_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_sos_user FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_sos_handler FOREIGN KEY (handled_by) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS emergency_response_logs (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  sos_request_id INT UNSIGNED NOT NULL,
  responder_id INT UNSIGNED NULL,
  action VARCHAR(30) NOT NULL,
  previous_status VARCHAR(20) NULL,
  new_status VARCHAR(20) NULL,
  note TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_emergency_log_request (sos_request_id, created_at),
  KEY ix_emergency_log_action (action),
  CONSTRAINT fk_emergency_log_sos FOREIGN KEY (sos_request_id) REFERENCES sos_requests (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_emergency_log_responder FOREIGN KEY (responder_id) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS accessibility_breakdowns (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  mobility_score DECIMAL(5, 1) NULL,
  visual_score DECIMAL(5, 1) NULL,
  hearing_score DECIMAL(5, 1) NULL,
  emergency_score DECIMAL(5, 1) NULL,
  classification VARCHAR(40) NOT NULL DEFAULT 'Unverified',
  critical_flags JSON NULL,
  computed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_breakdown_place (place_id),
  CONSTRAINT fk_breakdown_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_feedback (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  place_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  category ENUM('broken_lift', 'blocked_ramp', 'inaccessible_exit', 'incorrect_information', 'suggestion', 'other') NOT NULL DEFAULT 'other',
  comment TEXT NOT NULL,
  status ENUM('pending', 'verified', 'rejected') NOT NULL DEFAULT 'pending',
  photo_id INT UNSIGNED NULL,
  reviewer_id INT UNSIGNED NULL,
  verification_notes TEXT NULL,
  reviewed_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_feedback_place (place_id),
  KEY ix_feedback_user (user_id),
  KEY ix_feedback_status (status),
  CONSTRAINT fk_feedback_place FOREIGN KEY (place_id) REFERENCES public_places (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_feedback_user FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_feedback_photo FOREIGN KEY (photo_id) REFERENCES uploaded_images (id)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_feedback_reviewer FOREIGN KEY (reviewer_id) REFERENCES users (id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Reference data -----------------------------------------------------------

INSERT IGNORE INTO categories (id, name, slug, description) VALUES
  (1, 'Hospital', 'hospital', 'Hospitals, clinics and primary health centres'),
  (2, 'College', 'college', 'Colleges, universities and campuses'),
  (3, 'Shopping Mall', 'shopping-mall', 'Shopping malls and retail centres'),
  (4, 'Restaurant', 'restaurant', 'Restaurants, cafes and food courts'),
  (5, 'Park', 'park', 'Public parks and gardens'),
  (6, 'Railway Station', 'railway-station', 'Railway and metro stations'),
  (7, 'Bus Stop', 'bus-stop', 'Bus stands and transit stops'),
  (8, 'Government Office', 'government-office', 'Government and civic offices');

INSERT IGNORE INTO accessibility_features (id, code, label, description, weight, sort_order) VALUES
  (1, 'ramp', 'Wheelchair ramp', 'A continuous ramp with a safe slope at the entrance.', 12, 1),
  (2, 'accessible_entrance', 'Wheelchair-accessible entrance', 'An entrance wide enough for a wheelchair without steps.', 12, 2),
  (3, 'elevator', 'Elevator or lift', 'A working lift that reaches all public floors.', 12, 3),
  (4, 'accessible_restroom', 'Accessible restroom', 'A restroom with grab bars, turning space and an accessible door.', 12, 4),
  (5, 'tactile_flooring', 'Tactile flooring', 'Tactile paths or warning strips for blind visitors.', 8, 5),
  (6, 'braille_signage', 'Braille signboards', 'Braille or tactile labels on signs and controls.', 8, 6),
  (7, 'reserved_parking', 'Reserved parking', 'Designated parking close to an accessible entrance.', 8, 7),
  (8, 'accessible_pathway', 'Accessible pathway', 'Step-free, even pathways connecting the main areas.', 12, 8),
  (9, 'handrails', 'Handrails', 'Handrails on ramps and staircases.', 8, 9),
  (10, 'wheelchair_facilities', 'Wheelchair-friendly facilities', 'Accessible seating, counters and service points.', 8, 10);

CREATE TABLE IF NOT EXISTS roles (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(40) NOT NULL,
  description VARCHAR(255) NULL,
  is_system TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_roles_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_roles (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_user_role (user_id, role_id),
  CONSTRAINT fk_user_roles_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
  CONSTRAINT fk_user_roles_role FOREIGN KEY (role_id) REFERENCES roles (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS audit_logs (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  actor_id INT UNSIGNED NULL,
  action VARCHAR(120) NOT NULL,
  entity_type VARCHAR(60) NOT NULL,
  entity_id INT UNSIGNED NULL,
  details TEXT NULL,
  ip_address VARCHAR(45) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_audit_actor (actor_id),
  KEY ix_audit_entity (entity_type, entity_id),
  KEY ix_audit_created (created_at),
  CONSTRAINT fk_audit_actor FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS institutions (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(180) NOT NULL,
  code VARCHAR(40) NOT NULL,
  institution_type VARCHAR(40) NOT NULL DEFAULT 'college',
  address VARCHAR(255) NOT NULL,
  city VARCHAR(120) NOT NULL,
  latitude DECIMAL(10, 7) NOT NULL,
  longitude DECIMAL(10, 7) NOT NULL,
  map_file VARCHAR(255) NULL,
  contact_name VARCHAR(120) NULL,
  contact_email VARCHAR(255) NULL,
  contact_phone VARCHAR(40) NULL,
  administrative_details TEXT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  created_by INT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_institutions_code (code),
  KEY ix_institutions_city (city),
  CONSTRAINT fk_institutions_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS campuses (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  institution_id INT UNSIGNED NOT NULL,
  name VARCHAR(160) NOT NULL,
  code VARCHAR(40) NOT NULL,
  address VARCHAR(255) NULL,
  latitude DECIMAL(10, 7) NOT NULL,
  longitude DECIMAL(10, 7) NOT NULL,
  campus_map VARCHAR(255) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_campus_institution_code (institution_id, code),
  CONSTRAINT fk_campus_institution FOREIGN KEY (institution_id) REFERENCES institutions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS buildings (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  campus_id INT UNSIGNED NOT NULL,
  name VARCHAR(180) NOT NULL,
  code VARCHAR(40) NOT NULL,
  building_type VARCHAR(40) NOT NULL DEFAULT 'other',
  address VARCHAR(255) NULL,
  latitude DECIMAL(10, 7) NULL,
  longitude DECIMAL(10, 7) NULL,
  image_file VARCHAR(255) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_building_campus_code (campus_id, code),
  KEY ix_buildings_type (building_type),
  CONSTRAINT fk_building_campus FOREIGN KEY (campus_id) REFERENCES campuses (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS floors (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  building_id INT UNSIGNED NOT NULL,
  number VARCHAR(20) NOT NULL,
  label VARCHAR(80) NULL,
  floor_plan VARCHAR(255) NULL,
  map_data TEXT NULL,
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_floor_building_number (building_id, number),
  CONSTRAINT fk_floor_building FOREIGN KEY (building_id) REFERENCES buildings (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rooms (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  floor_id INT UNSIGNED NOT NULL,
  number VARCHAR(40) NOT NULL,
  name VARCHAR(160) NULL,
  room_type VARCHAR(40) NOT NULL DEFAULT 'classroom',
  capacity INT NULL,
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_room_floor_number (floor_id, number),
  CONSTRAINT fk_room_floor FOREIGN KEY (floor_id) REFERENCES floors (id) ON DELETE CASCADE,
  CONSTRAINT chk_room_capacity CHECK (capacity IS NULL OR capacity >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS facilities (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  code VARCHAR(60) NOT NULL,
  name VARCHAR(180) NOT NULL,
  category VARCHAR(40) NOT NULL,
  description TEXT NULL,
  institution_id INT UNSIGNED NULL,
  campus_id INT UNSIGNED NULL,
  building_id INT UNSIGNED NULL,
  floor_id INT UNSIGNED NULL,
  room_id INT UNSIGNED NULL,
  place_id INT UNSIGNED NULL,
  availability VARCHAR(30) NOT NULL DEFAULT 'not_verified',
  `condition` VARCHAR(40) NULL,
  verified TINYINT(1) NOT NULL DEFAULT 0,
  last_verified_at DATETIME NULL,
  verified_by INT UNSIGNED NULL,
  last_updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  updated_by INT UNSIGNED NULL,
  notes TEXT NULL,
  active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_facilities_code (code),
  KEY ix_facilities_category (category),
  KEY ix_facilities_availability (availability),
  KEY ix_facilities_location (institution_id, campus_id, building_id),
  CONSTRAINT fk_facility_institution FOREIGN KEY (institution_id) REFERENCES institutions (id) ON DELETE CASCADE,
  CONSTRAINT fk_facility_campus FOREIGN KEY (campus_id) REFERENCES campuses (id) ON DELETE CASCADE,
  CONSTRAINT fk_facility_building FOREIGN KEY (building_id) REFERENCES buildings (id) ON DELETE CASCADE,
  CONSTRAINT fk_facility_floor FOREIGN KEY (floor_id) REFERENCES floors (id) ON DELETE SET NULL,
  CONSTRAINT fk_facility_room FOREIGN KEY (room_id) REFERENCES rooms (id) ON DELETE SET NULL,
  CONSTRAINT fk_facility_place FOREIGN KEY (place_id) REFERENCES public_places (id) ON DELETE CASCADE,
  CONSTRAINT fk_facility_verifier FOREIGN KEY (verified_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_facility_updater FOREIGN KEY (updated_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS facility_availability_history (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  facility_id INT UNSIGNED NOT NULL,
  previous_status VARCHAR(30) NULL,
  new_status VARCHAR(30) NOT NULL,
  reason VARCHAR(500) NULL,
  changed_by INT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_availability_history_facility (facility_id),
  KEY ix_availability_history_created (created_at),
  CONSTRAINT fk_availability_facility FOREIGN KEY (facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
  CONSTRAINT fk_availability_user FOREIGN KEY (changed_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS facility_evidence (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  facility_id INT UNSIGNED NOT NULL,
  uploaded_by INT UNSIGNED NULL,
  title VARCHAR(160) NULL,
  filename VARCHAR(255) NOT NULL,
  original_name VARCHAR(255) NULL,
  content_type VARCHAR(80) NULL,
  size INT NULL,
  evidence_type VARCHAR(40) DEFAULT 'photo',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_evidence_facility (facility_id),
  CONSTRAINT fk_evidence_facility FOREIGN KEY (facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
  CONSTRAINT fk_evidence_uploader FOREIGN KEY (uploaded_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS notifications (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id INT UNSIGNED NOT NULL,
  title VARCHAR(160) NOT NULL,
  message TEXT NOT NULL,
  category VARCHAR(40) NOT NULL DEFAULT 'facility',
  severity VARCHAR(20) NOT NULL DEFAULT 'info',
  link VARCHAR(255) NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_notifications_user_read (user_id, is_read),
  CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inspection_templates (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(180) NOT NULL,
  description TEXT NULL,
  category VARCHAR(40) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_inspection_templates_name (name),
  KEY ix_inspection_templates_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inspection_questions (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  template_id INT UNSIGNED NOT NULL,
  code VARCHAR(60) NOT NULL,
  prompt VARCHAR(500) NOT NULL,
  help_text TEXT NULL,
  severity VARCHAR(20) NOT NULL DEFAULT 'medium',
  sort_order INT NOT NULL DEFAULT 0,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  UNIQUE KEY uq_inspection_question_code (template_id, code),
  CONSTRAINT fk_inspection_question_template FOREIGN KEY (template_id) REFERENCES inspection_templates (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inspections (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  code VARCHAR(60) NOT NULL,
  title VARCHAR(180) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'scheduled',
  template_id INT UNSIGNED NOT NULL,
  facility_id INT UNSIGNED NOT NULL,
  place_id INT UNSIGNED NULL,
  assigned_to INT UNSIGNED NULL,
  created_by INT UNSIGNED NULL,
  scheduled_for DATETIME NULL,
  started_at DATETIME NULL,
  completed_at DATETIME NULL,
  score INT NULL,
  summary TEXT NULL,
  recommendation TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_inspections_code (code),
  KEY ix_inspections_status (status),
  KEY ix_inspections_facility (facility_id),
  KEY ix_inspections_assignee (assigned_to),
  KEY ix_inspections_scheduled (scheduled_for),
  CONSTRAINT fk_inspection_template FOREIGN KEY (template_id) REFERENCES inspection_templates (id) ON DELETE RESTRICT,
  CONSTRAINT fk_inspection_facility FOREIGN KEY (facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
  CONSTRAINT fk_inspection_place FOREIGN KEY (place_id) REFERENCES public_places (id) ON DELETE SET NULL,
  CONSTRAINT fk_inspection_assignee FOREIGN KEY (assigned_to) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_inspection_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT chk_inspection_score CHECK (score IS NULL OR score BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inspection_responses (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  inspection_id INT UNSIGNED NOT NULL,
  question_id INT UNSIGNED NOT NULL,
  status VARCHAR(20) NOT NULL,
  note TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_inspection_response (inspection_id, question_id),
  KEY ix_inspection_responses_status (status),
  CONSTRAINT fk_response_inspection FOREIGN KEY (inspection_id) REFERENCES inspections (id) ON DELETE CASCADE,
  CONSTRAINT fk_response_question FOREIGN KEY (question_id) REFERENCES inspection_questions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inspection_findings (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  inspection_id INT UNSIGNED NOT NULL,
  question_id INT UNSIGNED NULL,
  title VARCHAR(180) NOT NULL,
  description TEXT NULL,
  severity VARCHAR(20) NOT NULL DEFAULT 'medium',
  recommendation TEXT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'open',
  evidence_file VARCHAR(255) NULL,
  created_by INT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_inspection_findings_inspection (inspection_id),
  KEY ix_inspection_findings_severity (severity),
  KEY ix_inspection_findings_status (status),
  CONSTRAINT fk_finding_inspection FOREIGN KEY (inspection_id) REFERENCES inspections (id) ON DELETE CASCADE,
  CONSTRAINT fk_finding_question FOREIGN KEY (question_id) REFERENCES inspection_questions (id) ON DELETE SET NULL,
  CONSTRAINT fk_finding_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO inspection_templates (name, description, category, is_active)
VALUES ('Accessibility baseline inspection', 'Baseline checklist for public and campus accessibility inspections.', 'accessibility', 1);

INSERT IGNORE INTO inspection_questions (template_id, code, prompt, severity, sort_order, is_active)
SELECT id, 'step_free_entrance', 'Is there a step-free route into the main entrance?', 'high', 1, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'entrance_width', 'Is the entrance wide enough for a wheelchair user?', 'high', 2, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'ramp_gradient', 'Does any ramp have a safe gradient and handrails?', 'high', 3, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'lift_operation', 'Is the lift available and operable without assistance?', 'critical', 4, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'corridor_clearance', 'Are corridors free of obstacles and wide enough to pass?', 'medium', 5, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'accessible_restroom', 'Is an accessible restroom available and usable?', 'high', 6, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'visible_signage', 'Are signs high-contrast, large-print and easy to follow?', 'medium', 7, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'emergency_exit', 'Is the emergency exit route accessible and unobstructed?', 'critical', 8, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'emergency_alarm', 'Are visual and audible emergency alarms present?', 'critical', 9, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection'
UNION ALL SELECT id, 'staff_assistance', 'Is staff assistance available when requested?', 'medium', 10, 1 FROM inspection_templates WHERE name = 'Accessibility baseline inspection';

CREATE TABLE IF NOT EXISTS maintenance_requests (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  code VARCHAR(60) NOT NULL,
  title VARCHAR(180) NOT NULL,
  description TEXT NULL,
  facility_id INT UNSIGNED NOT NULL,
  finding_id INT UNSIGNED NULL,
  report_id INT UNSIGNED NULL,
  created_by INT UNSIGNED NULL,
  assigned_to INT UNSIGNED NULL,
  priority VARCHAR(20) NOT NULL DEFAULT 'medium',
  status VARCHAR(20) NOT NULL DEFAULT 'open',
  source VARCHAR(20) NOT NULL DEFAULT 'manual',
  due_at DATETIME NULL,
  started_at DATETIME NULL,
  resolved_at DATETIME NULL,
  verified_at DATETIME NULL,
  resolution_note TEXT NULL,
  reject_reason TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_maintenance_requests_code (code),
  KEY ix_maintenance_status (status),
  KEY ix_maintenance_priority (priority),
  KEY ix_maintenance_facility (facility_id),
  KEY ix_maintenance_assignee (assigned_to),
  KEY ix_maintenance_due (due_at),
  CONSTRAINT fk_maintenance_facility FOREIGN KEY (facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
  CONSTRAINT fk_maintenance_finding FOREIGN KEY (finding_id) REFERENCES inspection_findings (id) ON DELETE SET NULL,
  CONSTRAINT fk_maintenance_report FOREIGN KEY (report_id) REFERENCES user_reports (id) ON DELETE SET NULL,
  CONSTRAINT fk_maintenance_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_maintenance_assignee FOREIGN KEY (assigned_to) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS maintenance_updates (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  request_id INT UNSIGNED NOT NULL,
  author_id INT UNSIGNED NULL,
  update_type VARCHAR(30) NOT NULL DEFAULT 'note',
  message TEXT NULL,
  old_status VARCHAR(20) NULL,
  new_status VARCHAR(20) NULL,
  evidence_file VARCHAR(255) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_maintenance_updates_request (request_id),
  CONSTRAINT fk_maintenance_update_request FOREIGN KEY (request_id) REFERENCES maintenance_requests (id) ON DELETE CASCADE,
  CONSTRAINT fk_maintenance_update_author FOREIGN KEY (author_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO roles (name, description, is_system) VALUES
  ('super_admin', 'Full system administration', 1),
  ('institution_admin', 'Manages institutions and campuses', 1),
  ('campus_manager', 'Manages campus infrastructure', 1),
  ('accessibility_inspector', 'Verifies accessibility information', 1),
  ('maintenance_staff', 'Handles maintenance tasks', 1),
  ('emergency_staff', 'Handles assistance requests', 1),
  ('student', 'Student portal access', 1),
  ('visitor', 'General visitor access', 1);

-- The first administrator is created by the Python seeder because passwords use
-- Werkzeug scrypt hashes. Run: flask --app run seed  (after setting DATABASE_URL).
