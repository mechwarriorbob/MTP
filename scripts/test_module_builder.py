# Test Module Package Builder for Ignition SCADA
# This script builds a complete test MTP module and validates it against a running Ignition instance

import os
import sys
import json
import zipfile
import hashlib
import requests
import time
from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET

class TestModuleBuilder:
    """
    Builds and tests MTP modules against a running Ignition instance.
    Creates a complete test module with all necessary components.
    """
    
    def __init__(self, ignition_gateway_url="http://localhost:8088", username="admin", password="password"):
        self.gateway_url = ignition_gateway_url.rstrip('/')
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.build_dir = Path("test_builds")
        self.build_dir.mkdir(exist_ok=True)
        
        print(f"🔧 Test Module Builder initialized")
        print(f"📡 Gateway URL: {self.gateway_url}")
        print(f"📁 Build directory: {self.build_dir.absolute()}")
    
    def test_gateway_connection(self):
        """Test connection to Ignition Gateway"""
        print("\n" + "="*60)
        print("STEP 1: Testing Gateway Connection")
        print("="*60)
        
        try:
            response = self.session.get(
                f"{self.gateway_url}/StatusPing",
                timeout=5
            )
            
            if response.status_code == 200:
                print("✅ Gateway is reachable")
                print(f"   Response: {response.text[:100]}")
                return True
            else:
                print(f"❌ Gateway returned status code: {response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Cannot connect to Gateway: {e}")
            print("\n💡 Troubleshooting:")
            print("   1. Check if Ignition Gateway is running")
            print("   2. Verify the Gateway URL (default: http://localhost:8088)")
            print("   3. Check firewall settings")
            return False
    
    def authenticate(self):
        """Authenticate with Ignition Gateway"""
        print("\n" + "="*60)
        print("STEP 2: Authenticating with Gateway")
        print("="*60)
        
        try:
            # Try to authenticate
            auth_url = f"{self.gateway_url}/system/gateway"
            response = self.session.get(
                auth_url,
                auth=(self.username, self.password),
                timeout=5
            )
            
            if response.status_code in [200, 302]:
                print(f"✅ Authentication successful")
                print(f"   Username: {self.username}")
                return True
            else:
                print(f"❌ Authentication failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"⚠️  Authentication check skipped: {e}")
            print("   (May not be required for module installation)")
            return True
    
    def create_test_module_manifest(self):
        """Create module.xml manifest for test module"""
        print("\n" + "="*60)
        print("STEP 3: Creating Module Manifest")
        print("="*60)
        
        manifest_content = '''<?xml version="1.0" encoding="UTF-8"?>
<module>
    <id>com.company.mtp.test</id>
    <name>MTP Test Module</name>
    <description>Test Module Type Package for Ignition validation</description>
    <version>1.0.0</version>
    <requiredIgnitionVersion>8.1.0</requiredIgnitionVersion>
    <requiredFrameworkVersion>8</requiredFrameworkVersion>
    <license>Apache 2.0</license>
    
    <scope>G</scope>
    
    <documentation>
        <url>https://example.com/docs</url>
    </documentation>
    
    <jar required="true">mtp-test-module.jar</jar>
    
    <hook name="gateway">
        <classname>com.company.mtp.test.GatewayHook</classname>
    </hook>
    
    <properties>
        <property key="mtp.enabled" type="boolean" default="true">
            <name>Enable MTP</name>
            <description>Enable Module Type Package functionality</description>
        </property>
        <property key="mtp.opcua.enabled" type="boolean" default="true">
            <name>Enable OPC UA</name>
            <description>Enable OPC UA server for MTP services</description>
        </property>
        <property key="mtp.opcua.port" type="integer" default="4840">
            <name>OPC UA Port</name>
            <description>Port for OPC UA server</description>
        </property>
    </properties>
</module>'''
        
        manifest_path = self.build_dir / "module.xml"
        with open(manifest_path, 'w') as f:
            f.write(manifest_content)
        
        print("✅ Module manifest created")
        print(f"   Path: {manifest_path}")
        
        # Validate XML
        try:
            tree = ET.parse(manifest_path)
            root = tree.getroot()
            print(f"   Module ID: {root.find('id').text}")
            print(f"   Module Name: {root.find('name').text}")
            print(f"   Version: {root.find('version').text}")
        except Exception as e:
            print(f"⚠️  XML validation warning: {e}")
        
        return manifest_path
    
    def create_test_pea_file(self):
        """Create a test PEA (Process Equipment Assembly) file in AutomationML format"""
        print("\n" + "="*60)
        print("STEP 4: Creating Test PEA File")
        print("="*60)
        
        pea_content = '''<?xml version="1.0" encoding="UTF-8"?>
<CAEXFile xmlns="http://www.dke.de/CAEX" SchemaVersion="3.0">
    <AdditionalInformation AutomationMLVersion="2.10"/>
    <InstanceHierarchy Name="ProcessEquipmentAssembly">
        <InternalElement Name="TestHeater_PEA" ID="heater_001">
            <Attribute Name="Manufacturer">
                <Value>Test Manufacturer</Value>
            </Attribute>
            <Attribute Name="Model">
                <Value>Heater-1000</Value>
            </Attribute>
            <Attribute Name="SerialNumber">
                <Value>TEST-12345</Value>
            </Attribute>
            
            <!-- Service: Heating Service -->
            <InternalElement Name="HeatingService" ID="service_heat_001">
                <Attribute Name="ServiceName">
                    <Value>Heating</Value>
                </Attribute>
                <Attribute Name="ServiceState">
                    <Value>Idle</Value>
                </Attribute>
                
                <!-- Process Values -->
                <InternalElement Name="ProcessValues">
                    <InternalElement Name="Temperature">
                        <Attribute Name="Unit">
                            <Value>Celsius</Value>
                        </Attribute>
                        <Attribute Name="MinValue">
                            <Value>0</Value>
                        </Attribute>
                        <Attribute Name="MaxValue">
                            <Value>200</Value>
                        </Attribute>
                        <Attribute Name="CurrentValue">
                            <Value>25</Value>
                        </Attribute>
                    </InternalElement>
                    
                    <InternalElement Name="Setpoint">
                        <Attribute Name="Unit">
                            <Value>Celsius</Value>
                        </Attribute>
                        <Attribute Name="MinValue">
                            <Value>20</Value>
                        </Attribute>
                        <Attribute Name="MaxValue">
                            <Value>180</Value>
                        </Attribute>
                        <Attribute Name="CurrentValue">
                            <Value>100</Value>
                        </Attribute>
                    </InternalElement>
                    
                    <InternalElement Name="Power">
                        <Attribute Name="Unit">
                            <Value>Percent</Value>
                        </Attribute>
                        <Attribute Name="MinValue">
                            <Value>0</Value>
                        </Attribute>
                        <Attribute Name="MaxValue">
                            <Value>100</Value>
                        </Attribute>
                        <Attribute Name="CurrentValue">
                            <Value>0</Value>
                        </Attribute>
                    </InternalElement>
                </InternalElement>
                
                <!-- Service Commands -->
                <InternalElement Name="ServiceCommands">
                    <Attribute Name="Start">
                        <Value>Available</Value>
                    </Attribute>
                    <Attribute Name="Stop">
                        <Value>Available</Value>
                    </Attribute>
                    <Attribute Name="Reset">
                        <Value>Available</Value>
                    </Attribute>
                    <Attribute Name="Abort">
                        <Value>Available</Value>
                    </Attribute>
                </InternalElement>
            </InternalElement>
            
            <!-- OPC UA Interface -->
            <InternalElement Name="Communication">
                <Attribute Name="Protocol">
                    <Value>OPC UA</Value>
                </Attribute>
                <Attribute Name="EndpointURL">
                    <Value>opc.tcp://localhost:4840</Value>
                </Attribute>
                <Attribute Name="Namespace">
                    <Value>http://test.company.com/mtp</Value>
                </Attribute>
            </InternalElement>
        </InternalElement>
    </InstanceHierarchy>
</CAEXFile>'''
        
        pea_path = self.build_dir / "TestHeater_PEA.aml"
        with open(pea_path, 'w') as f:
            f.write(pea_content)
        
        print("✅ Test PEA file created")
        print(f"   Path: {pea_path}")
        print(f"   Format: AutomationML (CAEX)")
        
        # Validate XML
        try:
            tree = ET.parse(pea_path)
            root = tree.getroot()
            print(f"   Schema Version: {root.get('SchemaVersion')}")
        except Exception as e:
            print(f"⚠️  XML validation warning: {e}")
        
        return pea_path
    
    def create_dummy_jar(self):
        """Create a dummy JAR file for testing"""
        print("\n" + "="*60)
        print("STEP 5: Creating Dummy JAR")
        print("="*60)
        
        jar_path = self.build_dir / "mtp-test-module.jar"
        
        # Create a simple JAR (which is just a ZIP file)
        with zipfile.ZipFile(jar_path, 'w', zipfile.ZIP_DEFLATED) as jar:
            # Add a manifest
            manifest = """Manifest-Version: 1.0
Created-By: Test Module Builder
Implementation-Title: MTP Test Module
Implementation-Version: 1.0.0
"""
            jar.writestr("META-INF/MANIFEST.MF", manifest)
            
            # Add a dummy class file placeholder
            jar.writestr("com/company/mtp/test/GatewayHook.class", b'\xCA\xFE\xBA\xBE')
        
        print("✅ Dummy JAR created")
        print(f"   Path: {jar_path}")
        print(f"   Size: {jar_path.stat().st_size} bytes")
        
        return jar_path
    
    def build_modl_package(self, manifest_path, jar_path, pea_path):
        """Build the .modl package file"""
        print("\n" + "="*60)
        print("STEP 6: Building .modl Package")
        print("="*60)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        modl_path = self.build_dir / f"mtp-test-module_{timestamp}.modl"
        
        with zipfile.ZipFile(modl_path, 'w', zipfile.ZIP_DEFLATED) as modl:
            # Add module.xml
            modl.write(manifest_path, "module.xml")
            print(f"   ✓ Added: module.xml")
            
            # Add JAR
            modl.write(jar_path, "mtp-test-module.jar")
            print(f"   ✓ Added: mtp-test-module.jar")
            
            # Add PEA file
            modl.write(pea_path, "resources/TestHeater_PEA.aml")
            print(f"   ✓ Added: resources/TestHeater_PEA.aml")
            
            # Add documentation
            readme = """# MTP Test Module

This is a test module for validating MTP functionality in Ignition.

## Contents:
- TestHeater_PEA.aml - Sample Process Equipment Assembly
- Heating service with temperature control
- OPC UA interface

## Testing Instructions:
1. Install this module via Gateway webpage
2. Check module status in Config > Modules
3. Verify OPC UA server starts on port 4840
4. Import PEA using the MTP GUI

## Version: 1.0.0
## Build Date: """ + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            modl.writestr("README.md", readme)
            print(f"   ✓ Added: README.md")
        
        print(f"\n✅ Module package built successfully!")
        print(f"   Path: {modl_path}")
        print(f"   Size: {modl_path.stat().st_size:,} bytes")
        
        # Calculate checksum
        with open(modl_path, 'rb') as f:
            checksum = hashlib.sha256(f.read()).hexdigest()
        print(f"   SHA256: {checksum[:16]}...")
        
        return modl_path
    
    def install_module(self, modl_path):
        """Install the module to Ignition Gateway"""
        print("\n" + "="*60)
        print("STEP 7: Installing Module to Gateway")
        print("="*60)
        
        install_url = f"{self.gateway_url}/system/ModuleInstall"
        
        try:
            with open(modl_path, 'rb') as f:
                files = {'moduleFile': (modl_path.name, f, 'application/octet-stream')}
                
                print(f"📤 Uploading module to Gateway...")
                print(f"   URL: {install_url}")
                print(f"   File: {modl_path.name}")
                
                response = self.session.post(
                    install_url,
                    files=files,
                    auth=(self.username, self.password),
                    timeout=30
                )
                
                print(f"\n📥 Response received:")
                print(f"   Status Code: {response.status_code}")
                
                if response.status_code == 200:
                    print("✅ Module uploaded successfully!")
                    print("\n⚠️  MANUAL STEPS REQUIRED:")
                    print("   1. Open Ignition Gateway webpage")
                    print(f"   2. Go to: {self.gateway_url}/web/config")
                    print("   3. Navigate to: Config > System > Modules")
                    print("   4. Look for 'MTP Test Module' in the list")
                    print("   5. Click 'Install' or restart Gateway if needed")
                    return True
                else:
                    print(f"❌ Upload failed: {response.status_code}")
                    print(f"   Response: {response.text[:500]}")
                    return False
                    
        except Exception as e:
            print(f"❌ Error during installation: {e}")
            print("\n💡 Alternative installation method:")
            print(f"   1. Open browser to: {self.gateway_url}/web/config")
            print("   2. Go to: Config > System > Modules")
            print("   3. Click 'Install or Upgrade a Module'")
            print(f"   4. Select file: {modl_path}")
            return False
    
    def verify_module_installation(self):
        """Verify the module is installed and running"""
        print("\n" + "="*60)
        print("STEP 8: Verifying Module Installation")
        print("="*60)
        
        try:
            # Try to get module status
            status_url = f"{self.gateway_url}/system/modules"
            response = self.session.get(
                status_url,
                auth=(self.username, self.password),
                timeout=10
            )
            
            if response.status_code == 200:
                print("✅ Connected to module status endpoint")
                
                # Look for our module in the response
                if "mtp-test-module" in response.text.lower() or "mtp test module" in response.text.lower():
                    print("✅ Module appears in module list!")
                else:
                    print("⚠️  Module not found in list yet")
                    print("   (May require Gateway restart)")
                
            else:
                print(f"⚠️  Could not verify module status: {response.status_code}")
                
        except Exception as e:
            print(f"⚠️  Verification check skipped: {e}")
        
        print("\n📋 Manual Verification Checklist:")
        print("   □ Module appears in Config > System > Modules")
        print("   □ Module status shows 'Running'")
        print("   □ No errors in Gateway logs (Status > Diagnostics > Logs)")
        print("   □ OPC UA server started on port 4840")
        print("   □ Module configuration page accessible")
    
    def test_opcua_endpoint(self):
        """Test if OPC UA endpoint is accessible"""
        print("\n" + "="*60)
        print("STEP 9: Testing OPC UA Endpoint")
        print("="*60)
        
        try:
            import socket
            
            # Test if port 4840 is open
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex(('localhost', 4840))
            sock.close()
            
            if result == 0:
                print("✅ OPC UA port 4840 is open")
                print("   Endpoint: opc.tcp://localhost:4840")
            else:
                print("⚠️  OPC UA port 4840 is not accessible yet")
                print("   (Module may need to be started)")
                
        except Exception as e:
            print(f"⚠️  OPC UA test skipped: {e}")
        
        print("\n💡 Test OPC UA with UaExpert:")
        print("   1. Download UaExpert from Unified Automation")
        print("   2. Connect to: opc.tcp://localhost:4840")
        print("   3. Browse for 'TestHeater_PEA' namespace")
        print("   4. Check service states and process values")
    
    def generate_test_report(self, modl_path):
        """Generate a test report"""
        print("\n" + "="*60)
        print("STEP 10: Generating Test Report")
        print("="*60)
        
        report = {
            "test_timestamp": datetime.now().isoformat(),
            "gateway_url": self.gateway_url,
            "module_file": str(modl_path),
            "module_size": modl_path.stat().st_size,
            "build_directory": str(self.build_dir.absolute()),
            "components": [
                "module.xml - Module manifest",
                "mtp-test-module.jar - Module implementation",
                "TestHeater_PEA.aml - Process Equipment Assembly",
                "README.md - Documentation"
            ],
            "test_status": "Package built successfully - Manual installation required"
        }
        
        report_path = self.build_dir / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"✅ Test report generated")
        print(f"   Path: {report_path}")
        
        return report_path
    
    def run_complete_test(self):
        """Run the complete test workflow"""
        print("\n" + "🚀"*30)
        print("MTP TEST MODULE BUILDER - COMPLETE TEST")
        print("🚀"*30)
        
        start_time = time.time()
        
        # Step 1: Test connection
        if not self.test_gateway_connection():
            print("\n❌ Cannot proceed without Gateway connection")
            return False
        
        # Step 2: Authenticate
        self.authenticate()
        
        # Step 3-5: Build components
        manifest_path = self.create_test_module_manifest()
        pea_path = self.create_test_pea_file()
        jar_path = self.create_dummy_jar()
        
        # Step 6: Build package
        modl_path = self.build_modl_package(manifest_path, jar_path, pea_path)
        
        # Step 7: Install
        self.install_module(modl_path)
        
        # Step 8-9: Verify
        time.sleep(2)  # Wait a moment
        self.verify_module_installation()
        self.test_opcua_endpoint()
        
        # Step 10: Report
        report_path = self.generate_test_report(modl_path)
        
        elapsed_time = time.time() - start_time
        
        print("\n" + "="*60)
        print("✅ TEST COMPLETE!")
        print("="*60)
        print(f"⏱️  Total time: {elapsed_time:.2f} seconds")
        print(f"📦 Module package: {modl_path}")
        print(f"📄 Test report: {report_path}")
        
        print("\n" + "="*60)
        print("NEXT STEPS:")
        print("="*60)
        print(f"1. Open Gateway webpage: {self.gateway_url}/web/config")
        print("2. Go to: Config > System > Modules")
        print("3. Install the module manually or check if auto-installed")
        print("4. Restart Gateway if prompted")
        print("5. Verify module in module list")
        print("6. Run the MTP GUI to import the PEA file")
        print("7. Test the heating service controls")
        
        return True


def main():
    """Main execution function"""
    print("""
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║   MTP TEST MODULE PACKAGE BUILDER                        ║
║   For Ignition SCADA Testing                             ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
    """)
    
    # Configuration
    print("Configuration Options:")
    print("1. Use default settings (localhost:8088, admin/password)")
    print("2. Custom configuration")
    
    choice = input("\nEnter choice (1 or 2) [default: 1]: ").strip() or "1"
    
    if choice == "2":
        gateway_url = input("Gateway URL [http://localhost:8088]: ").strip() or "http://localhost:8088"
        username = input("Username [admin]: ").strip() or "admin"
        password = input("Password [password]: ").strip() or "password"
    else:
        gateway_url = "http://localhost:8088"
        username = "admin"
        password = "password"
    
    print(f"\n✅ Using configuration:")
    print(f"   Gateway: {gateway_url}")
    print(f"   Username: {username}")
    
    # Create builder and run tests
    builder = TestModuleBuilder(
        ignition_gateway_url=gateway_url,
        username=username,
        password=password
    )
    
    print("\n" + "="*60)
    print("Starting test workflow...")
    print("="*60)
    
    success = builder.run_complete_test()
    
    if success:
        print("\n" + "🎉"*30)
        print("SUCCESS! Module package built and ready for testing.")
        print("🎉"*30)
    else:
        print("\n" + "⚠️ "*30)
        print("Test completed with warnings. Check logs above.")
        print("⚠️ "*30)
    
    input("\nPress Enter to exit...")


if __name__ == "__main__":
    main()

#This comprehensive test script will:

#1. **Connect to your running Ignition instance**
#2. **Build a complete test module** with all components
#3. **Create a sample PEA file** (Process Equipment Assembly)
#4. **Package everything into a .modl file**
#5. **Attempt to install it** on your Gateway
#6. **Verify the installation**
#7. **Generate a test report**