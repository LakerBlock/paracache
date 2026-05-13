import os  
import tempfile  
import subprocess  
import cv2  
import numpy as np  
from typing import Optional, Tuple, List  
import colorsys  
from moviepy import VideoFileClip, TextClip, ImageClip, CompositeVideoClip  
from PIL import Image  
import io  
import re  

class EnhancementEffectsService:  
    def __init__(self):  
        """Initialize service."""
        pass  
        
    async def enhance_color(  
        self,  
        video_bytes: bytes,  
        brightness: float = 0.0,  
        contrast: float = 0.0,  
        saturation: float = 0.0  
    ) -> bytes:  
        """Enhance video color and apply color correction.

        Args:
            video_bytes (bytes): Input video byte stream.
            brightness (float): Brightness adjustment (-1.0 to 1.0).
            contrast (float): Contrast adjustment (-1.0 to 1.0).
            saturation (float): Saturation adjustment (-1.0 to 1.0).

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If color enhancement fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  

            # Convert adjustment values to FFmpeg parameters  
            # Map from -1.0 to 1.0 range to appropriate FFmpeg filter values  
            brightness_value = 1.0 + brightness  # -1.0->0.0, 0.0->1.0, 1.0->2.0  
            contrast_value = 1.0 + contrast * 2  # -1.0->-1.0, 0.0->1.0, 1.0->3.0  
            saturation_value = 1.0 + saturation * 2  # -1.0->-1.0, 0.0->1.0, 1.0->3.0  
            
            # Build FFmpeg command with color adjustment filters  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-vf', f"eq=brightness={brightness_value}:contrast={contrast_value}:saturation={saturation_value}",  
                '-c:a', 'copy',  # Copy audio stream  
                '-y',  # Overwrite output  
                output_path  
            ]  
            
            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Color enhancement failed: {e.stderr.decode() if hasattr(e, 'stderr') else str(e)}")  
        except Exception as e:  
            raise ValueError(f"Error enhancing video colors: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
                
    async def apply_filter(  
        self,  
        video_bytes: bytes,  
        filter_type: str,  
        filter_intensity: float = 1.0  
    ) -> bytes:  
        """Apply visual filter effects to video.

        Args:
            video_bytes (bytes): Input video byte stream.
            filter_type (str): Type of filter to apply.
            filter_intensity (float): Filter effect intensity (0.0-1.0).

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If filter application fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  

            # Define filter_complex based on filter type and intensity  
            filter_complex = ""  
            
            if filter_type == "SEPIA":  
                # Sepia filter  
                # Use colorchannelmixer with sepia tone values  
                # Intensity affects the mix between original and sepia  
                sepia_weights = f"colorchannelmixer=rr=0.393:rg=0.769:rb=0.189:gr=0.349:gg=0.686:gb=0.168:br=0.272:bg=0.534:bb=0.131"  
                if filter_intensity < 1.0:  
                    # Create a blend between original and sepia based on intensity  
                    filter_complex = f"split[original][filtered];[filtered]{sepia_weights}[sepia];[original][sepia]blend=all_mode=normal:all_opacity={filter_intensity}"  
                else:  
                    filter_complex = sepia_weights  
                    
            elif filter_type == "GRAYSCALE":  
                # Grayscale filter  
                if filter_intensity < 1.0:  
                    # Partial grayscale effect  
                    filter_complex = f"hue=s={1-filter_intensity}"  
                else:  
                    # Full grayscale  
                    filter_complex = "format=gray"  
                    
            elif filter_type == "BLUR":  
                # Gaussian blur with intensity control  
                # Map intensity 0-1 to reasonable blur sizes  
                blur_size = int(min(30, max(1, filter_intensity * 20)))  
                filter_complex = f"boxblur={blur_size}:{blur_size}:1"  
                
            elif filter_type == "SHARPEN":  
                # Unsharp mask filter for sharpening  
                # Intensity controls amount  
                amount = filter_intensity * 5.0  # Scale intensity to reasonable range  
                filter_complex = f"unsharp=5:5:{amount}:5:5:{amount}"  
                
            elif filter_type == "NEGATIVE":  
                # Negative filter (invert colors)  
                if filter_intensity < 1.0:  
                    # Partial negative effect (blend between original and negative)  
                    filter_complex = f"split[original][filtered];[filtered]negate[negative];[original][negative]blend=all_mode=normal:all_opacity={filter_intensity}"  
                else:  
                    filter_complex = "negate"  
            else:  
                raise ValueError(f"Unknown filter type: {filter_type}")  
            
            # Build FFmpeg command with filter  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-vf', filter_complex,  
                '-c:a', 'copy',  # Copy audio stream  
                '-y',           # Overwrite output  
                output_path  
            ]  
            
            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Filter application failed: {e.stderr.decode() if hasattr(e, 'stderr') else str(e)}")  
        except Exception as e:  
            raise ValueError(f"Error applying filter to video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
                
    async def add_watermark(  
        self,  
        video_bytes: bytes,  
        watermark_type: str,  
        watermark_image_bytes: Optional[bytes] = None,  
        watermark_text: Optional[str] = None,  
        position: str = "BOTTOM_RIGHT",  
        opacity: float = 0.7  
    ) -> bytes:  
        """Add watermark image or text to video."""
        # Create temporary input file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  
            
        watermark_path = None  
        
        try:  
            # Create temporary output file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Use FFmpeg to directly add watermark
            if watermark_type == "TEXT":  
                if not watermark_text:  
                    raise ValueError("Watermark text is required for TEXT watermark type")  
                
                # Use FFmpeg's drawtext filter to add text watermark
                # Correctly define position coordinates
                position_map = {  
                    "TOP_LEFT": "x=10:y=10",  
                    "TOP_RIGHT": "x=w-tw-10:y=10",  
                    "BOTTOM_LEFT": "x=10:y=h-th-10",  
                    "BOTTOM_RIGHT": "x=w-tw-10:y=h-th-10",  
                    "CENTER": "x=(w-tw)/2:y=(h-th)/2"  
                }  
                
                position_value = position_map.get(position, "x=w-tw-10:y=h-th-10")  
                
                # Build FFmpeg command - ensure text is properly escaped
                text = watermark_text.replace("'", "'\\''")  # Handle single quotes in text
                
                # Build drawtext filter string
                drawtext_filter = f"drawtext=text='{text}':fontcolor=white@{opacity}:fontsize=24:{position_value}:shadowcolor=black@0.5:shadowx=2:shadowy=2"  
                
                cmd = [  
                    'ffmpeg',  
                    '-i', input_path,  
                    '-vf', drawtext_filter,  
                    '-c:a', 'copy',  
                    '-y',  
                    output_path  
                ]  
            
            elif watermark_type == "IMAGE":  
                if not watermark_image_bytes:  
                    raise ValueError("Watermark image is required for IMAGE watermark type")  
                
                # Create temporary file for watermark image
                with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as watermark_temp:  
                    watermark_temp.write(watermark_image_bytes)  
                    watermark_path = watermark_temp.name  
                
                # Use FFmpeg's overlay filter to add image watermark
                position_map = {  
                    "TOP_LEFT": "10:10",  
                    "TOP_RIGHT": "main_w-overlay_w-10:10",  
                    "BOTTOM_LEFT": "10:main_h-overlay_h-10",  
                    "BOTTOM_RIGHT": "main_w-overlay_w-10:main_h-overlay_h-10",  
                    "CENTER": "(main_w-overlay_w)/2:(main_h-overlay_h)/2"  
                }  
                
                position_value = position_map.get(position, "main_w-overlay_w-10:main_h-overlay_h-10")  
                
                # Build FFmpeg command
                cmd = [  
                    'ffmpeg',  
                    '-i', input_path,  
                    '-i', watermark_path,  
                    '-filter_complex', f"[1:v]scale=iw/4:-1,format=rgba,colorchannelmixer=aa={opacity}[watermark];[0:v][watermark]overlay={position_value}",  
                    '-c:a', 'copy',  
                    '-y',  
                    output_path  
                ]  
            
            else:  
                raise ValueError(f"Unknown watermark type: {watermark_type}")  
            
            # Execute command
            print(f"Executing FFmpeg command: {' '.join(cmd)}")  
            subprocess.run(cmd, check=True, capture_output=True)  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                return f.read()  
        
        except Exception as e:  
            print(f"Error in add_watermark: {str(e)}")  
            if hasattr(e, 'stderr') and e.stderr:  
                print(f"FFmpeg error: {e.stderr.decode()}")  
            raise ValueError(f"Error adding watermark: {str(e)}")  
        finally:  
            # Clean up temporary files
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if watermark_path and os.path.exists(watermark_path):  
                os.unlink(watermark_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)               
   
    async def adjust_speed(  
        self,  
        video_bytes: bytes,  
        speed_factor: float,  
        adjust_audio_pitch: bool = True  
    ) -> bytes:  
        """Adjust video playback speed."""
        # Create temporary input file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Video filter: adjust playback speed
            video_filter = f"setpts={1/speed_factor}*PTS"  
            
            # Audio filter: decide based on whether to adjust pitch
            if adjust_audio_pitch:  
                # Use atempo filter to adjust speed while maintaining pitch
                # atempo value must be between 0.5 and 2.0
                audio_filters = []  
                
                # Handle extreme speed values
                temp_speed = speed_factor  
                while temp_speed > 2.0:  
                    audio_filters.append("atempo=2.0")  
                    temp_speed /= 2.0  
                while temp_speed < 0.5:  
                    audio_filters.append("atempo=0.5")  
                    temp_speed /= 0.5  
                
                if 0.5 <= temp_speed <= 2.0:  
                    audio_filters.append(f"atempo={temp_speed}")  
                    
                audio_filter = ",".join(audio_filters)  
            else:  
                # Directly adjust sample rate, will change pitch
                audio_filter = f"asetrate=44100*{speed_factor}"  
            
            # Build FFmpeg command
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-filter:v', video_filter,  
                '-filter:a', audio_filter,  
                '-c:v', 'libx264',  
                '-c:a', 'aac',  
                '-y',  
                output_path  
            ]  
            
            # Execute command
            print(f"Executing FFmpeg command: {' '.join(cmd)}")  
            subprocess.run(cmd, check=True, capture_output=True)  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                return f.read()  
        
        except Exception as e:  
            print(f"Error in adjust_speed: {str(e)}")  
            if hasattr(e, 'stderr') and e.stderr:  
                print(f"FFmpeg error: {e.stderr.decode()}")  
            raise ValueError(f"Error adjusting video speed: {str(e)}")  
        finally:  
            # Clean up temporary files
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
       
    async def apply_chromakey(  
        self,  
        video_bytes: bytes,  
        key_color: str = "#00FF00",  
        similarity: float = 0.4,  
        background_image_bytes: Optional[bytes] = None  
    ) -> bytes:  
        """Apply basic chroma key (green screen/blue screen) effect to video.

        Args:
            video_bytes (bytes): Input video byte stream.
            key_color (str): Color to be keyed out (hex code or color name).
            similarity (float): Color similarity threshold (0.0-1.0).
            background_image_bytes (bytes, optional): Optional background image to replace keyed color.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If chroma key effect application fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  
            
        background_path = None  
        
        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
                
            # Parse key color  
            if key_color.startswith('#'):  
                # Convert hex color to RGB  
                hex_color = key_color.lstrip('#')  
                if len(hex_color) == 6:  
                    r = int(hex_color[0:2], 16) / 255.0  
                    g = int(hex_color[2:4], 16) / 255.0  
                    b = int(hex_color[4:6], 16) / 255.0  
                else:  
                    raise ValueError(f"Invalid hex color format: {key_color}")  
            else:  
                # Handle common color names  
                color_map = {  
                    "green": (0, 1, 0),  
                    "blue": (0, 0, 1),  
                    "red": (1, 0, 0),  
                    "yellow": (1, 1, 0),  
                    "cyan": (0, 1, 1),  
                    "magenta": (1, 0, 1),  
                    "white": (1, 1, 1),  
                    "black": (0, 0, 0)  
                }  
                r, g, b = color_map.get(key_color.lower(), (0, 1, 0))  # Default to green  
                
            # Prepare FFmpeg command  
            cmd = ['ffmpeg', '-i', input_path]  
            
            # Add background image if provided  
            if background_image_bytes:  
                # Create temporary file for background image  
                with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as bg_temp:  
                    bg_temp.write(background_image_bytes)  
                    background_path = bg_temp.name  
                    
                # Add background image to command  
                cmd.extend(['-i', background_path])  
                
                # Build chromakey filter  
                # Convert similarity to FFmpeg colorkey range (0.01-0.5 is typical)  
                colorkey_similarity = min(0.5, max(0.01, similarity * 0.5))  
                colorkey_blend = min(0.2, max(0.01, similarity * 0.2))  
                
                filter_complex = (  
                    f"[0:v]colorkey=0x{hex_color[0:6]}:{colorkey_similarity}:{colorkey_blend}"  
                    f",format=yuva420p[fgd];"  
                    f"[1:v]scale=w={1920}:h={1080}:force_original_aspect_ratio=decrease,setsar=1[bg];"  
                    f"[bg][fgd]overlay=shortest=1[outv]"  
                )  
                
                cmd.extend([  
                    '-filter_complex', filter_complex,  
                    '-map', '[outv]',  
                    '-map', '0:a?',  # Copy audio if present  
                ])  
            else:  
                # Without background image, use a solid color or transparency  
                # Convert similarity to FFmpeg colorkey range  
                colorkey_similarity = min(0.5, max(0.01, similarity * 0.5))  
                colorkey_blend = min(0.2, max(0.01, similarity * 0.2))  
                
                # Use colorkey filter with alpha output  
                cmd.extend([  
                    '-vf', f"colorkey=0x{hex_color[0:6]}:{colorkey_similarity}:{colorkey_blend},format=yuva420p",  
                    '-c:a', 'copy'  # Copy audio  
                ])  
            
            # Output options  
            cmd.extend([  
                '-c:v', 'libx264',    # Video codec  
                '-preset', 'medium',   # Encoding preset  
                '-pix_fmt', 'yuv420p', # Pixel format for compatibility  
                '-y',                  # Overwrite output  
                output_path  
            ])  
            
            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            stderr = e.stderr.decode() if hasattr(e, 'stderr') else "Unknown error"  
            raise ValueError(f"Chromakey application failed: {stderr}")  
        except Exception as e:  
            raise ValueError(f"Error applying chromakey effect: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if background_path and os.path.exists(background_path):  
                os.unlink(background_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
                
    # Helper methods
    def _parse_hex_color(self, hex_color: str) -> Tuple[int, int, int]:  
        """Parse hexadecimal color code to RGB values."""
        hex_color = hex_color.lstrip('#')  
        if len(hex_color) == 6:  
            r = int(hex_color[0:2], 16)  
            g = int(hex_color[2:4], 16)  
            b = int(hex_color[4:6], 16)  
            return (r, g, b)  
        else:  
            raise ValueError(f"Invalid hex color format: #{hex_color}")  