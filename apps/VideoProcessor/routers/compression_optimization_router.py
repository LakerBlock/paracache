from fastapi import APIRouter, UploadFile, File, Body, HTTPException, BackgroundTasks  
from fastapi.responses import FileResponse
from typing import Optional, List  
import tempfile  
import os  
import uuid  
from pathlib import Path  
import logging  
import magic  

from services.compression_optimization_service import CompressionOptimizationService  

# Initialize logging
logger = logging.getLogger("CompressionOptimization")
logging.basicConfig(level=logging.INFO)

# Initialize MIME detector
mime_detector = magic.Magic(mime=True)
# MIME to video suffix mapping table (can be extended as needed)
video_mime_ext_map = {  
    "video/mp4": ".mp4",  
    "video/webm": ".webm",  
    "video/x-matroska": ".mkv"  
}  

# Helper function: get media type based on format
def get_media_type(format: str) -> str:
    """Get media type based on format"""
    format_map = {  
        "MP4": "video/mp4",  
        "WEBM": "video/webm",  
        "MKV": "video/x-matroska"  
    }  
    return format_map.get(format.upper(), "application/octet-stream")  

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

# Helper function: generate business filename.
# Format: {originalStem}_{operation}_{keyParams}_{randomID}{extension}
def generate_filename(original_filename: str, operation: str, key_params: str, extension: str) -> str:
    """Generate business filename containing original filename stem, operation type, key parameters and random code"""
    original_stem = sanitize_filename_part(Path(original_filename).stem[:20] if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

# Initialize service
service = CompressionOptimizationService()

# Create router (prefix consistent with JSON definition)
router = APIRouter(prefix="/api/v1/video", tags=["Compression & Optimization"])

@router.post("/compress-video")  
async def compress_video(  
    fileInput: UploadFile = File(..., description="Input video file to compress."),  
    targetSize: int = Body(0, description="Target file size in MB (0 for auto)"),  
    compressionLevel: str = Body("MEDIUM", description="Compression quality level", enum=["LOW", "MEDIUM", "HIGH", "VERY_HIGH"]),  
    reduceResolution: bool = Body(True, description="Allow reducing resolution to achieve compression"),  
    outputFormat: str = Body("MP4", description="Format of compressed video", enum=["MP4", "WEBM", "MKV"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Compress video file interface.

    Based on uploaded video file and compression parameters, implement video compression through service layer,
    process includes: input file MIME detection, call service layer, output file MIME detection and dynamic suffix mapping,
    while generating business filename containing original filename, operation type, key parameters and random code, and using temporary file management.

    Args:
        fileInput (UploadFile): Video file before compression.
        targetSize (int): Target file size (MB), 0 means automatic.
        compressionLevel (str): Compression quality level.
        reduceResolution (bool): Whether to allow resolution reduction.
        outputFormat (str): Output video format.
        background_tasks (BackgroundTasks): Background tasks object for deleting temporary files after response.

    Returns:
        FileResponse: Return compressed video file response with correct MIME and business filename.
    """
    try:  
        # Parameter validation
        valid_compression_levels = ["LOW", "MEDIUM", "HIGH", "VERY_HIGH"]  
        if compressionLevel not in valid_compression_levels:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid compression level: {compressionLevel}. Must be one of {valid_compression_levels}")  
        valid_formats = ["MP4", "WEBM", "MKV"]  
        if outputFormat not in valid_formats:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid output format: {outputFormat}. Must be one of {valid_formats}")  

        # 1. Read and detect uploaded file MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[compress_video] Input MIME: {in_mime}")  

        # 2. Call service layer for video compression processing
        result = await service.compress_video(  
            video_bytes=contents,  
            target_size=targetSize,  
            compression_level=compressionLevel,  
            reduce_resolution=reduceResolution,  
            output_format=outputFormat  
        )  

        # 3. Perform MIME detection on output file byte stream and dynamically map suffix
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[compress_video] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), f".{outputFormat.lower()}")  

        # 4. Generate business filename
        key_params = f"{targetSize}_{compressionLevel}"  
        final_filename = generate_filename(fileInput.filename, "compress", key_params, extension)  

        # 5. Write to temporary file and use background task to delete file
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_file_path)  

        return FileResponse(  
            path=tmp_file_path,  
            media_type=get_media_type(outputFormat),  
            filename=final_filename  
        )  
    except HTTPException:  
        raise  
    except Exception as e:  
        logger.error("Error in compress_video", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/optimize-video-streaming")  
async def optimize_for_streaming(  
    fileInput: UploadFile = File(..., description="Input video file to optimize for streaming."),  
    targetPlatform: str = Body("WEB", description="Target streaming platform", enum=["WEB", "YOUTUBE", "FACEBOOK", "INSTAGRAM", "TWITTER"]),  
    qualityLevel: str = Body("HD", description="Quality level for streaming", enum=["SD", "HD", "FULL_HD", "ULTRA_HD"]),  
    enableFastStart: bool = Body(True, description="Optimize for fast playback start"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Optimize video for network streaming playback interface.

    Based on uploaded video and streaming parameters, optimize video through service layer,
    process includes: input/output MIME detection, dynamic suffix mapping, business filename generation and temporary file management,
    and return streaming optimized video file (default output MP4).

    Args:
        fileInput (UploadFile): Video file to be optimized.
        targetPlatform (str): Target streaming platform.
        qualityLevel (str): Quality level for streaming.
        enableFastStart (bool): Whether to enable fast playback optimization.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return optimized video file response.
    """
    try:  
        valid_platforms = ["WEB", "YOUTUBE", "FACEBOOK", "INSTAGRAM", "TWITTER"]  
        if targetPlatform not in valid_platforms:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid target platform: {targetPlatform}. Must be one of {valid_platforms}")  
        valid_quality_levels = ["SD", "HD", "FULL_HD", "ULTRA_HD"]  
        if qualityLevel not in valid_quality_levels:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid quality level: {qualityLevel}. Must be one of {valid_quality_levels}")  

        # 1. Read uploaded file and detect MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[optimize_for_streaming] Input MIME: {in_mime}")  

        # 2. Call service layer for streaming optimization processing
        result = await service.optimize_for_streaming(  
            video_bytes=contents,  
            target_platform=targetPlatform,  
            quality_level=qualityLevel,  
            enable_fast_start=enableFastStart  
        )  

        # 3. Output MIME detection and suffix mapping
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[optimize_for_streaming] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # 4. Generate business filename
        key_params = f"{targetPlatform}_{qualityLevel}"  
        final_filename = generate_filename(fileInput.filename, "streaming", key_params, extension)  

        # 5. Write to temporary file and add background deletion task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_file_path)  

        return FileResponse(  
            path=tmp_file_path,  
            media_type="video/mp4",  # Streaming optimization default output MP4
            filename=final_filename  
        )  
    except HTTPException:  
        raise  
    except Exception as e:  
        logger.error("Error in optimize_for_streaming", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/optimize-video-device")  
async def optimize_for_device(  
    fileInput: UploadFile = File(..., description="Input video file to optimize for device playback."),  
    targetDevice: str = Body(..., description="Target device category", enum=["MOBILE", "TABLET", "TV", "DESKTOP"]),  
    maxResolution: str = Body("1080p", description="Maximum resolution for optimized video", enum=["480p", "720p", "1080p", "2K", "4K"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Optimize video for playback on specific devices interface.

    Based on uploaded video and device parameters, perform device adaptation optimization through service layer,
    process includes: input/output MIME detection, dynamic suffix mapping, business filename generation and temporary file management,
    default output is MP4 format.

    Args:
        fileInput (UploadFile): Video file to be optimized.
        targetDevice (str): Target device category.
        maxResolution (str): Maximum resolution.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return device optimized video file response.
    """
    try:  
        valid_devices = ["MOBILE", "TABLET", "TV", "DESKTOP"]  
        if targetDevice not in valid_devices:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid target device: {targetDevice}. Must be one of {valid_devices}")  
        valid_resolutions = ["480p", "720p", "1080p", "2K", "4K"]  
        if maxResolution not in valid_resolutions:  
            raise HTTPException(status_code=400,  
                                detail=f"Invalid max resolution: {maxResolution}. Must be one of {valid_resolutions}")  

        # 1. Read uploaded file and detect MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[optimize_for_device] Input MIME: {in_mime}")  

        # 2. Call service layer for device optimization processing
        result = await service.optimize_for_device(  
            video_bytes=contents,  
            target_device=targetDevice,  
            max_resolution=maxResolution  
        )  

        # 3. Output MIME detection and suffix mapping
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[optimize_for_device] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # 4. Generate business filename
        key_params = f"{targetDevice}_{maxResolution}"  
        final_filename = generate_filename(fileInput.filename, "device", key_params, extension)  

        # 5. Write to temporary file and schedule background deletion task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_file_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_file_path)  

        return FileResponse(  
            path=tmp_file_path,  
            media_type="video/mp4",  # Device optimization default output MP4
            filename=final_filename  
        )  
    except HTTPException:  
        raise  
    except Exception as e:  
        logger.error("Error in optimize_for_device", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  