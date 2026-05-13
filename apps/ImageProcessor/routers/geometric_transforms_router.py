from fastapi import APIRouter, UploadFile, File, Body, HTTPException, BackgroundTasks  
from fastapi.responses import FileResponse  
import tempfile  
import os  
from typing import Optional  
from services.geometric_transforms_services import GeometricTransformService  
import uuid  
import logging  
import magic  
from pathlib import Path  

# Initialize service, logger and MIME mapping
service = GeometricTransformService()
logger = logging.getLogger("geometric_transforms")
logging.basicConfig(level=logging.INFO)
# MIME to extension mapping table
mime_ext_map = {  
    "image/jpeg": ".jpg",  
    "image/png": ".png",  
    "image/gif": ".gif",  
}  

router = APIRouter()  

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
    {originalFilenameStem}_{operationType}_{keyParams}_{randomCode}{suffix}
    """
    original_stem = sanitize_filename_part(Path(original_filename).stem or "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

@router.post("/apply-skew")  
async def skew_image(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    xShear: Optional[float] = Body(  
        0,   
        description="Horizontal shear factor",   
        ge=-2,   
        le=2  
    ),  
    yShear: Optional[float] = Body(  
        0,   
        description="Vertical shear factor",   
        ge=-2,   
        le=2  
    ),  
    interpolationMethod: Optional[str] = Body(  
        "BILINEAR",   
        description="Interpolation method for transformation",   
        enum=["NEAREST", "BILINEAR", "BICUBIC"]  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Image skew/shear transformation interface.

    Given uploaded image (fileInput) with horizontal and vertical skew factors (xShear, yShear) and interpolation method (interpolationMethod), calls backend service for image skew transformation.
    Implementation points:
      1. Use magic for MIME detection on both input and output;
      2. Dynamically map file suffix based on output MIME;
      3. Generate business filename containing original filename, operation type and key parameters;
      4. Use temporary file to store result and delete through BackgroundTasks;
      5. Log recording and exception handling.

    Parameters:
        fileInput (UploadFile): Uploaded image file.
        xShear (float): Horizontal skew factor.
        yShear (float): Vertical skew factor.
        interpolationMethod (str): Interpolation method.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Processed image file response with business filename and correct suffix.
    """
    try:  
        # Read input file and detect MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)
        logger.info(f"[skew_image] Input MIME: {detected_in_mime}")

        # Call service layer for image skew transformation
        result = await service.skew(contents, x_shear=xShear, y_shear=yShear, interpolation_method=interpolationMethod)

        # Detect output result MIME
        detected_out_mime = magic.Magic(mime=True).from_buffer(result)
        logger.info(f"[skew_image] Output MIME: {detected_out_mime}")
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")

        # Generate business filename
        key_params = f"{xShear}_{yShear}"
        final_filename = generate_business_filename(fileInput.filename, "skew", key_params, extension)

        # Write processing result to temporary file and register background cleanup task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        # Return file response
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=detected_out_mime or "application/octet-stream"  
        )  
    except Exception as e:  
        logger.error("Error in skew_image", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(e))  

@router.post("/apply-perspective-transform")  
async def perspective_transform(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    top_left_x: float = Body(..., description="Top-left corner x coordinate"),  
    top_left_y: float = Body(..., description="Top-left corner y coordinate"),  
    top_right_x: float = Body(..., description="Top-right corner x coordinate"),  
    top_right_y: float = Body(..., description="Top-right corner y coordinate"),  
    bottom_right_x: float = Body(..., description="Bottom-right corner x coordinate"),  
    bottom_right_y: float = Body(..., description="Bottom-right corner y coordinate"),  
    bottom_left_x: float = Body(..., description="Bottom-left corner x coordinate"),  
    bottom_left_y: float = Body(..., description="Bottom-left corner y coordinate"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Perspective transformation interface.

    Perform perspective transformation on uploaded image based on provided four corner point coordinates.
    Implementation points:
      1. Use magic to detect actual MIME for input and output data;
      2. Dynamically map output file extension;
      3. Generate business filename containing original filename and partial coordinate information;
      4. Temporary file management and background task processing;
      5. Logging and exception handling.

    Parameters:
        fileInput (UploadFile): Uploaded image file.
        top_left_x (float): Top-left corner x coordinate.
        top_left_y (float): Top-left corner y coordinate.
        top_right_x (float): Top-right corner x coordinate.
        top_right_y (float): Top-right corner y coordinate.
        bottom_right_x (float): Bottom-right corner x coordinate.
        bottom_right_y (float): Bottom-right corner y coordinate.
        bottom_left_x (float): Bottom-left corner x coordinate.
        bottom_left_y (float): Bottom-left corner y coordinate.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Perspective transformed image file response.
    """
    try:  
        # Read input file and detect MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)
        logger.info(f"[perspective_transform] Input MIME: {detected_in_mime}")

        # Construct transformation coordinate points
        transform_points = [
            {"x": top_left_x, "y": top_left_y},
            {"x": top_right_x, "y": top_right_y},
            {"x": bottom_right_x, "y": bottom_right_y},
            {"x": bottom_left_x, "y": bottom_left_y}
        ]
        # Call service layer for perspective transformation
        result = await service.perspective(contents, transform_points)

        # Detect output data MIME and map extension
        detected_out_mime = magic.Magic(mime=True).from_buffer(result)
        logger.info(f"[perspective_transform] Output MIME: {detected_out_mime}")
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")

        # Generate business filename (using top-left coordinates as key parameters)
        key_params = f"{top_left_x}_{top_left_y}"
        final_filename = generate_business_filename(fileInput.filename, "perspective", key_params, extension)

        # Write to temporary file and register background cleanup task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        # Return file response
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=detected_out_mime or "application/octet-stream"  
        )  
    except Exception as e:  
        logger.error("Error in perspective_transform", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(e))  

@router.post("/mirror-image")  
async def mirror_image(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    mirrorAxis: str = Body(  
        ...,   
        description="Axis of mirroring",   
        enum=["VERTICAL", "HORIZONTAL", "DIAGONAL_TOP_LEFT", "DIAGONAL_TOP_RIGHT"]  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Image mirroring interface.

    Perform mirror flipping on uploaded image according to specified mirror axis (mirrorAxis).
    Implementation points:
      1. Use magic to detect input and output MIME;
      2. Dynamically map output file extension;
      3. Generate business filename containing mirror axis information;
      4. Temporary file storage and background task processing;
      5. Logging and exception handling.

    Parameters:
        fileInput (UploadFile): Uploaded image file.
        mirrorAxis (str): Mirror axis.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Mirror transformed image file response.
    """
    try:  
        # Read input file and detect MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)
        logger.info(f"[mirror_image] Input MIME: {detected_in_mime}")

        # Call service layer for mirror transformation
        result = await service.mirror(contents, mirror_axis=mirrorAxis)

        # Detect output data MIME and map extension
        detected_out_mime = magic.Magic(mime=True).from_buffer(result)
        logger.info(f"[mirror_image] Output MIME: {detected_out_mime}")
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")

        # Generate business filename
        key_params = mirrorAxis
        final_filename = generate_business_filename(fileInput.filename, "mirror", key_params, extension)

        # Write to temporary file and register background cleanup task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        # Return file response
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=detected_out_mime or "application/octet-stream"  
        )  
    except Exception as e:  
        logger.error("Error in mirror_image", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(e))  

@router.post("/apply-distortion")  
async def distort_image(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    distortionType: str = Body(  
        ...,   
        description="Type of image distortion",   
        enum=["WAVE", "RIPPLE", "SPHERIZE", "PINCH", "TWIRL"]  
    ),  
    intensity: Optional[float] = Body(  
        0.5,   
        description="Distortion intensity",   
        ge=0,   
        le=1  
    ),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Image distortion interface.

    Apply specified distortion filter (distortionType) and intensity (intensity) to uploaded image for processing.
    Implementation points:
      1. Use magic to detect input and output MIME;
      2. Dynamically map extension based on output MIME;
      3. Generate business filename containing distortion type and intensity information;
      4. Temporary file management and background task processing;
      5. Logging and exception handling.

    Parameters:
        fileInput (UploadFile): Uploaded image file.
        distortionType (str): Distortion type.
        intensity (float): Distortion intensity.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Image distorted file response.
    """
    try:  
        # Read input file and detect MIME
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)
        logger.info(f"[distort_image] Input MIME: {detected_in_mime}")

        # Call service layer for image distortion processing
        result = await service.distort(contents, distortionType, intensity)

        # Detect output data MIME and map extension
        detected_out_mime = magic.Magic(mime=True).from_buffer(result)
        logger.info(f"[distort_image] Output MIME: {detected_out_mime}")
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")

        # Generate business filename
        key_params = f"{distortionType}_{intensity}"
        final_filename = generate_business_filename(fileInput.filename, "distort", key_params, extension)

        # Write to temporary file and register background cleanup task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        # Return file response
        return FileResponse(  
            path=tmp_path,  
            filename=final_filename,  
            media_type=detected_out_mime or "application/octet-stream"  
        )  
    except Exception as e:  
        logger.error("Error in distort_image", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(e))  