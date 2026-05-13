import os  
import tempfile  
import uuid  
from typing import Optional, List  

from fastapi import (  
    APIRouter,  
    UploadFile,  
    File,  
    Body,  
    HTTPException,  
    BackgroundTasks  
)  
from fastapi.responses import FileResponse
from pathlib import Path  
import logging  
import magic  

from services.composite_transforms_service import CompositeTransformService

router = APIRouter()

service = CompositeTransformService()

# Initialize logger and magic detector
logger = logging.getLogger("composite_transforms")  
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
        mime_type (str): MIME type.

    Returns:
        str: Corresponding file extension, returns .bin if no match.
    """
    mime_to_extension = {  
        'image/jpeg': '.jpg',  
        'image/png': '.png',  
        'image/gif': '.gif',  
        'image/webp': '.webp',  
        'image/tiff': '.tiff',  
        'image/bmp': '.bmp'  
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

@router.post("/blend-images")  
async def blend_images(  
    baseImage: UploadFile = File(..., description="Base image file"),  
    overlayImage: UploadFile = File(..., description="Overlay image file"),  
    blendMode: Optional[str] = Body(  
        "NORMAL",  
        description="Image blending algorithm selection",  
        enum=[  
            "NORMAL", "MULTIPLY", "SCREEN", "OVERLAY",  
            "DARKEN", "LIGHTEN", "COLOR_DODGE", "COLOR_BURN",  
            "HARD_LIGHT", "SOFT_LIGHT", "DIFFERENCE", "EXCLUSION"  
        ]  
    ),  
    opacity: Optional[float] = Body(  
        0.5,  
        description="Overlay image transparency level",  
        ge=0,  
        le=1  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Image blending processing interface.

    This interface receives base image and overlay image, calls service layer for blending processing,
    uses magic to detect MIME for both input and output, dynamically maps suffix,
    and generates business filename, returning final result through temporary file.

    Args:
        baseImage (UploadFile): Base image file.
        overlayImage (UploadFile): Overlay image file.
        blendMode (str): Image blending algorithm.
        opacity (float): Overlay image transparency.
        background_tasks (BackgroundTasks): Background tasks object for deleting temporary files.

    Returns:
        FileResponse: Blended image file response with business filename and correct MIME type.
    """
    try:
        # Read uploaded images
        base_contents = await baseImage.read()
        overlay_contents = await overlayImage.read()
        if not base_contents or not overlay_contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        # Call service layer to blend images
        result = await service.blend_images(
            base_contents,
            overlay_contents,
            blendMode,
            opacity
        )

        # Detect output MIME and dynamically map extension
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[blend_images] Output MIME: {out_mime}")
        extension = get_file_extension_from_mime(out_mime)

        # Generate business filename using base image filename with blendMode and opacity as key parameters
        key_params = f"{blendMode}_{opacity}"
        final_filename = generate_business_filename(baseImage.filename, "blend", key_params, extension)

        # Save processed result to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  

        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=out_mime or baseImage.content_type  
        )  
    except Exception as e:  
        logger.error("Error in blend_images", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/apply-overlay")  
async def add_overlay(  
    baseImage: UploadFile = File(..., description="Base image file"),  
    overlayImage: UploadFile = File(..., description="Overlay image file"),  
    position: Optional[str] = Body(  
        "CENTER",  
        description="Predefined overlay positioning",  
        enum=[  
            "TOP_LEFT", "TOP_RIGHT",  
            "BOTTOM_LEFT", "BOTTOM_RIGHT",  
            "CENTER", "CUSTOM"  
        ]  
    ),  
    customX: Optional[int] = Body(  
        None,  
        description="Custom X coordinate for overlay positioning"  
    ),  
    customY: Optional[int] = Body(  
        None,  
        description="Custom Y coordinate for overlay positioning"  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Image watermark/overlay processing interface.

    Add watermark or overlay image on base image. If position is CUSTOM, customX and customY must be provided.
    Also performs MIME detection on output result and generates business filename.

    Args:
        baseImage (UploadFile): Base image file.
        overlayImage (UploadFile): Overlay image file.
        position (str): Fixed overlay position or CUSTOM.
        customX (int): Custom X coordinate (required when position is CUSTOM).
        customY (int): Custom Y coordinate (required when position is CUSTOM).
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: File response with overlay image added.
    """
    try:  
        base_contents = await baseImage.read()  
        overlay_contents = await overlayImage.read()  
        if not base_contents or not overlay_contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        custom_position = None
        if position == "CUSTOM":
            if customX is None or customY is None:
                raise HTTPException(status_code=400,
                                    detail="When position is CUSTOM, customX and customY must be provided")
            custom_position = {"x": customX, "y": customY}

        # Call service layer to add overlay effect
        result = await service.add_overlay(
            base_contents,
            overlay_contents,
            position,
            custom_position
        )

        # Detect output MIME and map extension (using base image MIME as reference)
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[add_overlay] Output MIME: {out_mime}")  
        extension = get_file_extension_from_mime(out_mime)  
        
        key_params = f"{position}"  
        if position == "CUSTOM":  
            key_params += f"_{customX}_{customY}"  
        final_filename = generate_business_filename(baseImage.filename, "overlay", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  

        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=out_mime or baseImage.content_type  
        )  
    except Exception as e:  
        logger.error("Error in add_overlay", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/merge-multiple-images")  
async def merge_images(  
    images: List[UploadFile] = File(..., description="List of images to merge"),  
    mergeMode: Optional[str] = Body(  
        "HORIZONTAL",  
        description="Image merging configuration",  
        enum=["HORIZONTAL", "VERTICAL", "GRID", "STACK"]  
    ),  
    spacing: Optional[int] = Body(  
        0,  
        description="Interval between merged images",  
        ge=0,  
        le=100  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Multi-image merge processing interface.

    Receive multiple image files and combine them according to specified merge mode, with support for image spacing settings.
    During processing, perform MIME detection and suffix mapping on output result, and generate business filename for return.

    Args:
        images (List[UploadFile]): Multiple image files.
        mergeMode (str): Merge mode.
        spacing (int): Interval between images.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Multi-image merged file response.
    """
    try:  
        image_contents = [await img.read() for img in images]  
        if not all(image_contents):
            raise HTTPException(status_code=400, detail="Some images are empty")

        result = await service.merge_images(
            image_contents,
            mergeMode,
            spacing
        )

        # Use first image MIME as reference
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[merge_images] Output MIME: {out_mime}")  
        extension = get_file_extension_from_mime(out_mime)  
        
        key_params = f"{mergeMode}_{spacing}"  
        final_filename = generate_business_filename(images[0].filename, "merge", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  

        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=out_mime or images[0].content_type  
        )  
    except Exception as e:  
        logger.error("Error in merge_images", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/extract-color-channels")  
async def split_image_channels(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    channelMode: Optional[str] = Body(  
        "RGB",  
        description="Channel separation methodology",  
        enum=["RGB", "RGBA", "HSV", "CMYK"]  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Image channel separation processing interface.

    Split input image into individual color channels. If service layer returns single image, return FileResponse;
    if multiple channels are returned (as list), return JSONResponse with each channel in base64 encoded format.

    Args:
        fileInput (UploadFile): Uploaded image file.
        channelMode (str): Channel separation mode.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse or JSONResponse: Channel separation response result.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        result = await service.split_image_channels(
            contents,
            channelMode
        )

        if isinstance(result, bytes):
            # Single image result
            out_mime = mime_detector.from_buffer(result)
            logger.info(f"[split_image_channels] Output MIME: {out_mime}")
            extension = get_file_extension_from_mime(out_mime)

            key_params = f"{channelMode}"
            final_filename = generate_business_filename(fileInput.filename, "channels", key_params, extension)

            with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
                tmp_file.write(result)
                tmp_path = tmp_file.name

            background_tasks.add_task(os.remove, tmp_path)
            return FileResponse(
                path=tmp_path,
                filename=final_filename,
                media_type=out_mime or fileInput.content_type
            )
        else:
            # Multi-channel result, create ZIP file containing all channels
            import zipfile
            import base64
            from io import BytesIO

            key_params = f"{channelMode}_channels"
            final_filename = generate_business_filename(fileInput.filename, "channels", key_params, ".zip")

            # Create temporary ZIP file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
                tmp_path = tmp_file.name

            with zipfile.ZipFile(tmp_path, 'w') as zip_file:
                for i, channel_b64 in enumerate(result):
                    # Decode base64 data
                    channel_data = base64.b64decode(channel_b64)
                    channel_filename = f"channel_{i+1}.png"
                    zip_file.writestr(channel_filename, channel_data)

            background_tasks.add_task(os.remove, tmp_path)
            return FileResponse(
                path=tmp_path,
                filename=final_filename,
                media_type="application/zip"
            )
    except Exception as e:  
        logger.error("Error in split_image_channels", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  