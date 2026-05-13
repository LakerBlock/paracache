import os  
import tempfile  
import uuid  
import logging  
from pathlib import Path  
from typing import Optional  

import magic  
from fastapi import APIRouter, BackgroundTasks, Body, File, HTTPException, UploadFile  
from fastapi.responses import FileResponse

from services.enhancement_effects_service import EnhancementEffectsService  

# Initialize logger and MIME detector
logger = logging.getLogger("EnhancementEffects")
logging.basicConfig(level=logging.INFO)
mime_detector = magic.Magic(mime=True)

# MIME to video suffix mapping table
video_mime_ext_map = {  
    "video/mp4": ".mp4",  
    "video/x-msvideo": ".avi",  
    "video/quicktime": ".mov",  
    "video/webm": ".webm",  
    "video/x-matroska": ".mkv"  
}  

def get_video_media_type(format: str = "mp4") -> str:  
    """Determine video media type based on output format."""
    format_to_media = {  
        "mp4": "video/mp4",  
        "avi": "video/x-msvideo",  
        "mov": "video/quicktime",  
        "webm": "video/webm",  
        "mkv": "video/x-matroska"  
    }  
    return format_to_media.get(format.lower(), "video/mp4")  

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

def generate_filename(original_filename: str, operation: str, key_params: str, extension: str) -> str:
    """
    Generate business filename.

    Format: {originalStem}_{operation}_{keyParams}_{randomID}{extension}
    """
    original_stem = sanitize_filename_part(Path(original_filename).stem[:20] if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

# Create EnhancementEffects service instance
service = EnhancementEffectsService()

# Router prefix consistent with JSON
router = APIRouter(prefix="/api/v1/video", tags=["Enhancement Effects"])

@router.post("/enhance-video-colors")  
async def enhance_color(  
    fileInput: UploadFile = File(..., description="Input video file to enhance."),  
    brightness: Optional[float] = Body(0.0, ge=-1.0, le=1.0, description="Brightness adjustment (-1.0 to 1.0)"),  
    contrast: Optional[float] = Body(0.0, ge=-1.0, le=1.0, description="Contrast adjustment (-1.0 to 1.0)"),  
    saturation: Optional[float] = Body(0.0, ge=-1.0, le=1.0, description="Saturation adjustment (-1.0 to 1.0)"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Enhance video color and apply color correction interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        brightness (float): Brightness adjustment parameter.
        contrast (float): Contrast adjustment parameter.
        saturation (float): Saturation adjustment parameter.
        background_tasks (BackgroundTasks): Background tasks object for deleting temporary files.

    Returns:
        FileResponse: Processed video with business filename.
    """
    try:  
        # Read and detect input file MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[enhance_color] Input MIME: {in_mime}")  

        # Call service layer for color enhancement
        result = await service.enhance_color(contents, brightness, contrast, saturation)  

        # Detect output file MIME
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[enhance_color] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # Generate business filename
        key_params = f"b{brightness}_c{contrast}_s{saturation}"  
        final_filename = generate_filename(fileInput.filename, "enhance_video_colors", key_params, extension)  

        # Write to temporary file and register background deletion task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in enhance_color", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/apply-video-filter")  
async def apply_filter(  
    fileInput: UploadFile = File(..., description="Input video file to process."),  
    filterType: str = Body(..., description="Type of filter to apply", enum=["SEPIA", "GRAYSCALE", "BLUR", "SHARPEN", "NEGATIVE"]),  
    filterIntensity: Optional[float] = Body(1.0, ge=0.0, le=1.0, description="Intensity of filter effect (0.0-1.0)"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Apply visual filter effects to video interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        filterType (str): Filter type.
        filterIntensity (float): Filter effect intensity.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Processed video with business filename.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[apply_filter] Input MIME: {in_mime}")  

        result = await service.apply_filter(contents, filterType, filterIntensity)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[apply_filter] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        key_params = f"{filterType.lower()}_{filterIntensity}"  
        final_filename = generate_filename(fileInput.filename, "apply_video_filter", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in apply_filter", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/add-video-watermark")  
async def add_watermark(  
    fileInput: UploadFile = File(..., description="Input video file to watermark."),  
    watermarkType: str = Body(..., description="Type of watermark to add", enum=["IMAGE", "TEXT"]),  
    watermarkImage: Optional[UploadFile] = File(None, description="Image file to use as watermark (required if type is IMAGE)"),  
    watermarkText: Optional[str] = Body(None, description="Text to use as watermark (required if type is TEXT)"),  
    position: Optional[str] = Body("BOTTOM_RIGHT", description="Position of watermark", enum=["TOP_LEFT", "TOP_RIGHT", "BOTTOM_LEFT", "BOTTOM_RIGHT", "CENTER"]),  
    opacity: Optional[float] = Body(0.7, ge=0.0, le=1.0, description="Opacity of watermark (0.0-1.0)"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Add watermark (image or text) to video interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        watermarkType (str): Watermark type.
        watermarkImage (UploadFile, optional): Image watermark.
        watermarkText (str, optional): Text watermark.
        position (str): Watermark position.
        opacity (float): Watermark opacity.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Watermarked video with business filename.
    """
    try:  
        # Validate parameters based on watermarkType
        if watermarkType == "IMAGE" and watermarkImage is None:  
            raise HTTPException(status_code=400, detail="Watermark image is required when watermarkType is IMAGE")  
        if watermarkType == "TEXT" and watermarkText is None:  
            raise HTTPException(status_code=400, detail="Watermark text is required when watermarkType is TEXT")  

        video_content = await fileInput.read()  
        if not video_content:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(video_content)  
        logger.info(f"[add_watermark] Input MIME: {in_mime}")  

        watermark_image_content = None  
        if watermarkType == "IMAGE" and watermarkImage:  
            watermark_image_content = await watermarkImage.read()  

        result = await service.add_watermark(  
            video_content, watermarkType, watermark_image_content, watermarkText, position, opacity  
        )  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[add_watermark] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        key_params = watermarkType.lower()  
        final_filename = generate_filename(fileInput.filename, "add_video_watermark", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in add_watermark", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/adjust-video-speed")  
async def adjust_speed(  
    fileInput: UploadFile = File(..., description="Input video file to process."),  
    speedFactor: float = Body(..., ge=0.25, le=4.0, description="Speed multiplier (0.25 to 4.0, where 1.0 is original speed)"),  
    adjustAudioPitch: Optional[bool] = Body(True, description="Whether to adjust audio pitch with speed change"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Adjust video playback speed interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        speedFactor (float): Playback speed multiplier.
        adjustAudioPitch (bool): Whether to adjust audio pitch.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Adjusted video with business filename.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[adjust_speed] Input MIME: {in_mime}")  

        result = await service.adjust_speed(contents, speedFactor, adjustAudioPitch)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[adjust_speed] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        key_params = f"{speedFactor}x"  
        final_filename = generate_filename(fileInput.filename, "adjust_video_speed", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in adjust_speed", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/chromakey-basic")  
async def chromakey_basic(  
    fileInput: UploadFile = File(..., description="Input video file with green/blue screen."),  
    keyColor: Optional[str] = Body("#00FF00", description="Color to key out (hex code or color name)"),  
    similarity: Optional[float] = Body(0.4, ge=0.0, le=1.0, description="Color similarity threshold (0.0-1.0)"),  
    backgroundImage: Optional[UploadFile] = File(None, description="Optional background image to replace keyed color"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Apply basic chroma key (green screen/blue screen) effect to video interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        keyColor (str): Color to be keyed out.
        similarity (float): Color similarity threshold.
        backgroundImage (UploadFile, optional): Replacement background image.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Processed video with business filename.
    """
    try:  
        video_content = await fileInput.read()  
        if not video_content:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(video_content)  
        logger.info(f"[chromakey_basic] Input MIME: {in_mime}")  

        background_image_content = None  
        if backgroundImage:  
            background_image_content = await backgroundImage.read()  

        result = await service.apply_chromakey(video_content, keyColor, similarity, background_image_content)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[chromakey_basic] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        key_params = keyColor.replace("#", "") + f"_sim{similarity}"  
        final_filename = generate_filename(fileInput.filename, "chromakey_basic", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in chromakey_basic", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  