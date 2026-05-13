#!/usr/bin/env python3
"""
Automatically query Kubernetes Direct services and update start_user_service.py configuration
"""

import subprocess
import json
import re
import sys
from pathlib import Path

class DirectServiceUpdater:
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent.parent
        self.start_service_path = self.base_dir / "paracache/test/service/start_user_service.py"
        self.local_json_path = self.base_dir / "paracache/config/local.json"

        # Service name mapping: k8s service name -> key name in local.json
        self.service_mapping = {
            "audio-processor-direct-service": "audio_processor",
            "image-processor-direct-service": "image_processor",
            "video-processor-direct-service": "video-processor",
            "stirling-pdf-direct-service": "stirling-pdf",
        }

    def check_kubectl(self):
        """Check if kubectl is available"""
        try:
            subprocess.run(['kubectl', 'cluster-info'],
                         capture_output=True, check=True, timeout=10)
            return True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def get_direct_services(self):
        """Get External IP of Direct version services"""
        try:
            # Use simpler method to get service information, avoiding jsonpath issues
            cmd = ['kubectl', 'get', 'svc', '-n', 'tool-env', '-o', 'json']

            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            services = {}

            print("Parsing Kubernetes services...")

            for item in data.get('items', []):
                name = item['metadata']['name']

                # Only process services defined in our mapping
                if name in self.service_mapping:
                    print(f"Checking service: {name}")

                    # Get External IP
                    external_ip = None
                    if 'status' in item and 'loadBalancer' in item['status']:
                        ingress = item['status']['loadBalancer'].get('ingress', [])
                        if ingress and len(ingress) > 0:
                            external_ip = ingress[0].get('ip')

                    # Get port
                    port = None
                    if 'spec' in item and 'ports' in item['spec']:
                        ports = item['spec']['ports']
                        if ports and len(ports) > 0:
                            port = ports[0].get('port')

                    if external_ip and port and external_ip not in ['<none>', '<pending>', '']:
                        key = self.service_mapping[name]
                        services[key] = f"http://{external_ip}:{port}"
                        print(f"✓ Found service: {name} -> {key} = http://{external_ip}:{port}")
                    else:
                        print(f"⚠ Service {name} External IP is still being allocated (IP: {external_ip}, Port: {port})")
                else:
                    # Show skipped services
                    print(f"Skipping service: {name} (not in mapping)")

            return services

        except subprocess.CalledProcessError as e:
            print(f"✗ Failed to get Kubernetes services: {e}")
            return {}
        except json.JSONDecodeError as e:
            print(f"✗ Failed to parse JSON: {e}")
            return {}
        except Exception as e:
            print(f"✗ Failed to parse service information: {e}")
            return {}
    
    def check_direct_apis_exist(self):
        """Check if direct type apis configuration exists in local.json"""
        try:
            with open(self.local_json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if 'direct_apis' not in data:
                return False

            # Check if there are direct type configurations
            for app_name, app_config in data['direct_apis'].items():
                for category, endpoints in app_config.items():
                    for endpoint_name, endpoint_config in endpoints.items():
                        if endpoint_config.get('type') == 'direct':
                            return True

            return False

        except Exception as e:
            print(f"✗ Failed to check local.json: {e}")
            return False

    def update_start_service_file(self, services):
        """Update update_info in start_user_service.py"""
        try:
            with open(self.start_service_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Build new update_info
            update_info_lines = ['update_info = {']

            for key, url in services.items():
                update_info_lines.append(f'    "{key}": "{url}",')

            update_info_lines.append('}')
            new_update_info = '\n    '.join(update_info_lines)

            # Use regex to replace update_info
            pattern = r'update_info\s*=\s*\{[^}]*\}'
            new_content = re.sub(pattern, new_update_info, content, flags=re.DOTALL)

            # Write back to file
            with open(self.start_service_path, 'w', encoding='utf-8') as f:
                f.write(new_content)

            print(f"✓ Updated {self.start_service_path}")
            return True

        except Exception as e:
            print(f"✗ Failed to update start_user_service.py: {e}")
            return False
    
    def run(self, force=False):
        """Run update process"""
        print("Direct Service Configuration Updater")
        print("=" * 40)

        # Check kubectl
        if not self.check_kubectl():
            print("✗ kubectl is not available or cannot connect to cluster")
            print("Please ensure:")
            print("1. kubectl is installed")
            print("2. Cluster connection is configured")
            print("3. Cluster is accessible")
            return False

        print("✓ kubectl connection is normal")

        # Check if update is needed (unless forced)
        if not force and not self.check_direct_apis_exist():
            print("⚠ No direct type API configuration found in local.json")
            print("If you want to use Direct deployment, please ensure local.json has apis configuration")
            print("If you want to use With Router deployment, no need to run this script")
            return False

        print("✓ Detected direct type API configuration")

        # Get service information
        print("\nQuerying Direct services...")
        services = self.get_direct_services()

        # Check each expected service
        expected_services = list(self.service_mapping.keys())
        print(f"\nExpected Direct services: {expected_services}")

        found_services = list(services.keys())
        print(f"Actually found services: {found_services}")

        # Show detailed search results
        for k8s_name, local_key in self.service_mapping.items():
            if local_key in services:
                print(f"✓ Found and replaced: {k8s_name} -> {local_key} = {services[local_key]}")
            else:
                print(f"✗ Service not found: {k8s_name} (mapped to {local_key})")

        if not services:
            print("\n✗ No available Direct services found")
            print("Please ensure:")
            print("1. Direct version is deployed: ./deploy-direct.sh")
            print("2. LoadBalancer has assigned External IP")
            print("3. Service names are correct (must contain '-direct-service' suffix)")
            return False

        print(f"\nFound {len(services)} available services in total, will proceed with configuration update")

        # Update configuration file
        print("\nUpdating configuration...")
        if self.update_start_service_file(services):
            print("\n✓ Direct service configuration update completed!")
            print("\nNow you can run:")
            print("python -u 'net_agent/test/service/start_user_service.py'")
            return True
        else:
            return False

def main():
    force = '--force' in sys.argv or '-f' in sys.argv
    
    updater = DirectServiceUpdater()
    success = updater.run(force=force)
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
