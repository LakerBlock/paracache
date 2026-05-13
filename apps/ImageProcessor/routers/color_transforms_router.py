import asyncio  
import os  
from pathlib import Path  
import tempfile  
from typing import Optional  

from fastapi import (  
    APIRouter,  
    UploadFile,  
    File,  
    Body,  
    HTTPException,  
    BackgroundTasks  
)  
from fastapi.responses import FileResponse  
import magic  
import uuid  
import logging  

from services.color_transforms_service import ColorTransformService

router = APIRouter()

service = ColorTransformService()

logger = logging.getLogger("color_transforms")
logging.basicConfig(level=logging.INFO)
mime_detector = magic.Magic(mime=True)

def get_file_suffix(content_type: str) -> str:
    """
    Return file extension based on MIME type.

    Args:
        content_type (str): File MIME type.

    Returns:
        str: Corresponding file extension. Defaults to .png if no match.
    """
    mime_map = {  
        'image/jpeg': '.jpg',  
        'image/png': '.png',  
        'image/gif': '.gif'  
    }  
    return mime_map.get(content_type.lower(), '.png')  

def get_file_extension_from_mime(mime_type: str) -> str:
    """
    Get file extension based on MIME type.

    Args:
        mime_type (str): File MIME type.

    Returns:
        str: Corresponding file extension. Returns .bin if no match.
    """
    mime_to_extension = {  
        'image/jpeg': '.jpg',  
        'image/png': '.png',  
        'image/gif': '.gif',  
        'image/webp': '.webp',  
        'image/tiff': '.tiff',  
        'image/bmp': '.bmp',  
        'application/pdf': '.pdf',  
        'image/svg+xml': '.svg'  
    }  
    return mime_to_extension.get(mime_type.lower(), '.bin')  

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

def generate_business_filename(original_filename: str, operation: str, key_params: str, extension: str) -> str:
    """
    Generate business meaningful filename with format:
    {originalStem}_{operation}_{keyParams}_{randomID}{extension}

    Args:
        original_filename (str): Original filename.
        operation (str): Operation type.
        key_params (str): Key parameters.
        extension (str): File extension.

    Returns:
        str: Generated business filename.
    """
    original_stem = sanitize_filename_part(Path(original_filename).stem or "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

@router.post("/adjust-brightness")  
async def adjust_brightness(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    brightnessLevel: float = Body(  
        1,  
        description="Brightness scaling factor",  
        ge=0,  
        le=2  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Adjust image brightness interface.

    This interface reads uploaded images and calls backend service to adjust brightness.
    Implementation points:
      1. Read input file and use magic to detect MIME;
      2. Call service layer to perform brightness adjustment;
      3. Perform MIME detection on output byte stream again, dynamically map suffix based on detection result;
      4. Generate business filename containing original filename, operation type and parameters;
      5. Use temporary file to store result and delete through BackgroundTasks;
      6. Return FileResponse with processed image.

    Args:
        fileInput (UploadFile): Uploaded image file.
        brightnessLevel (float): Brightness scaling factor.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Brightness adjusted image file response.
    """
    try:  
        # Read input file and detect input MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[adjust_brightness] Input MIME: {in_mime}")

        # Call service layer to handle brightness adjustment
        result = await service.adjust_brightness(contents, brightness_level=brightnessLevel)

        # Detect MIME on processed result
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[adjust_brightness] Output MIME: {out_mime}")
        extension = get_file_extension_from_mime(out_mime)

        # Generate business filename
        key_params = f"{brightnessLevel}"
        final_filename = generate_business_filename(fileInput.filename, "brightness", key_params, extension)

        # Save processing result to temporary file and register background task for deletion
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        # Return processed file response with explicit Content-Disposition header if needed
        headers = {"Content-Disposition": f'attachment; filename="{final_filename}"'}
        return FileResponse(
            path=tmp_path,
            filename=final_filename,
            media_type=out_mime or fileInput.content_type,
            headers=headers
        )
    except Exception as e:  
        logger.error("Error in adjust_brightness", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/enhance-contrast")  
async def adjust_contrast(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    contrastLevel: float = Body(1, description="Contrast modification factor", ge=0, le=2),
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Enhance image contrast interface.

    This interface reads uploaded image, uses magic to detect input file real MIME,
    and calls service layer for contrast adjustment. Then detects processed result MIME again,
    dynamically maps suffix, and generates business filename. Finally uses temporary file to store result,
    and automatically cleans temporary file through BackgroundTasks.

    Args:
        fileInput (UploadFile): Uploaded image file.
        contrastLevel (float): Contrast modification factor.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Contrast adjusted image file response.
    """
    try:  
        # Read input file
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        original_filename = fileInput.filename
        filename_stem = Path(original_filename).stem

        # Use magic to detect input file MIME
        detected_mime = mime_detector.from_buffer(contents)
        logger.info(f"[enhance-contrast] Detected input MIME: {detected_mime}")

        # Get extension based on detected MIME
        detected_extension = get_file_extension_from_mime(detected_mime)

        # Call service to handle contrast enhancement
        result = await service.adjust_contrast(contents, contrast_level=contrastLevel)

        # Detect processed result MIME again
        result_mime = mime_detector.from_buffer(result)
        logger.info(f"[enhance-contrast] Detected result MIME: {result_mime}")
        result_extension = get_file_extension_from_mime(result_mime)

        # Generate business filename
        key_params = f"{contrastLevel}"
        final_filename = generate_business_filename(original_filename, "contrast", key_params, result_extension)

        # Save result to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=result_extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        # Register background task to delete temporary file
        background_tasks.add_task(os.remove, tmp_file_path)

        headers = {"Content-Disposition": f'attachment; filename="{final_filename}"'}

        # Return file response
        return FileResponse(
            path=tmp_file_path,
            filename=final_filename,
            media_type=result_mime,
            headers=headers
        )

    except Exception as e:  
        logger.error("Error in enhance-contrast", exc_info=True)  
        import traceback  
        error_details = traceback.format_exc()
        logger.error(f"Error details: {error_details}")
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/adjust-saturation")  
async def adjust_saturation(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    saturationLevel: float = Body(  
        1,  
        description="Saturation intensity adjustment",  
        ge=0,  
        le=2  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Adjust image saturation interface.

    This interface reads uploaded image and calls service layer for saturation adjustment,
    performs MIME detection on both input and output, dynamically maps suffix based on output MIME,
    generates business filename and saves to temporary file, finally returns FileResponse.

    Args:
        fileInput (UploadFile): Uploaded image file.
        saturationLevel (float): Saturation adjustment factor.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Saturation adjusted image file response.
    """
    try:  
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[adjust_saturation] Input MIME: {in_mime}")

        result = await service.adjust_saturation(contents, saturationLevel)

        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[adjust_saturation] Output MIME: {out_mime}")
        extension = get_file_extension_from_mime(out_mime)

        key_params = f"{saturationLevel}"
        final_filename = generate_business_filename(fileInput.filename, "saturation", key_params, extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        return FileResponse(
            path=tmp_path,
            filename=final_filename,
            media_type=out_mime or fileInput.content_type
        )

    except Exception as e:  
        logger.error("Error in adjust_saturation", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/rotate-hue")  
async def rotate_hue(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    hueAngle: float = Body(  
        ...,  
        description="Color hue rotation angle",  
        ge=0,  
        le=360  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Precise hue rotation interface.

    This interface reads uploaded image and calls service layer to perform hue rotation on image.
    Uses magic bidirectionally to detect MIME, dynamically maps extension, generates business filename,
    and uses temporary file to return result, background task deletes temporary file.

    Args:
        fileInput (UploadFile): Uploaded image file.
        hueAngle (float): Hue rotation angle.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Hue rotated image file response.
    """
    try:  
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[rotate_hue] Input MIME: {in_mime}")

        result = await service.rotate_hue(contents, hue_angle=hueAngle)

        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[rotate_hue] Output MIME: {out_mime}")
        extension = get_file_extension_from_mime(out_mime)

        key_params = f"{hueAngle}"
        final_filename = generate_business_filename(fileInput.filename, "rotate_hue", key_params, extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        return FileResponse(
            path=tmp_path,
            filename=final_filename,
            media_type=out_mime or fileInput.content_type
        )

    except Exception as e:  
        logger.error("Error in rotate_hue", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/adjust-temperature")  
async def adjust_temperature(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    temperatureLevel: float = Body(  
        0,  
        description="Thermal color balance shift",  
        ge=-1,  
        le=1  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Adjust image temperature interface.

    This interface reads image, calls service layer for temperature adjustment,
    uses magic bidirectionally to detect MIME, maps suffix, generates business filename,
    and uses temporary file to store and return result, background task deletes the file.

    Args:
        fileInput (UploadFile): Uploaded image file.
        temperatureLevel (float): Temperature adjustment factor.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Temperature adjusted image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[adjust_temperature] Input MIME: {in_mime}")  

        result = await service.adjust_temperature(contents, temperatureLevel)  

        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[adjust_temperature] Output MIME: {out_mime}")  
        extension = get_file_extension_from_mime(out_mime)  

        key_params = f"{temperatureLevel}"  
        final_filename = generate_business_filename(fileInput.filename, "temperature", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=out_mime or fileInput.content_type  
        )  
    except Exception as e:  
        logger.error("Error in adjust_temperature", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/invert-colors")  
async def invert_colors(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    channelMode: Optional[str] = Body(  
        "RGB",  
        description="Color channel inversion strategy",  
        enum=["RGB", "GRAYSCALE", "INDIVIDUAL_CHANNELS"]  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Color inversion interface.

    This interface reads uploaded image, calls service layer for color inversion,
    uses bidirectional MIME detection, dynamic suffix mapping and business filename generation,
    and uses temporary file and background task management to return result.

    Args:
        fileInput (UploadFile): Uploaded image file.
        channelMode (str): Color inversion strategy.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Color inverted image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[invert_colors] Input MIME: {in_mime}")  

        result = await service.invert_colors(contents, channelMode)  

        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[invert_colors] Output MIME: {out_mime}")  
        extension = get_file_extension_from_mime(out_mime)  

        key_params = f"{channelMode}"  
        final_filename = generate_business_filename(fileInput.filename, "invert", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=out_mime or fileInput.content_type  
        )  
    except Exception as e:  
        logger.error("Error in invert_colors", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/apply-color-tint")  
async def colorize_image(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    tintColor: str = Body(  
        ...,  
        description="Hexadecimal color code for tinting",  
        pattern="^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$"  
    ),  
    intensity: Optional[float] = Body(  
        0.5,  
        description="Tinting color intensity",  
        ge=0,  
        le=1  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Artistic color tinting interface.

    This interface reads uploaded image, applies specified color (tintColor) and intensity (intensity) to image,
    performs MIME detection on both input and output, dynamically maps suffix, generates filename with business information,
    and uses temporary file to return final result.

    Args:
        fileInput (UploadFile): Uploaded image file.
        tintColor (str): Hexadecimal color code for tinting.
        intensity (float): Tinting intensity.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Image file response after applying color tinting.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[apply-color-tint] Input MIME: {in_mime}")  

        result = await service.colorize(contents, tint_color=tintColor, intensity=intensity)

        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[apply-color-tint] Output MIME: {out_mime}")  
        extension = get_file_extension_from_mime(out_mime)  

        key_params = f"{tintColor.strip('#')}_{intensity}"  
        final_filename = generate_business_filename(fileInput.filename, "colortint", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=out_mime or fileInput.content_type  
        )  
    except Exception as e:  
        logger.error("Error in apply-color-tint", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  