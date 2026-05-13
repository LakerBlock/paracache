from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks  
from typing import Optional  
import tempfile  
import os  
from fastapi.responses import FileResponse  
import re  
import uuid  
import logging  
import magic  
from pathlib import Path  

from services.filter_transforms_service import FilterTransformsService

router = APIRouter()
service = FilterTransformsService()

# Initialize logger and magic detector
logger = logging.getLogger("filter_transforms")  
logging.basicConfig(level=logging.INFO)  
mime_detector = magic.Magic(mime=True)  

def get_file_suffix(content_type: str) -> str:
    """
    Return file suffix based on MIME type.

    Args:
        content_type (str): File MIME type.

    Returns:
        str: Corresponding file extension; defaults to .jpg if no match.
    """
    if content_type == "image/jpeg":
        return ".jpg"
    elif content_type == "image/png":
        return ".png"
    elif content_type == "image/gif":
        return ".gif"
    elif content_type == "image/webp":
        return ".webp"
    else:
        return ".jpg"  # Default to jpg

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
        "image/gif": ".gif",  
        "image/webp": ".webp"  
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

@router.post("/apply-classic-filter")  
async def apply_classic_filter(  
    fileInput: UploadFile = File(...),  
    filterType: str = Form(..., description="Classic filter style"),  
    intensity: float = Form(  
        0.7,  
        description="Filter effect strength",  
        ge=0,  
        le=1  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Apply classic photography filter effects interface.

    This interface validates the provided filterType, reads uploaded file and calls service layer for classic filter effect processing,
    uses magic to detect MIME on processed byte stream again, obtains suffix through MIME mapping,
    and generates filename containing business information. Processing result is saved in temporary file, returns FileResponse and automatically deletes the file through BackgroundTasks.

    Args:
        fileInput (UploadFile): Uploaded image file.
        filterType (str): Classic filter style.
        intensity (float): Filter effect intensity.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Processed image file response with business filename and correct MIME type.
    """
    try:  
        valid_filter_types = [  
            "SEPIA", "NOIR", "VINTAGE", "POLAROID",  
            "AGED_FILM", "SOFT_FOCUS", "CROSS_PROCESS"  
        ]  
        if filterType not in valid_filter_types:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid filter type. Must be one of: {', '.join(valid_filter_types)}"  
            )  
        
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        result = await service.apply_classic_filter(contents, filter_type=filterType, intensity=intensity)

        # Detect output MIME and dynamically map suffix
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        
        key_params = f"{filterType}_{intensity}"  
        final_filename = generate_business_filename(fileInput.filename, "classicfilter", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime or fileInput.content_type)  
    
    except Exception as e:  
        logger.error("Error in apply-classic-filter", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/apply-artistic-filter")  
async def apply_artistic_filter(  
    fileInput: UploadFile = File(...),  
    filterType: str = Form(..., description="Artistic filter style"),  
    detailLevel: str = Form("MEDIUM", description="Artistic effect detail level"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Apply artistic and creative filter effects interface.

    Interface first validates the validity of filterType and detailLevel, then calls service layer for processing.
    After processing, performs MIME detection and suffix mapping on output byte stream, generates business filename and returns FileResponse.

    Args:
        fileInput (UploadFile): Uploaded image file.
        filterType (str): Artistic filter style.
        detailLevel (str): Artistic effect detail level.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Processed image file response.
    """
    try:  
        valid_filter_types = [  
            "WATERCOLOR", "PENCIL_SKETCH", "COMIC_BOOK",  
            "MOSAIC", "POINTILLISM", "CUBIST", "GLITCH"  
        ]  
        if filterType not in valid_filter_types:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid filter type. Must be one of: {', '.join(valid_filter_types)}"  
            )  
        
        valid_detail_levels = ["LOW", "MEDIUM", "HIGH"]  
        if detailLevel not in valid_detail_levels:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid detail level. Must be one of: {', '.join(valid_detail_levels)}"  
            )  
        
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        result = await service.apply_artistic_filter(contents, filter_type=filterType, detail_level=detailLevel)
        
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        
        key_params = f"{filterType}_{detailLevel}"  
        final_filename = generate_business_filename(fileInput.filename, "artisticfilter", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime or fileInput.content_type)  
    
    except Exception as e:  
        logger.error("Error in apply-artistic-filter", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/detect-edges")  
async def detect_edges(  
    fileInput: UploadFile = File(...),  
    edgeAlgorithm: str = Form("CANNY", description="Edge detection method"),  
    edgeColor: str = Form("#000000", description="Color of detected edges"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Apply advanced edge detection and tracing interface.

    Interface validates whether edgeAlgorithm is within allowed range, and checks if edgeColor is a valid hexadecimal color code.
    After calling service layer for processing, performs MIME detection and suffix mapping on output, generates business filename and returns result.

    Args:
        fileInput (UploadFile): Uploaded image file.
        edgeAlgorithm (str): Edge detection algorithm.
        edgeColor (str): Edge color (hexadecimal code).
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Edge detection processed image file response.
    """
    try:  
        valid_algorithms = ["SOBEL", "CANNY", "LAPLACIAN", "PREWITT", "ROBERTS"]  
        if edgeAlgorithm not in valid_algorithms:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid edge algorithm. Must be one of: {', '.join(valid_algorithms)}"  
            )  
        
        color_pattern = r"^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$"  
        if not re.match(color_pattern, edgeColor):  
            raise HTTPException(  
                status_code=400,  
                detail="Invalid color format. Must be a valid hex color code (e.g., #000000)"  
            )  
        
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        result = await service.apply_edge_detection(contents, edgeAlgorithm, edgeColor)  
        
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        
        key_params = f"{edgeAlgorithm}"  
        final_filename = generate_business_filename(fileInput.filename, "edge", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime or fileInput.content_type)  
    
    except Exception as e:  
        logger.error("Error in detect_edges", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/apply-convolution")  
async def apply_convolution(  
    fileInput: UploadFile = File(...),  
    kernelType: str = Form(..., description="Convolution kernel type"),  
    kernelSize: int = Form(3, description="Size of convolution kernel"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Apply advanced image convolution filter interface.

    Interface validates whether kernelType is within allowed range, and checks if kernelSize is 3, 5 or 7.
    Calls service layer to execute convolution filter processing, uses bidirectional MIME detection on output and generates business filename.

    Args:
        fileInput (UploadFile): Uploaded image file.
        kernelType (str): Convolution kernel type.
        kernelSize (int): Convolution kernel size.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Convolution filter processed image file response.
    """
    try:  
        valid_kernel_types = ["SHARPEN", "BLUR", "EDGE_ENHANCE", "EMBOSS", "GAUSSIAN_BLUR", "MOTION_BLUR"]  
        if kernelType not in valid_kernel_types:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid kernel type. Must be one of: {', '.join(valid_kernel_types)}"  
            )  
        
        valid_kernel_sizes = [3, 5, 7]  
        if kernelSize not in valid_kernel_sizes:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid kernel size. Must be one of: {', '.join(map(str, valid_kernel_sizes))}"  
            )  
        
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        result = await service.apply_convolution_filter(contents, kernel_type=kernelType, kernel_size=kernelSize)
        
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        
        key_params = f"{kernelType}_{kernelSize}"  
        final_filename = generate_business_filename(fileInput.filename, "convolution", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime or fileInput.content_type)  
    
    except Exception as e:  
        logger.error("Error in apply_convolution", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/add-noise-effect")  
async def add_noise_effect(  
    fileInput: UploadFile = File(...),  
    noiseType: str = Form("GAUSSIAN", description="Type of noise effect"),  
    noiseIntensity: float = Form(  
        0.3,  
        description="Noise effect strength",  
        ge=0,  
        le=1  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Apply noise and grain effect filter interface.

    Interface validates whether noiseType is valid, reads uploaded image and calls service layer to add corresponding noise effects,
    uses magic to detect MIME on output and maps file suffix, generates filename containing business information and returns result.

    Args:
        fileInput (UploadFile): Uploaded image file.
        noiseType (str): Noise type.
        noiseIntensity (float): Noise effect intensity.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Noise processed image file response.
    """
    try:  
        valid_noise_types = [  
            "GAUSSIAN", "SALT_PEPPER", "FILM_GRAIN", "DIGITAL_NOISE", "MONOCHROME_GRAIN"  
        ]  
        if noiseType not in valid_noise_types:  
            raise HTTPException(  
                status_code=400,  
                detail=f"Invalid noise type. Must be one of: {', '.join(valid_noise_types)}"  
            )  
        
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        result = await service.apply_noise_filter(contents, noiseType, noiseIntensity)  
        
        detected_mime = mime_detector.from_buffer(result)  
        extension = get_file_extension_from_mime(detected_mime)  
        
        key_params = f"{noiseType}_{noiseIntensity}"  
        final_filename = generate_business_filename(fileInput.filename, "noise", key_params, extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
            
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_mime or fileInput.content_type)  
    
    except Exception as e:  
        logger.error("Error in add_noise_effect", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  