import os
import shutil
from urllib.parse import urlparse, urlunparse
import json
class EndpointUpdater:
    def __init__(self, file_path, update_info):
        self.file_path = file_path  # JSON file path
        self.backup_path = file_path + '.bak'  # Backup file path
        self.update_info = update_info  # Dictionary of applications and new URLs to update

    def backup_file(self):
        # Backup original file
        shutil.copy(self.file_path, self.backup_path)

    def restore_file(self):
        # Restore original file
        os.remove(self.file_path)
        shutil.move(self.backup_path, self.file_path)

    def replace_endpoints(self):
        # Read original file content
        with open(self.file_path, 'r', encoding='utf-8') as file:
            data = json.load(file)

        # Iterate through each app
        for app_name, endpoints in data['direct_apis'].items():
            if app_name in self.update_info:  # Check if this app needs to be updated
                new_base_url = self.update_info[app_name]
                for category, endpoints_dict in endpoints.items():
                    for endpoint_key, endpoint_info in endpoints_dict.items():
                        if endpoint_info['type'] == 'direct':
                            # Parse original endpoint
                            original_url = endpoint_info['endpoint']
                            parsed_url = urlparse(original_url)

                            # Generate new endpoint, replace host and port
                            new_url = urlunparse(parsed_url._replace(netloc=new_base_url.split('//')[1]))

                            # Update endpoint
                            endpoint_info['endpoint'] = new_url
                            
                            # Debug information
                            print(f"Replacing {original_url} with {new_url}")
        
        # Write modified content back to file
        with open(self.file_path, 'w', encoding='utf-8') as file:
            json.dump(data, file, indent=2, ensure_ascii=False)

    def __enter__(self):
        self.backup_file()
        self.replace_endpoints()
        return self  # Return class instance for use

    def __exit__(self, exc_type, exc_value, traceback):
        self.restore_file()  # Restore file on exit



if __name__ == "__main__":
    test_file_path = 'paracache/config/local.json'
    update_info = {
    
    }

    # Get API mode from environment variable, default to auto
    api_mode = os.getenv("PARACACHE_API_MODE", "auto")
    print(f"Using API mode: {api_mode}")

    with EndpointUpdater(test_file_path, update_info):
        from paracache.services.user.user_cli import run_user_service
        run_user_service(log_level="error", api_mode=api_mode)