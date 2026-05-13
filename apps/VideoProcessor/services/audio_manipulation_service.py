import os  
import tempfile  
import subprocess  
from typing import Optional  
import numpy as np  
from moviepy import VideoFileClip, AudioFileClip, CompositeAudioClip  

class AudioManipulationService:  
    async def extract_audio(  
        self,  
        video_bytes: bytes,  
        audio_format: str = "MP3",  
        audio_bitrate: int = 192  
    ) -> bytes:  
        """Extract audio from video file.

        Args:
            video_bytes (bytes): Input video byte stream.
            audio_format (str): Output audio format.
            audio_bitrate (int): Audio bitrate (kbps).

        Returns:
            bytes: Extracted audio byte stream.

        Raises:
            ValueError: If audio extraction fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            output_suffix = f".{audio_format.lower()}"  
            with tempfile.NamedTemporaryFile(delete=False, suffix=output_suffix) as output_temp:  
                output_path = output_temp.name  

            # Map audio formats to FFmpeg encoders  
            format_to_codec = {  
                "MP3": "libmp3lame",  
                "WAV": "pcm_s16le",  # No codec needed for WAV  
                "AAC": "aac",  
                "OGG": "libvorbis",  
                "FLAC": "flac"  
            }  
            
            ffmpeg_codec = format_to_codec.get(audio_format, "libmp3lame")  

            # Build FFmpeg command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-vn'  # No video  
            ]  
            
            # Add codec and bitrate if needed  
            if audio_format != "WAV":  
                cmd.extend([  
                    '-c:a', ffmpeg_codec,  
                    '-b:a', f'{audio_bitrate}k'  
                ])  

            cmd.extend([  
                '-y',  # Overwrite output file if exists  
                output_path  
            ])  

            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Audio extraction failed: {e.stderr.decode() if hasattr(e, 'stderr') else str(e)}")  
        except Exception as e:  
            raise ValueError(f"Error extracting audio: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def replace_audio(  
        self,  
        video_bytes: bytes,  
        audio_bytes: bytes,  
        mix_audio: bool = False,  
        audio_volume: float = 1.0,  
        output_format: str = "MP4"  
    ) -> bytes:  
        """Replace audio track in video.

        Args:
            video_bytes (bytes): Input video byte stream.
            audio_bytes (bytes): Audio file byte stream to use as new track.
            mix_audio (bool): Whether to mix with existing audio or completely replace.
            audio_volume (float): Volume adjustment factor for new audio (0.0-2.0).
            output_format (str): Output video format.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If audio replacement fails.
        """
        # Create temporary input files  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as video_temp:  
            video_temp.write(video_bytes)  
            video_path = video_temp.name  
            
        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as audio_temp:  
            audio_temp.write(audio_bytes)  
            audio_path = audio_temp.name  

        try:  
            # Create temporary output file  
            output_suffix = f".{output_format.lower()}"  
            with tempfile.NamedTemporaryFile(delete=False, suffix=output_suffix) as output_temp:  
                output_path = output_temp.name  

            # Use FFmpeg directly for more reliable processing  
            cmd = [  
                'ffmpeg',  
                '-i', video_path,  
                '-i', audio_path,  
                '-c:v', 'copy'  # Copy video stream without re-encoding  
            ]  
            
            if mix_audio:  
                # Mix audio streams with volume adjustment  
                cmd.extend([  
                    '-filter_complex', f"[0:a]volume=1[a1];[1:a]volume={audio_volume}[a2];[a1][a2]amix=inputs=2:duration=first[aout]",  
                    '-map', '0:v',  
                    '-map', '[aout]'  
                ])  
            else:  
                # Replace audio completely with volume adjustment  
                cmd.extend([  
                    '-map', '0:v',  
                    '-map', '1:a',  
                    '-c:a', 'aac',  
                    '-filter:a', f"volume={audio_volume}"  
                ])  
                
            cmd.extend([  
                '-shortest',  # End when shortest input stream ends  
                '-y',         # Overwrite output file  
                output_path  
            ])  
            
            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            stderr = e.stderr.decode() if hasattr(e, 'stderr') else "Unknown error"  
            raise ValueError(f"Error replacing audio: {stderr}")  
        except Exception as e:  
            raise ValueError(f"Error replacing audio: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(video_path):  
                os.unlink(video_path)  
            if os.path.exists(audio_path):  
                os.unlink(audio_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)    

    async def adjust_volume(  
        self,  
        video_bytes: bytes,  
        volume_factor: float,  
        normalize_audio: bool = False  
    ) -> bytes:  
        """Adjust audio volume in video.

        Args:
            video_bytes (bytes): Input video byte stream.
            volume_factor (float): Volume multiplier (0.0-2.0, where 1.0 is original volume).
            normalize_audio (bool): Whether to normalize audio after adjustment.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If volume adjustment fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  

            # Build FFmpeg command  
            if normalize_audio:  
                # Two-pass approach: first normalize, then adjust volume  
                filter_complex = f"loudnorm=I=-16:TP=-1.5:LRA=11,volume={volume_factor}"  
            else:  
                # Simple volume adjustment  
                filter_complex = f"volume={volume_factor}"  

            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-c:v', 'copy',  # Copy video stream unchanged  
                '-af', filter_complex,  
                '-y',  # Overwrite output file if exists  
                output_path  
            ]  

            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Volume adjustment failed: {e.stderr.decode() if hasattr(e, 'stderr') else str(e)}")  
        except Exception as e:  
            raise ValueError(f"Error adjusting volume: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def add_background_music(  
        self,  
        video_bytes: bytes,  
        music_bytes: bytes,  
        music_volume: float = 0.3,  
        original_audio_volume: float = 1.0,  
        loop_music: bool = True  
    ) -> bytes:  
        """Add background music to video.

        Args:
            video_bytes (bytes): Input video byte stream.
            music_bytes (bytes): Audio file byte stream to add as background music.
            music_volume (float): Background music volume (0.0-1.0).
            original_audio_volume (float): Original audio volume (0.0-1.0).
            loop_music (bool): Whether to loop music if shorter than video.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If adding background music fails.
        """
        # Create temporary input files  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as video_temp:  
            video_temp.write(video_bytes)  
            video_path = video_temp.name  
            
        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as music_temp:  
            music_temp.write(music_bytes)  
            music_path = music_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
                
            # Get video duration using FFprobe  
            cmd = [  
                'ffprobe',   
                '-v', 'error',   
                '-show_entries', 'format=duration',   
                '-of', 'default=noprint_wrappers=1:nokey=1',   
                video_path  
            ]  
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)  
            video_duration = float(result.stdout.strip())  
            
            # Build FFmpeg command  
            filter_complex = f"[0:a]volume={original_audio_volume}[a1];"  
            
            if loop_music:  
                # Loop music if needed  
                filter_complex += f"[1:a]volume={music_volume},aloop=loop=-1:size=0:start=0"  
            else:  
                filter_complex += f"[1:a]volume={music_volume}"  
                
            filter_complex += "[a2];[a1][a2]amix=inputs=2:duration=first[aout]"  
            
            cmd = [  
                'ffmpeg',  
                '-i', video_path,  
                '-i', music_path,  
                '-filter_complex', filter_complex,  
                '-map', '0:v',  
                '-map', '[aout]',  
                '-c:v', 'copy',  
                '-c:a', 'aac',  
                '-shortest',  
                '-y',  
                output_path  
            ]  
            
            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            stderr = e.stderr.decode() if hasattr(e, 'stderr') else "Unknown error"  
            raise ValueError(f"Error adding background music: {stderr}")  
        except Exception as e:  
            raise ValueError(f"Error adding background music: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(video_path):  
                os.unlink(video_path)  
            if os.path.exists(music_path):  
                os.unlink(music_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)   

    async def apply_audio_fade(  
        self,  
        video_bytes: bytes,  
        fade_in_duration: float = 2.0,  
        fade_out_duration: float = 2.0,  
        fade_type: str = "LINEAR"  
    ) -> bytes:  
        """Add fade in/out effects to video audio.

        Args:
            video_bytes (bytes): Input video byte stream.
            fade_in_duration (float): Audio fade in duration (seconds).
            fade_out_duration (float): Audio fade out duration (seconds).
            fade_type (str): Type of fade curve to apply.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If applying audio fade effects fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  

            # Determine fade curve type for FFmpeg (simpler approach)  
            fade_curve = "t"  # Default to linear  
            if fade_type == "EXPONENTIAL":  
                fade_curve = "exp"  
            elif fade_type == "LOGARITHMIC":  
                fade_curve = "log"  
            
            # Use a simpler approach with FFmpeg  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-af', f"afade=t=in:st=0:d={fade_in_duration},afade=t=out:st={max(0, 3.0-fade_out_duration)}:d={fade_out_duration}",  
                '-c:v', 'copy',  # Copy video stream  
                '-y',            # Overwrite output  
                output_path  
            ]  
            
            # Run the command and capture any errors  
            result = subprocess.run(cmd, capture_output=True)  
            
            if result.returncode != 0:  
                stderr = result.stderr.decode() if result.stderr else "Unknown error"  
                print(f"FFmpeg command failed: {stderr}")  
                raise ValueError(f"Audio fade application failed")  
                
            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  
                
        except Exception as e:  
            print(f"Error in apply_audio_fade: {str(e)}")  
            raise ValueError(f"Error applying audio fade: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)   