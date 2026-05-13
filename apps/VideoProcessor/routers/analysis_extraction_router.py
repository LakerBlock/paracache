from fastapi import APIRouter, UploadFile, File, Body, HTTPException, BackgroundTasks  
from fastapi.responses import FileResponse
from typing import List  
import tempfile  
import os  
import json  
from io import BytesIO  
import zipfile  
import uuid  
from pathlib import Path  

from services.analysis_extraction_service import AnalysisExtractionService  

import logging  
import magic  

# Initialize logging
logger = logging.getLogger("AnalysisExtraction")
logging.basicConfig(level=logging.INFO)

# Initialize MIME detector
mime_detector = magic.Magic(mime=True)

# Helper mapping table: image format mapping to MIME and suffix
def get_image_media_type(fmt: str) -> str:
    """Get media type based on image format"""
    format_map = {  
        "JPG": "image/jpeg",  
        "PNG": "image/png",  
        "WEBP": "image/webp"  
    }  
    return format_map.get(fmt.upper(), "application/octet-stream")  

image_mime_ext_map = {  
    "image/jpeg": ".jpg",  
    "image/png": ".png",  
    "image/webp": ".webp"  
}  

# Clean filename part function
def sanitize_filename_part(text: str) -> str:
    """
    Clean filename part, keeping only letters, numbers and underscores

    Args:
        text (str): Original text

    Returns:
        str: Cleaned text containing only letters, numbers and underscores
    """
    import re
    # Keep only letters, numbers and underscores, replace other characters with underscores
    sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', text)
    # Remove consecutive underscores
    sanitized = re.sub(r'_+', '_', sanitized)
    # Remove leading and trailing underscores
    sanitized = sanitized.strip('_')
    return sanitized if sanitized else "unknown"

# Helper function: generate traceable business filename
# Format: {originalStem}_{operation}_{keyParams}_{randomID}{extension}
def generate_filename(original_filename: str, operation: str, key_params: str, extension: str) -> str:
    """Generate traceable business filename"""
    original_stem = sanitize_filename_part(Path(original_filename).stem[:20] if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

# Initialize service layer
service = AnalysisExtractionService()

# Create router (interface prefix consistent with JSON definition)
router = APIRouter(prefix="/api/v1/video", tags=["Analysis & Extraction"])

@router.post("/extract-video-frames")  
async def extract_video_frames(  
    fileInput: UploadFile = File(..., description="Input video file to extract frames from."),  
    frameRate: float = Body(1.0, description="Rate of frame extraction (frames per second, 0 for keyframes only)"),  
    startTime: float = Body(0.0, description="Start time in seconds."),  
    endTime: float = Body(0.0, description="End time in seconds (0 for end of video)."),  
    imageFormat: str = Body("JPG", description="Output image format", enum=["JPG", "PNG", "WEBP"]),  
    imageQuality: int = Body(90, description="Quality of output images (1-100)."),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Extract frames from video and generate image sequence interface.

    Based on uploaded video and parameters, extract frames (image sequence) through service layer,
    process includes:
      1. Input file MIME detection;
      2. Call service layer to extract frames, return image byte stream list;
      3. Package image sequence into ZIP file;
      4. Perform MIME detection and dynamic suffix mapping on output ZIP file;
      5. Generate business filename containing original filename, operation identifier, key parameters and random code;
      6. Use temporary file and background task management, automatically delete temporary file after response.

    Args:
        fileInput (UploadFile): Input video file.
        frameRate (float): Frame rate (fps, 0 means extract key frames only).
        startTime (float): Start time (seconds).
        endTime (float): End time (seconds, 0 means end of video).
        imageFormat (str): Output image format.
        imageQuality (int): Output image quality (1-100).
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return ZIP file response containing extracted frames.
    """
    try:  
        # Parameter validation
        if frameRate < 0:  
            raise HTTPException(status_code=400, detail="Frame rate must be non-negative")  
        if startTime < 0:  
            raise HTTPException(status_code=400, detail="Start time must be non-negative")  
        if endTime < 0 and endTime != 0:  
            raise HTTPException(status_code=400, detail="End time must be non-negative or 0")  
        if not 1 <= imageQuality <= 100:  
            raise HTTPException(status_code=400, detail="Image quality must be between 1 and 100")  
        valid_formats = ["JPG", "PNG", "WEBP"]  
        if imageFormat not in valid_formats:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid image format: {imageFormat}. Must be one of {valid_formats}")  
        
        # 1. Read uploaded file and detect MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[extract_video_frames] Input MIME: {in_mime}")  
        
        # 2. Call service layer to extract frames
        frames: List[bytes] = await service.extract_frames(  
            video_bytes=contents,  
            frame_rate=frameRate,  
            start_time=startTime,  
            end_time=endTime,  
            image_format=imageFormat,  
            image_quality=imageQuality  
        )  
        
        # If no frames were extracted, return error
        if len(frames) == 0:
            raise HTTPException(
                status_code=400,
                detail="No frames could be extracted from the video"
            )
        
        # 3. Write frame images to ZIP file
        zip_buffer = BytesIO()  
        with zipfile.ZipFile(zip_buffer, 'w') as zip_file:  
            original_stem = Path(fileInput.filename).stem or "unknown"  
            for idx, frame_data in enumerate(frames, start=1):  
                frame_filename = f"{original_stem}_frame_{idx:04d}.{imageFormat.lower()}"  
                zip_file.writestr(frame_filename, frame_data)  
        
        # 4. Write to temporary ZIP file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:  
            tmp_file.write(zip_buffer.getvalue())  
            tmp_file_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_file_path)  
        
        # 5. Generate business filename
        key_params = f"{frameRate}_{startTime}_{endTime}_{imageQuality}"  
        final_filename = generate_filename(fileInput.filename, "extract-video-frames", key_params, ".zip")  
        
        return FileResponse(  
            path=tmp_file_path,  
            media_type="application/zip",  
            filename=final_filename  
        )  
        
    except HTTPException:  
        raise  
    except Exception as e:  
        logger.error("Error in extract_video_frames", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/create-video-thumbnail")  
async def create_video_thumbnail(  
    fileInput: UploadFile = File(..., description="Input video file to create thumbnail from."),  
    timeOffset: float = Body(0.0, description="Time in seconds to capture thumbnail (negative values for percentage from end)"),  
    width: int = Body(0, description="Width of thumbnail in pixels (0 for auto)"),  
    height: int = Body(0, description="Height of thumbnail in pixels (0 for auto)"),  
    imageFormat: str = Body("JPG", description="Output image format", enum=["JPG", "PNG", "WEBP"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Generate thumbnail from video interface.

    Based on uploaded video and parameters, generate thumbnail through service layer,
    process includes:
      1. Input file MIME detection;
      2. Call service layer to generate thumbnail;
      3. Perform MIME detection and dynamic suffix mapping on output thumbnail;
      4. Generate business filename containing original filename, operation identifier, key parameters and random code;
      5. Use temporary file and background task management to automatically delete temporary file after response.

    Args:
        fileInput (UploadFile): Input video file.
        timeOffset (float): Thumbnail capture time (seconds, negative values for percentage from video end).
        width (int): Thumbnail width (0 for auto).
        height (int): Thumbnail height (0 for auto).
        imageFormat (str): Output image format.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return generated thumbnail response.
    """
    try:  
        # Parameter validation
        if width < 0:  
            raise HTTPException(status_code=400, detail="Width must be non-negative")  
        if height < 0:  
            raise HTTPException(status_code=400, detail="Height must be non-negative")  
        valid_formats = ["JPG", "PNG", "WEBP"]  
        if imageFormat not in valid_formats:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid image format: {imageFormat}. Must be one of {valid_formats}")  
        
        # 1. Read file and detect MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[create_video_thumbnail] Input MIME: {in_mime}")  
        
        # 2. Call service layer to generate thumbnail
        thumbnail = await service.create_thumbnail(  
            video_bytes=contents,  
            time_offset=timeOffset,  
            width=width,  
            height=height,  
            image_format=imageFormat  
        )  
        if not thumbnail:  
            raise HTTPException(status_code=400, detail="Thumbnail generation failed")
        
        # 3. Detect output file MIME and map suffix
        out_mime = mime_detector.from_buffer(thumbnail)  
        logger.info(f"[create_video_thumbnail] Output MIME: {out_mime}")  
        ext = image_mime_ext_map.get(out_mime.lower(), f".{imageFormat.lower()}")  
        
        # 4. Generate business filename
        key_params = f"{timeOffset}_{width}_{height}"  
        final_filename = generate_filename(fileInput.filename, "create-video-thumbnail", key_params, ext)  
        
        # 5. Write to temporary file and add background deletion task
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp_file:  
            tmp_file.write(thumbnail)  
            tmp_file_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_file_path)  
        
        return FileResponse(  
            path=tmp_file_path,  
            media_type=get_image_media_type(imageFormat),  
            filename=final_filename  
        )  
        
    except HTTPException:  
        raise  
    except Exception as e:  
        logger.error("Error in create_video_thumbnail", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/extract-video-info")
async def extract_video_info(
    fileInput: UploadFile = File(..., description="Input video file to analyze."),
    includeStreams: bool = Body(True, description="Include detailed stream information"),
    includeChapters: bool = Body(True, description="Include chapter information if available"),
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> FileResponse:
    """
    Extract comprehensive video metadata and technical information interface.

    Based on uploaded video, extract video information through service layer,
    including input file MIME detection, call service layer and return text file.

    Args:
        fileInput (UploadFile): Input video file.
        includeStreams (bool): Whether to include detailed stream information.
        includeChapters (bool): Whether to include chapter information.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return text file with video information.
    """
    try:
        # Read file and detect MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[extract_video_info] Input MIME: {in_mime}")

        # Call service layer
        info: dict = await service.get_video_info(
            video_bytes=contents,
            include_streams=includeStreams,
            include_chapters=includeChapters
        )

        # Convert information to formatted text content
        import json
        info_text = json.dumps(info, indent=2, ensure_ascii=False)
        info_bytes = info_text.encode('utf-8')

        # Generate business filename
        key_params = f"streams_{includeStreams}_chapters_{includeChapters}"
        final_filename = generate_filename(fileInput.filename, "extract_info", key_params, ".txt")

        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp_file:
            tmp_file.write(info_bytes)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)

        return FileResponse(
            path=tmp_path,
            filename=final_filename,
            media_type="text/plain"
        )

    except Exception as e:
        logger.error("Error in extract_video_info", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/detect-video-scenes-basic")
async def detect_video_scenes_basic(
    fileInput: UploadFile = File(..., description="Input video file to analyze."),
    threshold: float = Body(0.4, description="Threshold for scene change detection (0.1-1.0)"),
    minSceneDuration: float = Body(1.0, description="Minimum scene duration in seconds"),
    background_tasks: BackgroundTasks = BackgroundTasks()
) -> FileResponse:
    """
    Basic scene change detection interface using simple threshold analysis.

    Based on uploaded video and detection parameters, perform scene change detection through service layer,
    including input file MIME detection, call service layer and return detection result text file.

    Args:
        fileInput (UploadFile): Input video file.
        threshold (float): Scene change detection threshold.
        minSceneDuration (float): Minimum scene duration (seconds).
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return text file with scene detection results.
    """
    try:
        # Parameter validation
        if not 0.1 <= threshold <= 1.0:
            raise HTTPException(status_code=400,
                                detail=f"Threshold must be between 0.1 and 1.0, got {threshold}")
        if minSceneDuration < 0:
            raise HTTPException(status_code=400,
                                detail=f"Minimum scene duration must be non-negative, got {minSceneDuration}")

        # Read uploaded file and detect MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[detect_video_scenes_basic] Input MIME: {in_mime}")

        # Call service layer for scene detection
        scenes: dict = await service.detect_scenes_basic(
            video_bytes=contents,
            threshold=threshold,
            min_scene_duration=minSceneDuration
        )

        # Convert scene detection results to formatted text content
        import json
        scenes_text = json.dumps(scenes, indent=2, ensure_ascii=False)
        scenes_bytes = scenes_text.encode('utf-8')

        # Generate business filename
        key_params = f"threshold_{threshold}_mindur_{minSceneDuration}"
        final_filename = generate_filename(fileInput.filename, "detect_scenes", key_params, ".txt")

        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp_file:
            tmp_file.write(scenes_bytes)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)

        return FileResponse(
            path=tmp_path,
            filename=final_filename,
            media_type="text/plain"
        )
        
    except HTTPException:  
        raise  
    except Exception as e:  
        logger.error("Error in detect_video_scenes_basic", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  