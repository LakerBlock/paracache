import os  
import tempfile  
import subprocess  
import json  
import cv2  
import numpy as np  
from typing import List, Dict, Any, Optional, Tuple  
import logging  
import io  
from PIL import Image  
import math  

# Set up logging  
logging.basicConfig(level=logging.INFO,   
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')  
logger = logging.getLogger(__name__)  

class AnalysisExtractionService:  
    async def extract_frames(  
        self,  
        video_bytes: bytes,  
        frame_rate: float = 1.0,  
        start_time: float = 0.0,  
        end_time: float = 0.0,  
        image_format: str = "JPG",  
        image_quality: int = 90  
    ) -> List[bytes]:  
        """Extract frames from video and generate image sequence.

        Args:
            video_bytes (bytes): Input video byte stream.
            frame_rate (float): Extraction frame rate (frames per second, 0 means extract key frames only).
            start_time (float): Start time (seconds).
            end_time (float): End time (seconds, 0 means end of video).
            image_format (str): Output image format (JPG, PNG, WEBP).
            image_quality (int): Output image quality (1-100).

        Returns:
            List[bytes]: List of frame image byte streams.

        Raises:
            ValueError: If frame extraction fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Get video duration if needed  
            if end_time <= 0:  
                video_info = self._get_video_info_internal(input_path)  
                end_time = float(video_info.get('duration', 0))  
                if end_time <= 0:  
                    raise ValueError("Could not determine video duration")  
            
            # Create temporary directory for frames  
            with tempfile.TemporaryDirectory() as output_dir:  
                # Build FFmpeg command for frame extraction  
                cmd = ['ffmpeg', '-i', input_path]  
                
                # Add time range if specified  
                if start_time > 0 or end_time > 0:  
                    cmd.extend(['-ss', str(start_time)])  
                    
                    if end_time > start_time:  
                        cmd.extend(['-to', str(end_time)])  
                
                # Determine extraction method  
                if frame_rate <= 0:  
                    # Extract keyframes only  
                    cmd.extend([  
                        '-vf', 'select=eq(pict_type\\,I)',  
                        '-vsync', 'vfr'  
                    ])  
                else:  
                    # Extract frames at specified frame rate  
                    cmd.extend([  
                        '-vf', f'fps={frame_rate}',  
                        '-vsync', '0'  
                    ])  
                
                # Add output format and path  
                output_pattern = os.path.join(output_dir, 'frame_%04d.' + image_format.lower())  
                cmd.append(output_pattern)  
                
                # Run FFmpeg command  
                logger.info(f"Executing frame extraction: {' '.join(cmd)}")  
                result = subprocess.run(cmd, capture_output=True)  
                
                if result.returncode != 0:  
                    logger.error(f"FFmpeg error: {result.stderr.decode()}")  
                    raise ValueError(f"Frame extraction failed: {result.stderr.decode()}")  
                
                # Read extracted frames  
                frames = []  
                frame_files = sorted([f for f in os.listdir(output_dir)   
                                     if f.startswith('frame_') and f.endswith(f'.{image_format.lower()}')])  
                
                # Process the frames based on format and quality  
                for frame_file in frame_files:  
                    frame_path = os.path.join(output_dir, frame_file)  
                    
                    # Open image and apply quality settings  
                    img = Image.open(frame_path)  
                    
                    # Save to byte buffer with appropriate format and quality  
                    img_buffer = io.BytesIO()  
                    if image_format == "JPG":  
                        img.save(img_buffer, format="JPEG", quality=image_quality)  
                    elif image_format == "PNG":  
                        compression = max(0, min(9, 9 - int(image_quality / 11.1)))  
                        img.save(img_buffer, format="PNG", compress_level=compression)  
                    elif image_format == "WEBP":  
                        img.save(img_buffer, format="WEBP", quality=image_quality)  
                    
                    img_buffer.seek(0)  
                    frames.append(img_buffer.read())  
                
                return frames  
                
        except Exception as e:  
            logger.error(f"Error extracting frames: {str(e)}")  
            raise ValueError(f"Failed to extract frames: {str(e)}")  
        finally:  
            # Clean up temporary file  
            if os.path.exists(input_path):  
                os.unlink(input_path)  

    async def create_thumbnail(  
        self,  
        video_bytes: bytes,  
        time_offset: float = 0.0,  
        width: int = 0,  
        height: int = 0,  
        image_format: str = "JPG"  
    ) -> bytes:  
        """Generate thumbnail from video.

        Args:
            video_bytes (bytes): Input video byte stream.
            time_offset (float): Time to capture thumbnail (seconds, negative values for percentage from end).
            width (int): Thumbnail width (pixels, 0 for auto).
            height (int): Thumbnail height (pixels, 0 for auto).
            image_format (str): Output image format (JPG, PNG, WEBP).

        Returns:
            bytes: Thumbnail byte stream.

        Raises:
            ValueError: If thumbnail generation fails.
        """
        # Create temporary input file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        # Create temporary output file
        output_path = None  
        try:  
            # Create temporary file for output
            with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{image_format.lower()}') as output_temp:  
                output_path = output_temp.name  

            # Get video duration (if need to handle negative time offset)
            actual_time_offset = time_offset  
            if time_offset < 0:  
                video_info = self._get_video_info_internal(input_path)  
                duration = float(video_info.get('duration', 0))  
                
                if duration <= 0:  
                    raise ValueError("Could not determine video duration")  
                
                # Convert negative offset to percentage from start
                # -1.0 means 100% (end of video), -0.5 means 50% from start
                percentage = min(1.0, abs(time_offset))  
                actual_time_offset = duration * percentage  
                logger.info(f"Converted negative offset {time_offset} to actual offset {actual_time_offset}s based on {duration}s duration")  
            
            # Build FFmpeg command to extract thumbnail
            cmd = [  
                'ffmpeg',  
                '-y',  # Add -y flag to overwrite output file
                '-ss', str(actual_time_offset),  # Seek before reading (faster)
                '-i', input_path,  
                '-frames:v', '1'  # Extract only one frame
            ]  
            
            # Add scaling if dimensions are specified
            if width > 0 or height > 0:  
                # Set unspecified dimension to -1 for auto scaling
                w = str(width) if width > 0 else '-1'  
                h = str(height) if height > 0 else '-1'  
                cmd.extend(['-vf', f'scale={w}:{h}'])  
            
            # Add format-specific parameters
            if image_format == "JPG":  
                cmd.extend(['-q:v', '2'])  # High quality JPEG
            elif image_format == "PNG":  
                cmd.extend(['-compression_level', '3'])  # PNG compression level
            
            # Add output path
            cmd.append(output_path)  
            
            logger.info(f"Executing thumbnail creation: {' '.join(cmd)}")  
            result = subprocess.run(cmd, capture_output=True, text=True)  
            
            if result.returncode != 0:  
                logger.error(f"FFmpeg error: {result.stderr}")  
                raise ValueError(f"Thumbnail extraction failed: {result.stderr}")  
            
            # Verify output file exists and is not empty
            if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:  
                logger.error(f"Output file is missing or empty: {output_path}")  
                raise ValueError("Generated thumbnail is empty or missing")  
            
            # Read output file
            with open(output_path, 'rb') as f:  
                thumbnail_data = f.read()  
                
            if not thumbnail_data:  
                raise ValueError("Read empty thumbnail data")  
                
            return thumbnail_data  
                
        except Exception as e:  
            logger.error(f"Error creating thumbnail: {str(e)}")  
            raise ValueError(f"Failed to create thumbnail: {str(e)}")  
        finally:  
            # Clean up temporary files
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if output_path and os.path.exists(output_path):  
                os.unlink(output_path)  

    async def get_video_info(  
        self,  
        video_bytes: bytes,  
        include_streams: bool = True,  
        include_chapters: bool = True  
    ) -> Dict[str, Any]:  
        """Extract comprehensive metadata and technical information from video.

        Args:
            video_bytes (bytes): Input video byte stream.
            include_streams (bool): Whether to include detailed stream information.
            include_chapters (bool): Whether to include chapter information (if available).

        Returns:
            Dict[str, Any]: Video information dictionary.

        Raises:
            ValueError: If information extraction fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Build entries to extract  
            entries = ['format']  
            if include_streams:  
                entries.append('stream')  
            if include_chapters:  
                entries.append('chapter')  
            
            entries_str = ','.join(entries)  
            
            # Use ffprobe to get detailed information  
            cmd = [  
                'ffprobe',  
                '-v', 'quiet',  
                '-print_format', 'json',  
                '-show_format',  
                '-show_streams' if include_streams else '',  
                '-show_chapters' if include_chapters else '',  
                input_path  
            ]  
            
            # Remove empty arguments  
            cmd = [arg for arg in cmd if arg]  
            
            # Execute ffprobe command  
            logger.info(f"Executing video info extraction: {' '.join(cmd)}")  
            result = subprocess.run(cmd, capture_output=True, text=True)  
            
            if result.returncode != 0:  
                logger.error(f"FFprobe error: {result.stderr}")  
                raise ValueError(f"Video info extraction failed: {result.stderr}")  
            
            # Parse JSON result  
            info = json.loads(result.stdout)  
            
            # Extract and organize important information  
            organized_info = {  
                'general': {},  
                'streams': [],  
                'chapters': []  
            }  
            
            # Process format information  
            if 'format' in info:  
                format_info = info['format']  
                organized_info['general'] = {  
                    'filename': format_info.get('filename', ''),  
                    'format_name': format_info.get('format_name', ''),  
                    'format_long_name': format_info.get('format_long_name', ''),  
                    'duration': float(format_info.get('duration', 0)),  
                    'size': int(format_info.get('size', 0)),  
                    'bit_rate': int(format_info.get('bit_rate', 0)),  
                    'tags': format_info.get('tags', {})  
                }  
            
            # Process stream information  
            if include_streams and 'streams' in info:  
                for stream in info['streams']:  
                    stream_info = {  
                        'index': stream.get('index', 0),  
                        'codec_name': stream.get('codec_name', ''),  
                        'codec_long_name': stream.get('codec_long_name', ''),  
                        'codec_type': stream.get('codec_type', ''),  
                        'tags': stream.get('tags', {})  
                    }  
                    
                    # Add type-specific information  
                    if stream.get('codec_type') == 'video':  
                        stream_info.update({  
                            'width': stream.get('width', 0),  
                            'height': stream.get('height', 0),  
                            'pix_fmt': stream.get('pix_fmt', ''),  
                            'frame_rate': self._calculate_frame_rate(stream),  
                            'avg_frame_rate': stream.get('avg_frame_rate', ''),  
                            'duration': float(stream.get('duration', 0)),  
                            'bit_rate': int(stream.get('bit_rate', 0) or 0),  
                            'nb_frames': int(stream.get('nb_frames', 0) or 0)  
                        })  
                    elif stream.get('codec_type') == 'audio':  
                        stream_info.update({  
                            'sample_rate': int(stream.get('sample_rate', 0) or 0),  
                            'channels': stream.get('channels', 0),  
                            'channel_layout': stream.get('channel_layout', ''),  
                            'duration': float(stream.get('duration', 0)),  
                            'bit_rate': int(stream.get('bit_rate', 0) or 0)  
                        })  
                    
                    organized_info['streams'].append(stream_info)  
            
            # Process chapter information  
            if include_chapters and 'chapters' in info:  
                for chapter in info['chapters']:  
                    chapter_info = {  
                        'id': chapter.get('id', 0),  
                        'time_base': chapter.get('time_base', ''),  
                        'start': chapter.get('start', 0),  
                        'start_time': float(chapter.get('start_time', 0)),  
                        'end': chapter.get('end', 0),  
                        'end_time': float(chapter.get('end_time', 0)),  
                        'tags': chapter.get('tags', {})  
                    }  
                    organized_info['chapters'].append(chapter_info)  
            
            return organized_info  
                
        except Exception as e:  
            logger.error(f"Error getting video info: {str(e)}")  
            raise ValueError(f"Failed to get video info: {str(e)}")  
        finally:  
            # Clean up temporary file  
            if os.path.exists(input_path):  
                os.unlink(input_path)  

    async def detect_scenes_basic(  
        self,  
        video_bytes: bytes,  
        threshold: float = 0.4,  
        min_scene_duration: float = 1.0  
    ) -> Dict[str, Any]:  
        """Basic scene change detection using simple threshold analysis.

        Args:
            video_bytes (bytes): Input video byte stream.
            threshold (float): Threshold for scene change detection (0.1-1.0).
            min_scene_duration (float): Minimum scene duration (seconds).

        Returns:
            Dict[str, Any]: Dictionary containing scene information.

        Raises:
            ValueError: If scene detection fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Get video info to compute fps  
            video_info = self._get_video_info_internal(input_path)  
            fps = float(video_info.get('fps', 0))  
            duration = float(video_info.get('duration', 0))  
            
            if fps <= 0 or duration <= 0:  
                raise ValueError("Could not determine video duration or frame rate")  
            
            # Open video with OpenCV  
            cap = cv2.VideoCapture(input_path)  
            if not cap.isOpened():  
                raise ValueError("Could not open video file")  
            
            scenes = []  
            prev_frame = None  
            frame_count = 0  
            last_scene_start = 0  
            last_scene_frame = 0  
            
            # Calculate minimum frames between scenes  
            min_frames_between_scenes = int(min_scene_duration * fps)  
            
            while True:  
                ret, frame = cap.read()  
                if not ret:  
                    break  
                
                # Convert to grayscale for better comparison  
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)  
                
                if prev_frame is not None:  
                    # Calculate difference between frames  
                    frame_diff = cv2.absdiff(gray, prev_frame)  
                    
                    # Calculate difference score (normalized)  
                    score = np.sum(frame_diff) / (255.0 * frame_diff.size)  
                    
                    # Detect scene change  
                    if score > threshold and (frame_count - last_scene_frame) >= min_frames_between_scenes:  
                        # Calculate time in seconds  
                        time_sec = frame_count / fps  
                        
                        # Add scene info  
                        scenes.append({  
                            'scene_id': len(scenes) + 1,  
                            'start_frame': last_scene_frame,  
                            'end_frame': frame_count - 1,  
                            'start_time': round(last_scene_start, 2),  
                            'end_time': round(time_sec, 2),  
                            'duration': round(time_sec - last_scene_start, 2),  
                            'change_score': round(score, 4)  
                        })  
                        
                        last_scene_start = time_sec  
                        last_scene_frame = frame_count  
                
                prev_frame = gray  
                frame_count += 1  
            
            # Add the final scene  
            if frame_count > 0 and (last_scene_frame < frame_count - 1):  
                scenes.append({  
                    'scene_id': len(scenes) + 1,  
                    'start_frame': last_scene_frame,  
                    'end_frame': frame_count - 1,  
                    'start_time': round(last_scene_start, 2),  
                    'end_time': round(duration, 2),  
                    'duration': round(duration - last_scene_start, 2),  
                    'change_score': 0.0  # No change at end  
                })  
            
            # Release resources  
            cap.release()  
            
            return {  
                'video_info': {  
                    'duration': duration,  
                    'fps': fps,  
                    'total_frames': frame_count  
                },  
                'detection_params': {  
                    'threshold': threshold,  
                    'min_scene_duration': min_scene_duration  
                },  
                'scenes': scenes,  
                'total_scenes': len(scenes)  
            }  
                
        except Exception as e:  
            logger.error(f"Error detecting scenes: {str(e)}")  
            raise ValueError(f"Failed to detect scenes: {str(e)}")  
        finally:  
            # Clean up temporary file  
            if os.path.exists(input_path):  
                os.unlink(input_path)  

    def _get_video_info_internal(self, video_path: str) -> Dict[str, Any]:  
        """Get basic video information (internal helper method)."""
        try:  
            # Use ffprobe to get basic video information  
            cmd = [  
                'ffprobe',  
                '-v', 'quiet',  
                '-print_format', 'json',  
                '-show_format',  
                '-show_streams',  
                video_path  
            ]  
            
            result = subprocess.run(cmd, capture_output=True, text=True)  
            
            if result.returncode != 0:  
                logger.error(f"FFprobe error: {result.stderr}")  
                return {}  
            
            info = json.loads(result.stdout)  
            
            # Extract relevant information  
            video_info = {  
                'duration': 0,  
                'width': 0,  
                'height': 0,  
                'fps': 0  
            }  
            
            # Get duration from format  
            if 'format' in info and 'duration' in info['format']:  
                video_info['duration'] = float(info['format']['duration'])  
            
            # Get video stream info  
            if 'streams' in info:  
                for stream in info['streams']:  
                    if stream.get('codec_type') == 'video':  
                        video_info['width'] = stream.get('width', 0)  
                        video_info['height'] = stream.get('height', 0)  
                        
                        # Calculate FPS  
                        video_info['fps'] = self._calculate_frame_rate(stream)  
                        break  
            
            return video_info  
            
        except Exception as e:  
            logger.error(f"Error in _get_video_info_internal: {str(e)}")  
            return {}  
    
    def _calculate_frame_rate(self, stream: Dict[str, Any]) -> float:  
        """Calculate frame rate (internal helper method)."""
        fps = 0  
        
        # Try to get from avg_frame_rate  
        if 'avg_frame_rate' in stream:  
            try:  
                # Handle fraction format like "30000/1001"  
                fps_str = stream['avg_frame_rate']  
                if '/' in fps_str:  
                    num, den = map(int, fps_str.split('/'))  
                    if den != 0:  
                        fps = num / den  
                else:  
                    fps = float(fps_str)  
            except (ValueError, ZeroDivisionError):  
                pass  
        
        # Fallback to r_frame_rate  
        if fps <= 0 and 'r_frame_rate' in stream:  
            try:  
                fps_str = stream['r_frame_rate']  
                if '/' in fps_str:  
                    num, den = map(int, fps_str.split('/'))  
                    if den != 0:  
                        fps = num / den  
                else:  
                    fps = float(fps_str)  
            except (ValueError, ZeroDivisionError):  
                pass  
        
        return fps  
    