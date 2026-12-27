CREATE DATABASE IF NOT EXISTS `training_synthetic_demo` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `training_synthetic_demo`;

CREATE TABLE `courses` (
  `course_id` int unsigned NOT NULL AUTO_INCREMENT,
  `course_code` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `course_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`course_id`),
  UNIQUE KEY `uq_courses_code_name` (`course_code`,`course_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `employees` (
  `employee_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `employee_code` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`employee_id`),
  UNIQUE KEY `uq_employees_code` (`employee_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `organizations` (
  `organization_id` int unsigned NOT NULL AUTO_INCREMENT,
  `organization_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`organization_id`),
  UNIQUE KEY `uq_organizations_name` (`organization_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `training_records` (
  `record_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `employee_id` bigint unsigned NOT NULL,
  `course_id` int unsigned NOT NULL,
  `organization_id` int unsigned NOT NULL,
  `start_datetime` datetime(6) NOT NULL,
  `end_datetime` datetime(6) NOT NULL,
  `status` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `source_row_number` int unsigned NOT NULL,
  PRIMARY KEY (`record_id`),
  UNIQUE KEY `uq_training_source_row` (`source_row_number`),
  KEY `idx_training_employee` (`employee_id`),
  KEY `idx_training_course` (`course_id`),
  KEY `idx_training_organization` (`organization_id`),
  KEY `idx_training_status` (`status`),
  KEY `idx_training_start_datetime` (`start_datetime`),
  KEY `idx_training_org_status` (`organization_id`,`status`),
  KEY `idx_training_course_status` (`course_id`,`status`),
  CONSTRAINT `fk_training_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`course_id`),
  CONSTRAINT `fk_training_employee` FOREIGN KEY (`employee_id`) REFERENCES `employees` (`employee_id`),
  CONSTRAINT `fk_training_organization` FOREIGN KEY (`organization_id`) REFERENCES `organizations` (`organization_id`),
  CONSTRAINT `chk_training_status` CHECK ((`status` in (_utf8mb4'Tamamlandı',_utf8mb4'Devam ediyor',_utf8mb4'Başlamadı')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
