import io  
import os  
import tempfile  
import zipfile  
import uuid  
import logging  
from pathlib import Path  
from typing import List, Optional  

import magic  
from fastapi import (  
    APIRouter, BackgroundTasks, Body, File, HTTPException, UploadFile  
)  
from fastapi.responses import FileResponse  
from services.basic_video_service import BasicVideoService  

logger = logging.getLogger("BasicVideoTransforms")
logging.basicConfig(level=logging.INFO)
mime_detector = magic.Magic(mime=True)
mime_ext_map = {
    "video/mp4": ".mp4",
    "video/x-msvideo": ".avi",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
    "video/x-matroska": ".mkv",
    "video/x-flv": ".flv"
}

def get_media_type(format: str) -> str:
    """Get media type based on output format."""
    format_to_media = {
        "MP4": "video/mp4",
        "AVI": "video/x-msvideo",
        "MOV": "video/quicktime",
        "WEBM": "video/webm",
        "MKV": "video/x-matroska",
        "FLV": "video/x-flv"
    }
    return format_to_media.get(format.upper(), "video/mp4")

def sanitize_filename_part(text: str) -> str:
    """
    Sanitize filename part, keeping only letters, numbers and underscores

    Args:
        text (str): Original text

    Returns:
        str: Sanitized text containing only letters, numbers and underscores
    """
    import re
    sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', text)
    sanitized = re.sub(r'_+', '_', sanitized)
    sanitized = sanitized.strip('_')
    return sanitized if sanitized else "unknown"

def generate_filename(original_filename: str, operation: str, key_params: str, ext: str) -> str:
    """Generate business filename with original stem, operation type, key parameters and random ID."""
    original_stem = sanitize_filename_part(Path(original_filename).stem[:20] if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{ext}"

service = BasicVideoService()

router = APIRouter(prefix="/api/v1/video", tags=["Basic Video Transforms"])  

@router.post("/convert-video-files")  
async def convert_video_files(  
    fileInput: UploadFile = File(..., description="Input video file to be converted"),  
    targetFormat: str = Body(..., description="Target video format for conversion", enum=["MP4", "AVI", "MOV", "WEBM", "MKV", "FLV"]),  
    codec: Optional[str] = Body("H264", description="Video codec to use for encoding", enum=["H264", "H265", "VP9", "MPEG4"]),  
    bitrate: Optional[int] = Body(2000, description="Target bitrate in kbps"),  
    preserveAudio: Optional[bool] = Body(True, description="Whether to preserve audio in output video"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Convert video between different formats while preserving quality.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")  
        input_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[convert_video_files] Input MIME: {input_mime}")  
        
        result = await service.convert_video(contents, target_format=targetFormat, codec=codec, bitrate=bitrate, preserve_audio=preserveAudio)
        output_mime = mime_detector.from_buffer(result)  
        logger.info(f"[convert_video_files] Output MIME: {output_mime}")  
        extension = mime_ext_map.get(output_mime.lower(), f".{targetFormat.lower()}")  
        final_filename = generate_filename(fileInput.filename, "convert", targetFormat, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            media_type=get_media_type(targetFormat),  
            filename=final_filename  
        )  
    except Exception as e:  
        logger.error("Error in convert_video_files", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  


@router.post("/resize-video")  
async def resize_video(  
    fileInput: UploadFile = File(..., description="Input video file to resize"),  
    width: int = Body(..., gt=0, description="Target width in pixels"),  
    height: int = Body(..., gt=0, description="Target height in pixels"),  
    preserveAspectRatio: Optional[bool] = Body(True, description="Whether to maintain original aspect ratio"),  
    resizeMethod: Optional[str] = Body("SCALE", description="Method to use when resizing", enum=["SCALE", "CROP", "LETTERBOX", "STRETCH"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Resize video dimensions while optionally maintaining aspect ratio.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")  
        input_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[resize-video] Input MIME: {input_mime}")  

        result = await service.resize_video(contents, width, height, preserve_aspect_ratio=preserveAspectRatio, resize_method=resizeMethod)
        output_mime = mime_detector.from_buffer(result)  
        logger.info(f"[resize-video] Output MIME: {output_mime}")  
        extension = mime_ext_map.get(output_mime.lower(), os.path.splitext(fileInput.filename)[1] or ".dat")  
        final_filename = generate_filename(fileInput.filename, "resize", f"{width}x{height}", extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            filename=final_filename  
        )  
    except Exception as e:  
        logger.error("Error in resize-video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  


@router.post("/trim-video")  
async def trim_video(  
    fileInput: UploadFile = File(..., description="Input video file to trim"),  
    startTime: float = Body(..., ge=0, description="Start time in seconds"),  
    endTime: float = Body(..., gt=0, description="End time in seconds"),  
    preserveAudio: Optional[bool] = Body(True, description="Whether to preserve audio in trimmed segment"),  
    outputFormat: Optional[str] = Body("MP4", description="Format of output video", enum=["MP4", "AVI", "MOV", "WEBM", "MKV"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Cut out a segment of video between specified start and end times.
    """
    try:  
        if startTime >= endTime:  
            raise HTTPException(status_code=400, detail="End time must be greater than start time")  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")  
        input_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[trim-video] Input MIME: {input_mime}")  
        
        result = await service.trim_video(contents, start_time=startTime, end_time=endTime, preserve_audio=preserveAudio, output_format=outputFormat)
        output_mime = mime_detector.from_buffer(result)  
        logger.info(f"[trim-video] Output MIME: {output_mime}")  
        extension = mime_ext_map.get(output_mime.lower(), f".{outputFormat.lower()}")  
        final_filename = generate_filename(fileInput.filename, "trim", f"{startTime}-{endTime}", extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            media_type=get_media_type(outputFormat),  
            filename=final_filename  
        )  
    except Exception as e:  
        logger.error("Error in trim-video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  


@router.post("/merge-video")  
async def merge_video(  
    fileInputs: List[UploadFile] = File(..., description="Array of input video files to merge"),  
    transitionType: Optional[str] = Body("NONE", description="Type of transition between videos", enum=["NONE", "FADE", "CROSSFADE"]),  
    transitionDuration: Optional[float] = Body(1.0, ge=0, description="Duration of transition in seconds"),  
    outputFormat: Optional[str] = Body("MP4", description="Format of output video", enum=["MP4", "AVI", "MOV", "WEBM", "MKV"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Combine multiple video files into a single video.
    """
    try:  
        if len(fileInputs) < 2:  
            raise HTTPException(status_code=400, detail="At least two video files are required for merging")  
        contents = []  
        for file in fileInputs:  
            data = await file.read()  
            if not data:  
                raise HTTPException(status_code=400, detail="One of the uploaded files is empty")  
            contents.append(data)  
        base_filename = fileInputs[0].filename  
        result = await service.merge_videos(contents, transitionType, transitionDuration, outputFormat)  
        output_mime = mime_detector.from_buffer(result)  
        logger.info(f"[merge-video] Output MIME: {output_mime}")  
        extension = mime_ext_map.get(output_mime.lower(), f".{outputFormat.lower()}")  
        final_filename = generate_filename(base_filename, "merge", f"{len(fileInputs)}files", extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            media_type=get_media_type(outputFormat),  
            filename=final_filename  
        )  
    except Exception as e:  
        logger.error("Error in merge-video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  



@router.post("/rotate-video")  
async def rotate_video(  
    fileInput: UploadFile = File(..., description="Input video file to rotate or flip"),  
    rotationAngle: Optional[int] = Body(90, description="Rotation angle in degrees", enum=[0, 90, 180, 270]),  
    flipHorizontal: Optional[bool] = Body(False, description="Flip video horizontally"),  
    flipVertical: Optional[bool] = Body(False, description="Flip video vertically"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Rotate or flip the video.
    """
    try:  
        if rotationAngle not in [0, 90, 180, 270]:  
            raise HTTPException(status_code=400, detail="Rotation angle must be one of: 0, 90, 180, or 270 degrees")  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")  
        input_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[rotate-video] Input MIME: {input_mime}")  
        
        result = await service.rotate_video(contents, rotation_angle=rotationAngle, flip_horizontal=flipHorizontal, flip_vertical=flipVertical)
        output_mime = mime_detector.from_buffer(result)  
        logger.info(f"[rotate-video] Output MIME: {output_mime}")  
        extension = mime_ext_map.get(output_mime.lower(), os.path.splitext(fileInput.filename)[1] or ".dat")  
        key_params = f"{rotationAngle}_fh{flipHorizontal}_fv{flipVertical}"  
        final_filename = generate_filename(fileInput.filename, "rotate", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            filename=final_filename  
        )  
    except Exception as e:  
        logger.error("Error in rotate-video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  


@router.post("/framerate-video")  
async def framerate_video(  
    fileInput: UploadFile = File(..., description="Input video file to change frame rate"),  
    targetFps: float = Body(..., gt=0, description="Target frames per second (e.g., 24, 30, 60)"),  
    interpolationMethod: Optional[str] = Body("BLEND", description="Method to use for frame interpolation", enum=["DUPLICATE", "BLEND"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Convert video to different frame rate.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")  
        input_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[framerate-video] Input MIME: {input_mime}")  
        
        result = await service.change_framerate(contents, target_fps=targetFps, interpolation_method=interpolationMethod)
        output_mime = mime_detector.from_buffer(result)  
        logger.info(f"[framerate-video] Output MIME: {output_mime}")  
        extension = mime_ext_map.get(output_mime.lower(), os.path.splitext(fileInput.filename)[1] or ".dat")  
        final_filename = generate_filename(fileInput.filename, "framerate", f"{int(targetFps)}fps", extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            filename=final_filename  
        )  
    except Exception as e:  
        logger.error("Error in framerate-video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  


@router.post("/split-video")  
async def split_video(  
    fileInput: UploadFile = File(..., description="Input video file to split"),  
    segmentDuration: float = Body(..., gt=0, description="Duration of each segment in seconds"),  
    overlapDuration: Optional[float] = Body(0.0, ge=0, description="Overlap between segments in seconds"),  
    outputFormat: Optional[str] = Body("MP4", description="Format of output segments", enum=["MP4", "AVI", "MOV", "WEBM", "MKV"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """
    Split a video into multiple segments of equal duration.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")  
        input_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[split-video] Input MIME: {input_mime}")  
        
        result_files = await service.split_video(contents, segment_duration=segmentDuration, overlap_duration=overlapDuration, output_format=outputFormat)
        base_filename = fileInput.filename  
        zip_buffer = io.BytesIO()  
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:  
            for i, segment_data in enumerate(result_files):  
                seg_mime = mime_detector.from_buffer(segment_data)  
                seg_ext = mime_ext_map.get(seg_mime.lower(), f".{outputFormat.lower()}")  
                seg_filename = generate_filename(base_filename, f"split_seg{i+1}", "", seg_ext)  
                zip_file.writestr(seg_filename, segment_data)  
        zip_buffer.seek(0)  
        final_zip_filename = generate_filename(base_filename, "split", f"{len(result_files)}seg", ".zip")  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:  
            tmp_file.write(zip_buffer.getvalue())  
            tmp_file_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_file_path)  
        return FileResponse(  
            tmp_file_path,  
            media_type="application/zip",  
            filename=final_zip_filename  
        )  
    except Exception as e:  
        logger.error("Error in split-video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  