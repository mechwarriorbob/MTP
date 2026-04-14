import system.perspective
import system.tag
import system.db
from datetime import datetime
import json

# Ignition Perspective MTP Dashboard - Main View Component
# This creates a comprehensive GUI for MTP module management and PEA upload

class MTPDashboardController:
    """Controller for MTP Dashboard operations"""
    
    def __init__(self):
        self.logger = system.util.getLogger("MTP.Dashboard")
        self.upload_path = "C:/Program Files/Inductive Automation/Ignition/user-lib/uploads/mtp/"
        
    def upload_pea_file(self, file_data, filename):
        """Upload PEA (Process Equipment Assembly) file"""
        try:
            file_path = self.upload_path + filename
            
            # Validate file type
            valid_extensions = ['.aml', '.xml', '.mtp', '.pea', '.zip']
            if not any(filename.lower().endswith(ext) for ext in valid_extensions):
                return {"success": False, "message": "Invalid file type. Must be AML, XML, MTP, PEA, or ZIP"}
            
            # Save file
            with open(file_path, 'wb') as f:
                f.write(file_data)
            
            # Parse PEA metadata
            metadata = self.parse_pea_metadata(file_path)
            
            # Store in database
            self.store_module_metadata(metadata, file_path)
            
            self.logger.info("PEA file uploaded: " + filename)
            return {"success": True, "message": "File uploaded successfully", "metadata": metadata}
            
        except Exception as e:
            self.logger.error("Upload failed: " + str(e))
            return {"success": False, "message": str(e)}
    
    def parse_pea_metadata(self, file_path):
        """Extract metadata from PEA/AML file"""
        import xml.etree.ElementTree as ET
        
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            # Extract AutomationML/MTP metadata
            metadata = {
                "module_name": root.get("FileName", "Unknown"),
                "version": root.get("SchemaVersion", "1.0"),
                "vendor": self.find_element_value(root, "VendorName"),
                "device_type": self.find_element_value(root, "DeviceType"),
                "services": self.extract_services(root),
                "upload_date": datetime.now().isoformat(),
                "status": "uploaded"
            }
            
            return metadata
            
        except Exception as e:
            self.logger.error("Failed to parse PEA metadata: " + str(e))
            return {
                "module_name": file_path.split('/')[-1],
                "version": "unknown",
                "vendor": "unknown",
                "upload_date": datetime.now().isoformat(),
                "status": "error"
            }
    
    def find_element_value(self, root, tag_name):
        """Helper to find element value in XML"""
        for elem in root.iter():
            if tag_name in elem.tag:
                return elem.text or elem.get('Value', 'N/A')
        return "N/A"
    
    def extract_services(self, root):
        """Extract service definitions from MTP file"""
        services = []
        for elem in root.iter():
            if 'Service' in elem.tag:
                service = {
                    "name": elem.get('Name', 'Unknown'),
                    "type": elem.get('Type', 'Generic'),
                    "state": "idle"
                }
                services.append(service)
        return services
    
    def store_module_metadata(self, metadata, file_path):
        """Store module metadata in database"""
        query = """
            INSERT INTO mtp_modules 
            (module_name, version, vendor, device_type, services, file_path, upload_date, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        params = [
            metadata.get("module_name"),
            metadata.get("version"),
            metadata.get("vendor"),
            metadata.get("device_type"),
            json.dumps(metadata.get("services", [])),
            file_path,
            metadata.get("upload_date"),
            metadata.get("status")
        ]
        
        system.db.runPrepUpdate(query, params)
    
    def get_installed_modules(self):
        """Retrieve all installed MTP modules"""
        query = "SELECT * FROM mtp_modules ORDER BY upload_date DESC"
        return system.dataset.toPyDataSet(system.db.runQuery(query))
    
    def deploy_module(self, module_id):
        """Deploy MTP module to Ignition"""
        try:
            # Get module info
            query = "SELECT * FROM mtp_modules WHERE id = ?"
            result = system.db.runPrepQuery(query, [module_id])
            
            if result.getRowCount() == 0:
                return {"success": False, "message": "Module not found"}
            
            row = result.getRow(0)
            file_path = row['file_path']
            module_name = row['module_name']
            
            # Load module configuration
            config = self.load_module_config(file_path)
            
            # Create tag provider structure
            self.create_tag_structure(module_name, config)
            
            # Register OPC UA endpoints
            self.register_opcua_endpoints(module_name, config)
            
            # Update status
            update_query = "UPDATE mtp_modules SET status = 'deployed' WHERE id = ?"
            system.db.runPrepUpdate(update_query, [module_id])
            
            self.logger.info("Module deployed: " + module_name)
            return {"success": True, "message": "Module deployed successfully"}
            
        except Exception as e:
            self.logger.error("Deployment failed: " + str(e))
            return {"success": False, "message": str(e)}
    
    def load_module_config(self, file_path):
        """Load configuration from MTP file"""
        import xml.etree.ElementTree as ET
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        config = {
            "services": [],
            "process_values": [],
            "interlocks": []
        }
        
        # Parse services
        for service in root.iter():
            if 'Service' in service.tag:
                config["services"].append({
                    "name": service.get('Name'),
                    "type": service.get('Type'),
                    "parameters": self.parse_service_parameters(service)
                })
        
        return config
    
    def parse_service_parameters(self, service_element):
        """Parse service parameters from XML"""
        parameters = []
        for param in service_element:
            if 'Parameter' in param.tag or 'ProcessValue' in param.tag:
                parameters.append({
                    "name": param.get('Name'),
                    "dataType": param.get('DataType'),
                    "unit": param.get('Unit'),
                    "min": param.get('Min'),
                    "max": param.get('Max')
                })
        return parameters
    
    def create_tag_structure(self, module_name, config):
        """Create Ignition tag structure for module"""
        base_path = "[default]MTP/" + module_name
        
        # Create module folder
        system.tag.addTag(
            parentPath="[default]MTP",
            name=module_name,
            tagType="Folder"
        )
        
        # Create service tags
        for service in config.get("services", []):
            service_path = base_path + "/Services/" + service["name"]
            
            # Service control tags
            tags = [
                {"name": "Command", "dataType": "Int4", "value": 0},
                {"name": "State", "dataType": "Int4", "value": 0},
                {"name": "StateText", "dataType": "String", "value": "Idle"},
                {"name": "SourceMode", "dataType": "Int4", "value": 0}
            ]
            
            for tag_def in tags:
                system.tag.addTag(
                    parentPath=service_path,
                    name=tag_def["name"],
                    tagType="Memory",
                    dataType=tag_def["dataType"],
                    value=tag_def.get("value")
                )
            
            # Process value tags
            for param in service.get("parameters", []):
                param_path = service_path + "/ProcessValues/" + param["name"]
                system.tag.addTag(
                    parentPath=param_path,
                    name="Value",
                    tagType="Memory",
                    dataType=self.map_datatype(param.get("dataType")),
                    value=0
                )
    
    def map_datatype(self, mtp_datatype):
        """Map MTP data type to Ignition data type"""
        mapping = {
            "Float": "Float8",
            "Integer": "Int4",
            "Boolean": "Boolean",
            "String": "String"
        }
        return mapping.get(mtp_datatype, "String")
    
    def register_opcua_endpoints(self, module_name, config):
        """Register OPC UA endpoints for module"""
        # This would integrate with Ignition OPC UA server
        # Implementation depends on specific OPC UA configuration
        pass
    
    def delete_module(self, module_id):
        """Delete module from system"""
        try:
            query = "DELETE FROM mtp_modules WHERE id = ?"
            system.db.runPrepUpdate(query, [module_id])
            return {"success": True, "message": "Module deleted"}
        except Exception as e:
            return {"success": False, "message": str(e)}


# Perspective View JSON Configuration
DASHBOARD_VIEW_JSON = {
    "custom": {},
    "params": {},
    "propConfig": {},
    "props": {
        "defaultSize": {
            "height": 1080,
            "width": 1920
        }
    },
    "root": {
        "children": [
            {
                "meta": {
                    "name": "Header"
                },
                "position": {
                    "height": 80,
                    "width": 1920
                },
                "props": {
                    "style": {
                        "backgroundColor": "#1a237e",
                        "alignItems": "center",
                        "justifyContent": "space-between"
                    }
                },
                "type": "ia.container.flex",
                "children": [
                    {
                        "meta": {"name": "Title"},
                        "props": {
                            "text": "MTP Module Management Dashboard",
                            "style": {
                                "color": "#ffffff",
                                "fontSize": "32px",
                                "fontWeight": "bold",
                                "marginLeft": "20px"
                            }
                        },
                        "type": "ia.display.label"
                    },
                    {
                        "meta": {"name": "SystemStatus"},
                        "props": {
                            "text": "System Online",
                            "style": {
                                "color": "#4caf50",
                                "fontSize": "18px",
                                "marginRight": "20px"
                            }
                        },
                        "type": "ia.display.label"
                    }
                ]
            },
            {
                "meta": {
                    "name": "MainContainer"
                },
                "position": {
                    "height": 1000,
                    "width": 1920,
                    "y": 80
                },
                "props": {
                    "style": {
                        "backgroundColor": "#f5f5f5",
                        "padding": "20px"
                    }
                },
                "type": "ia.container.flex",
                "children": [
                    {
                        "meta": {"name": "LeftPanel"},
                        "position": {
                            "width": 600
                        },
                        "props": {
                            "direction": "column",
                            "style": {
                                "backgroundColor": "#ffffff",
                                "borderRadius": "8px",
                                "padding": "20px",
                                "marginRight": "20px"
                            }
                        },
                        "type": "ia.container.flex",
                        "children": [
                            {
                                "meta": {"name": "UploadSection"},
                                "props": {
                                    "text": "Upload PEA/MTP Module",
                                    "style": {
                                        "fontSize": "24px",
                                        "fontWeight": "bold",
                                        "marginBottom": "20px"
                                    }
                                },
                                "type": "ia.display.label"
                            },
                            {
                                "meta": {"name": "FileUpload"},
                                "props": {
                                    "accept": ".aml,.xml,.mtp,.pea,.zip",
                                    "text": "Select File",
                                    "style": {
                                        "marginBottom": "20px"
                                    }
                                },
                                "type": "ia.input.file-upload",
                                "events": {
                                    "onFileReceived": {
                                        "config": {
                                            "script": """
controller = MTPDashboardController()
result = controller.upload_pea_file(self.props.files[0].data, self.props.files[0].name)

if result['success']:
    system.perspective.sendMessage('module-uploaded', result['metadata'], scope='page')
    system.perspective.notify(result['message'], 'success')
else:
    system.perspective.notify(result['message'], 'error')
"""
                                        },
                                        "scope": "page",
                                        "type": "script"
                                    }
                                }
                            },
                            {
                                "meta": {"name": "UploadInfo"},
                                "props": {
                                    "text": "Supported formats: AML, XML, MTP, PEA, ZIP\nMax file size: 50MB",
                                    "style": {
                                        "fontSize": "14px",
                                        "color": "#666666",
                                        "marginBottom": "20px"
                                    }
                                },
                                "type": "ia.display.label"
                            },
                            {
                                "meta": {"name": "QuickActions"},
                                "props": {
                                    "text": "Quick Actions",
                                    "style": {
                                        "fontSize": "20px",
                                        "fontWeight": "bold",
                                        "marginTop": "20px",
                                        "marginBottom": "10px"
                                    }
                                },
                                "type": "ia.display.label"
                            },
                            {
                                "meta": {"name": "RefreshButton"},
                                "props": {
                                    "text": "Refresh Module List",
                                    "style": {
                                        "width": "100%",
                                        "marginBottom": "10px",
                                        "backgroundColor": "#2196f3"
                                    }
                                },
                                "type": "ia.input.button",
                                "events": {
                                    "onActionPerformed": {
                                        "config": {
                                            "script": """
controller = MTPDashboardController()
modules = controller.get_installed_modules()
self.parent.parent.getChild('RightPanel').getChild('ModuleTable').props.data = modules
"""
                                        },
                                        "type": "script"
                                    }
                                }
                            },
                            {
                                "meta": {"name": "ExportButton"},
                                "props": {
                                    "text": "Export Module List",
                                    "style": {
                                        "width": "100%",
                                        "marginBottom": "10px",
                                        "backgroundColor": "#4caf50"
                                    }
                                },
                                "type": "ia.input.button"
                            },
                            {
                                "meta": {"name": "ValidationSection"},
                                "props": {
                                    "text": "Module Validation",
                                    "style": {
                                        "fontSize": "20px",
                                        "fontWeight": "bold",
                                        "marginTop": "30px",
                                        "marginBottom": "10px"
                                    }
                                },
                                "type": "ia.display.label"
                            },
                            {
                                "meta": {"name": "ValidateButton"},
                                "props": {
                                    "text": "Validate All Modules",
                                    "style": {
                                        "width": "100%",
                                        "backgroundColor": "#ff9800"
                                    }
                                },
                                "type": "ia.input.button"
                            }
                        ]
                    },
                    {
                        "meta": {"name": "RightPanel"},
                        "position": {
                            "grow": 1
                        },
                        "props": {
                            "direction": "column",
                            "style": {
                                "backgroundColor": "#ffffff",
                                "borderRadius": "8px",
                                "padding": "20px"
                            }
                        },
                        "type": "ia.container.flex",
                        "children": [
                            {
                                "meta": {"name": "ModuleListTitle"},
                                "props": {
                                    "text": "Installed MTP Modules",
                                    "style": {
                                        "fontSize": "24px",
                                        "fontWeight": "bold",
                                        "marginBottom": "20px"
                                    }
                                },
                                "type": "ia.display.label"
                            },
                            {
                                "meta": {"name": "ModuleTable"},
                                "position": {
                                    "grow": 1
                                },
                                "props": {
                                    "columns": [
                                        {
                                            "field": "module_name",
                                            "header": "Module Name",
                                            "width": 200
                                        },
                                        {
                                            "field": "version",
                                            "header": "Version",
                                            "width": 100
                                        },
                                        {
                                            "field": "vendor",
                                            "header": "Vendor",
                                            "width": 150
                                        },
                                        {
                                            "field": "device_type",
                                            "header": "Type",
                                            "width": 150
                                        },
                                        {
                                            "field": "upload_date",
                                            "header": "Upload Date",
                                            "width": 180,
                                            "render": "date"
                                        },
                                        {
                                            "field": "status",
                                            "header": "Status",
                                            "width": 120,
                                            "render": "auto"
                                        }
                                    ],
                                    "data": [],
                                    "selection": {
                                        "mode": "single"
                                    },
                                    "style": {
                                        "height": "600px"
                                    }
                                },
                                "type": "ia.display.table",
                                "events": {
                                    "onRowClick": {
                                        "config": {
                                            "script": """
selected_row = self.props.selection.data[0]
self.parent.getChild('ModuleDetails').custom.selectedModule = selected_row
"""
                                        },
                                        "type": "script"
                                    }
                                }
                            },
                            {
                                "meta": {"name": "TableActions"},
                                "props": {
                                    "style": {
                                        "marginTop": "20px",
                                        "justifyContent": "flex-end"
                                    }
                                },
                                "type": "ia.container.flex",
                                "children": [
                                    {
                                        "meta": {"name": "DeployButton"},
                                        "props": {
                                            "text": "Deploy Module",
                                            "style": {
                                                "backgroundColor": "#4caf50",
                                                "marginRight": "10px"
                                            }
                                        },
                                        "type": "ia.input.button",
                                        "events": {
                                            "onActionPerformed": {
                                                "config": {
                                                    "script": """
controller = MTPDashboardController()
table = self.parent.parent.getChild('ModuleTable')
if table.props.selection.data:
    module_id = table.props.selection.data[0]['id']
    result = controller.deploy_module(module_id)
    system.perspective.notify(result['message'], 'success' if result['success'] else 'error')
"""
                                                },
                                                "type": "script"
                                            }
                                        }
                                    },
                                    {
                                        "meta": {"name": "DeleteButton"},
                                        "props": {
                                            "text": "Delete Module",
                                            "style": {
                                                "backgroundColor": "#f44336"
                                            }
                                        },
                                        "type": "ia.input.button",
                                        "events": {
                                            "onActionPerformed": {
                                                "config": {
                                                    "script": """
controller = MTPDashboardController()
table = self.parent.parent.getChild('ModuleTable')
if table.props.selection.data:
    module_id = table.props.selection.data[0]['id']
    result = controller.delete_module(module_id)
    system.perspective.notify(result['message'], 'success' if result['success'] else 'error')
"""
                                                },
                                                "type": "script"
                                            }
                                        }
                                    }
                                ]
                            }
                        ]
                    }
                ]
            },
            {
                "meta": {"name": "ModuleDetailsPopup"},
                "props": {
                    "modal": True,
                    "visible": False,
                    "style": {
                        "width": "800px",
                        "height": "600px"
                    }
                },
                "type": "ia.container.popup",
                "children": [
                    {
                        "meta": {"name": "DetailsContent"},
                        "props": {
                            "direction": "column",
                            "style": {
                                "padding": "20px"
                            }
                        },
                        "type": "ia.container.flex",
                        "children": [
                            {
                                "meta": {"name": "DetailsTitle"},
                                "props": {
                                    "text": "Module Details",
                                    "style": {
                                        "fontSize": "24px",
                                        "fontWeight": "bold",
                                        "marginBottom": "20px"
                                    }
                                },
                                "type": "ia.display.label"
                            },
                            {
                                "meta": {"name": "ServicesList"},
                                "props": {
                                    "columns": [
                                        {"field": "name", "header": "Service Name"},
                                        {"field": "type", "header": "Type"},
                                        {"field": "state", "header": "State"}
                                    ],
                                    "data": []
                                },
                                "type": "ia.display.table"
                            }
                        ]
                    }
                ]
            }
        ],
        "meta": {
            "name": "root"
        },
        "type": "ia.container.coord"
    }
}


# Page Configuration Script
PAGE_STARTUP_SCRIPT = """
# Initialize dashboard on page load
controller = MTPDashboardController()

# Load initial module list
modules = controller.get_installed_modules()
page_root = self.getSibling("root")
module_table = page_root.getChild("MainContainer").getChild("RightPanel").getChild("ModuleTable")
module_table.props.data = modules

# Setup message handlers
def handleModuleUploaded(payload):
    # Refresh module list when new module is uploaded
    updated_modules = controller.get_installed_modules()
    module_table.props.data = updated_modules

system.perspective.messageHandler('module-uploaded', handleModuleUploaded)
"""


# Database Schema Creation Script
DATABASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS mtp_modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_name VARCHAR(255) NOT NULL,
    version VARCHAR(50),
    vendor VARCHAR(255),
    device_type VARCHAR(100),
    services TEXT,
    file_path VARCHAR(500),
    upload_date DATETIME,
    status VARCHAR(50),
    deployed_date DATETIME,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mtp_services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id INTEGER,
    service_name VARCHAR(255),
    service_type VARCHAR(100),
    state INTEGER DEFAULT 0,
    command INTEGER DEFAULT 0,
    source_mode INTEGER DEFAULT 0,
    FOREIGN KEY (module_id) REFERENCES mtp_modules(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mtp_process_values (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_id INTEGER,
    parameter_name VARCHAR(255),
    data_type VARCHAR(50),
    unit VARCHAR(50),
    min_value REAL,
    max_value REAL,
    current_value REAL,
    FOREIGN KEY (service_id) REFERENCES mtp_services(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mtp_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id INTEGER,
    action VARCHAR(100),
    user_name VARCHAR(100),
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    details TEXT,
    FOREIGN KEY (module_id) REFERENCES mtp_modules(id) ON DELETE CASCADE
);

CREATE INDEX idx_module_name ON mtp_modules(module_name);
CREATE INDEX idx_module_status ON mtp_modules(status);
CREATE INDEX idx_service_module ON mtp_services(module_id);
"""


# Gateway Script for Background Processing
GATEWAY_SCRIPT = """
import system.tag
import system.db
from java.util import Date

def process_module_states():
    '''Background script to monitor and update module states'''
    
    # Get all deployed modules
    query = "SELECT * FROM mtp_modules WHERE status = 'deployed'"
    modules = system.db.runQuery(query)
    
    for module in modules:
        module_name = module['module_name']
        base_path = "[default]MTP/" + module_name + "/Services"
        
        # Read service states
        services_query = "SELECT * FROM mtp_services WHERE module_id = ?"
        services = system.db.runPrepQuery(services_query, [module['id']])
        
        for service in services:
            service_path = base_path + "/" + service['service_name']
            
            try:
                # Read current state from tags
                state_tag = service_path + "/State"
                current_state = system.tag.readBlocking([state_tag])[0].value
                
                # Update database if changed
                if current_state != service['state']:
                    update_query = "UPDATE mtp_services SET state = ? WHERE id = ?"
                    system.db.runPrepUpdate(update_query, [current_state, service['id']])
                    
                    # Log state change
                    log_query = """
                        INSERT INTO mtp_audit_log (module_id, action, user_name, details)
                        VALUES (?, ?, ?, ?)
                    """
                    details = "Service %s state changed from %d to %d" % (service['service_name'], service['state'], current_state)
                    system.db.runPrepUpdate(log_query, [module['id'], 'state_change', 'system', details])
                    
            except Exception as e:
                system.util.getLogger("MTP.Gateway").error("Error processing service: " + str(e))

# Run this function every 5 seconds
"""


# Named Query for Module Operations
NAMED_QUERIES = {
    "GetModuleDetails": {
        "query": """
            SELECT 
                m.*,
                COUNT(s.id) as service_count,
                GROUP_CONCAT(s.service_name) as service_names
            FROM mtp_modules m
            LEFT JOIN mtp_services s ON m.id = s.module_id
            WHERE m.id = :module_id
            GROUP BY m.id
        """,
        "parameters": ["module_id"]
    },
    "GetModuleServices": {
        "query": """
            SELECT 
                s.*,
                COUNT(pv.id) as parameter_count
            FROM mtp_services s
            LEFT JOIN mtp_process_values pv ON s.id = pv.service_id
            WHERE s.module_id = :module_id
            GROUP BY s.id
        """,
        "parameters": ["module_id"]
    },
    "GetAuditLog": {
        "query": """
            SELECT 
                al.*,
                m.module_name
            FROM mtp_audit_log al
            JOIN mtp_modules m ON al.module_id = m.id
            WHERE al.timestamp > :start_date
            ORDER BY al.timestamp DESC
            LIMIT 100
        """,
        "parameters": ["start_date"]
    }
}


# Export configuration
EXPORT_CONFIG = {
    "view_path": "MTP/ModuleManagement/Dashboard",
    "view_json": DASHBOARD_VIEW_JSON,
    "page_startup_script": PAGE_STARTUP_SCRIPT,
    "database_schema": DATABASE_SCHEMA,
    "gateway_script": GATEWAY_SCRIPT,
    "named_queries": NAMED_QUERIES,
    "controller_class": MTPDashboardController
}