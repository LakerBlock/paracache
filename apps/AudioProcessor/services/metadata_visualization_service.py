import io  
from typing import Dict, Any  
import mutagen  
from mutagen.id3 import ID3, TIT2, TPE1, TALB, TDRC  
from mutagen.flac import FLAC  
from mutagen.mp4 import MP4  
from pydub import AudioSegment  
import numpy as np  
import matplotlib.pyplot as plt  
import matplotlib  
matplotlib.use('Agg')  # Set non-interactive backend for server environments  

class MetadataVisualizationService:  
    async def read_metadata(self, audio_bytes: bytes) -> Dict[str, Any]:
        """Read metadata from audio file.

        Args:
            audio_bytes (bytes): Input audio byte stream.

        Returns:
            Dict[str, Any]: Dictionary containing metadata fields.

        Raises:
            ValueError: If metadata reading fails.
        """
        try:  
            # Create a BytesIO object from the audio bytes  
            audio_file = io.BytesIO(audio_bytes)  
            
            # Use mutagen to identify and extract metadata  
            metadata = {}  
            try:  
                # Try to read using mutagen's auto detection  
                audio = mutagen.File(audio_file)  
                
                if audio is None:  
                    # If mutagen's auto detection fails, return empty metadata  
                    return {"message": "No metadata found or unsupported format"}  
                
                # Extract common metadata fields  
                if isinstance(audio, ID3) or hasattr(audio, 'tags'):  
                    tags = audio if isinstance(audio, ID3) else audio.tags  
                    
                    # Process ID3 tags  
                    if hasattr(tags, 'getall'):  
                        for key in tags.keys():  
                            try:  
                                metadata[key] = str(tags[key])  
                            except:  
                                pass  
                        
                    # Map common fields to a standard format  
                    common_keys = {  
                        'title': ['TIT2', 'title', '©nam', 'TITLE'],  
                        'artist': ['TPE1', 'artist', '©ART', 'ARTIST'],  
                        'album': ['TALB', 'album', '©alb', 'ALBUM'],  
                        'year': ['TDRC', 'date', '©day', 'DATE']  
                    }  
                    
                    for common_key, possible_keys in common_keys.items():  
                        for key in possible_keys:  
                            if key in audio:  
                                metadata[common_key] = str(audio[key][0]) if isinstance(audio[key], list) else str(audio[key])  
                                break  
                
                # Add audio info  
                if hasattr(audio.info, 'length'):  
                    metadata['duration'] = audio.info.length  
                if hasattr(audio.info, 'bitrate'):  
                    metadata['bitrate'] = audio.info.bitrate  
                if hasattr(audio.info, 'sample_rate'):  
                    metadata['sample_rate'] = audio.info.sample_rate  
                
                return metadata  
                
            except Exception as mutagen_error:  
                # If mutagen fails, try fallback method with pydub  
                audio_file.seek(0)  
                audio = AudioSegment.from_file(audio_file)  
                
                metadata = {  
                    'channels': audio.channels,  
                    'sample_width': audio.sample_width,  
                    'frame_rate': audio.frame_rate,  
                    'duration_seconds': len(audio) / 1000.0  
                }  
                
                return metadata  
            
        except Exception as e:  
            raise ValueError(f"Failed to read metadata: {str(e)}")  
    
    async def edit_metadata(self, audio_bytes: bytes, metadata: Dict[str, Any]) -> bytes:
        """Edit audio file metadata.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            metadata (Dict[str, Any]): Dictionary containing metadata fields to modify.

        Returns:
            bytes: Audio file byte stream with updated metadata.

        Raises:
            ValueError: If metadata editing fails.
        """
        try:  
            # Create a BytesIO object from the audio bytes  
            audio_file = io.BytesIO(audio_bytes)  
            
            # Create a temporary buffer for the output  
            output_buffer = io.BytesIO()  
            output_buffer.write(audio_bytes)  
            output_buffer.seek(0)  
            
            # Detect file format and apply metadata updates  
            audio = mutagen.File(audio_file, easy=False)  
            
            if audio is None:  
                raise ValueError("Unsupported audio format")  
            
            # Update metadata based on detected format  
            if isinstance(audio, mutagen.mp3.MP3):  
                # Handle MP3 files  
                try:  
                    tags = ID3(audio_file)  
                except:  
                    # Create ID3 tag if it doesn't exist  
                    tags = ID3()  
                
                # Map metadata fields to ID3 tags  
                mapping = {  
                    'title': lambda v: TIT2(encoding=3, text=v),  
                    'artist': lambda v: TPE1(encoding=3, text=v),  
                    'album': lambda v: TALB(encoding=3, text=v),  
                    'year': lambda v: TDRC(encoding=3, text=v)  
                }  
                
                # Update tags with provided metadata  
                for field, value in metadata.items():  
                    if field.lower() in mapping:  
                        tags[field.upper()] = mapping[field.lower()](value)  
                    else:  
                        # Handle custom or additional tags  
                        try:  
                            tags[field.upper()] = value  
                        except:  
                            pass  
                
                # Reopen the buffer and apply the tags  
                output_buffer.seek(0)  
                audio = mutagen.mp3.MP3(output_buffer)  
                audio.tags = tags  
                audio.save(output_buffer)  
                
            elif isinstance(audio, FLAC):  
                # Handle FLAC files  
                for field, value in metadata.items():  
                    if field.lower() in ['title', 'artist', 'album', 'date']:  
                        audio[field.lower()] = str(value)  
                
                audio.save(output_buffer)  
                
            elif isinstance(audio, MP4):  
                # Handle M4A files  
                mapping = {  
                    'title': '©nam',  
                    'artist': '©ART',  
                    'album': '©alb',  
                    'year': '©day'  
                }  
                
                for field, value in metadata.items():  
                    if field.lower() in mapping:  
                        mp4_field = mapping[field.lower()]  
                        audio[mp4_field] = [str(value)]  
                
                audio.save(output_buffer)  
                
            else:  
                # Generic approach for other formats  
                for field, value in metadata.items():  
                    try:  
                        audio[field] = value  
                    except:  
                        pass  
                
                audio.save(output_buffer)  
            
            # Return the modified audio file bytes  
            output_buffer.seek(0)  
            return output_buffer.read()  
            
        except Exception as e:  
            raise ValueError(f"Failed to edit metadata: {str(e)}")  
    
    async def generate_waveform(self, audio_bytes: bytes, width: int = 800, height: int = 400, color: str = "blue") -> bytes:
        """Generate waveform image from audio file.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            width (int): Waveform image width in pixels.
            height (int): Waveform image height in pixels.
            color (str): Waveform color.

        Returns:
            bytes: PNG image byte stream of the waveform.

        Raises:
            ValueError: If waveform generation fails.
        """
        try:  
            # Load audio file using pydub  
            audio_file = io.BytesIO(audio_bytes)  
            audio = AudioSegment.from_file(audio_file)  
            
            # Convert audio to numpy array  
            samples = np.array(audio.get_array_of_samples())  
            
            # Handle stereo by averaging channels  
            if audio.channels == 2:  
                samples = samples.reshape((-1, 2))  
                samples = samples.mean(axis=1)  
            
            # Normalize samples to range between -1 and 1  
            samples = samples / (2.0**15 if audio.sample_width == 2 else 2.0**(8 * audio.sample_width - 1))  
            
            # Downsample if there are too many samples for the width  
            # This ensures good performance and appropriate detail level  
            if len(samples) > width * 10:  
                samples_per_pixel = len(samples) // (width * 5)  
                samples = samples[::samples_per_pixel]  
            
            # Create figure with desired dimensions  
            plt.figure(figsize=(width/100, height/100), dpi=100)  
            
            # Plot waveform  
            plt.plot(samples, color=color, linewidth=0.75)  
            plt.axis('off')  # Hide axes  
            plt.tight_layout(pad=0)  
            plt.margins(0, 0)  # Remove margins  
            
            # Save plot to BytesIO as PNG  
            buf = io.BytesIO()  
            plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0, transparent=True)  
            plt.close()  
            
            # Return PNG bytes  
            buf.seek(0)  
            return buf.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to generate waveform: {str(e)}")  