```python
#!/usr/bin/env python3
"""
Module Signing and Deployment Script for Ignition MTP Modules

This script handles the complete process of:
1. Generating or using existing code signing certificates
2. Signing MTP modules for Ignition Gateway
3. Deploying signed modules to production
4. Managing module lifecycle (install, update, remove)

Usage:
    python module_signing_deployment.py --sign my_module.modl
    python module_signing_deployment.py --deploy my_module.modl --gateway http://localhost:8088
    python module_signing_deployment.py --create-cert --company "My Company"
"""

import os
import sys
import argparse
import json
import zipfile
import hashlib
import base64
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import requests
from pathlib import Path

# Try to import cryptography for certificate generation
try:
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.backends import default_backend
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False
    print("Warning: cryptography library not available. Install with: pip install cryptography")


class ModuleSigner:
    """Handles code signing for Ignition modules"""
    
    def __init__(self, cert_path=None, key_path=None):
        self.cert_path = cert_path or "module_cert.pem"
        self.key_path = key_path or "module_key.pem"
        self.backend = default_backend()
        
    def generate_self_signed_cert(self, company_name="MTP Module Developer", 
                                  valid_days=3650):
        """Generate a self-signed certificate for module signing"""
        if not CRYPTO_AVAILABLE:
            print("Error: cryptography library required for certificate generation")
            sys.exit(1)
            
        print(f"Generating self-signed certificate for '{company_name}'...")
        
        # Generate private key
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=self.backend
        )
        
        # Create certificate
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "State"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "City"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, company_name),
            x509.NameAttribute(NameOID.COMMON_NAME, f"{company_name} Module Signing"),
        ])
        
        cert = x509.CertificateBuilder().subject_name(
            subject
        ).issuer_name(
            issuer
        ).public_key(
            private_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.utcnow()
        ).not_valid_after(
            datetime.utcnow() + timedelta(days=valid_days)
        ).add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]),
            critical=False,
        ).sign(private_key, hashes.SHA256(), self.backend)
        
        # Write private key
        with open(self.key_path, "wb") as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        # Write certificate
        with open(self.cert_path, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        
        print(f"✓ Certificate generated: {self.cert_path}")
        print(f"✓ Private key generated: {self.key_path}")
        print(f"✓ Valid for {valid_days} days")
        
        return cert, private_key
    
    def sign_module(self, module_path, output_path=None):
        """Sign an Ignition module file"""
        if not os.path.exists(module_path):
            print(f"Error: Module file not found: {module_path}")
            return False
        
        if not os.path.exists(self.cert_path) or not os.path.exists(self.key_path):
            print("Error: Certificate or key not found. Generate with --create-cert")
            return False
        
        output_path = output_path or module_path.replace('.modl', '_signed.modl')
        
        print(f"Signing module: {module_path}")
        
        # Read the module file
        with zipfile.ZipFile(module_path, 'r') as zip_in:
            # Create signed module
            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zip_out:
                # Copy all files
                for item in zip_in.infolist():
                    data = zip_in.read(item.filename)
                    zip_out.writestr(item, data)
                
                # Add signature file
                manifest_data = zip_in.read('module.xml')
                signature = self._generate_signature(manifest_data)
                
                # Create signature XML
                sig_xml = self._create_signature_xml(signature)
                zip_out.writestr('META-INF/signature.xml', sig_xml)
                
                # Add certificate
                with open(self.cert_path, 'rb') as cert_file:
                    zip_out.writestr('META-INF/certificate.pem', cert_file.read())
        
        print(f"✓ Module signed: {output_path}")
        return output_path
    
    def _generate_signature(self, data):
        """Generate SHA256 signature for data"""
        if not CRYPTO_AVAILABLE:
            # Fallback to simple hash if cryptography not available
            return hashlib.sha256(data).hexdigest()
        
        # Load private key
        with open(self.key_path, 'rb') as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(),
                password=None,
                backend=self.backend
            )
        
        # Sign the data
        from cryptography.hazmat.primitives.asymmetric import padding
        signature = private_key.sign(
            data,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        
        return base64.b64encode(signature).decode('utf-8')
    
    def _create_signature_xml(self, signature):
        """Create signature XML structure"""
        root = ET.Element('Signature')
        
        # Add signature value
        sig_value = ET.SubElement(root, 'SignatureValue')
        sig_value.text = signature
        
        # Add timestamp
        timestamp = ET.SubElement(root, 'Timestamp')
        timestamp.text = datetime.utcnow().isoformat()
        
        # Add algorithm
        algorithm = ET.SubElement(root, 'Algorithm')
        algorithm.text = 'SHA256withRSA'
        
        return ET.tostring(root, encoding='unicode')


class ModuleDeployer:
    """Handles deployment of modules to Ignition Gateway"""
    
    def __init__(self, gateway_url, username='admin', password='password'):
        self.gateway_url = gateway_url.rstrip('/')
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.session.auth = (username, password)
        
    def test_connection(self):
        """Test connection to Gateway"""
        try:
            response = self.session.get(f"{self.gateway_url}/StatusPing")
            if response.status_code == 200 and response.text == "Alive":
                print(f"✓ Gateway reachable at {self.gateway_url}")
                return True
            else:
                print(f"✗ Gateway returned unexpected response: {response.text}")
                return False
        except Exception as e:
            print(f"✗ Cannot reach gateway: {e}")
            return False
    
    def get_installed_modules(self):
        """Get list of installed modules"""
        try:
            response = self.session.get(f"{self.gateway_url}/system/modules")
            if response.status_code == 200:
                return response.json()
            return []
        except Exception as e:
            print(f"Error getting modules: {e}")
            return []
    
    def install_module(self, module_path, force=False):
        """Install a module to the Gateway"""
        if not os.path.exists(module_path):
            print(f"Error: Module file not found: {module_path}")
            return False
        
        print(f"Installing module: {module_path}")
        
        # Read module file
        with open(module_path, 'rb') as f:
            module_data = f.read()
        
        # Upload module
        files = {'module': (os.path.basename(module_path), module_data, 'application/zip')}
        
        try:
            response = self.session.post(
                f"{self.gateway_url}/system/modules/install",
                files=files,
                params={'force': str(force).lower()}
            )
            
            if response.status_code == 200:
                print("✓ Module installed successfully")
                print(f"✓ Gateway restart may be required")
                return True
            else:
                print(f"✗ Installation failed: {response.text}")
                return False
                
        except Exception as e:
            print(f"✗ Installation error: {e}")
            return False
    
    def remove_module(self, module_id):
        """Remove a module from the Gateway"""
        print(f"Removing module: {module_id}")
        
        try:
            response = self.session.delete(
                f"{self.gateway_url}/system/modules/{module_id}"
            )
            
            if response.status_code == 200:
                print("✓ Module removed successfully")
                return True
            else:
                print(f"✗ Removal failed: {response.text}")
                return False
                
        except Exception as e:
            print(f"✗ Removal error: {e}")
            return False
    
    def restart_gateway(self):
        """Request Gateway restart"""
        print("Requesting Gateway restart...")
        
        try:
            response = self.session.post(f"{self.gateway_url}/system/restart")
            
            if response.status_code == 200:
                print("✓ Restart initiated")
                print("  Note: Gateway will be unavailable for ~30 seconds")
                return True
            else:
                print(f"✗ Restart failed: {response.text}")
                return False
                
        except Exception as e:
            print(f"✗ Restart error: {e}")
            return False


class ProductionDeployment:
    """Handles production deployment workflow"""
    
    def __init__(self, config_file='deployment_config.json'):
        self.config_file = config_file
        self.config = self.load_config()
    
    def load_config(self):
        """Load deployment configuration"""
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                return json.load(f)
        else:
            # Create default config
            config = {
                "environments": {
                    "development": {
                        "gateway_url": "http://localhost:8088",
                        "username": "admin",
                        "password": "password",
                        "allow_unsigned": True
                    },
                    "staging": {
                        "gateway_url": "http://staging-gateway:8088",
                        "username": "admin",
                        "password": "changeme",
                        "allow_unsigned": False
                    },
                    "production": {
                        "gateway_url": "http://prod-gateway:8088",
                        "username": "admin",
                        "password": "changeme",
                        "allow_unsigned": False,
                        "require_approval": True
                    }
                },
                "deployment_steps": [
                    "validate_module",
                    "sign_module",
                    "backup_gateway",
                    "install_module",
                    "verify_installation",
                    "restart_if_needed"
                ]
            }
            
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
            
            print(f"✓ Created default config: {self.config_file}")
            return config
    
    def deploy_to_environment(self, module_path, environment='development'):
        """Deploy module to specified environment"""
        if environment not in self.config['environments']:
            print(f"Error: Unknown environment '{environment}'")
            print(f"Available: {', '.join(self.config['environments'].keys())}")
            return False
        
        env_config = self.config['environments'][environment]
        
        print(f"\n{'='*60}")
        print(f"Deploying to {environment.upper()} environment")
        print(f"Gateway: {env_config['gateway_url']}")
        print(f"{'='*60}\n")
        
        # Check if module needs signing
        if not env_config.get('allow_unsigned', False):
            print("Environment requires signed modules")
            if not self._is_module_signed(module_path):
                print("Module is not signed. Signing now...")
                signer = ModuleSigner()
                module_path = signer.sign_module(module_path)
                if not module_path:
                    return False
        
        # Check if approval required
        if env_config.get('require_approval', False):
            approval = input("Production deployment requires approval. Continue? (yes/no): ")
            if approval.lower() != 'yes':
                print("Deployment cancelled")
                return False
        
        # Create deployer
        deployer = ModuleDeployer(
            env_config['gateway_url'],
            env_config['username'],
            env_config['password']
        )
        
        # Test connection
        if not deployer.test_connection():
            return False
        
        # Backup (if production)
        if environment == 'production':
            print("\nCreating backup before deployment...")
            print("Please create manual backup via Gateway web interface")
            input("Press Enter when backup is complete...")
        
        # Install module
        success = deployer.install_module(module_path)
        
        if success:
            print("\n" + "="*60)
            print(f"✓ DEPLOYMENT TO {environment.upper()} SUCCESSFUL")
            print("="*60)
            
            # Ask about restart
            restart = input("\nRestart Gateway now? (yes/no): ")
            if restart.lower() == 'yes':
                deployer.restart_gateway()
        
        return success
    
    def _is_module_signed(self, module_path):
        """Check if module is signed"""
        try:
            with zipfile.ZipFile(module_path, 'r') as zip_file:
                return 'META-INF/signature.xml' in zip_file.namelist()
        except:
            return False


def main():
    parser = argparse.ArgumentParser(
        description='Sign and deploy Ignition MTP modules',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate certificate
  python module_signing_deployment.py --create-cert --company "My Company"
  
  # Sign a module
  python module_signing_deployment.py --sign my_module.modl
  
  # Deploy to development
  python module_signing_deployment.py --deploy my_module.modl --env development
  
  # Deploy to production (requires signing)
  python module_signing_deployment.py --deploy my_module.modl --env production
  
  # List installed modules
  python module_signing_deployment.py --list --gateway http://localhost:8088
        """
    )
    
    parser.add_argument('--create-cert', action='store_true',
                       help='Generate self-signed certificate')
    parser.add_argument('--company', default='MTP Module Developer',
                       help='Company name for certificate')
    parser.add_argument('--sign', metavar='MODULE',
                       help='Sign a module file')
    parser.add_argument('--deploy', metavar='MODULE',
                       help='Deploy a module')
    parser.add_argument('--env', default='development',
                       help='Target environment (development/staging/production)')
    parser.add_argument('--gateway', 
                       help='Gateway URL (overrides config)')
    parser.add_argument('--username', default='admin',
                       help='Gateway username')
    parser.add_argument('--password', default='password',
                       help='Gateway password')
    parser.add_argument('--list', action='store_true',
                       help='List installed modules')
    parser.add_argument('--remove', metavar='MODULE_ID',
                       help='Remove a module')
    
    args = parser.parse_args()
    
    # Generate certificate
    if args.create_cert:
        signer = ModuleSigner()
        signer.generate_self_signed_cert(args.company)
        return
    
    # Sign module
    if args.sign:
        signer = ModuleSigner()
        signer.sign_module(args.sign)
        return
    
    # List modules
    if args.list:
        gateway_url = args.gateway or 'http://localhost:8088'
        deployer = ModuleDeployer(gateway_url, args.username, args.password)
        
        if deployer.test_connection():
            modules = deployer.get_installed_modules()
            print(f"\nInstalled Modules ({len(modules)}):")
            print("-" * 80)
            for mod in modules:
                print(f"  {mod.get('name', 'Unknown')} v{mod.get('version', 'Unknown')}")
                print(f"    ID: {mod.get('id', 'Unknown')}")
                print(f"    Status: {mod.get('state', 'Unknown')}")
                print()
        return
    
    # Remove module
    if args.remove:
        gateway_url = args.gateway or 'http://localhost:8088'
        deployer = ModuleDeployer(gateway_url, args.username, args.password)
        deployer.remove_module(args.remove)
        return
    
    # Deploy module
    if args.deploy:
        deployment = ProductionDeployment()
        
        # Override gateway URL if provided
        if args.gateway:
            if args.env not in deployment.config['environments']:
                deployment.config['environments'][args.env] = {}
            deployment.config['environments'][args.env]['gateway_url'] = args.gateway
            deployment.config['environments'][args.env]['username'] = args.username
            deployment.config['environments'][args.env]['password'] = args.password
        
        deployment.deploy_to_environment(args.deploy, args.env)
        return
    
    # No action specified
    parser.print_help()


if __name__ == '__main__':
    main()
```

This comprehensive script provides everything needed for module signing and deployment! Here's what it includes:

## 🔐 **Key Features:**

1. **Certificate Generation** - Creates self-signed certificates for development
2. **Module Signing** - Signs .modl files with cryptographic signatures
3. **Environment Management** - Separate configs for dev/staging/production
4. **Automated Deployment** - One-command deployment to any environment
5. **Safety Checks** - Approval workflows for production deployments
6. **Module Management** - List, install, and remove modules

## 📋 **Quick Usage:**

```bash
# First time setup
pip install cryptography requests

# Generate signing certificate
python module_signing_deployment.py --create-cert --company "Your Company"

# Sign your module
python module_signing_deployment.py --sign test_heater_pea.modl

# Deploy to development
python module_signing_deployment.py --deploy test_heater_pea_signed.modl --env development

# Deploy to production (requires approval)
python module_signing_deployment.py --deploy test_heater_pea_signed.modl --env production
```

Would you like me to create additional deployment tools like Docker containers or CI/CD pipeline configurations?