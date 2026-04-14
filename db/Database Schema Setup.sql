```sql
-- =====================================================
-- MTP MODULE MANAGER - DATABASE SCHEMA SETUP
-- =====================================================
-- Purpose: Store MTP modules, PEAs, services, and operational data
-- Database: SQLite (default) / PostgreSQL / MySQL compatible
-- Version: 1.0.0
-- =====================================================

-- =====================================================
-- DROP EXISTING TABLES (for clean reinstall)
-- =====================================================

DROP TABLE IF EXISTS process_values;
DROP TABLE IF EXISTS service_commands;
DROP TABLE IF EXISTS service_states;
DROP TABLE IF EXISTS services;
DROP TABLE IF EXISTS module_dependencies;
DROP TABLE IF EXISTS pea_modules;
DROP TABLE IF EXISTS ignition_modules;
DROP TABLE IF EXISTS upload_history;
DROP TABLE IF EXISTS deployment_logs;
DROP TABLE IF EXISTS system_config;
DROP TABLE IF EXISTS audit_log;

-- =====================================================
-- CORE TABLES
-- =====================================================

-- Main Ignition Modules table
CREATE TABLE ignition_modules (
    module_id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_name VARCHAR(255) NOT NULL UNIQUE,
    module_version VARCHAR(50) NOT NULL,
    vendor VARCHAR(255),
    description TEXT,
    file_path VARCHAR(512),
    file_hash VARCHAR(64),
    file_size INTEGER,
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'uploaded',
    deployment_date TIMESTAMP,
    gateway_status VARCHAR(50),
    created_by VARCHAR(100),
    last_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_status CHECK (status IN ('uploaded', 'validated', 'deployed', 'active', 'stopped', 'error', 'uninstalled'))
);

-- Process Equipment Assemblies (PEAs)
CREATE TABLE pea_modules (
    pea_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pea_name VARCHAR(255) NOT NULL UNIQUE,
    pea_version VARCHAR(50) NOT NULL,
    vendor VARCHAR(255),
    description TEXT,
    aml_file_path VARCHAR(512),
    mtp_file_path VARCHAR(512),
    file_hash VARCHAR(64),
    module_id INTEGER,
    equipment_type VARCHAR(100),
    process_category VARCHAR(100),
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    validation_status VARCHAR(50) DEFAULT 'pending',
    validation_errors TEXT,
    deployment_status VARCHAR(50) DEFAULT 'not_deployed',
    opcua_namespace VARCHAR(255),
    opcua_endpoint VARCHAR(512),
    created_by VARCHAR(100),
    last_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (module_id) REFERENCES ignition_modules(module_id) ON DELETE SET NULL,
    CONSTRAINT chk_validation CHECK (validation_status IN ('pending', 'valid', 'invalid', 'warning')),
    CONSTRAINT chk_deployment CHECK (deployment_status IN ('not_deployed', 'deploying', 'deployed', 'failed', 'retired'))
);

-- Services within PEAs
CREATE TABLE services (
    service_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pea_id INTEGER NOT NULL,
    service_name VARCHAR(255) NOT NULL,
    service_type VARCHAR(100),
    description TEXT,
    current_state VARCHAR(50) DEFAULT 'IDLE',
    current_command INTEGER DEFAULT 0,
    is_enabled BOOLEAN DEFAULT 1,
    is_interlocked BOOLEAN DEFAULT 0,
    interlock_reason TEXT,
    opcua_node_id VARCHAR(255),
    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_state_change TIMESTAMP,
    execution_count INTEGER DEFAULT 0,
    error_count INTEGER DEFAULT 0,
    last_error TEXT,
    FOREIGN KEY (pea_id) REFERENCES pea_modules(pea_id) ON DELETE CASCADE,
    CONSTRAINT uq_service_name UNIQUE (pea_id, service_name),
    CONSTRAINT chk_state CHECK (current_state IN ('IDLE', 'STARTING', 'EXECUTE', 'COMPLETING', 'COMPLETED', 'PAUSING', 'PAUSED', 'RESUMING', 'HOLDING', 'HELD', 'UNHOLDING', 'STOPPING', 'STOPPED', 'ABORTING', 'ABORTED', 'RESETTING'))
);

-- Service State History
CREATE TABLE service_states (
    state_id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_id INTEGER NOT NULL,
    previous_state VARCHAR(50),
    new_state VARCHAR(50) NOT NULL,
    command_issued INTEGER,
    transition_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    transition_duration_ms INTEGER,
    user_initiated VARCHAR(100),
    automation_initiated BOOLEAN DEFAULT 0,
    transition_successful BOOLEAN DEFAULT 1,
    error_message TEXT,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE CASCADE
);

-- Service Commands Log
CREATE TABLE service_commands (
    command_id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_id INTEGER NOT NULL,
    command_code INTEGER NOT NULL,
    command_name VARCHAR(100),
    command_source VARCHAR(100),
    issued_by VARCHAR(100),
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    executed_at TIMESTAMP,
    completed_at TIMESTAMP,
    status VARCHAR(50) DEFAULT 'pending',
    result_code INTEGER,
    result_message TEXT,
    parameters TEXT,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE CASCADE,
    CONSTRAINT chk_cmd_status CHECK (status IN ('pending', 'executing', 'completed', 'failed', 'cancelled', 'timeout'))
);

-- Process Values (Analog/Digital I/O)
CREATE TABLE process_values (
    pv_id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_id INTEGER NOT NULL,
    pv_name VARCHAR(255) NOT NULL,
    pv_type VARCHAR(50),
    data_type VARCHAR(50),
    current_value REAL,
    string_value TEXT,
    unit VARCHAR(50),
    min_value REAL,
    max_value REAL,
    setpoint REAL,
    is_input BOOLEAN DEFAULT 1,
    is_output BOOLEAN DEFAULT 0,
    opcua_node_id VARCHAR(255),
    tag_path VARCHAR(512),
    last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    quality_code INTEGER DEFAULT 192,
    is_interlocked BOOLEAN DEFAULT 0,
    interlock_limit REAL,
    alarm_enabled BOOLEAN DEFAULT 0,
    alarm_high REAL,
    alarm_low REAL,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE CASCADE,
    CONSTRAINT uq_pv_name UNIQUE (service_id, pv_name),
    CONSTRAINT chk_pv_type CHECK (pv_type IN ('analog_input', 'analog_output', 'digital_input', 'digital_output', 'setpoint', 'status'))
);

-- Module Dependencies
CREATE TABLE module_dependencies (
    dependency_id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id INTEGER NOT NULL,
    depends_on_module_id INTEGER NOT NULL,
    dependency_type VARCHAR(50),
    minimum_version VARCHAR(50),
    is_required BOOLEAN DEFAULT 1,
    FOREIGN KEY (module_id) REFERENCES ignition_modules(module_id) ON DELETE CASCADE,
    FOREIGN KEY (depends_on_module_id) REFERENCES ignition_modules(module_id) ON DELETE CASCADE,
    CONSTRAINT chk_dep_type CHECK (dependency_type IN ('runtime', 'build', 'optional'))
);

-- Upload History
CREATE TABLE upload_history (
    upload_id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(50),
    file_size INTEGER,
    file_hash VARCHAR(64),
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    uploaded_by VARCHAR(100),
    source_ip VARCHAR(45),
    validation_status VARCHAR(50),
    processing_status VARCHAR(50),
    error_message TEXT,
    module_id INTEGER,
    pea_id INTEGER,
    FOREIGN KEY (module_id) REFERENCES ignition_modules(module_id) ON DELETE SET NULL,
    FOREIGN KEY (pea_id) REFERENCES pea_modules(pea_id) ON DELETE SET NULL,
    CONSTRAINT chk_file_type CHECK (file_type IN ('modl', 'aml', 'mtp', 'pea', 'zip', 'xml', 'json'))
);

-- Deployment Logs
CREATE TABLE deployment_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id INTEGER,
    pea_id INTEGER,
    deployment_type VARCHAR(50),
    deployment_action VARCHAR(100),
    gateway_url VARCHAR(255),
    initiated_by VARCHAR(100),
    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    end_time TIMESTAMP,
    status VARCHAR(50),
    error_code VARCHAR(50),
    error_message TEXT,
    rollback_available BOOLEAN DEFAULT 0,
    log_details TEXT,
    FOREIGN KEY (module_id) REFERENCES ignition_modules(module_id) ON DELETE SET NULL,
    FOREIGN KEY (pea_id) REFERENCES pea_modules(pea_id) ON DELETE SET NULL,
    CONSTRAINT chk_deploy_type CHECK (deployment_type IN ('initial', 'update', 'rollback', 'uninstall', 'restart')),
    CONSTRAINT chk_deploy_status CHECK (status IN ('started', 'in_progress', 'completed', 'failed', 'cancelled'))
);

-- System Configuration
CREATE TABLE system_config (
    config_id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_key VARCHAR(100) NOT NULL UNIQUE,
    config_value TEXT,
    config_type VARCHAR(50) DEFAULT 'string',
    description TEXT,
    is_sensitive BOOLEAN DEFAULT 0,
    last_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    modified_by VARCHAR(100),
    CONSTRAINT chk_config_type CHECK (config_type IN ('string', 'integer', 'boolean', 'json', 'password'))
);

-- Audit Log
CREATE TABLE audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    event_type VARCHAR(100),
    user_name VARCHAR(100),
    source_ip VARCHAR(45),
    action VARCHAR(255),
    target_type VARCHAR(50),
    target_id INTEGER,
    old_value TEXT,
    new_value TEXT,
    success BOOLEAN DEFAULT 1,
    error_message TEXT,
    session_id VARCHAR(100),
    CONSTRAINT chk_event_type CHECK (event_type IN ('login', 'logout', 'upload', 'deploy', 'delete', 'config_change', 'command', 'state_change', 'alarm'))
);

-- =====================================================
-- INDEXES FOR PERFORMANCE
-- =====================================================

CREATE INDEX idx_modules_status ON ignition_modules(status);
CREATE INDEX idx_modules_name ON ignition_modules(module_name);
CREATE INDEX idx_pea_validation ON pea_modules(validation_status);
CREATE INDEX idx_pea_deployment ON pea_modules(deployment_status);
CREATE INDEX idx_services_state ON services(current_state);
CREATE INDEX idx_services_pea ON services(pea_id);
CREATE INDEX idx_service_states_time ON service_states(transition_time);
CREATE INDEX idx_commands_status ON service_commands(status);
CREATE INDEX idx_commands_issued ON service_commands(issued_at);
CREATE INDEX idx_pv_update ON process_values(last_update);
CREATE INDEX idx_pv_service ON process_values(service_id);
CREATE INDEX idx_upload_date ON upload_history(upload_date);
CREATE INDEX idx_upload_type ON upload_history(file_type);
CREATE INDEX idx_deploy_time ON deployment_logs(start_time);
CREATE INDEX idx_audit_time ON audit_log(event_timestamp);
CREATE INDEX idx_audit_user ON audit_log(user_name);
CREATE INDEX idx_audit_type ON audit_log(event_type);

-- =====================================================
-- INITIAL SYSTEM CONFIGURATION
-- =====================================================

INSERT INTO system_config (config_key, config_value, config_type, description) VALUES
('gateway_url', 'http://localhost:8088', 'string', 'Ignition Gateway URL'),
('gateway_username', 'admin', 'string', 'Gateway admin username'),
('gateway_password', '', 'password', 'Gateway admin password (encrypted)'),
('opcua_endpoint', 'opc.tcp://localhost:62541', 'string', 'OPC UA Server endpoint'),
('opcua_namespace', 'MTP', 'string', 'OPC UA namespace for MTP modules'),
('upload_directory', './uploads', 'string', 'Directory for uploaded files'),
('module_directory', './modules', 'string', 'Directory for extracted modules'),
('auto_validate', 'true', 'boolean', 'Automatically validate uploads'),
('auto_deploy', 'false', 'boolean', 'Automatically deploy validated modules'),
('max_upload_size_mb', '100', 'integer', 'Maximum upload file size in MB'),
('session_timeout_minutes', '30', 'integer', 'User session timeout'),
('enable_audit_log', 'true', 'boolean', 'Enable detailed audit logging'),
('log_retention_days', '90', 'integer', 'Days to retain logs'),
('backup_before_deploy', 'true', 'boolean', 'Create backup before deployment'),
('allow_unsigned_modules', 'false', 'boolean', 'Allow unsigned module deployment (dev only)');

-- =====================================================
-- VIEWS FOR COMMON QUERIES
-- =====================================================

-- View: Active Modules Summary
CREATE VIEW v_active_modules AS
SELECT 
    m.module_id,
    m.module_name,
    m.module_version,
    m.vendor,
    m.status,
    m.gateway_status,
    COUNT(DISTINCT p.pea_id) as pea_count,
    COUNT(DISTINCT s.service_id) as service_count,
    m.deployment_date
FROM ignition_modules m
LEFT JOIN pea_modules p ON m.module_id = p.module_id
LEFT JOIN services s ON p.pea_id = s.pea_id
WHERE m.status IN ('deployed', 'active')
GROUP BY m.module_id;

-- View: Service Status Overview
CREATE VIEW v_service_status AS
SELECT 
    s.service_id,
    p.pea_name,
    s.service_name,
    s.current_state,
    s.is_enabled,
    s.is_interlocked,
    s.execution_count,
    s.error_count,
    s.last_state_change,
    COUNT(pv.pv_id) as process_value_count
FROM services s
JOIN pea_modules p ON s.pea_id = p.pea_id
LEFT JOIN process_values pv ON s.service_id = pv.service_id
GROUP BY s.service_id;

-- View: Recent Deployments
CREATE VIEW v_recent_deployments AS
SELECT 
    dl.log_id,
    COALESCE(m.module_name, p.pea_name) as name,
    dl.deployment_type,
    dl.deployment_action,
    dl.initiated_by,
    dl.start_time,
    dl.end_time,
    dl.status,
    ROUND((JULIANDAY(dl.end_time) - JULIANDAY(dl.start_time)) * 86400, 2) as duration_seconds
FROM deployment_logs dl
LEFT JOIN ignition_modules m ON dl.module_id = m.module_id
LEFT JOIN pea_modules p ON dl.pea_id = p.pea_id
ORDER BY dl.start_time DESC
LIMIT 50;

-- View: Upload Statistics
CREATE VIEW v_upload_stats AS
SELECT 
    file_type,
    COUNT(*) as total_uploads,
    SUM(file_size) as total_size_bytes,
    AVG(file_size) as avg_size_bytes,
    SUM(CASE WHEN validation_status = 'valid' THEN 1 ELSE 0 END) as valid_count,
    SUM(CASE WHEN validation_status = 'invalid' THEN 1 ELSE 0 END) as invalid_count,
    MIN(upload_date) as first_upload,
    MAX(upload_date) as last_upload
FROM upload_history
GROUP BY file_type;

-- View: Process Value Alarms
CREATE VIEW v_active_alarms AS
SELECT 
    pv.pv_id,
    s.service_name,
    p.pea_name,
    pv.pv_name,
    pv.current_value,
    pv.alarm_high,
    pv.alarm_low,
    pv.unit,
    pv.last_update,
    CASE 
        WHEN pv.current_value > pv.alarm_high THEN 'HIGH'
        WHEN pv.current_value < pv.alarm_low THEN 'LOW'
        ELSE 'NORMAL'
    END as alarm_status
FROM process_values pv
JOIN services s ON pv.service_id = s.service_id
JOIN pea_modules p ON s.pea_id = p.pea_id
WHERE pv.alarm_enabled = 1
  AND (pv.current_value > pv.alarm_high OR pv.current_value < pv.alarm_low);

-- =====================================================
-- TRIGGERS FOR AUTOMATED OPERATIONS
-- =====================================================

-- Trigger: Update last_modified on module changes
CREATE TRIGGER trg_modules_update
AFTER UPDATE ON ignition_modules
FOR EACH ROW
BEGIN
    UPDATE ignition_modules 
    SET last_modified = CURRENT_TIMESTAMP 
    WHERE module_id = NEW.module_id;
END;

-- Trigger: Log state changes
CREATE TRIGGER trg_service_state_change
AFTER UPDATE OF current_state ON services
FOR EACH ROW
WHEN OLD.current_state != NEW.current_state
BEGIN
    INSERT INTO service_states (
        service_id, 
        previous_state, 
        new_state, 
        command_issued,
        transition_time
    ) VALUES (
        NEW.service_id,
        OLD.current_state,
        NEW.current_state,
        NEW.current_command,
        CURRENT_TIMESTAMP
    );
    
    UPDATE services 
    SET last_state_change = CURRENT_TIMESTAMP 
    WHERE service_id = NEW.service_id;
END;

-- Trigger: Audit log for module deployment
CREATE TRIGGER trg_audit_deployment
AFTER INSERT ON deployment_logs
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (
        event_type,
        user_name,
        action,
        target_type,
        target_id,
        success
    ) VALUES (
        'deploy',
        NEW.initiated_by,
        NEW.deployment_action,
        CASE WHEN NEW.module_id IS NOT NULL THEN 'module' ELSE 'pea' END,
        COALESCE(NEW.module_id, NEW.pea_id),
        CASE WHEN NEW.status = 'completed' THEN 1 ELSE 0 END
    );
END;

-- Trigger: Update process value timestamp
CREATE TRIGGER trg_pv_update
AFTER UPDATE OF current_value ON process_values
FOR EACH ROW
BEGIN
    UPDATE process_values 
    SET last_update = CURRENT_TIMESTAMP 
    WHERE pv_id = NEW.pv_id;
END;

-- =====================================================
-- STORED PROCEDURES (SQLite compatible functions)
-- =====================================================

-- Note: SQLite doesn't support stored procedures, but these are
-- SQL statements you can use in your Python code

-- Get Module Statistics
-- SELECT * FROM v_active_modules;

-- Get Service Health
-- SELECT 
--     COUNT(*) as total_services,
--     SUM(CASE WHEN current_state = 'EXECUTE' THEN 1 ELSE 0 END) as running,
--     SUM(CASE WHEN current_state = 'IDLE' THEN 1 ELSE 0 END) as idle,
--     SUM(CASE WHEN is_interlocked = 1 THEN 1 ELSE 0 END) as interlocked,
--     SUM(error_count) as total_errors
-- FROM services;

-- Get Recent Errors
-- SELECT 
--     s.service_name,
--     s.last_error,
--     s.last_state_change,
--     s.error_count
-- FROM services s
-- WHERE s.error_count > 0
-- ORDER BY s.last_state_change DESC
-- LIMIT 10;

-- =====================================================
-- DATA CLEANUP PROCEDURES
-- =====================================================

-- Delete old audit logs (run periodically)
-- DELETE FROM audit_log 
-- WHERE event_timestamp < datetime('now', '-90 days');

-- Delete old state history (run periodically)
-- DELETE FROM service_states 
-- WHERE transition_time < datetime('now', '-30 days');

-- Delete old upload history (run periodically)
-- DELETE FROM upload_history 
-- WHERE upload_date < datetime('now', '-180 days')
--   AND processing_status = 'completed';

-- =====================================================
-- SAMPLE DATA FOR TESTING
-- =====================================================

-- Insert test module
INSERT INTO ignition_modules (
    module_name, 
    module_version, 
    vendor, 
    description, 
    status
) VALUES (
    'Test-Heater-PEA',
    '1.0.0',
    'Test Vendor',
    'Sample heater module for testing',
    'uploaded'
);

-- Insert test PEA
INSERT INTO pea_modules (
    pea_name,
    pea_version,
    vendor,
    description,
    module_id,
    equipment_type,
    validation_status
) VALUES (
    'TestHeater',
    '1.0.0',
    'Test Vendor',
    'Test heating equipment',
    1,
    'Heater',
    'valid'
);

-- Insert test service
INSERT INTO services (
    pea_id,
    service_name,
    service_type,
    description,
    current_state
) VALUES (
    1,
    'HeatingService',
    'AnalogControl',
    'Temperature control service',
    'IDLE'
);

-- Insert test process values
INSERT INTO process_values (
    service_id,
    pv_name,
    pv_type,
    data_type,
    current_value,
    unit,
    min_value,
    max_value,
    is_input
) VALUES 
(1, 'Temperature', 'analog_input', 'float', 25.0, '°C', 0.0, 200.0, 1),
(1, 'Setpoint', 'setpoint', 'float', 50.0, '°C', 0.0, 200.0, 0),
(1, 'Enable', 'digital_input', 'boolean', 0, '', 0, 1, 1);

-- =====================================================
-- VERIFICATION QUERIES
-- =====================================================

-- Verify all tables were created
-- SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;

-- Verify indexes
-- SELECT name FROM sqlite_master WHERE type='index' ORDER BY name;

-- Verify views
-- SELECT name FROM sqlite_master WHERE type='view' ORDER BY name;

-- Verify triggers
-- SELECT name FROM sqlite_master WHERE type='trigger' ORDER BY name;

-- Count records in each table
-- SELECT 
--     'ignition_modules' as table_name, COUNT(*) as row_count FROM ignition_modules
-- UNION ALL SELECT 'pea_modules', COUNT(*) FROM pea_modules
-- UNION ALL SELECT 'services', COUNT(*) FROM services
-- UNION ALL SELECT 'process_values', COUNT(*) FROM process_values
-- UNION ALL SELECT 'system_config', COUNT(*) FROM system_config;

-- =====================================================
-- DATABASE INITIALIZATION COMPLETE
-- =====================================================

-- Run this script to initialize the database:
-- sqlite3 mtp_modules.db < database_schema_setup.sql

-- For PostgreSQL, modify AUTOINCREMENT to SERIAL
-- For MySQL, modify data types as needed

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

SELECT 'Database schema initialized successfully!' as status;
```