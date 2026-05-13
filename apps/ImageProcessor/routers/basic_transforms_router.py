from fastapi import APIRouter, File, UploadFile, HTTPException, Body, Query, BackgroundTasks  
from typing import Optional, List, Dict  
from services.basic_transforms_services import BasicImageService  
from fastapi.responses import FileResponse  
import tempfile  
import os  
import uuid  
import logging  
import magic  
from pathlib import Path  

service = BasicImageService()
logger = logging.getLogger("basic_transforms")
logging.basicConfig(level=logging.INFO)
mime_ext_map = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
}

router = APIRouter()

def get_file_suffix(content_type: str) -> str:
    """
    Get file extension based on MIME type.
    Args:
        content_type (str): File MIME type.
    Returns:
        str: Corresponding file extension.
    """
    return mime_ext_map.get(content_type.lower(), ".png")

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

def generate_business_filename(original_filename: str, operation: str, key_params: str, extension: str) -> str:
    """
    Generate business filename in format:
    {original_stem}_{operation}_{key_params}_{random_id}{extension}
    """
    original_stem = sanitize_filename_part(Path(original_filename).stem or "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

@router.post("/resize/resize-proportionally")  
async def resize_proportional(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    width: int = Body(..., gt=0, description="Target width in pixels for proportional resize"),  
    height: int = Body(..., gt=0, description="Target height in pixels for proportional resize"),  
    resizeMode: Optional[str] = Body(  
        "SCALE",  
        description="Resize algorithm to apply during image scaling",  
        enum=["SCALE", "CROP", "FILL", "LETTERBOX", "STRETCH", "SMART_RESIZE"]  
    ),  
    preserveAspectRatio: Optional[bool] = Body(True, description="Maintain original aspect ratio"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Proportional image scaling interface.
    This interface calls the service layer to proportionally scale uploaded images to target width and height.
    Key points:
      1. Use magic to detect input file MIME type;
      2. Call service layer to process image;
      3. Use magic again to detect output MIME, dynamically map file extension based on detection result;
      4. Generate business filename containing operation information based on original filename;
      5. Save result using temporary file and delete it through BackgroundTasks;
      6. Return FileResponse result.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        width (int): Target width (positive integer).
        height (int): Target height (positive integer).
        resizeMode (str): Scaling algorithm.
        preserveAspectRatio (bool): Whether to maintain original aspect ratio.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Scaled image file response (with business filename and correct MIME).
    """
    try:  
        # Read file content and detect input MIME
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[resize_proportional] Input MIME: {detected_in_mime}")  

        # Call service layer to handle proportional scaling
        result = await service.resize_proportional(contents, width, height, resizeMode, preserveAspectRatio)  

        # Detect output result MIME
        detected_out_mime = magic.Magic(mime=True).from_buffer(result)
        logger.info(f"[resize_proportional] Output MIME: {detected_out_mime}")
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")

        # Generate business filename
        key_params = f"{width}_{height}"
        final_filename = generate_business_filename(fileInput.filename, "resize_prop", key_params, extension)

        # Write to temporary file and register background task to delete file
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name
        background_tasks.add_task(os.remove, tmp_path)

        # Return file response
        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in resize_proportional", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/resize/resize-by-percentage")  
async def resize_percentage(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    percentage: float = Body(..., ge=10, le=500, description="Percentage scale factor"),  
    resizeMode: Optional[str] = Body("SCALE", description="Resize scaling strategy", enum=["SCALE", "CROP", "SMART_RESIZE"]),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Resize image by percentage interface.
    This interface scales uploaded images according to percentage factor.
    Implementation points are similar to proportional scaling interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        percentage (float): Scaling percentage ratio.
        resizeMode (str): Scaling algorithm.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Scaled image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[resize_percentage] Input MIME: {detected_in_mime}")  

        result = await service.resize_percentage(contents, percentage, resizeMode)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[resize_percentage] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{percentage}"  
        final_filename = generate_business_filename(fileInput.filename, "resize_pct", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in resize_percentage", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/resize/resize-to-exact-dimensions")  
async def resize_exact(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    width: int = Body(..., gt=0, description="Exact target width in pixels"),  
    height: int = Body(..., gt=0, description="Exact target height in pixels"),  
    fitMode: Optional[str] = Body("STRETCH", description="Strategy for fitting image to exact dimensions",  
                                   enum=["STRETCH", "CROP_CENTER", "CROP_TOP_LEFT", "CROP_BOTTOM_RIGHT", "LETTERBOX"]),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Resize image to exact pixel dimensions interface.
    Parameters and return logic are similar to other scaling interfaces.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        width (int): Target width.
        height (int): Target height.
        fitMode (str): Fitting mode.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Resized image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[resize_exact] Input MIME: {detected_in_mime}")  

        result = await service.resize_exact(contents, width, height, fitMode)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[resize_exact] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{width}_{height}"  
        final_filename = generate_business_filename(fileInput.filename, "resize_exact", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in resize_exact", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/crop/crop-rectangular")  
async def crop_rectangular(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    x: int = Body(..., ge=0, description="X-coordinate of crop start point"),  
    y: int = Body(..., ge=0, description="Y-coordinate of crop start point"),  
    width: int = Body(..., ge=1, description="Width of crop area"),  
    height: int = Body(..., ge=1, description="Height of crop area"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Standard rectangular image cropping interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        x (int): Crop starting point X coordinate.
        y (int): Crop starting point Y coordinate.
        width (int): Crop region width.
        height (int): Crop region height.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Cropped image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[crop_rectangular] Input MIME: {detected_in_mime}")  

        result = await service.crop_rectangular(contents, x, y, width, height)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[crop_rectangular] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{x}_{y}_{width}_{height}"  
        final_filename = generate_business_filename(fileInput.filename, "crop_rect", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in crop_rectangular", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/crop/crop-to-aspect-ratio")  
async def crop_aspect_ratio(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    aspectRatio: str = Body(..., description="Desired aspect ratio", enum=["1:1", "4:3", "16:9", "3:2", "2:3", "9:16"]),  
    cropPosition: Optional[str] = Body("CENTER", description="Position of crop area",   
                                        enum=["CENTER", "TOP", "BOTTOM", "LEFT", "RIGHT", "TOP_LEFT", "TOP_RIGHT", "BOTTOM_LEFT", "BOTTOM_RIGHT"]),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Crop image according to specific aspect ratio interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        aspectRatio (str): Target aspect ratio.
        cropPosition (str): Crop region position.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Cropped image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[crop_aspect_ratio] Input MIME: {detected_in_mime}")  

        result = await service.crop_aspect_ratio(contents, aspectRatio, cropPosition)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[crop_aspect_ratio] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{aspectRatio}_{cropPosition}"  
        final_filename = generate_business_filename(fileInput.filename, "crop_aspect", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in crop_aspect_ratio", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/crop/crop-circular")  
async def crop_circular(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    diameter: int = Body(..., gt=0, description="Diameter of circular crop"),  
    cropPosition: Optional[str] = Body("CENTER", description="Position of circular crop", enum=["CENTER", "TOP", "BOTTOM", "LEFT", "RIGHT"]),  
    backgroundColor: Optional[str] = Body("transparent", description="Background color for circular crop"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Circular image cropping interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        diameter (int): Crop diameter.
        cropPosition (str): Crop region position.
        backgroundColor (str): Background color.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Circular cropped image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[crop_circular] Input MIME: {detected_in_mime}")  

        result = await service.crop_circular(contents, diameter, cropPosition, backgroundColor)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[crop_circular] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{diameter}_{cropPosition}"  
        final_filename = generate_business_filename(fileInput.filename, "crop_circular", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in crop_circular", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/rotate/rotate-standard")  
async def rotate_standard(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    angle: float = Body(..., description="Rotation angle in degrees", ge=-360, le=360),  
    backgroundColor: Optional[str] = Body("transparent", description="Background color for rotated areas"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Standard image rotation interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        angle (float): Rotation angle.
        backgroundColor (str): Background color.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Standard rotated image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[rotate_standard] Input MIME: {detected_in_mime}")  

        result = await service.rotate_standard(contents, angle, backgroundColor)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[rotate_standard] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{angle}"  
        final_filename = generate_business_filename(fileInput.filename, "rotate_std", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in rotate_standard", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/rotate/rotate-precisely")  
async def rotate_precise(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    angle: float = Body(..., description="Rotation angle in degrees", ge=-360, le=360),  
    interpolationMethod: Optional[str] = Body("BICUBIC", description="Interpolation method for rotation", enum=["NEAREST", "BILINEAR", "BICUBIC", "LANCZOS"]),  
    expandImage: Optional[bool] = Body(False, description="Expand image to fit rotated content"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Precise image rotation interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        angle (float): Rotation angle.
        interpolationMethod (str): Interpolation method.
        expandImage (bool): Whether to expand image to fit rotated content.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Precisely rotated image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[rotate_precise] Input MIME: {detected_in_mime}")  

        result = await service.rotate_precise(contents, angle, interpolationMethod, expandImage)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[rotate_precise] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{angle}_{interpolationMethod}_{expandImage}"  
        final_filename = generate_business_filename(fileInput.filename, "rotate_precise", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in rotate_precise", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/rotate/apply-preset-rotation")  
async def rotate_preset(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    rotation: str = Body(..., description="Preset rotation direction", enum=["90_CLOCKWISE", "90_COUNTERCLOCKWISE", "180_DEGREES", "FLIP_HORIZONTAL", "FLIP_VERTICAL"]),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Preset angle image rotation interface.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        rotation (str): Preset rotation direction.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Preset angle rotated image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[rotate_preset] Input MIME: {detected_in_mime}")  

        result = await service.rotate_preset(contents, rotation)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[rotate_preset] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{rotation}"  
        final_filename = generate_business_filename(fileInput.filename, "rotate_preset", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in rotate_preset", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  

@router.post("/rotate/apply-perspective-transform")  
async def rotate_perspective(  
    fileInput: UploadFile = File(..., description="Uploaded image file"),  
    top_left_x: float = Body(..., description="Top-left corner x coordinate"),  
    top_left_y: float = Body(..., description="Top-left corner y coordinate"),  
    top_right_x: float = Body(..., description="Top-right corner x coordinate"),  
    top_right_y: float = Body(..., description="Top-right corner y coordinate"),  
    bottom_right_x: float = Body(..., description="Bottom-right corner x coordinate"),  
    bottom_right_y: float = Body(..., description="Bottom-right corner y coordinate"),  
    bottom_left_x: float = Body(..., description="Bottom-left corner x coordinate"),  
    bottom_left_y: float = Body(..., description="Bottom-left corner y coordinate"),  
    outputWidth: Optional[int] = Body(1, gt=0, description="Output image width"),  
    outputHeight: Optional[int] = Body(1, gt=0, description="Output image height"),  
    background_tasks: BackgroundTasks = BackgroundTasks  
):  
    """
    Advanced perspective transformation interface.
    Perform perspective transformation on uploaded image based on provided four corner points and output dimensions.
    Parameters:
        fileInput (UploadFile): Uploaded image file.
        top_left_x, top_left_y, top_right_x, top_right_y, bottom_right_x, bottom_right_y, bottom_left_x, bottom_left_y (float): Float coordinates.
        outputWidth (int): Output image width.
        outputHeight (int): Output image height.
        background_tasks (BackgroundTasks): Background tasks object.
    Returns:
        FileResponse: Perspective transformed image file response.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")  
        detected_in_mime = magic.Magic(mime=True).from_buffer(contents)  
        logger.info(f"[rotate_perspective] Input MIME: {detected_in_mime}")  

        # Construct perspective transformation corner point list
        transform_points = [  
            {"x": top_left_x, "y": top_left_y},  
            {"x": top_right_x, "y": top_right_y},  
            {"x": bottom_right_x, "y": bottom_right_y},  
            {"x": bottom_left_x, "y": bottom_left_y}  
        ]  

        result = await service.rotate_perspective(contents, transform_points, outputWidth, outputHeight)  

        detected_out_mime = magic.Magic(mime=True).from_buffer(result)  
        logger.info(f"[rotate_perspective] Output MIME: {detected_out_mime}")  
        extension = mime_ext_map.get(detected_out_mime.lower(), ".dat")  

        key_params = f"{top_left_x}_{top_left_y}_{outputWidth}_{outputHeight}"  
        final_filename = generate_business_filename(fileInput.filename, "rotate_perspective", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(tmp_path, filename=final_filename, media_type=detected_out_mime or "application/octet-stream")  
    except Exception as e:  
        logger.error("Error in rotate_perspective", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  