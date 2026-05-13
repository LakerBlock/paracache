import requests
import os

# URL of the MP3 file to download
url = "https://filesamples.com/samples/audio/mp3/Symphony%20No.6%20(1st%20movement).mp3"

# Define the output directory and make it if it doesn't exist
OUTPUT_DIR = "../"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Set a user agent to mimic a browser
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"
}

# Download the MP3 file
response = requests.get(url, headers=headers, stream=True)

if response.status_code == 200:
    # Create ten copies directly from the response content
    for i in range(1, 15):
        copy_path = os.path.join(OUTPUT_DIR, f"example{i}.mp3")
        
        # Save each copy directly from the response stream
        with open(copy_path, 'wb') as f:
            f.write(response.content)  # Write the content of the response directly
        
        print(f"Created: {copy_path}")
else:
    print(f"Failed to download file. Status code: {response.status_code}")