import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import json
import os
from pathlib import Path
from datetime import datetime
import threading
import queue
import zipfile
import xml.etree.ElementTree as ET


class MTPModuleManagerGUI:
    """
    GUI Application for Managing MTP Modules, PEAs, and Ignition Plugins
    Supports uploading, validation, and deployment of Module Type Packages
    """
    
    def __init__(self, root):
        self.root = root
        self.root.title("MTP Module Manager - Ignition SCADA")
        self.root.geometry("1200x800")
        
        # Data structures
        self.modules = []
        self.pea_modules = []
        self.upload_queue = queue.Queue()
        
        # Configuration
        self.config = {
            "gateway_url": "http://localhost:8088",
            "upload_dir": "./uploads",
            "modules_dir": "./modules",
            "pea_dir": "./pea_modules"
        }
        
        # Create directories
        for dir_path in [self.config["upload_dir"], 
                         self.config["modules_dir"], 
                         self.config["pea_dir"]]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)
        
        self.create_gui()
        self.load_existing_modules()
        
    def create_gui(self):
        """Create the main GUI layout"""
        
        # Menu Bar
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Import Module (.modl)", command=self.import_modl)
        file_menu.add_command(label="Import PEA (.aml)", command=self.import_pea)
        file_menu.add_command(label="Import Multiple Files", command=self.import_multiple)
        file_menu.add_separator()
        file_menu.add_command(label="Settings", command=self.show_settings)
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Tools", menu=tools_menu)
        tools_menu.add_command(label="Validate Module", command=self.validate_module)
        tools_menu.add_command(label="Export Configuration", command=self.export_config)
        tools_menu.add_command(label="Clear All Modules", command=self.clear_modules)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Documentation", command=self.show_documentation)
        help_menu.add_command(label="About", command=self.show_about)
        
        # Main container
        main_container = ttk.Frame(self.root, padding="10")
        main_container.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # Top section - Upload area
        upload_frame = ttk.LabelFrame(main_container, text="Module Upload", padding="10")
        upload_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Button(upload_frame, text="📁 Upload .modl Module", 
                   command=self.import_modl, width=20).grid(row=0, column=0, padx=5)
        ttk.Button(upload_frame, text="📄 Upload PEA (.aml)", 
                   command=self.import_pea, width=20).grid(row=0, column=1, padx=5)
        ttk.Button(upload_frame, text="📦 Batch Upload", 
                   command=self.import_multiple, width=20).grid(row=0, column=2, padx=5)
        
        self.upload_status = ttk.Label(upload_frame, text="Ready to upload modules", 
                                        foreground="green")
        self.upload_status.grid(row=1, column=0, columnspan=3, pady=(10, 0))
        
        # Middle section - Module Lists (side by side)
        list_container = ttk.Frame(main_container)
        list_container.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        list_container.columnconfigure(0, weight=1)
        list_container.columnconfigure(1, weight=1)
        list_container.rowconfigure(0, weight=1)
        
        # MTP Modules List
        mtp_frame = ttk.LabelFrame(list_container, text="MTP Modules (.modl)", padding="5")
        mtp_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        mtp_frame.columnconfigure(0, weight=1)
        mtp_frame.rowconfigure(0, weight=1)
        
        # Treeview for MTP modules
        self.mtp_tree = ttk.Treeview(mtp_frame, columns=("Name", "Version", "Status", "Date"), 
                                     show="tree headings", height=10)
        self.mtp_tree.heading("#0", text="ID")
        self.mtp_tree.heading("Name", text="Module Name")
        self.mtp_tree.heading("Version", text="Version")
        self.mtp_tree.heading("Status", text="Status")
        self.mtp_tree.heading("Date", text="Upload Date")
        
        self.mtp_tree.column("#0", width=50)
        self.mtp_tree.column("Name", width=200)
        self.mtp_tree.column("Version", width=80)
        self.mtp_tree.column("Status", width=100)
        self.mtp_tree.column("Date", width=150)
        
        mtp_scrollbar = ttk.Scrollbar(mtp_frame, orient="vertical", command=self.mtp_tree.yview)
        self.mtp_tree.configure(yscrollcommand=mtp_scrollbar.set)
        
        self.mtp_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        mtp_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # MTP module buttons
        mtp_btn_frame = ttk.Frame(mtp_frame)
        mtp_btn_frame.grid(row=1, column=0, columnspan=2, pady=(5, 0))
        
        ttk.Button(mtp_btn_frame, text="Deploy", command=self.deploy_mtp_module).pack(side=tk.LEFT, padx=2)
        ttk.Button(mtp_btn_frame, text="View Details", command=self.view_mtp_details).pack(side=tk.LEFT, padx=2)
        ttk.Button(mtp_btn_frame, text="Delete", command=self.delete_mtp_module).pack(side=tk.LEFT, padx=2)
        
        # PEA Modules List
        pea_frame = ttk.LabelFrame(list_container, text="PEA Modules (.aml)", padding="5")
        pea_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        pea_frame.columnconfigure(0, weight=1)
        pea_frame.rowconfigure(0, weight=1)
        
        # Treeview for PEA modules
        self.pea_tree = ttk.Treeview(pea_frame, columns=("Name", "Type", "Status", "Date"), 
                                     show="tree headings", height=10)
        self.pea_tree.heading("#0", text="ID")
        self.pea_tree.heading("Name", text="PEA Name")
        self.pea_tree.heading("Type", text="Type")
        self.pea_tree.heading("Status", text="Status")
        self.pea_tree.heading("Date", text="Upload Date")
        
        self.pea_tree.column("#0", width=50)
        self.pea_tree.column("Name", width=200)
        self.pea_tree.column("Type", width=100)
        self.pea_tree.column("Status", width=100)
        self.pea_tree.column("Date", width=150)
        
        pea_scrollbar = ttk.Scrollbar(pea_frame, orient="vertical", command=self.pea_tree.yview)
        self.pea_tree.configure(yscrollcommand=pea_scrollbar.set)
        
        self.pea_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        pea_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # PEA module buttons
        pea_btn_frame = ttk.Frame(pea_frame)
        pea_btn_frame.grid(row=1, column=0, columnspan=2, pady=(5, 0))
        
        ttk.Button(pea_btn_frame, text="Import to MTP", command=self.import_pea_to_mtp).pack(side=tk.LEFT, padx=2)
        ttk.Button(pea_btn_frame, text="View AML", command=self.view_pea_details).pack(side=tk.LEFT, padx=2)
        ttk.Button(pea_btn_frame, text="Delete", command=self.delete_pea_module).pack(side=tk.LEFT, padx=2)
        
        # Bottom section - Log/Console
        log_frame = ttk.LabelFrame(main_container, text="Activity Log", padding="5")
        log_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(10, 0))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, wrap=tk.WORD)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Status bar
        status_frame = ttk.Frame(main_container)
        status_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 0))
        
        self.status_label = ttk.Label(status_frame, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        self.module_count_label = ttk.Label(status_frame, text="Modules: 0 | PEAs: 0", relief=tk.SUNKEN)
        self.module_count_label.pack(side=tk.RIGHT)
        
        # Configure grid weights
        main_container.columnconfigure(0, weight=1)
        main_container.columnconfigure(1, weight=1)
        main_container.rowconfigure(1, weight=3)
        main_container.rowconfigure(2, weight=1)
        
        self.log("MTP Module Manager initialized successfully")
        
    def log(self, message, level="INFO"):
        """Add message to activity log"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level}] {message}\n"
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
        print(log_entry.strip())
        
    def update_status(self, message):
        """Update status bar"""
        self.status_label.config(text=message)
        self.root.update_idletasks()
        
    def update_counts(self):
        """Update module and PEA counts"""
        mtp_count = len(self.modules)
        pea_count = len(self.pea_modules)
        self.module_count_label.config(text=f"Modules: {mtp_count} | PEAs: {pea_count}")
        
    def import_modl(self):
        """Import a .modl module file"""
        filename = filedialog.askopenfilename(
            title="Select MTP Module",
            filetypes=[("Module files", "*.modl"), ("All files", "*.*")]
        )
        
        if filename:
            self.process_modl_file(filename)
            
    def import_pea(self):
        """Import a .aml PEA file"""
        filename = filedialog.askopenfilename(
            title="Select PEA Module",
            filetypes=[("AML files", "*.aml"), ("XML files", "*.xml"), ("All files", "*.*")]
        )
        
        if filename:
            self.process_pea_file(filename)
            
    def import_multiple(self):
        """Import multiple module files at once"""
        filenames = filedialog.askopenfilenames(
            title="Select Multiple Modules",
            filetypes=[("Module files", "*.modl *.aml *.xml"), ("All files", "*.*")]
        )
        
        if filenames:
            self.upload_status.config(text=f"Processing {len(filenames)} files...", foreground="orange")
            for filename in filenames:
                if filename.endswith('.modl'):
                    self.process_modl_file(filename)
                elif filename.endswith(('.aml', '.xml')):
                    self.process_pea_file(filename)
            self.upload_status.config(text=f"Processed {len(filenames)} files", foreground="green")
            
    def process_modl_file(self, filepath):
        """Process and extract .modl file"""
        try:
            self.log(f"Processing module: {os.path.basename(filepath)}")
            self.update_status("Extracting module...")
            
            # Extract module
            module_name = Path(filepath).stem
            extract_path = Path(self.config["modules_dir"]) / module_name
            extract_path.mkdir(parents=True, exist_ok=True)
            
            with zipfile.ZipFile(filepath, 'r') as zip_ref:
                zip_ref.extractall(extract_path)
            
            # Parse module.xml
            module_xml = extract_path / "module.xml"
            if module_xml.exists():
                tree = ET.parse(module_xml)
                root = tree.getroot()
                
                module_info = {
                    "id": len(self.modules) + 1,
                    "name": root.find(".//name").text if root.find(".//name") is not None else module_name,
                    "version": root.find(".//version").text if root.find(".//version") is not None else "1.0.0",
                    "description": root.find(".//description").text if root.find(".//description") is not None else "",
                    "status": "Uploaded",
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "path": str(extract_path),
                    "original_file": filepath
                }
            else:
                module_info = {
                    "id": len(self.modules) + 1,
                    "name": module_name,
                    "version": "Unknown",
                    "description": "No module.xml found",
                    "status": "Warning",
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "path": str(extract_path),
                    "original_file": filepath
                }
            
            self.modules.append(module_info)
            self.add_mtp_to_tree(module_info)
            self.update_counts()
            
            self.log(f"Successfully imported module: {module_info['name']} v{module_info['version']}", "SUCCESS")
            self.update_status("Module imported successfully")
            
        except Exception as e:
            self.log(f"Error processing module: {str(e)}", "ERROR")
            messagebox.showerror("Import Error", f"Failed to import module:\n{str(e)}")
            
    def process_pea_file(self, filepath):
        """Process PEA/AML file"""
        try:
            self.log(f"Processing PEA: {os.path.basename(filepath)}")
            self.update_status("Parsing PEA file...")
            
            # Parse AML/XML
            tree = ET.parse(filepath)
            root = tree.getroot()
            
            # Extract PEA information
            pea_name = Path(filepath).stem
            
            # Try to find InstanceHierarchy or RoleClassLib
            instance_hierarchy = root.find(".//{http://www.dke.de/CAEX}InstanceHierarchy")
            role_class_lib = root.find(".//{http://www.dke.de/CAEX}RoleClassLib")
            
            pea_type = "Unknown"
            if instance_hierarchy is not None:
                pea_type = "Process Equipment Assembly"
            elif role_class_lib is not None:
                pea_type = "Role Class Library"
            
            pea_info = {
                "id": len(self.pea_modules) + 1,
                "name": pea_name,
                "type": pea_type,
                "status": "Parsed",
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "path": filepath,
                "namespace": root.tag.split('}')[0].strip('{') if '}' in root.tag else None
            }
            
            # Copy to PEA directory
            dest_path = Path(self.config["pea_dir"]) / os.path.basename(filepath)
            import shutil
            shutil.copy2(filepath, dest_path)
            pea_info["stored_path"] = str(dest_path)
            
            self.pea_modules.append(pea_info)
            self.add_pea_to_tree(pea_info)
            self.update_counts()
            
            self.log(f"Successfully imported PEA: {pea_info['name']}", "SUCCESS")
            self.update_status("PEA imported successfully")
            
        except Exception as e:
            self.log(f"Error processing PEA: {str(e)}", "ERROR")
            messagebox.showerror("Import Error", f"Failed to import PEA:\n{str(e)}")
            
    def add_mtp_to_tree(self, module_info):
        """Add module to MTP treeview"""
        self.mtp_tree.insert("", tk.END, text=str(module_info["id"]),
                            values=(module_info["name"], module_info["version"],
                                   module_info["status"], module_info["date"]))
        
    def add_pea_to_tree(self, pea_info):
        """Add PEA to treeview"""
        self.pea_tree.insert("", tk.END, text=str(pea_info["id"]),
                            values=(pea_info["name"], pea_info["type"],
                                   pea_info["status"], pea_info["date"]))
        
    def deploy_mtp_module(self):
        """Deploy selected MTP module to Ignition gateway"""
        selection = self.mtp_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a module to deploy")
            return
        
        item = self.mtp_tree.item(selection[0])
        module_id = int(item["text"]) - 1
        module = self.modules[module_id]
        
        response = messagebox.askyesno("Deploy Module", 
                                       f"Deploy module '{module['name']}' v{module['version']} to Ignition Gateway?\n\n"
                                       f"Gateway: {self.config['gateway_url']}")
        
        if response:
            self.log(f"Deploying module: {module['name']}")
            self.update_status("Deploying module...")
            
            # Simulate deployment
            import time
            threading.Thread(target=self._simulate_deployment, args=(module,), daemon=True).start()
            
    def _simulate_deployment(self, module):
        """Simulate module deployment (replace with actual deployment logic)"""
        import time
        time.sleep(2)
        
        module["status"] = "Deployed"
        self.log(f"Module '{module['name']}' deployed successfully", "SUCCESS")
        self.root.after(0, self.refresh_mtp_tree)
        self.root.after(0, lambda: self.update_status("Module deployed"))
        
    def view_mtp_details(self):
        """Show detailed information about selected MTP module"""
        selection = self.mtp_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a module to view")
            return
        
        item = self.mtp_tree.item(selection[0])
        module_id = int(item["text"]) - 1
        module = self.modules[module_id]
        
        details_window = tk.Toplevel(self.root)
        details_window.title(f"Module Details - {module['name']}")
        details_window.geometry("600x400")
        
        text = scrolledtext.ScrolledText(details_window, wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        details = f"""Module Information
==================
Name: {module['name']}
Version: {module['version']}
Status: {module['status']}
Upload Date: {module['date']}
Path: {module['path']}
Original File: {module['original_file']}

Description:
{module.get('description', 'No description available')}

Module Structure:
"""
        
        # List files in module directory
        if os.path.exists(module['path']):
            for root, dirs, files in os.walk(module['path']):
                level = root.replace(module['path'], '').count(os.sep)
                indent = ' ' * 2 * level
                details += f"\n{indent}{os.path.basename(root)}/"
                sub_indent = ' ' * 2 * (level + 1)
                for file in files:
                    details += f"\n{sub_indent}{file}"
        
        text.insert(tk.END, details)
        text.config(state=tk.DISABLED)
        
    def view_pea_details(self):
        """Show detailed information about selected PEA"""
        selection = self.pea_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a PEA to view")
            return
        
        item = self.pea_tree.item(selection[0])
        pea_id = int(item["text"]) - 1
        pea = self.pea_modules[pea_id]
        
        details_window = tk.Toplevel(self.root)
        details_window.title(f"PEA Details - {pea['name']}")
        details_window.geometry("700x500")
        
        text = scrolledtext.ScrolledText(details_window, wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Read and display AML content
        try:
            with open(pea['path'], 'r', encoding='utf-8') as f:
                content = f.read()
            
            details = f"""PEA Information
===============
Name: {pea['name']}
Type: {pea['type']}
Status: {pea['status']}
Upload Date: {pea['date']}
Namespace: {pea.get('namespace', 'N/A')}

AML Content:
============
{content}
"""
            text.insert(tk.END, details)
        except Exception as e:
            text.insert(tk.END, f"Error reading PEA file: {str(e)}")
        
        text.config(state=tk.DISABLED)
        
    def import_pea_to_mtp(self):
        """Convert PEA to MTP module"""
        selection = self.pea_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a PEA to convert")
            return
        
        item = self.pea_tree.item(selection[0])
        pea_id = int(item["text"]) - 1
        pea = self.pea_modules[pea_id]
        
        self.log(f"Converting PEA to MTP: {pea['name']}")
        
        # Create basic MTP structure from PEA
        module_info = {
            "id": len(self.modules) + 1,
            "name": f"{pea['name']}_MTP",
            "version": "1.0.0",
            "description": f"Converted from PEA: {pea['name']}",
            "status": "Converted",
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "path": str(Path(self.config["modules_dir"]) / f"{pea['name']}_MTP"),
            "original_file": pea['path'],
            "source_pea": pea['name']
        }
        
        self.modules.append(module_info)
        self.add_mtp_to_tree(module_info)
        self.update_counts()
        
        self.log(f"Successfully converted PEA to MTP: {module_info['name']}", "SUCCESS")
        messagebox.showinfo("Conversion Complete", 
                          f"PEA '{pea['name']}' converted to MTP module '{module_info['name']}'")
        
    def delete_mtp_module(self):
        """Delete selected MTP module"""
        selection = self.mtp_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a module to delete")
            return
        
        item = self.mtp_tree.item(selection[0])
        module_id = int(item["text"]) - 1
        module = self.modules[module_id]
        
        response = messagebox.askyesno("Delete Module", 
                                       f"Delete module '{module['name']}'?\nThis cannot be undone.")
        
        if response:
            self.mtp_tree.delete(selection[0])
            self.modules.pop(module_id)
            self.update_counts()
            self.log(f"Deleted module: {module['name']}", "WARNING")
            
    def delete_pea_module(self):
        """Delete selected PEA module"""
        selection = self.pea_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a PEA to delete")
            return
        
        item = self.pea_tree.item(selection[0])
        pea_id = int(item["text"]) - 1
        pea = self.pea_modules[pea_id]
        
        response = messagebox.askyesno("Delete PEA", 
                                       f"Delete PEA '{pea['name']}'?\nThis cannot be undone.")
        
        if response:
            self.pea_tree.delete(selection[0])
            self.pea_modules.pop(pea_id)
            self.update_counts()
            self.log(f"Deleted PEA: {pea['name']}", "WARNING")
            
    def refresh_mtp_tree(self):
        """Refresh MTP module tree"""
        for item in self.mtp_tree.get_children():
            self.mtp_tree.delete(item)
        for module in self.modules:
            self.add_mtp_to_tree(module)
            
    def validate_module(self):
        """Validate selected module structure"""
        selection = self.mtp_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a module to validate")
            return
        
        item = self.mtp_tree.item(selection[0])
        module_id = int(item["text"]) - 1
        module = self.modules[module_id]
        
        self.log(f"Validating module: {module['name']}")
        
        validation_results = []
        
        # Check for module.xml
        module_xml = Path(module['path']) / "module.xml"
        if module_xml.exists():
            validation_results.append("✓ module.xml found")
        else:
            validation_results.append("✗ module.xml missing")
        
        # Check for common directories
        for dir_name in ['gateway', 'designer', 'client']:
            dir_path = Path(module['path']) / dir_name
            if dir_path.exists():
                validation_results.append(f"✓ {dir_name}/ directory found")
            else:
                validation_results.append(f"✗ {dir_name}/ directory missing")
        
        result_text = "\n".join(validation_results)
        messagebox.showinfo("Validation Results", 
                          f"Module: {module['name']}\n\n{result_text}")
        
        self.log(f"Validation complete for {module['name']}")
        
    def export_config(self):
        """Export current configuration"""
        filename = filedialog.asksaveasfilename(
            title="Export Configuration",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if filename:
            config_data = {
                "config": self.config,
                "modules": self.modules,
                "pea_modules": self.pea_modules,
                "export_date": datetime.now().isoformat()
            }
            
            with open(filename, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            self.log(f"Configuration exported to {filename}", "SUCCESS")
            messagebox.showinfo("Export Complete", "Configuration exported successfully")
            
    def clear_modules(self):
        """Clear all loaded modules"""
        response = messagebox.askyesno("Clear All", 
                                       "Clear all modules and PEAs?\nThis will not delete files.")
        if response:
            self.modules.clear()
            self.pea_modules.clear()
            self.refresh_mtp_tree()
            for item in self.pea_tree.get_children():
                self.pea_tree.delete(item)
            self.update_counts()
            self.log("All modules cleared", "WARNING")
            
    def show_settings(self):
        """Show settings dialog"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("Settings")
        settings_window.geometry("500x300")
        
        ttk.Label(settings_window, text="Gateway URL:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)
        gateway_entry = ttk.Entry(settings_window, width=40)
        gateway_entry.insert(0, self.config["gateway_url"])
        gateway_entry.grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(settings_window, text="Upload Directory:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        upload_entry = ttk.Entry(settings_window, width=40)
        upload_entry.insert(0, self.config["upload_dir"])
        upload_entry.grid(row=1, column=1, padx=10, pady=5)
        
        ttk.Label(settings_window, text="Modules Directory:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=5)
        modules_entry = ttk.Entry(settings_window, width=40)
        modules_entry.insert(0, self.config["modules_dir"])
        modules_entry.grid(row=2, column=1, padx=10, pady=5)
        
        ttk.Label(settings_window, text="PEA Directory:").grid(row=3, column=0, sticky=tk.W, padx=10, pady=5)
        pea_entry = ttk.Entry(settings_window, width=40)
        pea_entry.insert(0, self.config["pea_dir"])
        pea_entry.grid(row=3, column=1, padx=10, pady=5)
        
        def save_settings():
            self.config["gateway_url"] = gateway_entry.get()
            self.config["upload_dir"] = upload_entry.get()
            self.config["modules_dir"] = modules_entry.get()
            self.config["pea_dir"] = pea_entry.get()
            self.log("Settings updated", "SUCCESS")
            settings_window.destroy()
        
        ttk.Button(settings_window, text="Save", command=save_settings).grid(row=4, column=0, columnspan=2, pady=20)
        
    def show_documentation(self):
        """Show documentation window"""
        doc_window = tk.Toplevel(self.root)
        doc_window.title("Documentation")
        doc_window.geometry("700x600")
        
        text = scrolledtext.ScrolledText(doc_window, wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        docs = """MTP Module Manager - Documentation
=====================================

Overview:
---------
This application manages Module Type Packages (MTP) and Process Equipment Assemblies (PEA)
for Ignition SCADA systems following NAMUR NE148 and VDI/VDE/NAMUR 2658 standards.

Features:
---------
1. Upload and manage .modl module files
2. Import and parse .aml PEA files (AutomationML)
3. Batch upload multiple files
4. Deploy modules to Ignition Gateway
5. Convert PEAs to MTP modules
6. Validate module structure
7. Export configuration

File Types:
-----------
- .modl: Ignition module package (ZIP format)
- .aml/.xml: AutomationML PEA files

Workflow:
---------
1. Upload modules using "Upload .modl Module" or drag-and-drop
2. Import PEA files for process equipment definitions
3. View module details and validate structure
4. Convert PEAs to MTP modules if needed
5. Deploy modules to Ignition Gateway
6. Monitor deployment in Activity Log

Module Structure:
-----------------
A valid MTP module should contain:
- module.xml (required metadata)
- gateway/ (gateway scope resources)
- designer/ (designer scope resources)
- client/ (client scope resources)

PEA Files:
----------
PEA files follow AutomationML format and contain:
- InstanceHierarchy: Equipment structure
- SystemUnitClassLib: Equipment types
- RoleClassLib: Role definitions
- InterfaceClassLib: Interface definitions

Tips:
-----
- Use batch upload for multiple files
- Validate modules before deployment
- Export configuration regularly for backup
- Check Activity Log for errors

Support:
--------
For issues or questions, refer to:
- NAMUR NE148 specification
- Ignition SDK documentation
- AutomationML standards
"""
        
        text.insert(tk.END, docs)
        text.config(state=tk.DISABLED)
        
    def show_about(self):
        """Show about dialog"""
        messagebox.showinfo("About", 
                          "MTP Module Manager v1.0\n\n"
                          "For Ignition SCADA\n"
                          "Module Type Package Management\n\n"
                          "Supports:\n"
                          "- NAMUR NE148\n"
                          "- VDI/VDE/NAMUR 2658\n"
                          "- AutomationML PEAs\n\n"
                          "© 2024")
        
    def load_existing_modules(self):
        """Load existing modules from directories on startup"""
        self.log("Scanning for existing modules...")
        
        # Scan modules directory
        modules_path = Path(self.config["modules_dir"])
        if modules_path.exists():
            for item in modules_path.iterdir():
                if item.is_dir():
                    module_xml = item / "module.xml"
                    if module_xml.exists():
                        try:
                            tree = ET.parse(module_xml)
                            root = tree.getroot()
                            
                            module_info = {
                                "id": len(self.modules) + 1,
                                "name": root.find(".//name").text if root.find(".//name") is not None else item.name,
                                "version": root.find(".//version").text if root.find(".//version") is not None else "1.0.0",
                                "description": root.find(".//description").text if root.find(".//description") is not None else "",
                                "status": "Loaded",
                                "date": datetime.fromtimestamp(item.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                                "path": str(item),
                                "original_file": "N/A"
                            }
                            
                            self.modules.append(module_info)
                            self.add_mtp_to_tree(module_info)
                        except Exception as e:
                            self.log(f"Error loading module {item.name}: {str(e)}", "ERROR")
        
        # Scan PEA directory
        pea_path = Path(self.config["pea_dir"])
        if pea_path.exists():
            for item in pea_path.iterdir():
                if item.suffix in ['.aml', '.xml']:
                    try:
                        pea_info = {
                            "id": len(self.pea_modules) + 1,
                            "name": item.stem,
                            "type": "Process Equipment Assembly",
                            "status": "Loaded",
                            "date": datetime.fromtimestamp(item.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                            "path": str(item),
                            "stored_path": str(item)
                        }
                        
                        self.pea_modules.append(pea_info)
                        self.add_pea_to_tree(pea_info)
                    except Exception as e:
                        self.log(f"Error loading PEA {item.name}: {str(e)}", "ERROR")
        
        self.update_counts()
        self.log(f"Loaded {len(self.modules)} modules and {len(self.pea_modules)} PEAs")


def main():
    """Main entry point"""
    root = tk.Tk()
    app = MTPModuleManagerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()