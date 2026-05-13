import io
import os
import tempfile
import subprocess
import uuid
from typing import List, Optional
import cv2
import numpy as np
from moviepy import VideoFileClip, concatenate_videoclips, vfx

class BasicVideoService:  
    async def convert_video(  
        self,  
        video_bytes: bytes,  
        target_format: str,  
        codec: str = "H264",  
        bitrate: int = 2000,  
        preserve_audio: bool = True  
    ) -> bytes:  
        """Convert video to specified format.

        Args:
            video_bytes (bytes): Input video byte stream.
            target_format (str): Target video format.
            codec (str): Video codec.
            bitrate (int): Bitrate in kbps.
            preserve_audio (bool): Whether to preserve audio.

        Returns:
            bytes: Converted video byte stream.

        Raises:
            ValueError: If video processing fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            output_suffix = f".{target_format.lower()}"  
            with tempfile.NamedTemporaryFile(delete=False, suffix=output_suffix) as output_temp:  
                output_path = output_temp.name  

            # Map codecs to ffmpeg codecs  
            codec_map = {  
                "H264": "libx264",  
                "H265": "libx265",  
                "VP9": "libvpx-vp9",  
                "MPEG4": "mpeg4"  
            }  
            ffmpeg_codec = codec_map.get(codec, "libx264")  

            # Build FFmpeg command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-c:v', ffmpeg_codec,  
                '-b:v', f'{bitrate}k'  
            ]  

            if preserve_audio:  
                cmd.extend(['-c:a', 'aac'])  
            else:  
                cmd.extend(['-an'])  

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
            raise ValueError(f"Video conversion failed: {e.stderr.decode()}")  
        except Exception as e:  
            raise ValueError(f"Error converting video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def resize_video(  
        self,  
        video_bytes: bytes,  
        width: int,  
        height: int,  
        preserve_aspect_ratio: bool = True,  
        resize_method: str = "SCALE"  
    ) -> bytes:  
        """Resize video dimensions.

        Args:
            video_bytes (bytes): Input video byte stream.
            width (int): Target width.
            height (int): Target height.
            preserve_aspect_ratio (bool): Whether to preserve aspect ratio.
            resize_method (str): Resize method.

        Returns:
            bytes: Resized video byte stream.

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

            # Build FFmpeg filter based on resize method  
            filter_complex = ""  
            if resize_method == "SCALE" and preserve_aspect_ratio:  
                filter_complex = f"scale={width}:{height}:force_original_aspect_ratio=decrease"  
            elif resize_method == "CROP" and preserve_aspect_ratio:  
                filter_complex = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"  
            elif resize_method == "LETTERBOX" and preserve_aspect_ratio:  
                filter_complex = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"  
            else:  # STRETCH or fallback  
                filter_complex = f"scale={width}:{height}"  

            # Build FFmpeg command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-vf', filter_complex,  
                '-c:a', 'copy',  # Copy audio stream  
                '-y',  # Overwrite output file if exists  
                output_path  
            ]  

            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Video resizing failed: {e.stderr.decode()}")  
        except Exception as e:  
            raise ValueError(f"Error resizing video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def trim_video(  
        self,  
        video_bytes: bytes,  
        start_time: float,  
        end_time: float,  
        preserve_audio: bool = True,  
        output_format: str = "MP4"  
    ) -> bytes:  
        """Trim video to specified time segment.

        Args:
            video_bytes (bytes): Input video byte stream.
            start_time (float): Start time in seconds.
            end_time (float): End time in seconds.
            preserve_audio (bool): Whether to preserve audio.
            output_format (str): Output video format.

        Returns:
            bytes: Trimmed video byte stream.

        Raises:
            ValueError: If video processing fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Create temporary output file  
            output_suffix = f".{output_format.lower()}"  
            with tempfile.NamedTemporaryFile(delete=False, suffix=output_suffix) as output_temp:  
                output_path = output_temp.name  

            # Build FFmpeg command  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-ss', str(start_time),  
                '-to', str(end_time),  
                '-c:v', 'copy'  # Copy video stream for faster processing  
            ]  

            if preserve_audio:  
                cmd.extend(['-c:a', 'copy'])  
            else:  
                cmd.extend(['-an'])  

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
            raise ValueError(f"Video trimming failed: {e.stderr.decode()}")  
        except Exception as e:  
            raise ValueError(f"Error trimming video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def merge_videos(
        self,
        video_bytes_list: List[bytes],
        transition_type: str = "NONE",
        transition_duration: float = 1.0,
        output_format: str = "MP4"
    ) -> bytes:

        input_paths = []
        output_path = None
        
        try:
            for i, data in enumerate(video_bytes_list):
                tf = tempfile.NamedTemporaryFile(delete=False, suffix=f"_{i}.mp4")
                tf.write(data)
                tf.close()
                input_paths.append(tf.name)


            out_suffix = f".{output_format.lower()}"
            out_tf = tempfile.NamedTemporaryFile(delete=False, suffix=out_suffix)
            output_path = out_tf.name
            out_tf.close()

            # 3) Load clips
            clips = [VideoFileClip(p) for p in input_paths]
            
            # 4) Apply transition effects
            if transition_type == "FADE" and len(clips) > 1:
                fxed = []
                for idx, clip in enumerate(clips):
                    # Use new class syntax to apply effects
                    if idx > 0:
                        # Create effect instance and apply
                        clip = vfx.FadeIn(transition_duration).apply(clip)
                    if idx < len(clips) - 1:
                        clip = vfx.FadeOut(transition_duration).apply(clip)
                    fxed.append(clip)
                # Connect clips with effects
                final = concatenate_videoclips(fxed, method="compose")
            
            elif transition_type == "CROSSFADE" and len(clips) > 1:
                # For crossfade, use new method
                final = concatenate_videoclips(
                    clips,
                    method="crossfade",
                    crossfade_duration=transition_duration
                )
            
            else:  # NONE or single video
                final = concatenate_videoclips(clips, method="compose")

            # 5) Write out
            final.write_videofile(
                output_path,
                codec="libx264",
                audio_codec="aac" if any(c.audio for c in clips) else None,
                fps=final.fps
            )
            for clip in clips:
                clip.close()
            final.close()

            # 6) Return bytes
            with open(output_path, "rb") as f:
                return f.read()

        except Exception as e:
            raise ValueError(f"Error merging videos: {str(e)}")
            
        finally:
            # 7) Clean up temporary files
            for path in input_paths:
                if path and os.path.exists(path):
                    try:
                        os.unlink(path)
                    except:
                        pass
            if output_path and os.path.exists(output_path):
                try:
                    os.unlink(output_path)
                except:
                    pass

    async def rotate_video(  
        self,  
        video_bytes: bytes,  
        rotation_angle: int = 90,  
        flip_horizontal: bool = False,  
        flip_vertical: bool = False  
    ) -> bytes:  
        """Rotate or flip video.

        Args:
            video_bytes (bytes): Input video byte stream.
            rotation_angle (int): Rotation angle (0, 90, 180, 270).
            flip_horizontal (bool): Whether to flip horizontally.
            flip_vertical (bool): Whether to flip vertically.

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

            # Determine rotation and flip transformations  
            transpose_map = {  
                0: None,  
                90: "1",  # 90 degrees clockwise  
                180: "2,2",  # 180 degrees  
                270: "2"  # 90 degrees counterclockwise  
            }  
            
            vf_parts = []  
            
            # Add rotation if needed  
            if rotation_angle in transpose_map and transpose_map[rotation_angle]:  
                vf_parts.append(f"transpose={transpose_map[rotation_angle]}")  
            
            # Add horizontal flip if requested  
            if flip_horizontal:  
                vf_parts.append("hflip")  
                
            # Add vertical flip if requested  
            if flip_vertical:  
                vf_parts.append("vflip")  
            
            # Build FFmpeg command  
            cmd = ['ffmpeg', '-i', input_path]  
            
            if vf_parts:  
                cmd.extend(['-vf', ','.join(vf_parts)])  
            
            # Copy audio stream  
            cmd.extend([  
                '-c:a', 'copy',  
                '-y',  # Overwrite output file if exists  
                output_path  
            ])  

            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Video rotation failed: {e.stderr.decode()}")  
        except Exception as e:  
            raise ValueError(f"Error rotating video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def change_framerate(  
        self,  
        video_bytes: bytes,  
        target_fps: float,  
        interpolation_method: str = "BLEND"  
    ) -> bytes:  
        """Change video frame rate.

        Args:
            video_bytes (bytes): Input video byte stream.
            target_fps (float): Target frame rate.
            interpolation_method (str): Frame interpolation method.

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

            # Simplified framerate conversion approach - more reliable  
            cmd = [  
                'ffmpeg',  
                '-i', input_path,  
                '-r', str(target_fps),  # Simplified approach just using -r  
                '-c:v', 'libx264',      # Explicitly specify video codec  
                '-preset', 'fast',      # Use fast preset for faster encoding  
                '-c:a', 'copy',         # Copy audio stream  
                '-y',                   # Overwrite output file if exists  
                output_path  
            ]  

            # Execute command  
            subprocess.run(cmd, check=True, capture_output=True)  

            # Read output file  
            with open(output_path, 'rb') as f:  
                return f.read()  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Framerate change failed: {e.stderr.decode() if e.stderr else str(e)}")  
        except Exception as e:  
            raise ValueError(f"Error changing framerate: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            if os.path.exists(output_path):  
                os.unlink(output_path)  

    async def split_video(  
        self,  
        video_bytes: bytes,  
        segment_duration: float,  
        overlap_duration: float = 0.0,  
        output_format: str = "MP4"  
    ) -> List[bytes]:  
        """Split video into multiple equal-length segments.

        Args:
            video_bytes (bytes): Input video byte stream.
            segment_duration (float): Duration of each segment (seconds).
            overlap_duration (float): Overlap time between segments (seconds).
            output_format (str): Output video format.

        Returns:
            List[bytes]: List of byte streams for split video segments.

        Raises:
            ValueError: If video processing fails.
        """
        # Create temporary input file  
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as input_temp:  
            input_temp.write(video_bytes)  
            input_path = input_temp.name  

        try:  
            # Get video duration using FFprobe  
            cmd = [  
                'ffprobe',   
                '-v', 'error',   
                '-show_entries', 'format=duration',   
                '-of', 'default=noprint_wrappers=1:nokey=1',   
                input_path  
            ]  
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)  
            duration = float(result.stdout.strip())  
            
            # Calculate segment start times with overlap  
            start_times = []  
            current_time = 0.0  
            
            while current_time < duration:  
                start_times.append(current_time)  
                current_time += segment_duration - overlap_duration  
                
            # Create a temporary directory to store segment files  
            temp_dir = tempfile.mkdtemp()  
            segment_paths = []  
            
            # Generate each segment
            for i, start_time in enumerate(start_times):
                segment_path = os.path.join(temp_dir, f"example1_split_seg{i+1}__{uuid.uuid4().hex[:4]}.{output_format.lower()}")
                segment_paths.append(segment_path)
                
                # Calculate end time for this segment  
                end_time = min(start_time + segment_duration, duration)  
                
                # Use FFmpeg to extract segment  
                cmd = [  
                    'ffmpeg',  
                    '-i', input_path,  
                    '-ss', str(start_time),  
                    '-to', str(end_time),  
                    '-c:v', 'copy',  # Copy video stream for faster processing  
                    '-c:a', 'copy',  # Copy audio stream  
                    '-y',  # Overwrite output file if exists  
                    segment_path  
                ]  
                
                subprocess.run(cmd, check=True, capture_output=True)  
            
            # Read segment files and return as list of bytes  
            segments_bytes = []  
            for path in segment_paths:  
                with open(path, 'rb') as f:  
                    segments_bytes.append(f.read())  
                    
            return segments_bytes  

        except subprocess.CalledProcessError as e:  
            raise ValueError(f"Video splitting failed: {e.stderr.decode() if hasattr(e, 'stderr') else str(e)}")  
        except Exception as e:  
            raise ValueError(f"Error splitting video: {str(e)}")  
        finally:  
            # Clean up temporary files  
            if os.path.exists(input_path):  
                os.unlink(input_path)  
            
            # Clean up segment files and temporary directory  
            if 'temp_dir' in locals() and os.path.exists(temp_dir):  
                for path in segment_paths:  
                    if os.path.exists(path):  
                        os.unlink(path)  
                os.rmdir(temp_dir)  