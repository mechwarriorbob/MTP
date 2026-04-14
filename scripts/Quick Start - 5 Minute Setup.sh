```bash
#!/bin/bash

###############################################################################
# MTP MODULE MANAGER - QUICK START (5 MINUTE SETUP)
# Complete automated setup for Ignition MTP Module Manager
###############################################################################

echo "=========================================="
echo "MTP MODULE MANAGER - QUICK START"
echo "=========================================="
echo ""

# Color codes for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

###############################################################################
# STEP 1: CHECK PREREQUISITES
###############################################################################
echo -e "${BLUE}[STEP 1/7]${NC} Checking prerequisites..."

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}ERROR: Python 3.7+ is required but not installed${NC}"
    echo "Please install Python from https://www.python.org/downloads/"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo -e "${GREEN}✓${NC} Python ${PYTHON_VERSION} detected"

# Check pip
if ! command -v pip3 &> /dev/null; then
    echo -e "${RED}ERROR: pip is required but not installed${NC}"
    exit 1
fi
echo -e "${GREEN}✓${NC} pip detected"

# Check Java (for Ignition)
if ! command -v java &> /dev/null; then
    echo -e "${YELLOW}WARNING: Java not detected. Required for Ignition Gateway${NC}"
    echo "Download from: https://adoptium.net/"
else
    JAVA_VERSION=$(java -version 2>&1 | head -n 1)
    echo -e "${GREEN}✓${NC} ${JAVA_VERSION}"
fi

echo ""

###############################################################################
# STEP 2: CREATE PROJECT STRUCTURE
###############################################################################
echo -e "${BLUE}[STEP 2/7]${NC} Creating project structure..."

PROJECT_DIR="mtp_ignition_project"
mkdir -p ${PROJECT_DIR}/{modules,peas,uploads,logs,config,database}

echo -e "${GREEN}✓${NC} Created directory structure:"
tree -L 1 ${PROJECT_DIR} 2>/dev/null || ls -la ${PROJECT_DIR}

cd ${PROJECT_DIR}
echo ""

###############################################################################
# STEP 3: CREATE VIRTUAL ENVIRONMENT
###############################################################################
echo -e "${BLUE}[STEP 3/7]${NC} Setting up Python virtual environment..."

python3 -m venv venv

# Activate virtual environment
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source venv/Scripts/activate
else
    source venv/bin/activate
fi

echo -e "${GREEN}✓${NC} Virtual environment created and activated"
echo ""

###############################################################################
# STEP 4: INSTALL DEPENDENCIES
###############################################################################
echo -e "${BLUE}[STEP 4/7]${NC} Installing Python dependencies..."

cat > requirements.txt << 'EOF'
# Core Dependencies
opcua==0.98.13
requests==2.31.0
pyyaml==6.0.1

# GUI Dependencies
tkinterdnd2==0.3.0
pillow==10.1.0

# Database
sqlalchemy==2.0.23

# XML/AML Processing
lxml==4.9.3
xmltodict==0.13.0

# Ignition SDK
java-gateway==0.2.0

# Utilities
python-dateutil==2.8.2
pytz==2023.3
EOF

pip install --upgrade pip
pip install -r requirements.txt

echo -e "${GREEN}✓${NC} All dependencies installed"
echo ""

###############################################################################
# STEP 5: CREATE CONFIGURATION FILES
###############################################################################
echo -e "${BLUE}[STEP 5/7]${NC} Creating configuration files..."

# config.yaml
cat > config/config.yaml << 'EOF'
# Ignition Gateway Configuration
ignition:
  gateway_url: "http://localhost:8088"
  username: "admin"
  password: "password"
  project_name: "MTP_Project"

# OPC UA Configuration
opcua:
  endpoint: "opc.tcp://localhost:4840"
  namespace: "http://opcfoundation.org/UA/"
  security_policy: "None"

# MTP Module Settings
mtp:
  upload_dir: "./uploads"
  module_dir: "./modules"
  pea_dir: "./peas"
  auto_deploy: false
  validate_on_upload: true

# Database Configuration
database:
  type: "sqlite"
  path: "./database/mtp_modules.db"

# Logging
logging:
  level: "INFO"
  file: "./logs/mtp_manager.log"
  max_size_mb: 10
  backup_count: 5
EOF

echo -e "${GREEN}✓${NC} Created config/config.yaml"

# Create database schema
cat > database/schema.sql << 'EOF'
CREATE TABLE IF NOT EXISTS modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    version TEXT NOT NULL,
    vendor TEXT,
    file_path TEXT NOT NULL,
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'uploaded',
    metadata TEXT
);

CREATE TABLE IF NOT EXISTS peas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id INTEGER,
    name TEXT NOT NULL,
    type TEXT,
    services INTEGER DEFAULT 0,
    aml_path TEXT,
    deployed BOOLEAN DEFAULT 0,
    FOREIGN KEY (module_id) REFERENCES modules (id)
);

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pea_id INTEGER,
    name TEXT NOT NULL,
    state TEXT DEFAULT 'idle',
    command TEXT,
    last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (pea_id) REFERENCES peas (id)
);

CREATE INDEX idx_module_name ON modules(name);
CREATE INDEX idx_pea_name ON peas(name);
EOF

sqlite3 database/mtp_modules.db < database/schema.sql
echo -e "${GREEN}✓${NC} Created database schema"

echo ""

###############################################################################
# STEP 6: CREATE MAIN APPLICATION FILES
###############################################################################
echo -e "${BLUE}[STEP 6/7]${NC} Creating application files..."

# Main launcher script
cat > run.py << 'EOF'
#!/usr/bin/env python3
"""
MTP Module Manager - Main Launcher
"""
import sys
import tkinter as tk
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

def main():
    print("=" * 60)
    print("MTP MODULE MANAGER FOR IGNITION SCADA")
    print("=" * 60)
    print("\nStarting GUI application...\n")
    
    root = tk.Tk()
    root.title("MTP Module Manager")
    root.geometry("1200x800")
    
    # Import and initialize GUI (assuming previous GUI code is in mtp_gui.py)
    try:
        from mtp_gui import MTPModuleManagerGUI
        app = MTPModuleManagerGUI(root)
        
        print("✓ Application started successfully!")
        print("✓ Upload your PEA/MTP modules using the interface")
        print("✓ Configure Ignition gateway in Settings tab\n")
        
        root.mainloop()
        
    except ImportError as e:
        print(f"ERROR: Could not import GUI module: {e}")
        print("Please ensure mtp_gui.py is in the current directory")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
EOF

chmod +x run.py

# Create simplified GUI module
cat > mtp_gui.py << 'EOF'
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import yaml
import sqlite3
from pathlib import Path
from datetime import datetime

class MTPModuleManagerGUI:
    def __init__(self, root):
        self.root = root
        self.load_config()
        self.setup_gui()
        self.refresh_module_list()
    
    def load_config(self):
        with open('config/config.yaml', 'r') as f:
            self.config = yaml.safe_load(f)
        self.db_path = self.config['database']['path']
    
    def setup_gui(self):
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Upload Tab
        self.upload_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.upload_frame, text='Upload Modules')
        self.create_upload_tab()
        
        # Modules Tab
        self.modules_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.modules_frame, text='Installed Modules')
        self.create_modules_tab()
        
        # Settings Tab
        self.settings_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.settings_frame, text='Settings')
        self.create_settings_tab()
    
    def create_upload_tab(self):
        # Upload button
        upload_btn = ttk.Button(
            self.upload_frame, 
            text="📁 Select Files to Upload",
            command=self.upload_files
        )
        upload_btn.pack(pady=20)
        
        # Status text
        self.status_text = tk.Text(self.upload_frame, height=20, width=80)
        self.status_text.pack(padx=20, pady=10)
    
    def create_modules_tab(self):
        # Module list
        columns = ('Name', 'Version', 'Vendor', 'Status', 'Upload Date')
        self.module_tree = ttk.Treeview(self.modules_frame, columns=columns, show='tree headings')
        
        for col in columns:
            self.module_tree.heading(col, text=col)
            self.module_tree.column(col, width=150)
        
        self.module_tree.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Refresh button
        ttk.Button(self.modules_frame, text="🔄 Refresh", command=self.refresh_module_list).pack(pady=5)
    
    def create_settings_tab(self):
        # Gateway URL
        ttk.Label(self.settings_frame, text="Ignition Gateway URL:").grid(row=0, column=0, padx=10, pady=10, sticky='w')
        self.gateway_url = tk.StringVar(value=self.config['ignition']['gateway_url'])
        ttk.Entry(self.settings_frame, textvariable=self.gateway_url, width=40).grid(row=0, column=1, padx=10, pady=10)
        
        # Save button
        ttk.Button(self.settings_frame, text="💾 Save Settings", command=self.save_settings).grid(row=10, column=1, pady=20)
    
    def upload_files(self):
        files = filedialog.askopenfilenames(
            title="Select Module Files",
            filetypes=[
                ("All Module Files", "*.modl *.aml *.mtp *.pea *.zip"),
                ("Ignition Modules", "*.modl"),
                ("AutomationML", "*.aml"),
                ("All Files", "*.*")
            ]
        )
        
        if files:
            self.status_text.delete('1.0', tk.END)
            for file in files:
                self.process_upload(file)
    
    def process_upload(self, file_path):
        self.status_text.insert(tk.END, f"\n📤 Uploading: {Path(file_path).name}\n")
        
        # Insert into database
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO modules (name, version, vendor, file_path, status)
                VALUES (?, ?, ?, ?, ?)
            ''', (Path(file_path).stem, '1.0.0', 'Unknown', file_path, 'uploaded'))
            
            conn.commit()
            self.status_text.insert(tk.END, f"✓ Successfully uploaded\n")
            self.refresh_module_list()
            
        except sqlite3.IntegrityError:
            self.status_text.insert(tk.END, f"⚠ Module already exists\n")
        finally:
            conn.close()
    
    def refresh_module_list(self):
        # Clear existing items
        for item in self.module_tree.get_children():
            self.module_tree.delete(item)
        
        # Load from database
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT name, version, vendor, status, upload_date FROM modules')
        
        for row in cursor.fetchall():
            self.module_tree.insert('', 'end', values=row)
        
        conn.close()
    
    def save_settings(self):
        self.config['ignition']['gateway_url'] = self.gateway_url.get()
        
        with open('config/config.yaml', 'w') as f:
            yaml.dump(self.config, f)
        
        messagebox.showinfo("Success", "Settings saved successfully!")
EOF

echo -e "${GREEN}✓${NC} Created application files"
echo ""

###############################################################################
# STEP 7: CREATE START SCRIPTS
###############################################################################
echo -e "${BLUE}[STEP 7/7]${NC} Creating launch scripts..."

# Linux/Mac start script
cat > start.sh << 'EOF'
#!/bin/bash
echo "Starting MTP Module Manager..."
source venv/bin/activate
python3 run.py
EOF
chmod +x start.sh

# Windows start script
cat > start.bat << 'EOF'
@echo off
echo Starting MTP Module Manager...
call venv\Scripts\activate.bat
python run.py
pause
EOF

echo -e "${GREEN}✓${NC} Created start scripts"
echo ""

###############################################################################
# FINAL SUMMARY
###############################################################################
echo ""
echo "=========================================="
echo -e "${GREEN}✓ SETUP COMPLETE!${NC}"
echo "=========================================="
echo ""
echo "📁 Project directory: $(pwd)"
echo ""
echo "🚀 TO START THE APPLICATION:"
echo ""
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    echo "   Windows: Double-click start.bat"
    echo "   Or run:  start.bat"
else
    echo "   Linux/Mac: ./start.sh"
fi
echo ""
echo "🔧 NEXT STEPS:"
echo "   1. Configure Ignition Gateway URL in Settings tab"
echo "   2. Upload your .modl or .aml module files"
echo "   3. Deploy modules to Ignition"
echo ""
echo "📚 CONFIGURATION:"
echo "   - Config file: config/config.yaml"
echo "   - Database: database/mtp_modules.db"
echo "   - Logs: logs/mtp_manager.log"
echo ""
echo "❓ NEED HELP?"
echo "   - Check logs in: logs/"
echo "   - Review config: config/config.yaml"
echo ""
echo "=========================================="
echo ""

# Auto-start option
read -p "Would you like to start the application now? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "Launching MTP Module Manager..."
    sleep 2
    if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
        cmd //c start.bat
    else
        ./start.sh
    fi
fi
```