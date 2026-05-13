#!/usr/bin/env python3
"""
Unified Prometheus URL configuration update script
Update Prometheus URL in all related configuration files at once
"""

import json
import yaml
import os
import sys
from pathlib import Path

class PrometheusURLUpdater:
    def __init__(self, prometheus_url: str):
        self.prometheus_url = prometheus_url
        self.base_dir = Path(__file__).parent.parent.parent

    def update_local_json(self):
        """Update prometheus_base_url in paracache/config/local.json"""
        local_json_path = self.base_dir / "paracache/config/local.json"

        try:
            with open(local_json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Update pod_finder.prometheus_base_url
            if 'pod_finder' in data:
                data['pod_finder']['prometheus_base_url'] = self.prometheus_url
                print(f"✓ Updated prometheus_base_url in local.json: {self.prometheus_url}")
            else:
                print("⚠ pod_finder configuration not found in local.json")

            # Write back to file
            with open(local_json_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

        except Exception as e:
            print(f"✗ Failed to update local.json: {e}")
    
    def update_configmap_yaml(self):
        """Update PROMETHEUS_URL in k8s/common/configmap.yaml"""
        configmap_path = self.base_dir / "k8s/common/configmap.yaml"

        try:
            with open(configmap_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)

            # Update PROMETHEUS_URL in ConfigMap
            if 'data' in data and 'PROMETHEUS_URL' in data['data']:
                # Only update endpoint part, keep original path
                original_url = data['data']['PROMETHEUS_URL']
                if original_url.startswith('/'):
                    # If relative path, combine into complete URL
                    data['data']['PROMETHEUS_URL'] = self.prometheus_url + original_url
                else:
                    # If complete URL, replace base part
                    data['data']['PROMETHEUS_URL'] = self.prometheus_url + "/api/v1/query"

                print(f"✓ Updated PROMETHEUS_URL in configmap.yaml: {data['data']['PROMETHEUS_URL']}")
            else:
                print("⚠ PROMETHEUS_URL configuration not found in configmap.yaml")

            # Write back to file
            with open(configmap_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)

        except Exception as e:
            print(f"✗ Failed to update configmap.yaml: {e}")

    def update_all(self):
        """Update all configuration files"""
        print(f"Starting Prometheus URL update: {self.prometheus_url}")
        print("=" * 50)

        self.update_local_json()
        self.update_configmap_yaml()

        print("=" * 50)
        print("✓ Prometheus URL update completed!")
        print("\nNext steps:")
        print("1. If using With Router deployment, run tests directly")
        print("2. If using Direct deployment, run update_direct_services.py to update service IPs")

def main():
    if len(sys.argv) != 2:
        print("Usage: python update_prometheus_url.py <prometheus_url>")
        print("Example: python update_prometheus_url.py http://prometheus.example.com:9090")
        sys.exit(1)

    prometheus_url = sys.argv[1].rstrip('/')  # Remove trailing slash
    updater = PrometheusURLUpdater(prometheus_url)
    updater.update_all()

if __name__ == "__main__":
    main()
