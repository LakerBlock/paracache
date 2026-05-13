import os  
import tempfile  
import subprocess  
import math  
from typing import Optional, Dict, Any  
import logging  

# Set up logging  
logging.basicConfig(level=logging.INFO,   
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')  
logger = logging.getLogger(__name__)  

class CompressionOptimizationService:  
    async def compress_video(  
        self,  
        video_bytes: bytes,  
        target_size: int = 0,  
        compression_level: str = "MEDIUM",  
        reduce_resolution: bool = True,  
        output_format: str = "MP4"  
    ) -> bytes:  
        """Compress video file, balancing between quality and file size.

        Args:
            video_bytes (bytes): Input video byte stream.
            target_size (int): Target file size (MB), 0 means automatic.
            compression_level (str): Compression quality level (LOW, MEDIUM, HIGH, VERY_HIGH).
            reduce_resolution (bool): Whether to allow resolution reduction for compression.
            output_format (str): Output format for compressed video.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If video processing fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{output_format.lower()}') as output_temp:  
                output_path = output_temp.name  

            # Get video information  
            video_info = self._get_video_info(input_path)  
            duration = float(video_info.get('duration', 0))  
            original_width = int(video_info.get('width', 0))  
            original_height = int(video_info.get('height', 0))  
            
            # Set quality parameters based on compression level  
            compression_params = self._get_compression_params(compression_level)  
            
            # Calculate target bitrate if target size is specified  
            bitrate = compression_params["bitrate"]  
            if target_size > 0 and duration > 0:  
                # Convert MB to kilobits and divide by duration  
                bitrate = int((target_size * 8192) / duration)  
                logger.info(f"Calculated target bitrate: {bitrate} kbps for {target_size}MB target size")  
            
            # Set resolution based on settings  
            width, height = original_width, original_height  
            if reduce_resolution and compression_level in ["HIGH", "VERY_HIGH"]:  
                # Reduce resolution for higher compression levels  
                scale_factor = self._get_resolution_scale_factor(compression_level)  
                width = int(original_width * scale_factor)  
                height = int(original_height * scale_factor)  
                # Ensure dimensions are even (required by some codecs)  
                width = width + (width % 2)  
                height = height + (height % 2)  
                logger.info(f"Reducing resolution to {width}x{height}")  
            
            # Set codec based on output format  
            codec = "libx264"  # Default for MP4  
            if output_format == "WEBM":  
                codec = "libvpx-vp9"  
            elif output_format == "MKV":  
                codec = "libx265"  
            
            # Build command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-c:v', codec  
            ]  
            
            # Add resolution parameters if reducing resolution  
            if reduce_resolution and (width != original_width or height != original_height):  
                cmd.extend(['-vf', f'scale={width}:{height}'])  
            
            # Add quality and bitrate parameters  
            cmd.extend([  
                '-b:v', f'{bitrate}k',  
                '-maxrate', f'{int(bitrate * 1.5)}k',  
                '-bufsize', f'{bitrate * 2}k'  
            ])  
            
            # Add codec-specific parameters  
            if codec == "libx264" or codec == "libx265":  
                cmd.extend([  
                    '-preset', compression_params["preset"],  
                    '-crf', str(compression_params["crf"])  
                ])  
            elif codec == "libvpx-vp9":  
                cmd.extend([  
                    '-deadline', 'good',  
                    '-cpu-used', '2',  
                    '-row-mt', '1'  
                ])  
            
            # Add audio settings  
            cmd.extend([  
                '-c:a', 'aac',  
                '-b:a', '128k',  
                '-y',  
                output_path  
            ])  
            
            # Execute command  
            logger.info(f"Executing compression command: {' '.join(cmd)}")  
            subprocess.run(cmd, check=True, capture_output=True)  
            
            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  
                
        except Exception as e:  
            logger.error(f"Error compressing video: {str(e)}")  
            if hasattr(e, 'stderr') and e.stderr:  
                logger.error(f"FFmpeg error output: {e.stderr.decode()}")  
            raise ValueError(f"Failed to compress video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
    
    async def optimize_for_streaming(  
        self,  
        video_bytes: bytes,  
        target_platform: str = "WEB",  
        quality_level: str = "HD",  
        enable_fast_start: bool = True  
    ) -> bytes:  
        """Optimize video for network streaming playback.

        Args:
            video_bytes (bytes): Input video byte stream.
            target_platform (str): Target streaming platform.
            quality_level (str): Quality level for streaming.
            enable_fast_start (bool): Whether to optimize fast playback startup.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If video processing fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Get platform-specific parameters  
            platform_params = self._get_platform_params(target_platform)  
            
            # Get quality settings  
            quality_params = self._get_quality_params(quality_level)  
            
            # Get video info to determine if resolution change is needed  
            video_info = self._get_video_info(input_path)  
            original_width = int(video_info.get('width', 0))  
            original_height = int(video_info.get('height', 0))  
            
            # Determine target resolution  
            target_width, target_height = self._get_target_resolution(  
                original_width,   
                original_height,   
                quality_params["max_height"]  
            )  
            
            # Build command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-c:v', platform_params["codec"],  
                '-b:v', f'{quality_params["bitrate"]}k',  
                '-maxrate', f'{quality_params["max_bitrate"]}k',  
                '-bufsize', f'{quality_params["buffer_size"]}k'  
            ]  
            
            # Add platform-specific encoding parameters  
            cmd.extend(platform_params.get("extra_params", []))  
            
            # Add scaling if resolution is different  
            if target_width != original_width or target_height != original_height:  
                cmd.extend(['-vf', f'scale={target_width}:{target_height}'])  
            
            # Add fast start if enabled  
            if enable_fast_start:  
                cmd.extend(['-movflags', '+faststart'])  
            
            # Add audio settings  
            cmd.extend([  
                '-c:a', platform_params.get("audio_codec", "aac"),  
                '-b:a', f'{platform_params.get("audio_bitrate", 128)}k',  
                '-ar', '48000',  # Common sample rate for streaming  
                '-y',  
                output_path  
            ])  
            
            # Execute command  
            logger.info(f"Executing streaming optimization command: {' '.join(cmd)}")  
            subprocess.run(cmd, check=True, capture_output=True)  
            
            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  
                
        except Exception as e:  
            logger.error(f"Error optimizing video for streaming: {str(e)}")  
            if hasattr(e, 'stderr') and e.stderr:  
                logger.error(f"FFmpeg error output: {e.stderr.decode()}")  
            raise ValueError(f"Failed to optimize video for streaming: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
    
    async def optimize_for_device(  
        self,  
        video_bytes: bytes,  
        target_device: str = "MOBILE",  
        max_resolution: str = "1080p"  
    ) -> bytes:  
        """Optimize video for playback on specific devices.

        Args:
            video_bytes (bytes): Input video byte stream.
            target_device (str): Target device category.
            max_resolution (str): Maximum resolution for optimized video.

        Returns:
            bytes: Processed video byte stream.

        Raises:
            ValueError: If video processing fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Get device-specific parameters  
            device_params = self._get_device_params(target_device)  
            
            # Get resolution height from max_resolution string  
            resolution_map = {  
                "480p": 480,  
                "720p": 720,  
                "1080p": 1080,  
                "2K": 1440,  
                "4K": 2160  
            }  
            max_height = resolution_map.get(max_resolution, 1080)  
            
            # Get video info  
            video_info = self._get_video_info(input_path)  
            original_width = int(video_info.get('width', 0))  
            original_height = int(video_info.get('height', 0))  
            
            # Determine target resolution  
            target_width, target_height = self._get_target_resolution(  
                original_width,   
                original_height,   
                min(max_height, device_params["max_height"])  
            )  
            
            # Calculate appropriate bitrate for the resolution  
            bitrate = self._calculate_bitrate_for_resolution(target_width, target_height, device_params["bitrate_factor"])  
            
            # Build command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-c:v', device_params["codec"],  
                '-profile:v', device_params["profile"],  
                '-level', device_params["level"],  
                '-b:v', f'{bitrate}k',  
                '-maxrate', f'{int(bitrate * 1.5)}k',  
                '-bufsize', f'{bitrate * 2}k'  
            ]  
            
            # Add scaling if resolution is different  
            if target_width != original_width or target_height != original_height:  
                cmd.extend(['-vf', f'scale={target_width}:{target_height}'])  
            
            # Add device-specific encoding parameters  
            cmd.extend(device_params.get("extra_params", []))  
            
            # Add audio settings optimized for the device  
            cmd.extend([  
                '-c:a', device_params.get("audio_codec", "aac"),  
                '-b:a', f'{device_params.get("audio_bitrate", 128)}k',  
                '-ar', f'{device_params.get("audio_sample_rate", 44100)}',  
                '-y',  
                output_path  
            ])  
            
            # Execute command  
            logger.info(f"Executing device optimization command: {' '.join(cmd)}")  
            subprocess.run(cmd, check=True, capture_output=True)  
            
            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  
                
        except Exception as e:  
            logger.error(f"Error optimizing video for device: {str(e)}")  
            if hasattr(e, 'stderr') and e.stderr:  
                logger.error(f"FFmpeg error output: {e.stderr.decode()}")  
            raise ValueError(f"Failed to optimize video for device: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  
    
    def _get_video_info(self, video_path: str) -> Dict[str, Any]:  
        """Get basic video information."""
        try:  
            # Use ffprobe to get video information  
            cmd = [  
                'ffprobe',  
                '-v', 'error',  
                '-select_streams', 'v:0',  
                '-show_entries', 'stream=width,height,duration',  
                '-of', 'json',  
                video_path  
            ]  
            
            result = subprocess.run(cmd, capture_output=True, check=True, text=True)  
            import json  
            info = json.loads(result.stdout)  
            
            if 'streams' in info and len(info['streams']) > 0:  
                stream = info['streams'][0]  
                return {  
                    'width': stream.get('width', 0),  
                    'height': stream.get('height', 0),  
                    'duration': stream.get('duration', 0)  
                }  
            
            # If stream info not available, try format info for duration  
            cmd = [  
                'ffprobe',  
                '-v', 'error',  
                '-show_entries', 'format=duration',  
                '-of', 'json',  
                video_path  
            ]  
            
            result = subprocess.run(cmd, capture_output=True, check=True, text=True)  
            info = json.loads(result.stdout)  
            
            if 'format' in info:  
                return {  
                    'width': 0,  
                    'height': 0,  
                    'duration': info['format'].get('duration', 0)  
                }  
            
            return {'width': 0, 'height': 0, 'duration': 0}  
            
        except Exception as e:  
            logger.error(f"Error getting video info: {str(e)}")  
            return {'width': 0, 'height': 0, 'duration': 0}  
    
    def _get_compression_params(self, compression_level: str) -> Dict[str, Any]:  
        """Get encoding parameters based on compression level."""
        params = {  
            "LOW": {  
                "preset": "veryfast",  
                "crf": 28,  
                "bitrate": 1000  
            },  
            "MEDIUM": {  
                "preset": "medium",  
                "crf": 23,  
                "bitrate": 2000  
            },  
            "HIGH": {  
                "preset": "slow",  
                "crf": 18,  
                "bitrate": 4000  
            },  
            "VERY_HIGH": {  
                "preset": "veryslow",  
                "crf": 15,  
                "bitrate": 8000  
            }  
        }  
        
        return params.get(compression_level, params["MEDIUM"])  
    
    def _get_resolution_scale_factor(self, compression_level: str) -> float:  
        """Get resolution scaling factor based on compression level."""
        scale_factors = {  
            "HIGH": 0.75,  
            "VERY_HIGH": 0.5  
        }  
        
        return scale_factors.get(compression_level, 1.0)  
    
    def _get_platform_params(self, target_platform: str) -> Dict[str, Any]:  
        """Get optimization parameters based on target platform."""
        params = {  
            "WEB": {  
                "codec": "libx264",  
                "audio_codec": "aac",  
                "audio_bitrate": 128,  
                "extra_params": ['-preset', 'medium', '-crf', '23']  
            },  
            "YOUTUBE": {  
                "codec": "libx264",  
                "audio_codec": "aac",  
                "audio_bitrate": 192,  
                "extra_params": ['-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p']  
            },  
            "FACEBOOK": {  
                "codec": "libx264",  
                "audio_codec": "aac",  
                "audio_bitrate": 128,  
                "extra_params": ['-preset', 'medium', '-crf', '23', '-pix_fmt', 'yuv420p']  
            },  
            "INSTAGRAM": {  
                "codec": "libx264",  
                "audio_codec": "aac",  
                "audio_bitrate": 128,  
                "extra_params": ['-preset', 'medium', '-crf', '23', '-pix_fmt', 'yuv420p']  
            },  
            "TWITTER": {  
                "codec": "libx264",  
                "audio_codec": "aac",  
                "audio_bitrate": 128,  
                "extra_params": ['-preset', 'medium', '-crf', '23', '-pix_fmt', 'yuv420p']  
            }  
        }  
        
        return params.get(target_platform, params["WEB"])  
    
    def _get_quality_params(self, quality_level: str) -> Dict[str, Any]:  
        """Get parameters based on quality level."""
        params = {  
            "SD": {  
                "max_height": 480,  
                "bitrate": 1000,  
                "max_bitrate": 1500,  
                "buffer_size": 2000  
            },  
            "HD": {  
                "max_height": 720,  
                "bitrate": 2500,  
                "max_bitrate": 4000,  
                "buffer_size": 5000  
            },  
            "FULL_HD": {  
                "max_height": 1080,  
                "bitrate": 5000,  
                "max_bitrate": 8000,  
                "buffer_size": 10000  
            },  
            "ULTRA_HD": {  
                "max_height": 2160,  
                "bitrate": 15000,  
                "max_bitrate": 20000,  
                "buffer_size": 25000  
            }  
        }  
        
        return params.get(quality_level, params["HD"])  
    
    def _get_device_params(self, target_device: str) -> Dict[str, Any]:  
        """Get optimization parameters based on target device."""
        params = {  
            "MOBILE": {  
                "codec": "libx264",  
                "profile": "baseline",  
                "level": "3.0",  
                "max_height": 720,  
                "bitrate_factor": 0.8,  
                "audio_codec": "aac",  
                "audio_bitrate": 96,  
                "audio_sample_rate": 44100,  
                "extra_params": ['-preset', 'faster', '-crf', '23', '-pix_fmt', 'yuv420p']  
            },  
            "TABLET": {  
                "codec": "libx264",  
                "profile": "main",  
                "level": "3.1",  
                "max_height": 1080,  
                "bitrate_factor": 1.0,  
                "audio_codec": "aac",  
                "audio_bitrate": 128,  
                "audio_sample_rate": 44100,  
                "extra_params": ['-preset', 'medium', '-crf', '22', '-pix_fmt', 'yuv420p']  
            },  
            "TV": {  
                "codec": "libx264",  
                "profile": "high",  
                "level": "4.0",  
                "max_height": 1080,  
                "bitrate_factor": 1.2,  
                "audio_codec": "aac",  
                "audio_bitrate": 192,  
                "audio_sample_rate": 48000,  
                "extra_params": ['-preset', 'slow', '-crf', '20', '-pix_fmt', 'yuv420p']  
            },  
            "DESKTOP": {  
                "codec": "libx264",  
                "profile": "high",  
                "level": "4.1",  
                "max_height": 1440,  
                "bitrate_factor": 1.2,  
                "audio_codec": "aac",  
                "audio_bitrate": 192,  
                "audio_sample_rate": 48000,  
                "extra_params": ['-preset', 'medium', '-crf', '21', '-pix_fmt', 'yuv420p']  
            }  
        }  
        
        return params.get(target_device, params["MOBILE"])  
    
    def _get_target_resolution(self, original_width: int, original_height: int, max_height: int) -> tuple:  
        """Calculate target resolution while maintaining aspect ratio."""
        if original_height <= max_height:  
            return original_width, original_height  
        
        # Calculate new width to maintain aspect ratio  
        new_width = int((original_width * max_height) / original_height)  
        # Ensure width is even (required by some codecs)  
        if new_width % 2 != 0:  
            new_width += 1  
            
        return new_width, max_height  
    
    def _calculate_bitrate_for_resolution(self, width: int, height: int, factor: float = 1.0) -> int:  
        """Calculate appropriate bitrate based on resolution."""
        # Simple formula based on pixel count  
        pixel_count = width * height  
        
        if pixel_count <= 409920:  # 854x480 or less  
            base_bitrate = 1000  
        elif pixel_count <= 921600:  # 1280x720 or less  
            base_bitrate = 2500  
        elif pixel_count <= 2073600:  # 1920x1080 or less  
            base_bitrate = 5000  
        elif pixel_count <= 3686400:  # 2560x1440 or less  
            base_bitrate = 8000  
        else:  # 4K or higher  
            base_bitrate = 15000  
            
        return int(base_bitrate * factor)  