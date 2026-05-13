from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Body  
from fastapi.responses import FileResponse
from typing import Optional, List  
import tempfile  
import os  
import uuid  
import logging  
import magic  
from pathlib import Path  

from services.metadata_transforms_service import MetadataTransformsService

router = APIRouter()
service = MetadataTransformsService()

# Initialize logger and magic detector
logger = logging.getLogger("metadata_transforms")  
logging.basicConfig(level=logging.INFO)  
mime_detector = magic.Magic(mime=True)  

def get_file_suffix(content_type: str) -> str:
    """
    Return file suffix based on MIME type.

    Args:
        content_type (str): File MIME type.

    Returns:
        str: Corresponding file extension; returns default suffix .jpg if no match.
    """
    if content_type == "image/jpeg":
        return ".jpg"
    elif content_type == "image/png":
        return ".png"
    elif content_type == "image/webp":
        return ".webp"
    elif content_type == "image/tiff":
        return ".tiff"
    elif content_type == "image/bmp":
        return ".bmp"
    else:
        return ".jpg"  # Default suffix

def get_file_extension_from_mime(mime_type: str) -> str:
    """
    Get file extension based on MIME type.

    Args:
        mime_type (str): MIME type.

    Returns:
        str: Corresponding file extension; returns .dat if no match.
    """
    mime_to_extension = {  
        "image/jpeg": ".jpg",  
        "image/png": ".png",  
        "image/webp": ".webp",  
        "image/tiff": ".tiff",  
        "image/bmp": ".bmp"  
    }  
    return mime_to_extension.get(mime_type.lower(), ".dat")  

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

@router.post("/update-exif-data")  
async def update_exif_data(  
    fileInput: UploadFile = File(...),  
    artist: Optional[str] = Body(None, description="Artist name to add to EXIF metadata"),  
    copyright: Optional[str] = Body(None, description="Copyright information to add to EXIF metadata"),  
    dateTime: Optional[str] = Body(None, description="Date and time to add to EXIF metadata (format: YYYY:MM:DD HH:MM:SS)"),  
    imageDescription: Optional[str] = Body(None, description="Image description to add to EXIF metadata"),  
    gpsLatitude: Optional[float] = Body(None, description="GPS latitude coordinates"),  
    gpsLongitude: Optional[float] = Body(None, description="GPS longitude coordinates"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Modify or add EXIF metadata to image interface.

    Interface reads uploaded file, assembles metadata to be updated and calls service layer for EXIF metadata modification,
    detects MIME again on byte stream returned by service, dynamically maps output file suffix, generates business filename,
    and finally writes result to temporary file and deletes through BackgroundTasks.

    Args:
        fileInput (UploadFile): Uploaded image file.
        artist (str): Artist name to add.
        copyright (str): Copyright information.
        dateTime (str): Date time, format required YYYY:MM:DD HH:MM:SS.
        imageDescription (str): Image description.
        gpsLatitude (float): GPS latitude.
        gpsLongitude (float): GPS longitude.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Image file response after modifying or adding EXIF.
    """
    try:  
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        # Assemble metadata update dictionary
        metadata_updates = {}  
        if artist is not None:  
            metadata_updates["Artist"] = artist  
        if copyright is not None:  
            metadata_updates["Copyright"] = copyright  
        if dateTime is not None:  
            metadata_updates["DateTime"] = dateTime  
        if imageDescription is not None:  
            metadata_updates["ImageDescription"] = imageDescription  
        if gpsLatitude is not None and gpsLongitude is not None:  
            metadata_updates["GPSInfo"] = {"Latitude": gpsLatitude, "Longitude": gpsLongitude}  
        
        # Call service layer to modify EXIF metadata
        result = await service.modify_exif_metadata(contents, metadata_updates)

        # Use magic to detect MIME type on output byte stream
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        key_params = "exif"  
        final_filename = generate_business_filename(fileInput.filename, "exif", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime)  
    
    except Exception as e:  
        logger.error("Error in update_exif_data", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/add-watermark")  
async def add_watermark(  
    fileInput: UploadFile = File(...),  
    watermarkType: str = Body(..., description="Type of watermark", enum=["TEXT", "IMAGE", "COPYRIGHT", "DIGITAL_SIGNATURE"]),  
    watermarkText: Optional[str] = Body(None, description="Text to use in the watermark"),  
    fontFamily: Optional[str] = Body("Arial", description="Font family for text watermark"),  
    fontSize: Optional[int] = Body(36, description="Font size for text watermark"),  
    watermarkColor: Optional[str] = Body("#FFFFFF", description="Color for the watermark (hex format)"),  
    opacity: Optional[float] = Body(0.7, ge=0, le=1, description="Opacity level for watermark (0.0-1.0)"),  
    placement: Optional[str] = Body("BOTTOM_RIGHT", description="Watermark positioning", enum=["TOP_LEFT", "TOP_RIGHT", "BOTTOM_LEFT", "BOTTOM_RIGHT", "CENTER"]),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Add digital watermark to image interface.

    Interface reads uploaded image, prepares watermark content and parameters and calls service layer to add watermark,
    detects MIME again on output result, dynamically maps suffix, generates business filename, and returns processed image.

    Args:
        fileInput (UploadFile): Uploaded image file.
        watermarkType (str): Watermark type.
        watermarkText (str): Watermark text.
        fontFamily (str): Font name.
        fontSize (int): Font size.
        watermarkColor (str): Watermark color (hexadecimal).
        opacity (float): Watermark transparency.
        placement (str): Watermark position.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Image file response after adding watermark.
    """
    try:  
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        # Prepare watermark parameter dictionary
        watermark_content = {  
            "text": watermarkText,  
            "fontFamily": fontFamily,  
            "fontSize": fontSize,  
            "color": watermarkColor,  
            "opacity": opacity  
        }  
        
        result = await service.add_watermark(contents, watermarkType, watermark_content, placement)  
        
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        key_params = f"{watermarkType}"  
        final_filename = generate_business_filename(fileInput.filename, "watermark", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime)  
    
    except Exception as e:  
        logger.error("Error in add_watermark", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/extract-exif-data")
async def extract_exif_data(
    fileInput: UploadFile = File(...),
    detailLevel: Optional[str] = Body("STANDARD", description="Depth of metadata extraction"),
    background_tasks: BackgroundTasks = BackgroundTasks
):
    """
    Read image EXIF metadata interface.

    Interface reads uploaded image and calls service layer to extract metadata, returns different depths of metadata based on detailLevel,
    and finally returns metadata content in text file format.

    Args:
        fileInput (UploadFile): Uploaded image file.
        detailLevel (str): Metadata extraction depth, supports BASIC, STANDARD, COMPREHENSIVE.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Text file response of image EXIF metadata.
    """
    try:
        valid_detail_levels = ["BASIC", "STANDARD", "COMPREHENSIVE"]
        if detailLevel not in valid_detail_levels:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid detail level. Must be one of: {', '.join(valid_detail_levels)}"
            )

        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        metadata = await service.read_exif_metadata(contents, detailLevel)

        # Convert metadata to formatted text content
        import json
        metadata_text = json.dumps(metadata, indent=2, ensure_ascii=False)
        metadata_bytes = metadata_text.encode('utf-8')

        # Generate business filename
        key_params = f"exif_{detailLevel}"
        final_filename = generate_business_filename(fileInput.filename, "extract_exif", key_params, ".txt")

        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp_file:
            tmp_file.write(metadata_bytes)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)

        return FileResponse(
            path=tmp_path,
            filename=final_filename,
            media_type="text/plain"
        )

    except Exception as e:
        logger.error("Error in extract_exif_data", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/apply-copyright-protection")  
async def apply_copyright_protection(  
    fileInput: UploadFile = File(...),  
    protectionLevel: Optional[str] = Body("MODERATE", description="Copyright protection intensity"),  
    protectionMethodsList: Optional[str] = Body(None, description="Comma-separated list of protection techniques (VISIBLE_WATERMARK,INVISIBLE_WATERMARK,DIGITAL_SIGNATURE,METADATA_TRACKING,PIXEL_NOISE)"),  
    useVisibleWatermark: Optional[bool] = Body(False, description="Apply visible watermark protection"),  
    useInvisibleWatermark: Optional[bool] = Body(False, description="Apply invisible watermark protection"),  
    useDigitalSignature: Optional[bool] = Body(False, description="Apply digital signature protection"),  
    useMetadataTracking: Optional[bool] = Body(False, description="Apply metadata tracking protection"),  
    usePixelNoise: Optional[bool] = Body(False, description="Apply pixel noise protection"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Apply advanced copyright protection to image interface.

    Interface first validates the validity of protectionLevel, then processes protectionMethodsList parameter and individual flags,
    combines protection methods list to be applied, calls service layer to execute copyright protection,
    detects output MIME, dynamically maps suffix, and generates business filename to return processing result.

    Args:
        fileInput (UploadFile): Uploaded image file.
        protectionLevel (str): Copyright protection strength.
        protectionMethodsList (str): Comma-separated list of protection methods.
        useVisibleWatermark (bool): Whether to apply visible watermark.
        useInvisibleWatermark (bool): Whether to apply invisible watermark.
        useDigitalSignature (bool): Whether to apply digital signature.
        useMetadataTracking (bool): Whether to apply metadata tracking.
        usePixelNoise (bool): Whether to apply pixel noise protection.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Image file response after applying copyright protection.
    """
    try:  
        valid_protection_levels = ["LIGHT", "MODERATE", "AGGRESSIVE"]  
        if protectionLevel not in valid_protection_levels:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid protection level. Must be one of: {', '.join(valid_protection_levels)}"  
            )  
        
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        protection_methods = []
        # Add protection methods from protectionMethodsList
        if protectionMethodsList:  
            methods_list = [m.strip() for m in protectionMethodsList.split(",")]  
            valid_methods = ["VISIBLE_WATERMARK", "INVISIBLE_WATERMARK", "DIGITAL_SIGNATURE", "METADATA_TRACKING", "PIXEL_NOISE"]  
            for method in methods_list:  
                if method not in valid_methods:  
                    raise HTTPException(  
                        status_code=400,  
                        detail=f"Invalid protection method: {method}. Must be one of: {', '.join(valid_methods)}"  
                    )  
            protection_methods.extend(methods_list)  
        
        # Add individual boolean flags
        if useVisibleWatermark:  
            protection_methods.append("VISIBLE_WATERMARK")  
        if useInvisibleWatermark:  
            protection_methods.append("INVISIBLE_WATERMARK")  
        if useDigitalSignature:  
            protection_methods.append("DIGITAL_SIGNATURE")  
        if useMetadataTracking:  
            protection_methods.append("METADATA_TRACKING")  
        if usePixelNoise:  
            protection_methods.append("PIXEL_NOISE")  
        protection_methods = list(set(protection_methods))  
        
        result = await service.apply_copyright_protection(contents, protectionLevel, protection_methods)  
        
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        key_params = f"{protectionLevel}"  
        final_filename = generate_business_filename(fileInput.filename, "copyright", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime)  
    
    except Exception as e:  
        logger.error("Error in apply_copyright_protection", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/convert-image-format")  
async def convert_image_format(  
    fileInput: UploadFile = File(...),  
    targetFormat: str = Body(..., description="Target image format"),  
    metadataHandling: Optional[str] = Body("PRESERVE", description="How to handle metadata during conversion"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Convert image format while preserving metadata interface.

    Interface first validates the validity of targetFormat and metadataHandling, reads uploaded image and calls service layer for format conversion,
    service layer returns result containing both converted byte stream and new MIME type;
    then maps suffix based on new MIME type for byte stream, generates filename containing business information and returns result.

    Args:
        fileInput (UploadFile): Uploaded image file.
        targetFormat (str): Target image format (e.g. JPEG, PNG, etc.).
        metadataHandling (str): How to handle metadata during image conversion (PRESERVE, STRIP, MINIMAL).
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Image file response after format conversion, using new MIME type.
    """
    try:  
        valid_formats = ["JPEG", "PNG", "WEBP", "TIFF", "BMP", "AVIF"]  
        if targetFormat not in valid_formats:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid target format. Must be one of: {', '.join(valid_formats)}"  
            )  
        
        valid_metadata_handling = ["PRESERVE", "STRIP", "MINIMAL"]  
        if metadataHandling not in valid_metadata_handling:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid metadata handling. Must be one of: {', '.join(valid_metadata_handling)}"  
            )  
        
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded.")  
        
        # Call service layer to convert image format, returns converted image byte stream and new MIME type
        result, new_content_type = await service.convert_image_format(contents, targetFormat, metadataHandling)

        # Use magic to detect MIME on result byte stream and map suffix based on new MIME
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        key_params = f"{targetFormat}_{metadataHandling}"  
        final_filename = generate_business_filename(fileInput.filename, "convert", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=new_content_type)  
    
    except Exception as e:  
        logger.error("Error in convert_image_format", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  