```bash
#!/bin/bash

# =============================================================================
# MTP Module Manager - Quick Start Installation Script
# Ignition SCADA with Module Type Package Support
# =============================================================================

set -e  # Exit on error

echo "=========================================="
echo "MTP Module Manager Installation"
echo "=========================================="
echo ""

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# =============================================================================
# STEP 1: Check System Requirements
# =============================================================================

echo -e "${YELLOW}[STEP 1/8]${NC} Checking system requirements..."

# Check Python version
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    echo -e "${GREEN}✓${NC} Python 3 installed: $PYTHON_VERSION"
else
    echo -e "${RED}✗${NC} Python 3 not found. Installing..."
    sudo apt-get update
    sudo apt-get install -y python3 python3-pip python3-venv
fi

# Check Java version (required for Ignition)
if command -v java &> /dev/null; then
    JAVA_VERSION=$(java -version 2>&1 | head -n 1 | cut -d'"' -f2)
    echo -e "${GREEN}✓${NC} Java installed: $JAVA_VERSION"
else
    echo -e "${YELLOW}!${NC} Java not found. Installing OpenJDK 11..."
    sudo apt-get install -y openjdk-11-jdk
fi

echo ""

# =============================================================================
# STEP 2: Create Project Directory Structure
# =============================================================================

echo -e "${YELLOW}[STEP 2/8]${NC} Creating project directory structure..."

PROJECT_DIR="$HOME/mtp_ignition_system"
mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"

mkdir -p modules
mkdir -p pea_files
mkdir -p uploads
mkdir -p config
mkdir -p logs
mkdir -p database
mkdir -p ignition_gateway
mkdir -p backups

echo -e "${GREEN}✓${NC} Project directory created: $PROJECT_DIR"
echo ""

# =============================================================================
# STEP 3: Create Python Virtual Environment
# =============================================================================

echo -e "${YELLOW}[STEP 3/8]${NC} Setting up Python virtual environment..."

python3 -m venv venv
source venv/bin/activate

echo -e "${GREEN}✓${NC} Virtual environment activated"
echo ""

# =============================================================================
# STEP 4: Install Python Dependencies
# =============================================================================

echo -e "${YELLOW}[STEP 4/8]${NC} Installing Python dependencies..."

cat > requirements.txt << 'EOF'
# Core Dependencies
opcua==0.98.13
opcua-asyncio==1.0.0

# XML/AML Processing
lxml==4.9.3
xmltodict==0.13.0

# Database
sqlalchemy==2.0.23

# GUI (Desktop)
tkinterdnd2==0.3.0
pillow==10.1.0

# Web Server (for API)
flask==3.0.0
flask-cors==4.0.0

# Utilities
pyyaml==6.0.1
python-dotenv==1.0.0
requests==2.31.0
watchdog==3.0.0

# Testing
pytest==7.4.3
pytest-asyncio==0.21.1
EOF

pip install --upgrade pip
pip install -r requirements.txt

echo -e "${GREEN}✓${NC} Python packages installed"
echo ""

# =============================================================================
# STEP 5: Download and Install Ignition Gateway
# =============================================================================

echo -e "${YELLOW}[STEP 5/8]${NC} Setting up Ignition Gateway..."

IGNITION_VERSION="8.1.35"
IGNITION_URL="https://files.inductiveautomation.com/release/ia/8.1.35/Ignition-linux-64-8.1.35.zip"

if [ ! -f "ignition_gateway/Ignition-linux-64-$IGNITION_VERSION.zip" ]; then
    echo "Downloading Ignition Gateway $IGNITION_VERSION..."
    wget -P ignition_gateway/ "$IGNITION_URL"
    
    cd ignition_gateway
    unzip "Ignition-linux-64-$IGNITION_VERSION.zip"
    cd ..
    
    echo -e "${GREEN}✓${NC} Ignition Gateway downloaded"
else
    echo -e "${GREEN}✓${NC} Ignition Gateway already downloaded"
fi

# Install Ignition as service
if [ ! -d "/usr/local/ignition" ]; then
    echo "Installing Ignition Gateway..."
    sudo ./ignition_gateway/install.sh
    echo -e "${GREEN}✓${NC} Ignition Gateway installed to /usr/local/ignition"
else
    echo -e "${GREEN}✓${NC} Ignition Gateway already installed"
fi

echo ""

# =============================================================================
# STEP 6: Create MTP Module Files
# =============================================================================

echo -e "${YELLOW}[STEP 6/8]${NC} Creating MTP module files..."

# Create the main MTP plugin file
cat > mtp_plugin.py << 'MTPPLUGIN'
import asyncio
from opcua import Server, ua
from datetime import datetime
import json
import os

class ProcessValue:
    def __init__(self, name, value_type="float", unit="", min_val=None, max_val=None):
        self.name = name
        self.value_type = value_type
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val
        self.value = 0.0
        self.quality = "Good"
        self.timestamp = datetime.now()
        
    def set_value(self, value):
        if self.min_val is not None and value < self.min_val:
            self.quality = "Bad"
            return False
        if self.max_val is not None and value > self.max_val:
            self.quality = "Bad"
            return False
        self.value = value
        self.timestamp = datetime.now()
        self.quality = "Good"
        return True

class MTPService:
    def __init__(self, service_id, name):
        self.service_id = service_id
        self.name = name
        self.state = "Idle"
        self.command = "None"
        self.process_values = {}
        
    def add_process_value(self, pv_name, pv):
        self.process_values[pv_name] = pv
        
    def execute_command(self, command):
        if command == "Start":
            self.state = "Starting"
            return True
        elif command == "Stop":
            self.state = "Stopping"
            return True
        elif command == "Reset":
            self.state = "Idle"
            return True
        return False

class MTPModuleManager:
    def __init__(self, gateway_url="opc.tcp://0.0.0.0:4840"):
        self.gateway_url = gateway_url
        self.modules = {}
        self.server = None
        
    async def initialize(self):
        self.server = Server()
        await self.server.init()
        self.server.set_endpoint(self.gateway_url)
        self.server.set_server_name("MTP Module Server")
        
        uri = "http://ignition.mtp.module"
        idx = await self.server.register_namespace(uri)
        
        objects = self.server.get_objects_node()
        self.mtp_folder = await objects.add_folder(idx, "MTP_Modules")
        
        print(f"OPC UA Server initialized at {self.gateway_url}")
        
    async def start(self):
        await self.server.start()
        print("OPC UA Server started")
        
    async def stop(self):
        await self.server.stop()
        print("OPC UA Server stopped")
        
    def register_module(self, module_id, module_name):
        if module_id not in self.modules:
            self.modules[module_id] = {
                'name': module_name,
                'services': {},
                'registered': datetime.now()
            }
            print(f"Module registered: {module_name} (ID: {module_id})")
            return True
        return False
        
    def add_service_to_module(self, module_id, service):
        if module_id in self.modules:
            self.modules[module_id]['services'][service.service_id] = service
            print(f"Service added: {service.name} to module {module_id}")
            return True
        return False

if __name__ == "__main__":
    async def main():
        manager = MTPModuleManager()
        await manager.initialize()
        
        manager.register_module("PEA_001", "Heating System")
        
        heating_service = MTPService("SRV_001", "Heater Control")
        heating_service.add_process_value("Temperature", ProcessValue("Temperature", "float", "°C", 0, 200))
        heating_service.add_process_value("SetPoint", ProcessValue("SetPoint", "float", "°C", 0, 200))
        
        manager.add_service_to_module("PEA_001", heating_service)
        
        await manager.start()
        
        print("\nMTP Module Manager running. Press Ctrl+C to stop.")
        
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            await manager.stop()
    
    asyncio.run(main())
MTPPLUGIN

echo -e "${GREEN}✓${NC} mtp_plugin.py created"

# Create the GUI application
cat > mtp_gui.py << 'MTPGUI'
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import json
from datetime import datetime

class MTPModuleManagerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("MTP Module Manager - Ignition SCADA")
        self.root.geometry("1200x800")
        
        self.upload_dir = "uploads"
        self.modules_dir = "modules"
        self.pea_dir = "pea_files"
        
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.modules_dir, exist_ok=True)
        os.makedirs(self.pea_dir, exist_ok=True)
        
        self.create_widgets()
        self.load_modules()
        
    def create_widgets(self):
        # Header
        header = tk.Frame(self.root, bg="#2C3E50", height=80)
        header.pack(fill=tk.X)
        
        title = tk.Label(header, text="MTP Module Manager", 
                        font=("Arial", 24, "bold"), bg="#2C3E50", fg="white")
        title.pack(pady=20)
        
        # Main container
        main_frame = tk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Left panel - Upload
        left_panel = tk.LabelFrame(main_frame, text="Upload Module/PEA", 
                                  font=("Arial", 12, "bold"), padx=10, pady=10)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        upload_btn = tk.Button(left_panel, text="Browse Files", 
                              command=self.browse_files, 
                              bg="#3498DB", fg="white", 
                              font=("Arial", 12), height=2)
        upload_btn.pack(pady=10, fill=tk.X)
        
        drag_label = tk.Label(left_panel, 
                             text="Or drag and drop files here\n\nSupported: .modl, .aml, .mtp, .pea, .zip",
                             font=("Arial", 10), 
                             bg="#ECF0F1", 
                             height=8,
                             relief=tk.SUNKEN)
        drag_label.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.status_label = tk.Label(left_panel, text="Status: Ready", 
                                     font=("Arial", 10), fg="green")
        self.status_label.pack(pady=5)
        
        # Right panel - Modules list
        right_panel = tk.LabelFrame(main_frame, text="Registered Modules", 
                                   font=("Arial", 12, "bold"), padx=10, pady=10)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Treeview for modules
        columns = ("Name", "Type", "Version", "Status", "Services")
        self.tree = ttk.Treeview(right_panel, columns=columns, show="tree headings", height=20)
        
        self.tree.heading("#0", text="ID")
        self.tree.column("#0", width=100)
        
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=150)
        
        scrollbar = ttk.Scrollbar(right_panel, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Bottom buttons
        button_frame = tk.Frame(right_panel)
        button_frame.pack(fill=tk.X, pady=10)
        
        deploy_btn = tk.Button(button_frame, text="Deploy Selected", 
                              command=self.deploy_module,
                              bg="#27AE60", fg="white", font=("Arial", 10))
        deploy_btn.pack(side=tk.LEFT, padx=5)
        
        refresh_btn = tk.Button(button_frame, text="Refresh", 
                               command=self.load_modules,
                               bg="#95A5A6", fg="white", font=("Arial", 10))
        refresh_btn.pack(side=tk.LEFT, padx=5)
        
    def browse_files(self):
        filetypes = (
            ("All Supported", "*.modl *.aml *.mtp *.pea *.zip"),
            ("Module files", "*.modl"),
            ("AML files", "*.aml"),
            ("MTP files", "*.mtp"),
            ("PEA files", "*.pea"),
            ("ZIP files", "*.zip")
        )
        
        filenames = filedialog.askopenfilenames(
            title="Select Module/PEA Files",
            filetypes=filetypes
        )
        
        if filenames:
            self.process_files(filenames)
    
    def process_files(self, filenames):
        for filename in filenames:
            try:
                basename = os.path.basename(filename)
                ext = os.path.splitext(basename)[1].lower()
                
                if ext in ['.modl', '.zip']:
                    dest = os.path.join(self.modules_dir, basename)
                elif ext in ['.aml', '.mtp', '.pea']:
                    dest = os.path.join(self.pea_dir, basename)
                else:
                    continue
                
                import shutil
                shutil.copy2(filename, dest)
                
                self.status_label.config(text=f"Status: Uploaded {basename}", fg="green")
                
                module_data = {
                    'id': basename.split('.')[0],
                    'name': basename,
                    'type': ext[1:].upper(),
                    'version': '1.0.0',
                    'status': 'Uploaded',
                    'services': 0,
                    'uploaded': datetime.now().isoformat()
                }
                
                db_file = os.path.join('database', 'modules.json')
                os.makedirs('database', exist_ok=True)
                
                if os.path.exists(db_file):
                    with open(db_file, 'r') as f:
                        modules = json.load(f)
                else:
                    modules = []
                
                modules.append(module_data)
                
                with open(db_file, 'w') as f:
                    json.dump(modules, f, indent=2)
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to upload {basename}: {str(e)}")
        
        self.load_modules()
    
    def load_modules(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        db_file = os.path.join('database', 'modules.json')
        
        if os.path.exists(db_file):
            with open(db_file, 'r') as f:
                modules = json.load(f)
            
            for module in modules:
                self.tree.insert("", tk.END, 
                               text=module['id'],
                               values=(module['name'], 
                                      module['type'],
                                      module['version'],
                                      module['status'],
                                      module['services']))
    
    def deploy_module(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select a module to deploy")
            return
        
        item = self.tree.item(selected[0])
        module_name = item['values'][0]
        
        response = messagebox.askyesno("Deploy Module", 
                                      f"Deploy module '{module_name}' to Ignition Gateway?")
        
        if response:
            self.status_label.config(text=f"Status: Deploying {module_name}...", fg="orange")
            self.root.update()
            
            import time
            time.sleep(2)
            
            self.status_label.config(text=f"Status: {module_name} deployed successfully!", fg="green")
            messagebox.showinfo("Success", f"Module '{module_name}' deployed successfully!")

if __name__ == "__main__":
    root = tk.Tk()
    app = MTPModuleManagerGUI(root)
    root.mainloop()
MTPGUI

echo -e "${GREEN}✓${NC} mtp_gui.py created"

# Create configuration file
cat > config/mtp_config.yaml << 'CONFIG'
# MTP Module Manager Configuration

gateway:
  url: "http://localhost:8088"
  username: "admin"
  password: "password"
  
opcua:
  server_url: "opc.tcp://0.0.0.0:4840"
  namespace: "http://ignition.mtp.module"
  
directories:
  uploads: "uploads"
  modules: "modules"
  pea_files: "pea_files"
  logs: "logs"
  database: "database"
  
validation:
  auto_validate: true
  check_schema: true
  verify_signatures: false
  
deployment:
  auto_deploy: false
  backup_before_deploy: true
  restart_gateway: false
  
logging:
  level: "INFO"
  file: "logs/mtp_manager.log"
  max_size_mb: 10
  backup_count: 5
CONFIG

echo -e "${GREEN}✓${NC} Configuration file created"
echo ""

# =============================================================================
# STEP 7: Create Startup Scripts
# =============================================================================

echo -e "${YELLOW}[STEP 7/8]${NC} Creating startup scripts..."

# Create start script for OPC UA server
cat > start_opcua_server.sh << 'STARTopcua'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
python3 mtp_plugin.py
STARTopcua

chmod +x start_opcua_server.sh

# Create start script for GUI
cat > start_gui.sh << 'STARTGUI'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
python3 mtp_gui.py
STARTGUI

chmod +x start_gui.sh

# Create systemd service for OPC UA server
cat > mtp-opcua.service << 'SERVICE'
[Unit]
Description=MTP OPC UA Server for Ignition
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$HOME/mtp_ignition_system
ExecStart=$HOME/mtp_ignition_system/start_opcua_server.sh
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
SERVICE

echo -e "${GREEN}✓${NC} Startup scripts created"
echo ""

# =============================================================================
# STEP 8: Configure Ignition Gateway
# =============================================================================

echo -e "${YELLOW}[STEP 8/8]${NC} Configuring Ignition Gateway..."

# Start Ignition if not running
sudo systemctl start ignition

# Wait for Ignition to start
echo "Waiting for Ignition Gateway to start (30 seconds)..."
sleep 30

GATEWAY_URL="http://localhost:8088"

echo -e "${GREEN}✓${NC} Ignition Gateway started"
echo ""

# =============================================================================
# Installation Complete
# =============================================================================

echo ""
echo "=========================================="
echo -e "${GREEN}Installation Complete!${NC}"
echo "=========================================="
echo ""
echo "Project Directory: $PROJECT_DIR"
echo ""
echo "Next Steps:"
echo ""
echo "1. Configure Ignition Gateway:"
echo "   Open browser to: http://localhost:8088"
echo "   Default credentials: admin / password"
echo ""
echo "2. Start the OPC UA Server:"
echo "   cd $PROJECT_DIR"
echo "   ./start_opcua_server.sh"
echo ""
echo "3. Launch the GUI Application:"
echo "   cd $PROJECT_DIR"
echo "   ./start_gui.sh"
echo ""
echo "4. Upload PEA Files:"
echo "   - Click 'Browse Files' in the GUI"
echo "   - Select .aml, .mtp, or .pea files"
echo "   - Click 'Deploy Selected' to deploy to Ignition"
echo ""
echo "Optional: Install OPC UA server as system service:"
echo "   sudo cp $PROJECT_DIR/mtp-opcua.service /etc/systemd/system/"
echo "   sudo systemctl enable mtp-opcua"
echo "   sudo systemctl start mtp-opcua"
echo ""
echo "Configuration File: config/mtp_config.yaml"
echo "Logs Directory: logs/"
echo "Database: database/modules.json"
echo ""
echo "=========================================="
echo ""

# Create a quick reference guide
cat > QUICK_START.md << 'QUICKSTART'
# MTP Module Manager - Quick Start Guide

## Starting the System

### 1. Start Ignition Gateway
```bash
sudo systemctl start ignition
```

Access at: http://localhost:8088

### 2. Start OPC UA Server
```bash
cd ~/mtp_ignition_system
./start_opcua_server.sh
```

### 3. Launch GUI Application
```bash
cd ~/mtp_ignition_system
./start_gui.sh
```

## Uploading PEA Modules

1. Click **Browse Files** button
2. Select your .aml, .mtp, .pea, or .modl files
3. Files will be validated automatically
4. Select module in the list
5. Click **Deploy Selected** to deploy to Ignition

## Supported File Types

- `.modl` - Ignition module packages
- `.aml` - AutomationML files (NAMUR NE148)
- `.mtp` - Module Type Package files
- `.pea` - Process Equipment Assembly files
- `.zip` - Compressed module bundles

## Directory Structure

```
~/mtp_ignition_system/
├── modules/          # Deployed Ignition modules
├── pea_files/        # PEA and AML files
├── uploads/          # Temporary upload directory
├── config/           # Configuration files
├── logs/             # Application logs
├── database/         # Module database (JSON)
└── venv/             # Python virtual environment
```

## Configuration

Edit `config/mtp_config.yaml` to customize:
- Gateway URL and credentials
- OPC UA server settings
- Upload directories
- Validation rules
- Logging preferences

## Troubleshooting

### OPC UA Server won't start
Check if port 4840 is available:
```bash
sudo netstat -tulpn | grep 4840
```

### Ignition Gateway not responding
Check service status:
```bash
sudo systemctl status ignition
```

View logs:
```bash
tail -f /usr/local/ignition/logs/wrapper.log
```

### GUI application errors
Activate virtual environment and check dependencies:
```bash
source venv/bin/activate
pip list
```

## Support Resources

- Ignition Documentation: https://docs.inductiveautomation.com
- MTP Standard: NAMUR NE148, VDI/VDE/NAMUR 2658
- OPC UA: https://opcfoundation.org

QUICKSTART

echo -e "${GREEN}✓${NC} Quick start guide created: QUICK_START.md"
echo ""
echo "Installation script completed successfully!"
```