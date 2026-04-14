"""
MTP Manifest Generator and Integration Guide
Module Type Package (MTP) for Ignition SCADA Platform

This module provides utilities for generating MTP manifests and integrating
custom modules with Inductive Automation's Ignition SCADA system.

Author: Module Development Team
Version: 1.0.0
Compatible with: Ignition 8.x
"""

import json
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime
from typing import Dict, List, Optional, Any
import hashlib
import zipfile
import os


class MTPManifest:
    """
    Generates module.xml manifest files for Ignition Module Type Packages.
    The manifest defines module metadata, dependencies, and resources.
    """
    
    def __init__(self, module_id: str, module_name: str, version: str):
        """
        Initialize MTP Manifest Generator
        
        Args:
            module_id: Unique identifier (e.g., com.company.module)
            module_name: Human-readable module name
            version: Semantic version (e.g., 1.0.0)
        """
        self.module_id = module_id
        self.module_name = module_name
        self.version = version
        self.description = ""
        self.author = ""
        self.documentation_url = ""
        self.min_ignition_version = "8.0.0"
        self.dependencies = []
        self.hooks = []
        self.resources = []
        
    def set_metadata(self, description: str, author: str, 
                    documentation_url: str = "", min_ignition_version: str = "8.0.0"):
        """Set module metadata information"""
        self.description = description
        self.author = author
        self.documentation_url = documentation_url
        self.min_ignition_version = min_ignition_version
        
    def add_dependency(self, module_id: str, scope: str = "G"):
        """
        Add module dependency
        
        Args:
            module_id: ID of required module
            scope: G=Gateway, D=Designer, C=Client, CD=Client+Designer
        """
        self.dependencies.append({
            "module_id": module_id,
            "scope": scope
        })
        
    def add_hook(self, hook_class: str, scope: str = "G"):
        """
        Add module hook class
        
        Args:
            hook_class: Fully qualified class name
            scope: G=Gateway, D=Designer, C=Client
        """
        self.hooks.append({
            "class": hook_class,
            "scope": scope
        })
        
    def add_resource(self, resource_type: str, path: str, scope: str = "G"):
        """
        Add module resource (scripts, images, etc.)
        
        Args:
            resource_type: Type of resource (script, icon, jar, etc.)
            path: Path to resource file
            scope: Deployment scope
        """
        self.resources.append({
            "type": resource_type,
            "path": path,
            "scope": scope
        })
        
    def generate_xml(self) -> str:
        """Generate module.xml manifest content"""
        root = ET.Element("module")
        
        # Basic module info
        ET.SubElement(root, "id").text = self.module_id
        ET.SubElement(root, "name").text = self.module_name
        ET.SubElement(root, "version").text = self.version
        ET.SubElement(root, "description").text = self.description
        ET.SubElement(root, "author").text = self.author
        
        if self.documentation_url:
            ET.SubElement(root, "documentation-url").text = self.documentation_url
            
        # Ignition requirements
        requirements = ET.SubElement(root, "requirements")
        ET.SubElement(requirements, "ignition-version").text = self.min_ignition_version
        
        # Dependencies
        if self.dependencies:
            deps = ET.SubElement(root, "dependencies")
            for dep in self.dependencies:
                dep_elem = ET.SubElement(deps, "dependency")
                ET.SubElement(dep_elem, "module-id").text = dep["module_id"]
                ET.SubElement(dep_elem, "scope").text = dep["scope"]
        
        # Module hooks
        if self.hooks:
            hooks_elem = ET.SubElement(root, "hooks")
            for hook in self.hooks:
                hook_elem = ET.SubElement(hooks_elem, "hook")
                hook_elem.set("class", hook["class"])
                hook_elem.set("scope", hook["scope"])
        
        # Resources
        if self.resources:
            resources_elem = ET.SubElement(root, "resources")
            for resource in self.resources:
                res_elem = ET.SubElement(resources_elem, "resource")
                res_elem.set("type", resource["type"])
                res_elem.set("path", resource["path"])
                res_elem.set("scope", resource["scope"])
        
        # Pretty print XML
        xml_str = ET.tostring(root, encoding='unicode')
        dom = minidom.parseString(xml_str)
        return dom.toprettyxml(indent="  ")
    
    def save_manifest(self, output_path: str = "module.xml"):
        """Save manifest to file"""
        xml_content = self.generate_xml()
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(xml_content)
        print(f"Manifest saved to: {output_path}")


class GatewayHook:
    """
    Base class for Ignition Gateway Hook implementation.
    Gateway hooks execute on the Gateway scope and provide module initialization.
    """
    
    def __init__(self, context):
        """
        Initialize Gateway Hook
        
        Args:
            context: Gateway context provided by Ignition
        """
        self.context = context
        self.logger = None
        
    def setup(self, context):
        """
        Called when module is first installed or upgraded.
        Use for database setup, resource initialization, etc.
        """
        print(f"[Gateway Hook] Setup initiated for context: {context}")
        # Initialize logger
        self.logger = context.getLogger(self.__class__.__name__)
        self.logger.info("Gateway module setup completed")
        
    def startup(self, startup_state):
        """
        Called during Gateway startup after setup.
        Use to start services, register handlers, etc.
        """
        print(f"[Gateway Hook] Startup initiated with state: {startup_state}")
        if self.logger:
            self.logger.info("Gateway module starting up")
            
    def shutdown(self):
        """
        Called during Gateway shutdown.
        Use to cleanup resources, stop services, etc.
        """
        print("[Gateway Hook] Shutdown initiated")
        if self.logger:
            self.logger.info("Gateway module shutting down")
            
    def get_mount_path(self) -> str:
        """Return the web mount path for HTTP resources"""
        return "/system/custom-module"
    
    def is_free_module(self) -> bool:
        """Return whether this is a free module (no licensing)"""
        return True


class DesignerHook:
    """
    Base class for Ignition Designer Hook implementation.
    Designer hooks execute in the Designer scope for UI customization.
    """
    
    def __init__(self, context):
        """
        Initialize Designer Hook
        
        Args:
            context: Designer context provided by Ignition
        """
        self.context = context
        
    def startup(self, context, deserializer):
        """
        Called when Designer starts up.
        Register custom components, palette items, etc.
        """
        print(f"[Designer Hook] Startup initiated")
        # Register custom components
        self.register_components()
        
    def shutdown(self):
        """Called when Designer shuts down"""
        print("[Designer Hook] Shutdown initiated")
        
    def register_components(self):
        """Register custom Designer components"""
        print("[Designer Hook] Registering custom components")
        # Example: Register custom palette items, property editors, etc.
        
    def get_workspace_panels(self):
        """Return list of custom workspace panels"""
        return []


class ClientHook:
    """
    Base class for Ignition Client Hook implementation.
    Client hooks execute in Vision Client scope.
    """
    
    def __init__(self, context):
        """
        Initialize Client Hook
        
        Args:
            context: Client context provided by Ignition
        """
        self.context = context
        
    def startup(self, context):
        """
        Called when Vision Client starts up.
        Initialize client-side resources.
        """
        print(f"[Client Hook] Startup initiated")
        
    def shutdown(self):
        """Called when Vision Client shuts down"""
        print("[Client Hook] Shutdown initiated")
        
    def configure(self, panel):
        """Configure client-side UI panels"""
        print("[Client Hook] Configuring client panels")


class ScriptModule:
    """
    Base class for custom Ignition scripting functions.
    Scripts added here become available in the Ignition scripting environment.
    """
    
    @staticmethod
    def custom_function(param1, param2):
        """
        Example custom scripting function.
        This would be called as: system.custom.custom_function(a, b)
        
        Args:
            param1: First parameter
            param2: Second parameter
            
        Returns:
            Result of custom operation
        """
        print(f"Custom function called with: {param1}, {param2}")
        return param1 + param2
    
    @staticmethod
    def process_data(data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process industrial data with custom logic
        
        Args:
            data: List of data point dictionaries
            
        Returns:
            Processed data summary
        """
        print(f"Processing {len(data)} data points")
        
        if not data:
            return {"status": "no_data", "count": 0}
        
        # Calculate statistics
        total = len(data)
        avg_value = sum(d.get('value', 0) for d in data) / total
        
        return {
            "status": "success",
            "count": total,
            "average": avg_value,
            "timestamp": datetime.now().isoformat()
        }


class TagProvider:
    """
    Custom tag provider implementation for Ignition.
    Allows creation of custom tag sources and data handlers.
    """
    
    def __init__(self, provider_name: str):
        """
        Initialize Tag Provider
        
        Args:
            provider_name: Name of the tag provider
        """
        self.provider_name = provider_name
        self.tags = {}
        
    def create_tag(self, tag_path: str, tag_type: str, initial_value=None):
        """
        Create a new tag in the provider
        
        Args:
            tag_path: Full path to the tag
            tag_type: Data type (Int4, Float8, String, Boolean, etc.)
            initial_value: Starting value for the tag
        """
        self.tags[tag_path] = {
            "type": tag_type,
            "value": initial_value,
            "quality": "Good",
            "timestamp": datetime.now()
        }
        print(f"Tag created: {tag_path} ({tag_type})")
        
    def read_tag(self, tag_path: str) -> Optional[Dict[str, Any]]:
        """Read tag value and metadata"""
        tag = self.tags.get(tag_path)
        if tag:
            print(f"Reading tag: {tag_path} = {tag['value']}")
            return tag
        print(f"Tag not found: {tag_path}")
        return None
        
    def write_tag(self, tag_path: str, value: Any) -> bool:
        """Write value to tag"""
        if tag_path in self.tags:
            self.tags[tag_path]["value"] = value
            self.tags[tag_path]["timestamp"] = datetime.now()
            print(f"Tag written: {tag_path} = {value}")
            return True
        print(f"Cannot write to non-existent tag: {tag_path}")
        return False
    
    def browse_tags(self, path: str = "") -> List[str]:
        """Browse tags under a path"""
        if not path:
            return list(self.tags.keys())
        return [t for t in self.tags.keys() if t.startswith(path)]


class MTPBuilder:
    """
    Complete MTP package builder.
    Assembles all components into a deployable .modl file.
    """
    
    def __init__(self, manifest: MTPManifest):
        """
        Initialize MTP Builder
        
        Args:
            manifest: MTPManifest instance with module configuration
        """
        self.manifest = manifest
        self.build_dir = "build"
        self.output_file = f"{manifest.module_id}-{manifest.version}.modl"
        
    def add_jar_file(self, jar_path: str):
        """Add compiled JAR file to module"""
        self.manifest.add_resource("jar", jar_path, "G")
        print(f"Added JAR: {jar_path}")
        
    def add_icon(self, icon_path: str):
        """Add module icon"""
        self.manifest.add_resource("icon", icon_path, "G")
        print(f"Added icon: {icon_path}")
        
    def add_documentation(self, doc_path: str):
        """Add documentation files"""
        self.manifest.add_resource("doc", doc_path, "G")
        print(f"Added documentation: {doc_path}")
        
    def build(self) -> str:
        """
        Build the complete .modl package
        
        Returns:
            Path to generated .modl file
        """
        print(f"\nBuilding MTP package: {self.output_file}")
        print("=" * 60)
        
        # Create build directory
        os.makedirs(self.build_dir, exist_ok=True)
        
        # Generate manifest
        manifest_path = os.path.join(self.build_dir, "module.xml")
        self.manifest.save_manifest(manifest_path)
        
        # Create .modl file (signed zip archive)
        modl_path = os.path.join(self.build_dir, self.output_file)
        
        with zipfile.ZipFile(modl_path, 'w', zipfile.ZIP_DEFLATED) as modl:
            # Add manifest
            modl.write(manifest_path, "module.xml")
            
            # Add resources
            for resource in self.manifest.resources:
                if os.path.exists(resource['path']):
                    modl.write(resource['path'], os.path.basename(resource['path']))
                    print(f"  + Added: {resource['path']}")
        
        print(f"\nModule package built successfully: {modl_path}")
        print(f"Package size: {os.path.getsize(modl_path)} bytes")
        return modl_path
    
    def generate_signature(self, modl_path: str) -> str:
        """
        Generate SHA-256 signature for module verification
        
        Args:
            modl_path: Path to .modl file
            
        Returns:
            Hex digest of file signature
        """
        sha256_hash = hashlib.sha256()
        with open(modl_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        
        signature = sha256_hash.hexdigest()
        print(f"\nModule signature (SHA-256): {signature}")
        return signature


# ============================================================================
# EXAMPLE USAGE AND DEMONSTRATION
# ============================================================================

def create_sample_module():
    """
    Demonstration of creating a complete MTP module for Ignition.
    This example creates a custom industrial data processing module.
    """
    
    print("\n" + "=" * 60)
    print("IGNITION MTP MODULE BUILDER - DEMONSTRATION")
    print("=" * 60 + "\n")
    
    # Step 1: Create manifest
    print("STEP 1: Creating Module Manifest")
    print("-" * 60)
    manifest = MTPManifest(
        module_id="com.industrial.dataprocessor",
        module_name="Industrial Data Processor",
        version="1.0.0"
    )
    
    manifest.set_metadata(
        description="Advanced data processing module for industrial automation",
        author="Industrial Automation Team",
        documentation_url="https://docs.example.com/data-processor",
        min_ignition_version="8.1.0"
    )
    
    # Step 2: Add dependencies
    print("\nSTEP 2: Adding Module Dependencies")
    print("-" * 60)
    manifest.add_dependency("com.inductiveautomation.vision", "CD")
    manifest.add_dependency("com.inductiveautomation.perspective", "G")
    
    # Step 3: Add hooks
    print("\nSTEP 3: Registering Module Hooks")
    print("-" * 60)
    manifest.add_hook("com.industrial.dataprocessor.GatewayHookImpl", "G")
    manifest.add_hook("com.industrial.dataprocessor.DesignerHookImpl", "D")
    manifest.add_hook("com.industrial.dataprocessor.ClientHookImpl", "C")
    
    # Step 4: Add resources
    print("\nSTEP 4: Adding Module Resources")
    print("-" * 60)
    manifest.add_resource("jar", "lib/dataprocessor-core.jar", "G")
    manifest.add_resource("icon", "resources/module-icon.png", "G")
    manifest.add_resource("script", "scripts/custom_functions.py", "G")
    
    # Step 5: Generate manifest XML
    print("\nSTEP 5: Generating Manifest XML")
    print("-" * 60)
    xml_output = manifest.generate_xml()
    print(xml_output)
    
    return manifest


def demonstrate_hooks():
    """Demonstrate module hook implementations"""
    
    print("\n" + "=" * 60)
    print("MODULE HOOKS DEMONSTRATION")
    print("=" * 60 + "\n")
    
    # Mock context object
    class MockContext:
        def getLogger(self, name):
            class MockLogger:
                def info(self, msg):
                    print(f"[INFO] {msg}")
            return MockLogger()
    
    context = MockContext()
    
    # Gateway Hook
    print("Gateway Hook Lifecycle:")
    print("-" * 60)
    gateway_hook = GatewayHook(context)
    gateway_hook.setup(context)
    gateway_hook.startup("RUNNING")
    print(f"Mount path: {gateway_hook.get_mount_path()}")
    print(f"Free module: {gateway_hook.is_free_module()}")
    gateway_hook.shutdown()
    
    # Designer Hook
    print("\n\nDesigner Hook Lifecycle:")
    print("-" * 60)
    designer_hook = DesignerHook(context)
    designer_hook.startup(context, None)
    designer_hook.shutdown()
    
    # Client Hook
    print("\n\nClient Hook Lifecycle:")
    print("-" * 60)
    client_hook = ClientHook(context)
    client_hook.startup(context)
    client_hook.shutdown()


def demonstrate_scripting():
    """Demonstrate custom scripting functions"""
    
    print("\n" + "=" * 60)
    print("CUSTOM SCRIPTING FUNCTIONS DEMONSTRATION")
    print("=" * 60 + "\n")
    
    # Custom function
    result = ScriptModule.custom_function(10, 25)
    print(f"Result: {result}")
    
    # Data processing
    sample_data = [
        {"name": "Temp1", "value": 72.5},
        {"name": "Temp2", "value": 68.3},
        {"name": "Temp3", "value": 75.1},
        {"name": "Pressure1", "value": 101.3},
        {"name": "Pressure2", "value": 98.7}
    ]
    
    processed = ScriptModule.process_data(sample_data)
    print(f"\nProcessed Data Summary:")
    for key, value in processed.items():
        print(f"  {key}: {value}")


def demonstrate_tag_provider():
    """Demonstrate custom tag provider"""
    
    print("\n" + "=" * 60)
    print("CUSTOM TAG PROVIDER DEMONSTRATION")
    print("=" * 60 + "\n")
    
    # Create provider
    provider = TagProvider("CustomProvider")
    
    # Create tags
    print("Creating Tags:")
    print("-" * 60)
    provider.create_tag("[CustomProvider]Temperature/Reactor1", "Float8", 72.5)
    provider.create_tag("[CustomProvider]Temperature/Reactor2", "Float8", 68.3)
    provider.create_tag("[CustomProvider]Pressure/MainLine", "Float8", 101.3)
    provider.create_tag("[CustomProvider]Status/SystemRunning", "Boolean", True)
    
    # Read tags
    print("\n\nReading Tags:")
    print("-" * 60)
    tag_data = provider.read_tag("[CustomProvider]Temperature/Reactor1")
    if tag_data:
        print(f"  Value: {tag_data['value']}")
        print(f"  Quality: {tag_data['quality']}")
        print(f"  Timestamp: {tag_data['timestamp']}")
    
    # Write tags
    print("\n\nWriting Tags:")
    print("-" * 60)
    provider.write_tag("[CustomProvider]Temperature/Reactor1", 75.8)
    
    # Browse tags
    print("\n\nBrowsing Tags:")
    print("-" * 60)
    all_tags = provider.browse_tags()
    for tag in all_tags:
        print(f"  {tag}")
    
    # Browse filtered
    print("\n\nBrowsing Temperature Tags:")
    print("-" * 60)
    temp_tags = provider.browse_tags("[CustomProvider]Temperature/")
    for tag in temp_tags:
        print(f"  {tag}")


def build_complete_module():
    """Build a complete deployable module"""
    
    print("\n" + "=" * 60)
    print("BUILDING COMPLETE MTP PACKAGE")
    print("=" * 60 + "\n")
    
    # Create manifest
    manifest = create_sample_module()
    
    # Create builder
    builder = MTPBuilder(manifest)
    
    # Build package
    print("\n\nInitiating Build Process:")
    print("-" * 60)
    try:
        modl_path = builder.build()
        signature = builder.generate_signature(modl_path)
        
        print("\n\n" + "=" * 60)
        print("BUILD COMPLETE")
        print("=" * 60)
        print(f"\nModule File: {modl_path}")
        print(f"Signature: {signature}")
        print("\nInstallation Instructions:")
        print("1. Navigate to Ignition Gateway Config page")
        print("2. Go to System > Modules")
        print("3. Click 'Install or Upgrade a Module'")
        print("4. Select the .modl file")
        print("5. Restart Gateway when prompted")
        
    except Exception as e:
        print(f"\nBuild failed: {e}")


def main():
    """Main demonstration function"""
    
    print("\n" + "=" * 80)
    print(" " * 20 + "IGNITION MTP MODULE DEVELOPMENT KIT")
    print(" " * 15 + "Module Type Package Generator and Integration Guide")
    print("=" * 80)
    
    # Run all demonstrations
    create_sample_module()
    demonstrate_hooks()
    demonstrate_scripting()
    demonstrate_tag_provider()
    build_complete_module()
    
    print("\n\n" + "=" * 80)
    print("DEMONSTRATION COMPLETE")
    print("=" * 80)
    print("\nThis guide demonstrated:")
    print("  ✓ MTP manifest generation")
    print("  ✓ Gateway, Designer, and Client hooks")
    print("  ✓ Custom scripting functions")
    print("  ✓ Tag provider implementation")
    print("  ✓ Complete module packaging")
    print("\nFor production use:")
    print("  - Compile Java/Python code to JAR files")
    print("  - Sign modules with valid certificates")
    print("  - Implement proper error handling")
    print("  - Add comprehensive logging")
    print("  - Create unit and integration tests")
    print("  - Document all APIs and functions")
    print("\nRefer to Ignition SDK documentation for advanced features:")
    print("  https://docs.inductiveautomation.com/")


if __name__ == "__main__":
    main()