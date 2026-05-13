import os  
import tempfile  
import subprocess  
from typing import List, Optional  
import numpy as np  
import cv2  
import io  
import logging  

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AdvancedEditingService:  
    async def add_text_overlay(  
        self,  
        video_bytes: bytes,  
        text: str,  
        start_time: float = 0.0,  
        end_time: float = 0.0,  
        font_name: str = "Arial",  
        font_size: int = 32,  
        text_color: str = "white",  
        position: str = "BOTTOM"  
    ) -> bytes:  
        """Add text overlay or subtitle to video."""
        # Create temporary input file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  
        
        try:  
            # Create temporary output file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Define position mapping
            position_map = {  
                "TOP": "x=(w-text_w)/2:y=20",  
                "BOTTOM": "x=(w-text_w)/2:y=h-text_h-20",  
                "CENTER": "x=(w-text_w)/2:y=(h-text_h)/2",  
                "CUSTOM": "x=(w-text_w)/2:y=h-text_h-20"  # Default to bottom center
            }  
            
            position_value = position_map.get(position, position_map["BOTTOM"])  
            
            # Use FFmpeg to directly add text
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-vf', f"drawtext=text='{text}':fontcolor={text_color}:fontsize={font_size}:{position_value}:enable='between(t,{start_time},{end_time if end_time > 0 else 9999})'",  
                '-c:a', 'copy',  
                '-y',  
                output_path  
            ]  
            
            logger.info(f"Running FFmpeg command: {' '.join(cmd)}")  
            result = subprocess.run(cmd, capture_output=True, check=True)  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                return f.read()  
        except Exception as e:  
            logger.error(f"Error in add_text_overlay: {str(e)}")  
            if hasattr(e, 'stderr'):  
                logger.error(f"FFmpeg stderr: {e.stderr.decode() if e.stderr else 'None'}")  
            raise ValueError(f"Failed to add text overlay: {str(e)}")  
        finally:  
            # Clean up temporary files
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def create_picture_in_picture(  
        self,  
        main_video_bytes: bytes,  
        pip_video_bytes: bytes,  
        pip_position: str = "BOTTOM_RIGHT",  
        pip_size: float = 0.25,  
        start_time: float = 0.0,  
        end_time: float = 0.0  
    ) -> bytes:  
        """Create picture-in-picture effect, embedding one video into another video."""
        # Create temporary input files
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as main_temp:  
            main_temp.write(main_video_bytes)  
            main_path = main_temp.name  
            
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as pip_temp:  
            pip_temp.write(pip_video_bytes)  
            pip_path = pip_temp.name  
        
        try:  
            # Create temporary output file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Define position mapping
            position_map = {  
                "TOP_LEFT": "10:10",  
                "TOP_RIGHT": "main_w-overlay_w-10:10",  
                "BOTTOM_LEFT": "10:main_h-overlay_h-10",  
                "BOTTOM_RIGHT": "main_w-overlay_w-10:main_h-overlay_h-10",  
                "CENTER": "(main_w-overlay_w)/2:(main_h-overlay_h)/2"  
            }  
            
            position_value = position_map.get(pip_position, position_map["BOTTOM_RIGHT"])  
            
            # Use FFmpeg to create picture-in-picture effect
            filter_complex = f"[1:v]scale=iw*{pip_size}:-1[pip]; [0:v][pip]overlay={position_value}"  
            
            # Add time constraints
            if start_time > 0 or end_time > 0:  
                end_condition = f"{end_time}" if end_time > 0 else "999999"  
                filter_complex += f":enable='between(t,{start_time},{end_condition})'"  
            
            cmd = [  
                'ffmpeg',  
                '-i', main_path,  
                '-i', pip_path,  
                '-filter_complex', filter_complex,  
                '-map', '0:a',  
                '-c:a', 'copy',  
                '-y',  
                output_path  
            ]  
            
            logger.info(f"Running FFmpeg command: {' '.join(cmd)}")  
            result = subprocess.run(cmd, capture_output=True, check=True)  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                return f.read()  
        except Exception as e:  
            logger.error(f"Error in create_picture_in_picture: {str(e)}")  
            if hasattr(e, 'stderr'):  
                logger.error(f"FFmpeg stderr: {e.stderr.decode() if e.stderr else 'None'}")  
            raise ValueError(f"Failed to create picture-in-picture: {str(e)}")  
        finally:  
            # Clean up temporary files
            if os.path.exists(main_path):  
                os.unlink(main_path)  
            if os.path.exists(pip_path):  
                os.unlink(pip_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def reverse_video(  
        self,  
        video_bytes: bytes,  
        reverse_audio: bool = True  
    ) -> bytes:  
        """Create reversed version of video."""
        # Create temporary input file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  
        
        try:  
            # Create temporary output file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Use FFmpeg to reverse video
            if reverse_audio:  
                # Reverse video and audio
                cmd = [  
                    'ffmpeg',  
                    '-i', input_path,  
                    '-vf', 'reverse',  
                    '-af', 'areverse',  
                    '-y',  
                    output_path  
                ]  
            else:  
                # Only reverse video
                cmd = [  
                    'ffmpeg',  
                    '-i', input_path,  
                    '-vf', 'reverse',  
                    '-c:a', 'copy',  
                    '-y',  
                    output_path  
                ]  
            
            logger.info(f"Running FFmpeg command: {' '.join(cmd)}")  
            result = subprocess.run(cmd, capture_output=True, check=True)  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                return f.read()  
        except Exception as e:  
            logger.error(f"Error in reverse_video: {str(e)}")  
            if hasattr(e, 'stderr'):  
                logger.error(f"FFmpeg stderr: {e.stderr.decode() if e.stderr else 'None'}")  
            raise ValueError(f"Failed to reverse video: {str(e)}")  
        finally:  
            # Clean up temporary files
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def create_splitscreen(  
        self,  
        video_bytes_list: List[bytes],  
        layout: str = "HORIZONTAL_2",  
        border_width: int = 2,  
        border_color: str = "black"  
    ) -> bytes:  
        """Create split-screen composite effect for multiple videos."""
        # Validate input video count
        if len(video_bytes_list) < 2 or len(video_bytes_list) > 4:  
            raise ValueError("Split screen requires 2-4 videos")  
            
        # Validate layout configuration
        if layout == "QUAD" and len(video_bytes_list) != 4:  
            raise ValueError("QUAD layout requires exactly 4 videos")  
        
        # Create temporary input files
        input_paths = []  
        try:  
            for i, video_bytes in enumerate(video_bytes_list):  
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp:  
                    temp.write(video_bytes)  
                    input_paths.append(temp.name)  
            
            # Create temporary output file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as output_temp:  
                output_path = output_temp.name  
            
            # Build FFmpeg command
            inputs = []  
            for path in input_paths:  
                inputs.extend(['-i', path])  
            
            # Use pad filter to add borders instead of unsupported padding parameter
            if layout == "HORIZONTAL_2":  
                # Add border to each video, then stack horizontally
                filter_complex = (  
                    f"[0:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v0];"  
                    f"[1:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v1];"  
                    "[v0][v1]hstack=inputs=2"  
                )  
            elif layout == "VERTICAL_2":  
                # Add border to each video, then stack vertically
                filter_complex = (  
                    f"[0:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v0];"  
                    f"[1:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v1];"  
                    "[v0][v1]vstack=inputs=2"  
                )  
            elif layout == "QUAD":  
                # Add border to each video, then combine into 2x2 grid
                filter_complex = (  
                    f"[0:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v0];"  
                    f"[1:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v1];"  
                    f"[2:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v2];"  
                    f"[3:v]pad=iw+{border_width}*2:ih+{border_width}*2:{border_width}:{border_width}:color={border_color}[v3];"  
                    "[v0][v1]hstack=inputs=2[top];"  
                    "[v2][v3]hstack=inputs=2[bottom];"  
                    "[top][bottom]vstack=inputs=2"  
                )  
            
            # Build complete command
            cmd = [  
                'ffmpeg',  
                *inputs,  
                '-filter_complex', filter_complex,  
                '-an',  # No audio
                '-y',  
                output_path  
            ]  
            
            logger.info(f"Running FFmpeg command: {' '.join(cmd)}")  
            result = subprocess.run(cmd, capture_output=True, check=True)  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                return f.read()  
        except Exception as e:  
            logger.error(f"Error in create_splitscreen: {str(e)}")  
            if hasattr(e, 'stderr'):  
                logger.error(f"FFmpeg stderr: {e.stderr.decode() if e.stderr else 'None'}")  
            raise ValueError(f"Failed to create split screen: {str(e)}")  
        finally:  
            # Clean up temporary files
            for path in input_paths:  
                if os.path.exists(path):  
                    os.unlink(path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  