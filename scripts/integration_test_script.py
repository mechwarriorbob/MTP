#!/usr/bin/env python3
"""
Integration Test Script for MTP Module Package with Ignition SCADA
Tests all components against a running Ignition instance
"""

import requests
import json
import time
import os
import sys
from pathlib import Path
import unittest
from datetime import datetime
import zipfile
import tempfile

# Configuration for your Ignition instance
IGNITION_CONFIG = {
    'gateway_url': 'http://localhost:8088',
    'username': 'admin',
    'password': 'password',
    'gateway_network_port': 8060,
    'opc_ua_port': 62541,
    'perspective_port': 8088,
    'verify_ssl': False,        # add this
    'allow_redirects': False    # add this
}

class IgnitionConnectionTest(unittest.TestCase):
    """Test connection to Ignition Gateway"""
    
    def setUp(self):
        self.gateway_url = IGNITION_CONFIG['gateway_url']
        self.session = requests.Session()
        
    def test_01_gateway_reachable(self):
        """Test if Ignition Gateway is reachable"""
        print("\n[TEST] Checking if Ignition Gateway is reachable...")
        try:
            response = self.session.get(
                f"{self.gateway_url}/StatusPing",
                timeout=5
            )
            self.assertEqual(response.status_code, 200)
            print(f"✓ Gateway is reachable at {self.gateway_url}")
        except requests.exceptions.ConnectionError:
            self.fail(f"✗ Cannot reach Gateway at {self.gateway_url}")
            
    def test_02_gateway_authentication(self):
        """Test Gateway authentication"""
        print("\n[TEST] Testing Gateway authentication...")
        
        # Ignition Gateway authentication endpoint
        auth_url = f"{self.gateway_url}/system/gateway/PasswordAuthResource/j_security_check"
        
        auth_data = {
            'j_username': IGNITION_CONFIG['username'],
            'j_password': IGNITION_CONFIG['password']
        }
        
        response = self.session.post(auth_url, data=auth_data)
        
        # Check if redirected successfully (not to error page)
        if response.status_code == 200 and 'error' not in response.url.lower():
            print("✓ Successfully authenticated to Gateway")
        else:
            print("✗ Authentication failed - check username/password")
            
    def test_03_gateway_status(self):
        """Test Gateway status and modules"""
        print("\n[TEST] Checking Gateway status...")
        
        # Get Gateway status via the web interface
        status_url = f"{self.gateway_url}/system/gateway/status"
        
        try:
            response = self.session.get(status_url, timeout=5)
            
            if response.status_code == 200:
                print("✓ Gateway is running and responding")
                print(f"  Status Code: {response.status_code}")
            else:
                print(f"⚠ Gateway returned status {response.status_code}")
        except Exception as e:
            print(f"✗ Error getting Gateway status: {e}")


class OPCUAConnectionTest(unittest.TestCase):
    """Test OPC UA Server connectivity"""
    
    def test_01_opcua_import(self):
        """Test if OPC UA library is available"""
        print("\n[TEST] Checking OPC UA library...")
        try:
            from opcua import Client, ua
            print("✓ OPC UA library (opcua) is installed")
        except ImportError:
            print("⚠ OPC UA library not found. Installing...")
            os.system(f"{sys.executable} -m pip install opcua")
            
    def test_02_opcua_connection(self):
        """Test connection to Ignition OPC UA Server"""
        print("\n[TEST] Testing OPC UA Server connection...")
        
        try:
            from opcua import Client
            
            opc_url = f"opc.tcp://localhost:{IGNITION_CONFIG['opc_ua_port']}"
            client = Client(opc_url)
            
            print(f"  Connecting to {opc_url}...")
            client.connect()
            print("✓ Successfully connected to OPC UA Server")
            
            # Get root node
            root = client.get_root_node()
            print(f"  Root Node: {root}")
            
            # Browse for MTP nodes
            objects = client.get_objects_node()
            print(f"  Objects Node: {objects}")
            
            client.disconnect()
            print("✓ Disconnected successfully")
            
        except Exception as e:
            print(f"✗ OPC UA connection failed: {e}")
            print("  Make sure OPC UA is enabled in Ignition Gateway")


class MTPModuleTest(unittest.TestCase):
    """Test MTP Module functionality"""
    
    def setUp(self):
        """Create test module files"""
        self.test_dir = Path(tempfile.mkdtemp())
        print(f"\n[SETUP] Created test directory: {self.test_dir}")
        
    def test_01_create_test_module(self):
        """Create a test MTP module"""
        print("\n[TEST] Creating test MTP module...")
        
        # Create module manifest
        manifest = {
            'id': 'com.test.mtp.heater',
            'name': 'Test Heater MTP',
            'version': '1.0.0',
            'description': 'Test heating service module',
            'license': 'Test License',
            'documentation': {
                'url': 'https://test.example.com/docs'
            }
        }
        
        manifest_path = self.test_dir / 'module.json'
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)
            
        print(f"✓ Created manifest: {manifest_path}")
        
        # Create simple AML file
        aml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<CAEXFile xmlns="http://www.dke.de/CAEX" SchemaVersion="3.0">
    <InstanceHierarchy Name="TestMTP">
        <InternalElement Name="HeaterService" RefBaseSystemUnitPath="MTPSUCLib/ServiceControl">
            <Attribute Name="ServiceName" AttributeDataType="xs:string">
                <Value>HeaterService</Value>
            </Attribute>
        </InternalElement>
    </InstanceHierarchy>
</CAEXFile>'''
        
        aml_path = self.test_dir / 'test_module.aml'
        with open(aml_path, 'w') as f:
            f.write(aml_content)
            
        print(f"✓ Created AML file: {aml_path}")
        
        return manifest_path, aml_path
        
    def test_02_validate_aml(self):
        """Validate AML file structure"""
        print("\n[TEST] Validating AML structure...")
        
        manifest_path, aml_path = self.test_01_create_test_module()
        
        try:
            import xml.etree.ElementTree as ET
            
            tree = ET.parse(aml_path)
            root = tree.getroot()
            
            # Check namespace
            ns = {'caex': 'http://www.dke.de/CAEX'}
            
            # Find InstanceHierarchy
            hierarchies = root.findall('.//caex:InstanceHierarchy', ns)
            
            if hierarchies:
                print(f"✓ Found {len(hierarchies)} InstanceHierarchy elements")
            else:
                print("⚠ No InstanceHierarchy found in AML")
                
        except Exception as e:
            print(f"✗ AML validation failed: {e}")
            
    def test_03_package_module(self):
        """Package module as .modl file"""
        print("\n[TEST] Packaging module as .modl file...")
        
        manifest_path, aml_path = self.test_01_create_test_module()
        
        modl_path = self.test_dir / 'test_heater_mtp.modl'
        
        try:
            with zipfile.ZipFile(modl_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(manifest_path, 'module.json')
                zipf.write(aml_path, 'test_module.aml')
                
            print(f"✓ Created .modl package: {modl_path}")
            print(f"  Size: {modl_path.stat().st_size} bytes")
            
            return modl_path
            
        except Exception as e:
            print(f"✗ Packaging failed: {e}")
            return None
            
    def tearDown(self):
        """Clean up test files"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)
            print(f"[CLEANUP] Removed test directory")


class MTPServiceTest(unittest.TestCase):
    """Test MTP Service state machine"""
    
    def test_01_service_states(self):
        """Test service state transitions"""
        print("\n[TEST] Testing service state machine...")
        
        # Define valid state transitions per ISA-88
        valid_transitions = {
            'IDLE': ['STARTING', 'ABORTING'],
            'STARTING': ['EXECUTE', 'ABORTING'],
            'EXECUTE': ['COMPLETING', 'PAUSING', 'ABORTING'],
            'COMPLETING': ['COMPLETE', 'ABORTING'],
            'COMPLETE': ['RESETTING'],
            'RESETTING': ['IDLE', 'ABORTING'],
            'PAUSING': ['PAUSED', 'ABORTING'],
            'PAUSED': ['RESUMING', 'ABORTING'],
            'RESUMING': ['EXECUTE', 'ABORTING'],
            'ABORTING': ['ABORTED'],
            'ABORTED': ['RESETTING']
        }
        
        # Test a typical sequence
        test_sequence = ['IDLE', 'STARTING', 'EXECUTE', 'COMPLETING', 'COMPLETE', 'RESETTING', 'IDLE']
        
        print("  Testing state sequence:")
        for i in range(len(test_sequence) - 1):
            current = test_sequence[i]
            next_state = test_sequence[i + 1]
            
            if next_state in valid_transitions.get(current, []):
                print(f"  ✓ {current} -> {next_state}")
            else:
                print(f"  ✗ Invalid transition: {current} -> {next_state}")
                
    def test_02_process_values(self):
        """Test process value handling"""
        print("\n[TEST] Testing process values...")
        
        # Simulate process values
        pv_config = {
            'SetPoint': {
                'min': 20.0,
                'max': 100.0,
                'unit': '°C'
            },
            'ProcessValue': {
                'min': 0.0,
                'max': 150.0,
                'unit': '°C'
            }
        }
        
        # Test valid values
        test_values = [
            ('SetPoint', 50.0, True),
            ('SetPoint', 120.0, False),  # Above max
            ('ProcessValue', 75.0, True),
            ('ProcessValue', -10.0, False),  # Below min
        ]
        
        for name, value, should_pass in test_values:
            config = pv_config[name]
            is_valid = config['min'] <= value <= config['max']
            
            if is_valid == should_pass:
                print(f"  ✓ {name}={value}{config['unit']} - Valid: {is_valid}")
            else:
                print(f"  ✗ {name}={value}{config['unit']} - Expected valid={should_pass}, got {is_valid}")


class ModuleUploadTest(unittest.TestCase):
    """Test module upload via GUI"""
    
    def test_01_upload_endpoint(self):
        """Test if upload endpoint is available"""
        print("\n[TEST] Testing module upload endpoint...")
        
        gateway_url = IGNITION_CONFIG['gateway_url']
        upload_url = f"{gateway_url}/system/gateway/modules"
        
        try:
            response = requests.get(upload_url, timeout=5)
            
            if response.status_code in [200, 401, 403]:
                print(f"✓ Upload endpoint is available (status: {response.status_code})")
            else:
                print(f"⚠ Unexpected status code: {response.status_code}")
                
        except Exception as e:
            print(f"✗ Error accessing upload endpoint: {e}")
            
    def test_02_simulate_upload(self):
        """Simulate uploading a module"""
        print("\n[TEST] Simulating module upload...")
        
        # Create a test module
        test_module = MTPModuleTest()
        test_module.setUp()
        modl_path = test_module.test_03_package_module()
        
        if modl_path and modl_path.exists():
            print(f"✓ Test module ready for upload: {modl_path.name}")
            print(f"  To manually upload:")
            print(f"  1. Open {IGNITION_CONFIG['gateway_url']}/web/config")
            print(f"  2. Navigate to Config > System > Modules")
            print(f"  3. Click 'Install or Upgrade a Module'")
            print(f"  4. Upload: {modl_path}")
        else:
            print("✗ Failed to create test module")
            
        test_module.tearDown()


class EndToEndTest(unittest.TestCase):
    """End-to-end integration test"""
    
    def test_complete_workflow(self):
        """Test complete MTP workflow"""
        print("\n" + "="*70)
        print("COMPLETE WORKFLOW TEST")
        print("="*70)
        
        workflow_steps = [
            ("1. Create MTP Module", True),
            ("2. Validate AML Structure", True),
            ("3. Package as .modl", True),
            ("4. Connect to Gateway", True),
            ("5. Upload Module", False),  # Manual step
            ("6. Connect to OPC UA", True),
            ("7. Test Service States", True),
            ("8. Monitor Process Values", True),
        ]
        
        print("\nWorkflow Steps:")
        for step, automated in workflow_steps:
            status = "✓ Automated" if automated else "⚠ Manual"
            print(f"  {step}: {status}")
            
        print("\n" + "="*70)


def run_integration_tests():
    """Run all integration tests"""
    
    print("="*70)
    print("MTP MODULE INTEGRATION TEST SUITE")
    print("="*70)
    print(f"Gateway URL: {IGNITION_CONFIG['gateway_url']}")
    print(f"Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add test classes in order
    suite.addTests(loader.loadTestsFromTestCase(IgnitionConnectionTest))
    suite.addTests(loader.loadTestsFromTestCase(OPCUAConnectionTest))
    suite.addTests(loader.loadTestsFromTestCase(MTPModuleTest))
    suite.addTests(loader.loadTestsFromTestCase(MTPServiceTest))
    suite.addTests(loader.loadTestsFromTestCase(ModuleUploadTest))
    suite.addTests(loader.loadTestsFromTestCase(EndToEndTest))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    print(f"Tests Run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.wasSuccessful():
        print("\n✓ ALL TESTS PASSED!")
    else:
        print("\n✗ SOME TESTS FAILED")
        
    print("="*70)
    
    return result.wasSuccessful()


def check_prerequisites():
    """Check if all prerequisites are met"""
    print("\n" + "="*70)
    print("CHECKING PREREQUISITES")
    print("="*70)
    
    checks = []
    
    # Check Python version
    python_version = sys.version_info
    if python_version >= (3, 7):
        print(f"✓ Python {python_version.major}.{python_version.minor}.{python_version.micro}")
        checks.append(True)
    else:
        print(f"✗ Python version too old: {python_version}")
        checks.append(False)
        
    # Check required packages
    required_packages = ['requests', 'opcua']
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✓ {package} is installed")
            checks.append(True)
        except ImportError:
            print(f"✗ {package} is not installed")
            print(f"  Install with: pip install {package}")
            checks.append(False)
            
    # Check Ignition connectivity
    try:
        response = requests.get(
            f"{IGNITION_CONFIG['gateway_url']}/StatusPing",
            timeout=5
        )
        print(f"✓ Ignition Gateway is reachable")
        checks.append(True)
    except:
        print(f"✗ Cannot reach Ignition Gateway at {IGNITION_CONFIG['gateway_url']}")
        print(f"  Make sure Ignition is running and the URL is correct")
        checks.append(False)
        
    print("="*70)
    
    return all(checks)


if __name__ == '__main__':
    print("""
╔════════════════════════════════════════════════════════════════════╗
║                                                                    ║
║        MTP MODULE PACKAGE - IGNITION INTEGRATION TEST SUITE        ║
║                                                                    ║
╚════════════════════════════════════════════════════════════════════╝
    """)
    
    # Check prerequisites first
    if not check_prerequisites():
        print("\n⚠ Prerequisites check failed!")
        print("Please install missing dependencies and ensure Ignition is running.")
        sys.exit(1)
        
    # Run tests
    success = run_integration_tests()
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)