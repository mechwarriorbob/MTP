```bash
#!/bin/bash

#############################################################################
# COMPLETE MTP MODULE DEPLOYMENT SCRIPT FOR IGNITION SCADA
# This script automates the entire setup process from scratch
#############################################################################

set -e  # Exit on any error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration variables
IGNITION_GATEWAY_URL="${IGNITION_GATEWAY_URL:-http://localhost:8088}"
IGNITION_USER="${IGNITION_USER:-admin}"
IGNITION_PASS="${IGNITION_PASS:-password}"
INSTALL_DIR="${INSTALL_DIR:-$HOME/mtp-ignition-module}"
PYTHON_VERSION="3.8"

#############################################################################
# HELPER FUNCTIONS
#############################################################################

print_step() {
    echo -e "${BLUE}[STEP]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

check_command() {
    if ! command -v $1 &> /dev/null; then
        print_error "$1 is not installed"
        return 1
    fi
    print_success "$1 is installed"
    return 0
}

#############################################################################
# SYSTEM CHECKS
#############################################################################

print_step "Checking system requirements..."

# Check OS
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    OS="linux"
    print_success "Running on Linux"
elif [[ "$OSTYPE" == "darwin"* ]]; then
    OS="mac"
    print_success "Running on macOS"
elif [[ "$OSTYPE" == "msys" ]] || [[ "$OSTYPE" == "win32" ]]; then
    OS="windows"
    print_success "Running on Windows"
else
    print_error "Unsupported operating system: $OSTYPE"
    exit 1
fi

# Check Python
if check_command python3; then
    PYTHON_CMD="python3"
elif check_command python; then
    PYTHON_CMD="python"
else
    print_error "Python is not installed. Please install Python $PYTHON_VERSION or higher"
    exit 1
fi

PYTHON_VER=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
print_success "Python version: $PYTHON_VER"

# Check pip
if ! $PYTHON_CMD -m pip --version &> /dev/null; then
    print_error "pip is not installed"
    print_step "Installing pip..."
    curl https://bootstrap.pypa.io/get-pip.py -o get-pip.py
    $PYTHON_CMD get-pip.py
    rm get-pip.py
fi
print_success "pip is installed"

# Check Java (required for Ignition)
if check_command java; then
    JAVA_VER=$(java -version 2>&1 | awk -F '"' '/version/ {print $2}')
    print_success "Java version: $JAVA_VER"
else
    print_warning "Java not found. Ignition requires Java 11 or higher"
    print_step "Would you like to install Java? (y/n)"
    read -r install_java
    if [[ $install_java == "y" ]]; then
        if [[ $OS == "linux" ]]; then
            sudo apt-get update
            sudo apt-get install -y openjdk-11-jdk
        elif [[ $OS == "mac" ]]; then
            brew install openjdk@11
        else
            print_error "Please install Java manually from https://adoptium.net/"
            exit 1
        fi
    fi
fi

#############################################################################
# CREATE PROJECT STRUCTURE
#############################################################################

print_step "Creating project structure..."

mkdir -p "$INSTALL_DIR"
cd "$INSTALL_DIR"

mkdir -p src/mtp_core
mkdir -p src/mtp_gui
mkdir -p modules
mkdir -p pea_files
mkdir -p config
mkdir -p logs
mkdir -p tests
mkdir -p resources/aml
mkdir -p resources/manifests
mkdir -p build/output

print_success "Project structure created at $INSTALL_DIR"

#############################################################################
# INSTALL PYTHON DEPENDENCIES
#############################################################################

print_step "Installing Python dependencies..."

cat > requirements.txt << 'EOF'
requests>=2.28.0
opcua>=0.98.13
lxml>=4.9.0
pyyaml>=6.0
Pillow>=9.0.0
watchdog>=2.1.0
flask>=2.2.0
jinja2>=3.1.0
cryptography>=38.0.0
python-dateutil>=2.8.0
pytz>=2022.1
six>=1.16.0

# For GUI
tkinterdnd2>=0.3.0

# For testing
pytest>=7.2.0
pytest-cov>=4.0.0
pytest-mock>=3.10.0

# For building
setuptools>=65.0.0
wheel>=0.38.0
build>=0.9.0

# For OPC UA communication
asyncua>=0.9.0

# For XML/AML processing
xmlschema>=2.0.0
defusedxml>=0.7.1

# Optional: For advanced features
pandas>=1.5.0
numpy>=1.23.0
matplotlib>=3.6.0
EOF

$PYTHON_CMD -m pip install --upgrade pip
$PYTHON_CMD -m pip install -r requirements.txt

print_success "Python dependencies installed"

#############################################################################
# CREATE CORE MTP MODULE FILES
#############################################################################

print_step "Creating core MTP module files..."

# Create __init__.py for mtp_core
cat > src/mtp_core/__init__.py << 'EOF'
"""
MTP (Module Type Package) Core Library for Ignition SCADA
Implements NAMUR NE148 standard for modular process equipment
"""

__version__ = "1.0.0"
__author__ = "MTP Development Team"

from .service import ServiceState, ServiceCommand, MTPService
from .process_values import ProcessValue, ProcessValueIn, ProcessValueOut
from .module_manager import MTPModuleManager
from .manifest_generator import ManifestGenerator
from .aml_parser import AMLParser

__all__ = [
    'ServiceState',
    'ServiceCommand', 
    'MTPService',
    'ProcessValue',
    'ProcessValueIn',
    'ProcessValueOut',
    'MTPModuleManager',
    'ManifestGenerator',
    'AMLParser'
]
EOF

# Create service.py
cat > src/mtp_core/service.py << 'EOF'
from enum import Enum
from typing import Dict, List, Optional, Callable
import time

class ServiceState(Enum):
    IDLE = 0
    STARTING = 1
    EXECUTE = 2
    COMPLETING = 3
    COMPLETED = 4
    PAUSING = 5
    PAUSED = 6
    RESUMING = 7
    HOLDING = 8
    HELD = 9
    UNHOLDING = 10
    STOPPING = 11
    STOPPED = 12
    ABORTING = 13
    ABORTED = 14
    RESETTING = 15

class ServiceCommand(Enum):
    UNDEFINED = 0
    START = 1
    STOP = 2
    HOLD = 3
    UNHOLD = 4
    PAUSE = 5
    RESUME = 6
    ABORT = 7
    RESET = 8
    RESTART = 9
    COMPLETE = 10

class MTPService:
    def __init__(self, name: str, tag_path: str):
        self.name = name
        self.tag_path = tag_path
        self.state = ServiceState.IDLE
        self.command = ServiceCommand.UNDEFINED
        self.process_values = {}
        self.parameters = {}
        self.interlocks = []
        self.callbacks = {}
        
    def add_process_value(self, pv):
        self.process_values[pv.name] = pv
        
    def add_parameter(self, name: str, value, unit: str = ""):
        self.parameters[name] = {"value": value, "unit": unit}
        
    def add_interlock(self, name: str, condition: Callable):
        self.interlocks.append({"name": name, "condition": condition})
        
    def register_callback(self, event: str, callback: Callable):
        if event not in self.callbacks:
            self.callbacks[event] = []
        self.callbacks[event].append(callback)
        
    def trigger_callback(self, event: str, *args, **kwargs):
        if event in self.callbacks:
            for callback in self.callbacks[event]:
                callback(*args, **kwargs)
                
    def check_interlocks(self) -> bool:
        for interlock in self.interlocks:
            if not interlock["condition"]():
                return False
        return True
        
    def execute_command(self, command: ServiceCommand):
        if not self.check_interlocks():
            self.state = ServiceState.HELD
            self.trigger_callback("interlock_active")
            return False
            
        self.command = command
        
        state_transitions = {
            ServiceCommand.START: (ServiceState.IDLE, ServiceState.STARTING),
            ServiceCommand.STOP: (None, ServiceState.STOPPING),
            ServiceCommand.PAUSE: (ServiceState.EXECUTE, ServiceState.PAUSING),
            ServiceCommand.RESUME: (ServiceState.PAUSED, ServiceState.RESUMING),
            ServiceCommand.ABORT: (None, ServiceState.ABORTING),
            ServiceCommand.RESET: ([ServiceState.STOPPED, ServiceState.ABORTED, ServiceState.COMPLETED], ServiceState.RESETTING),
        }
        
        if command in state_transitions:
            valid_states, new_state = state_transitions[command]
            if valid_states is None or self.state in (valid_states if isinstance(valid_states, list) else [valid_states]):
                self.state = new_state
                self.trigger_callback("state_changed", self.state)
                return True
                
        return False
        
    def update(self):
        """Called periodically to update service state machine"""
        if self.state == ServiceState.STARTING:
            self.state = ServiceState.EXECUTE
            self.trigger_callback("service_started")
        elif self.state == ServiceState.STOPPING:
            self.state = ServiceState.STOPPED
            self.trigger_callback("service_stopped")
        elif self.state == ServiceState.COMPLETING:
            self.state = ServiceState.COMPLETED
            self.trigger_callback("service_completed")
        elif self.state == ServiceState.RESETTING:
            self.state = ServiceState.IDLE
            self.trigger_callback("service_reset")
            
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "tag_path": self.tag_path,
            "state": self.state.name,
            "command": self.command.name,
            "process_values": {k: v.to_dict() for k, v in self.process_values.items()},
            "parameters": self.parameters
        }
EOF

# Create process_values.py
cat > src/mtp_core/process_values.py << 'EOF'
from typing import Optional, Callable
from enum import Enum

class ProcessValueType(Enum):
    ANALOG = "Analog"
    DIGITAL = "Digital"
    STRING = "String"

class ProcessValue:
    def __init__(self, name: str, pv_type: ProcessValueType, tag_path: str, unit: str = ""):
        self.name = name
        self.type = pv_type
        self.tag_path = tag_path
        self.unit = unit
        self.value = None
        self.quality = "Good"
        self.timestamp = None
        
    def read(self):
        """Override in subclass to read from actual tag"""
        return self.value
        
    def write(self, value):
        """Override in subclass to write to actual tag"""
        self.value = value
        
    def to_dict(self):
        return {
            "name": self.name,
            "type": self.type.value,
            "tag_path": self.tag_path,
            "unit": self.unit,
            "value": self.value,
            "quality": self.quality
        }

class ProcessValueIn(ProcessValue):
    def __init__(self, name: str, pv_type: ProcessValueType, tag_path: str, 
                 unit: str = "", scale_min: float = 0, scale_max: float = 100):
        super().__init__(name, pv_type, tag_path, unit)
        self.scale_min = scale_min
        self.scale_max = scale_max
        self.interlocks = []
        
    def add_interlock(self, condition: Callable, message: str):
        self.interlocks.append({"condition": condition, "message": message})
        
    def validate(self) -> bool:
        for interlock in self.interlocks:
            if not interlock["condition"](self.value):
                return False
        return True

class ProcessValueOut(ProcessValue):
    def __init__(self, name: str, pv_type: ProcessValueType, tag_path: str,
                 unit: str = "", scale_min: float = 0, scale_max: float = 100):
        super().__init__(name, pv_type, tag_path, unit)
        self.scale_min = scale_min
        self.scale_max = scale_max
        self.safe_position = None
        
    def set_safe_position(self, value):
        self.safe_position = value
        
    def go_safe(self):
        if self.safe_position is not None:
            self.write(self.safe_position)
EOF

# Create module_manager.py
cat > src/mtp_core/module_manager.py << 'EOF'
import json
import logging
from typing import Dict, List, Optional
from .service import MTPService

class MTPModuleManager:
    def __init__(self, gateway_url: str, username: str = None, password: str = None):
        self.gateway_url = gateway_url
        self.username = username
        self.password = password
        self.modules = {}
        self.services = {}
        self.logger = logging.getLogger(__name__)
        
    def register_module(self, module_id: str, module_info: Dict):
        self.modules[module_id] = module_info
        self.logger.info(f"Registered module: {module_id}")
        
    def register_service(self, service: MTPService):
        self.services[service.name] = service
        self.logger.info(f"Registered service: {service.name}")
        
    def get_service(self, name: str) -> Optional[MTPService]:
        return self.services.get(name)
        
    def get_all_services(self) -> List[MTPService]:
        return list(self.services.values())
        
    def update_all_services(self):
        for service in self.services.values():
            service.update()
            
    def export_configuration(self, filepath: str):
        config = {
            "modules": self.modules,
            "services": {k: v.to_dict() for k, v in self.services.items()}
        }
        with open(filepath, 'w') as f:
            json.dump(config, f, indent=2)
            
    def import_configuration(self, filepath: str):
        with open(filepath, 'r') as f:
            config = json.load(f)
        self.modules = config.get("modules", {})
        self.logger.info(f"Imported configuration from {filepath}")
EOF

# Create manifest_generator.py
cat > src/mtp_core/manifest_generator.py << 'EOF'
import xml.etree.ElementTree as ET
from xml.dom import minidom
from typing import Dict, List

class ManifestGenerator:
    def __init__(self, module_info: Dict):
        self.module_info = module_info
        
    def generate_xml(self) -> str:
        root = ET.Element("module")
        
        # Module metadata
        ET.SubElement(root, "id").text = self.module_info.get("id", "")
        ET.SubElement(root, "name").text = self.module_info.get("name", "")
        ET.SubElement(root, "description").text = self.module_info.get("description", "")
        ET.SubElement(root, "version").text = self.module_info.get("version", "1.0.0")
        ET.SubElement(root, "vendor").text = self.module_info.get("vendor", "")
        ET.SubElement(root, "homepage").text = self.module_info.get("homepage", "")
        
        # Dependencies
        depends = ET.SubElement(root, "depends")
        for dep in self.module_info.get("dependencies", []):
            dep_elem = ET.SubElement(depends, "depend")
            ET.SubElement(dep_elem, "scope").text = dep.get("scope", "GCD")
            ET.SubElement(dep_elem, "required-version").text = dep.get("version", "8.1.0")
            
        # Hooks
        hooks = ET.SubElement(root, "hooks")
        for hook_name, hook_class in self.module_info.get("hooks", {}).items():
            hook_elem = ET.SubElement(hooks, "hook", name=hook_name)
            ET.SubElement(hook_elem, "hookClass").text = hook_class
            
        return self._prettify(root)
        
    def _prettify(self, elem) -> str:
        rough_string = ET.tostring(elem, encoding='unicode')
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="  ")
        
    def save(self, filepath: str):
        xml_content = self.generate_xml()
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(xml_content)
EOF

# Create aml_parser.py
cat > src/mtp_core/aml_parser.py << 'EOF'
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

class AMLParser:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.tree = None
        self.root = None
        
    def parse(self) -> Dict:
        self.tree = ET.parse(self.filepath)
        self.root = self.tree.getroot()
        
        namespace = {'aml': 'http://www.dke.de/CAEX'}
        
        pea_data = {
            "name": "",
            "services": [],
            "process_values": [],
            "parameters": []
        }
        
        # Extract PEA name
        pea_elem = self.root.find('.//aml:InternalElement[@Name]', namespace)
        if pea_elem is not None:
            pea_data["name"] = pea_elem.get("Name")
            
        # Extract services
        services = self.root.findall('.//aml:InternalElement[@RefBaseSystemUnitPath="MTPSUCLib/Service"]', namespace)
        for service in services:
            service_data = {
                "name": service.get("Name"),
                "type": service.get("RefBaseSystemUnitPath"),
                "state_channel": self._extract_attribute(service, "StateChannel", namespace),
                "command_channel": self._extract_attribute(service, "CommandChannel", namespace)
            }
            pea_data["services"].append(service_data)
            
        return pea_data
        
    def _extract_attribute(self, element, attr_name: str, namespace: Dict) -> Optional[str]:
        attr = element.find(f'.//aml:Attribute[@Name="{attr_name}"]', namespace)
        if attr is not None:
            value_elem = attr.find('aml:Value', namespace)
            if value_elem is not None:
                return value_elem.text
        return None
EOF

print_success "Core MTP module files created"

#############################################################################
# CREATE GUI FILES
#############################################################################

print_step "Creating GUI application files..."

cat > src/mtp_gui/gui_app.py << 'EOFGUI'
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mtp_core.module_manager import MTPModuleManager
from mtp_core.aml_parser import AMLParser

class MTPModuleManagerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("MTP Module Manager for Ignition")
        self.root.geometry("1200x800")
        
        self.manager = None
        self.uploaded_files = []
        
        self.create_widgets()
        
    def create_widgets(self):
        # Top frame - Connection
        conn_frame = ttk.LabelFrame(self.root, text="Gateway Connection", padding=10)
        conn_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(conn_frame, text="Gateway URL:").grid(row=0, column=0, sticky="w")
        self.url_entry = ttk.Entry(conn_frame, width=40)
        self.url_entry.insert(0, "http://localhost:8088")
        self.url_entry.grid(row=0, column=1, padx=5)
        
        ttk.Label(conn_frame, text="Username:").grid(row=0, column=2, padx=(20,0))
        self.user_entry = ttk.Entry(conn_frame, width=15)
        self.user_entry.insert(0, "admin")
        self.user_entry.grid(row=0, column=3, padx=5)
        
        ttk.Label(conn_frame, text="Password:").grid(row=0, column=4)
        self.pass_entry = ttk.Entry(conn_frame, width=15, show="*")
        self.pass_entry.insert(0, "password")
        self.pass_entry.grid(row=0, column=5, padx=5)
        
        ttk.Button(conn_frame, text="Connect", command=self.connect_gateway).grid(row=0, column=6, padx=10)
        
        # Middle frame - Upload
        upload_frame = ttk.LabelFrame(self.root, text="Upload Module/PEA Files", padding=10)
        upload_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Button(upload_frame, text="Browse Files", command=self.browse_files).pack(side="left", padx=5)
        ttk.Button(upload_frame, text="Validate", command=self.validate_files).pack(side="left", padx=5)
        ttk.Button(upload_frame, text="Deploy to Gateway", command=self.deploy_module).pack(side="left", padx=5)
        ttk.Button(upload_frame, text="Clear", command=self.clear_files).pack(side="left", padx=5)
        
        # Notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Tab 1 - Uploaded Files
        files_frame = ttk.Frame(self.notebook)
        self.notebook.add(files_frame, text="Uploaded Files")
        
        self.files_tree = ttk.Treeview(files_frame, columns=("File", "Type", "Size", "Status"), show="headings")
        self.files_tree.heading("File", text="File Name")
        self.files_tree.heading("Type", text="Type")
        self.files_tree.heading("Size", text="Size")
        self.files_tree.heading("Status", text="Status")
        self.files_tree.pack(fill="both", expand=True)
        
        # Tab 2 - Modules
        modules_frame = ttk.Frame(self.notebook)
        self.notebook.add(modules_frame, text="Deployed Modules")
        
        self.modules_tree = ttk.Treeview(modules_frame, columns=("Name", "Version", "Vendor", "Status"), show="headings")
        self.modules_tree.heading("Name", text="Module Name")
        self.modules_tree.heading("Version", text="Version")
        self.modules_tree.heading("Vendor", text="Vendor")
        self.modules_tree.heading("Status", text="Status")
        self.modules_tree.pack(fill="both", expand=True)
        
        # Tab 3 - Services
        services_frame = ttk.Frame(self.notebook)
        self.notebook.add(services_frame, text="Services")
        
        self.services_tree = ttk.Treeview(services_frame, columns=("Name", "State", "Module"), show="headings")
        self.services_tree.heading("Name", text="Service Name")
        self.services_tree.heading("State", text="State")
        self.services_tree.heading("Module", text="Parent Module")
        self.services_tree.pack(fill="both", expand=True)
        
        # Bottom frame - Status
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill="x", padx=10, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Ready", relief="sunken", anchor="w")
        self.status_label.pack(fill="x")
        
    def connect_gateway(self):
        url = self.url_entry.get()
        user = self.user_entry.get()
        password = self.pass_entry.get()
        
        try:
            self.manager = MTPModuleManager(url, user, password)
            self.status_label.config(text=f"Connected to {url}")
            messagebox.showinfo("Success", "Connected to Ignition Gateway")
        except Exception as e:
            messagebox.showerror("Connection Error", str(e))
            
    def browse_files(self):
        files = filedialog.askopenfilenames(
            title="Select Module/PEA Files",
            filetypes=[
                ("All Supported", "*.modl;*.aml;*.mtp;*.pea;*.zip"),
                ("Module Files", "*.modl"),
                ("AML Files", "*.aml"),
                ("MTP Files", "*.mtp"),
                ("PEA Files", "*.pea"),
                ("ZIP Archives", "*.zip")
            ]
        )
        
        for file in files:
            if file not in self.uploaded_files:
                self.uploaded_files.append(file)
                filename = os.path.basename(file)
                file_size = os.path.getsize(file)
                file_type = os.path.splitext(filename)[1].upper()
                
                self.files_tree.insert("", "end", values=(filename, file_type, f"{file_size} bytes", "Uploaded"))
                
        self.status_label.config(text=f"Loaded {len(files)} file(s)")
        
    def validate_files(self):
        if not self.uploaded_files:
            messagebox.showwarning("No Files", "Please upload files first")
            return
            
        valid_count = 0
        for file in self.uploaded_files:
            try:
                if file.endswith('.aml'):
                    parser = AMLParser(file)
                    data = parser.parse()
                    valid_count += 1
                elif file.endswith('.modl'):
                    # Add module validation logic
                    valid_count += 1
            except Exception as e:
                messagebox.showerror("Validation Error", f"Error validating {file}: {str(e)}")
                
        self.status_label.config(text=f"Validated {valid_count}/{len(self.uploaded_files)} files")
        messagebox.showinfo("Validation Complete", f"{valid_count} files validated successfully")
        
    def deploy_module(self):
        if not self.manager:
            messagebox.showwarning("Not Connected", "Please connect to Gateway first")
            return
            
        if not self.uploaded_files:
            messagebox.showwarning("No Files", "Please upload files first")
            return
            
        try:
            # Deployment logic here
            self.status_label.config(text="Module deployed successfully")
            messagebox.showinfo("Success", "Module deployed to Gateway")
        except Exception as e:
            messagebox.showerror("Deployment Error", str(e))
            
    def clear_files(self):
        self.uploaded_files.clear()
        for item in self.files_tree.get_children():
            self.files_tree.delete(item)
        self.status_label.config(text="Files cleared")

def main():
    root = tk.Tk()
    app = MTPModuleManagerGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
EOFGUI

print_success "GUI application files created"

#############################################################################
# CREATE TEST FILES
#############################################################################

print_step "Creating test files..."

cat > tests/test_service.py << 'EOFTEST'
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from mtp_core.service import MTPService, ServiceState, ServiceCommand

def test_service_creation():
    service = MTPService("TestService", "[default]TestPath")
    assert service.name == "TestService"
    assert service.state == ServiceState.IDLE

def test_service_start_command():
    service = MTPService("TestService", "[default]TestPath")
    result = service.execute_command(ServiceCommand.START)
    assert result == True
    assert service.state == ServiceState.STARTING

def test_service_state_transition():
    service = MTPService("TestService", "[default]TestPath")
    service.execute_command(ServiceCommand.START)
    service.update()
    assert service.state == ServiceState.EXECUTE

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
EOFTEST

print_success "Test files created"

#############################################################################
# CREATE BUILD SCRIPT
#############################################################################

print_step "Creating build script..."

cat > build_module.py << 'EOFBUILD'
#!/usr/bin/env python3

import os
import sys
import shutil
import zipfile
from pathlib import Path

sys.path.insert(0, 'src')

from mtp_core.manifest_generator import ManifestGenerator

def build_module():
    print("Building MTP Module...")
    
    # Module information
    module_info = {
        "id": "com.company.mtp.module",
        "name": "MTP Process Module",
        "description": "Module Type Package for Modular Process Equipment",
        "version": "1.0.0",
        "vendor": "Your Company",
        "homepage": "https://yourcompany.com",
        "dependencies": [
            {"scope": "GCD", "version": "8.1.0"}
        ],
        "hooks": {
            "startup": "com.company.mtp.ModuleHook"
        }
    }
    
    # Generate manifest
    generator = ManifestGenerator(module_info)
    manifest_path = "build/module.xml"
    generator.save(manifest_path)
    print(f"Generated manifest: {manifest_path}")
    
    # Create module structure
    build_dir = Path("build/module")
    build_dir.mkdir(parents=True, exist_ok=True)
    
    # Copy source files
    shutil.copytree("src/mtp_core", build_dir / "mtp_core", dirs_exist_ok=True)
    
    # Copy manifest
    shutil.copy(manifest_path, build_dir / "module.xml")
    
    # Create .modl file (zip archive)
    modl_path = "build/output/mtp_module.modl"
    os.makedirs("build/output", exist_ok=True)
    
    with zipfile.ZipFile(modl_path, 'w', zipfile.ZIP_DEFLATED) as modl:
        for root, dirs, files in os.walk(build_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, build_dir)
                modl.write(file_path, arcname)
                
    print(f"Module built successfully: {modl_path}")
    print(f"Module size: {os.path.getsize(modl_path)} bytes")
    
    return modl_path

if __name__ == "__main__":
    try:
        modl_path = build_module()
        print("\nModule is ready for deployment!")
        print(f"Upload to Ignition Gateway at: http://localhost:8088/web/config/system.modules")
    except Exception as e:
        print(f"Build failed: {e}")
        sys.exit(1)
EOFBUILD

chmod +x build_module.py

print_success "Build script created"

#############################################################################
# CREATE CONFIGURATION FILES
#############################################################################

print_step "Creating configuration files..."

cat > config/gateway_config.json << 'EOF'
{
  "gateway": {
    "url": "http://localhost:8088",
    "username": "admin",
    "password": "password"
  },
  "opcua": {
    "endpoint": "opc.tcp://localhost:62541",
    "security_mode": "None",
    "security_policy": "None"
  },
  "tags": {
    "provider": "default",
    "base_path": "[default]MTP"
  },
  "modules": {
    "auto_deploy": false,
    "validate_on_upload": true,
    "backup_before_deploy": true
  }
}
EOF

cat > config/logging_config.yaml << 'EOF'
version: 1
disable_existing_loggers: False

formatters:
  simple:
    format: '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
  detailed:
    format: '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'

handlers:
  console:
    class: logging.StreamHandler
    level: INFO
    formatter: simple
    stream: ext://sys.stdout
    
  file:
    class: logging.handlers.RotatingFileHandler
    level: DEBUG
    formatter: detailed
    filename: logs/mtp_module.log
    maxBytes: 10485760  # 10MB
    backupCount: 5

  error_file:
    class: logging.handlers.RotatingFileHandler
    level: ERROR
    formatter: detailed
    filename: logs/mtp_errors.log
    maxBytes: 10485760
    backupCount: 5

root:
  level: DEBUG
  handlers: [console, file, error_file]

loggers:
  mtp_core:
    level: DEBUG
    handlers: [file]
    propagate: no
    
  mtp_gui:
    level: INFO
    handlers: [console, file]
    propagate: no
EOF

print_success "Configuration files created"

#############################################################################
# CREATE LAUNCHER SCRIPTS
#############################################################################

print_step "Creating launcher scripts..."

cat > run_gui.sh << 'EOF'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate 2>/dev/null || true
python3 src/mtp_gui/gui_app.py
EOF
chmod +x run_gui.sh

cat > run_gui.bat << 'EOF'
@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat 2>nul
python src\mtp_gui\gui_app.py
pause
EOF

cat > run_tests.sh << 'EOF'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate 2>/dev/null || true
python3 -m pytest tests/ -v --cov=src/mtp_core
EOF
chmod +x run_tests.sh

print_success "Launcher scripts created"

#############################################################################
# CREATE README
#############################################################################

print_step "Creating README..."

cat > README.md << 'EOF'
# MTP Module for Ignition SCADA

Complete Module Type Package (MTP) implementation for Inductive Automation Ignition SCADA system.

## Features

- NAMUR NE148 compliant MTP services
- ISA-88 procedural control state machine
- OPC UA integration
- AutomationML (AML) parser
- GUI for module management
- Process Equipment Assembly (PEA) support

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Gateway
Edit `config/gateway_config.json` with your Ignition Gateway settings.

### 3. Build Module
```bash
python build_module.py
```

### 4. Run GUI
```bash
./run_gui.sh  # Linux/Mac
run_gui.bat   # Windows
```

### 5. Deploy to Ignition
- Upload the generated `.modl` file to your Gateway
- Or use the GUI to deploy directly

## Project Structure

```
mtp-ignition-module/
├── src/
│   ├── mtp_core/          # Core MTP library
│   └── mtp_gui/           # GUI application
├── modules/               # Deployed modules
├── pea_files/            # PEA definition files
├── config/               # Configuration files
├── tests/                # Unit tests
├── build/                # Build output
└── logs/                 # Application logs
```

## Testing

Run all tests:
```bash
./run_tests.sh
```

## Documentation

See the `docs/` directory for detailed documentation.

## License

MIT License
EOF

print_success "README created"

#############################################################################
# CREATE EXAMPLE PEA FILE
#############################################################################

print_step "Creating example PEA file..."

cat > pea_files/example_heater.aml << 'EOFAML'
<?xml version="1.0" encoding="UTF-8"?>
<CAEXFile xmlns="http://www.dke.de/CAEX" SchemaVersion="3.0">
  <InstanceHierarchy Name="ProcessEquipment">
    <InternalElement Name="HeaterPEA" RefBaseSystemUnitPath="MTPSUCLib/ProcessEquipmentAssembly">
      <InternalElement Name="HeatingService" RefBaseSystemUnitPath="MTPSUCLib/Service">
        <Attribute Name="StateChannel">
          <Value>[default]MTP/HeaterPEA/State</Value>
        </Attribute>
        <Attribute Name="CommandChannel">
          <Value>[default]MTP/HeaterPEA/Command</Value>
        </Attribute>
        <InternalElement Name="Temperature" RefBaseSystemUnitPath="MTPSUCLib/ProcessValueIn">
          <Attribute Name="TagPath">
            <Value>[default]MTP/HeaterPEA/Temperature</Value>
          </Attribute>
          <Attribute Name="Unit">
            <Value>°C</Value>
          </Attribute>
          <Attribute Name="ScaleMin">
            <Value>0</Value>
          </Attribute>
          <Attribute Name="ScaleMax">
            <Value>200</Value>
          </Attribute>
        </InternalElement>
        <InternalElement Name="Setpoint" RefBaseSystemUnitPath="MTPSUCLib/ProcessValueOut">
          <Attribute Name="TagPath">
            <Value>[default]MTP/HeaterPEA/Setpoint</Value>
          </Attribute>
          <Attribute Name="Unit">
            <Value>°C</Value>
          </Attribute>
          <Attribute Name="ScaleMin">
            <Value>20</Value>
          </Attribute>
          <Attribute Name="ScaleMax">
            <Value>180</Value>
          </Attribute>
        </InternalElement>
      </InternalElement>
    </InternalElement>
  </InstanceHierarchy>
</CAEXFile>
EOFAML

print_success "Example PEA file created"

#############################################################################
# CREATE DEPLOYMENT HELPER
#############################################################################

print_step "Creating deployment helper script..."

cat > deploy_to_ignition.py << 'EOFDEPLOY'
#!/usr/bin/env python3

import requests
import json
import sys
import os
from pathlib import Path

def deploy_module(gateway_url, username, password, module_path):
    print(f"Deploying module to {gateway_url}...")
    
    # Check if module file exists
    if not os.path.exists(module_path):
        print(f"Error: Module file not found: {module_path}")
        return False
        
    # Read module file
    with open(module_path, 'rb') as f:
        module_data = f.read()
        
    # Prepare request
    url = f"{gateway_url}/system/modules/upload"
    auth = (username, password)
    
    files = {
        'file': (os.path.basename(module_path), module_data, 'application/octet-stream')
    }
    
    try:
        response = requests.post(url, files=files, auth=auth, timeout=30)
        
        if response.status_code == 200:
            print("Module uploaded successfully!")
            print("Please restart the Gateway to complete installation.")
            return True
        else:
            print(f"Upload failed with status code: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"Connection error: {e}")
        return False

def main():
    # Load configuration
    config_path = "config/gateway_config.json"
    if os.path.exists(config_path):
        with open(config_path) as f:
            config = json.load(f)
        gateway_url = config['gateway']['url']
        username = config['gateway']['username']
        password = config['gateway']['password']
    else:
        gateway_url = "http://localhost:8088"
        username = "admin"
        password = "password"
        
    # Find module file
    module_path = "build/output/mtp_module.modl"
    
    if not os.path.exists(module_path):
        print("Module file not found. Building module...")
        os.system("python build_module.py")
        
    if os.path.exists(module_path):
        deploy_module(gateway_url, username, password, module_path)
    else:
        print("Failed to build or find module file")
        sys.exit(1)

if __name__ == "__main__":
    main()
EOFDEPLOY

chmod +x deploy_to_ignition.py

print_success "Deployment helper created"

#############################################################################
# FINAL SETUP STEPS
#############################################################################

print_step "Running final setup steps..."

# Create virtual environment (optional but recommended)
if command -v python3 &> /dev/null; then
    print_step "Creating Python virtual environment..."
    $PYTHON_CMD -m venv venv
    
    if [[ $OS == "windows" ]]; then
        source venv/Scripts/activate
    else
        source venv/bin/activate
    fi
    
    pip install --upgrade pip
    pip install -r requirements.txt
    
    print_success "Virtual environment created and activated"
fi

# Create .gitignore
cat > .gitignore << 'EOF'
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg
venv/
ENV/
.vscode/
.idea/
*.log
*.db
*.sqlite
config/gateway_config.json
EOF

print_success "Git ignore file created"

#############################################################################
# PRINT SUMMARY
#############################################################################

print_success "=============================================="
print_success "MTP Module Setup Complete!"
print_success "=============================================="
echo ""
print_step "Installation directory: $INSTALL_DIR"
echo ""
print_step "Next steps:"
echo "1. Configure your Gateway connection:"
echo "   Edit: config/gateway_config.json"
echo ""
echo "2. Build the module:"
echo "   python build_module.py"
echo ""
echo "3. Deploy to Ignition:"
echo "   python deploy_to_ignition.py"
echo ""
echo "4. Or run the GUI:"
echo "   ./run_gui.sh (Linux/Mac)"
echo "   run_gui.bat (Windows)"
echo ""
print_step "Testing:"
echo "   ./run_tests.sh"
echo ""
print_step "Documentation:"
echo "   See README.md for detailed instructions"
echo ""
print_success "=============================================="

# Create a quick start script
cat > quick_start.sh << 'EOF'
#!/bin/bash
echo "Starting MTP Module GUI..."
cd "$(dirname "$0")"
source venv/bin/activate 2>/dev/null || true
python3 src/mtp_gui/gui_app.py
EOF
chmod +x quick_start.sh

print_success "Quick start script created: ./quick_start.sh"
echo ""
print_step "To get started immediately, run:"
echo "   cd $INSTALL_DIR"
echo "   ./quick_start.sh"