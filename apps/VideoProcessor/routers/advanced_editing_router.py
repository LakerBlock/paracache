import os  
import tempfile  
import uuid  
import logging  
from pathlib import Path  
from typing import List, Optional  

import magic  
from fastapi import APIRouter, BackgroundTasks, Body, File, HTTPException, UploadFile  
from fastapi.responses import FileResponse  

from services.advanced_editing_service import AdvancedEditingService  

# Initialize logger and MIME detector
logger = logging.getLogger("AdvancedEditing")
logging.basicConfig(level=logging.INFO)
mime_detector = magic.Magic(mime=True)

# MIME to video suffix mapping table, supports extension
video_mime_ext_map = {  
    "video/mp4": ".mp4",  
    "video/x-msvideo": ".avi",  
    "video/quicktime": ".mov",  
    "video/webm": ".webm",  
    "video/x-matroska": ".mkv"  
}  

def get_media_type(format: str = "MP4") -> str:
    """
    Get media type based on format.

    Args:
        format (str): Format string.

    Returns:
        str: Corresponding media type.
    """
    format_map = {  
        "MP4": "video/mp4",  
        "AVI": "video/x-msvideo",  
        "MOV": "video/quicktime",  
        "WEBM": "video/webm",  
        "MKV": "video/x-matroska",  
        "FLV": "video/x-flv"  
    }  
    return format_map.get(format.upper(), "application/octet-stream")  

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

    Filename format:
      {originalStem}_{operation}_{keyParams}_{randomID}{extension}

    Args:
        original_filename (str): Original filename.
        operation (str): Operation type.
        key_params (str): Key parameter information.
        extension (str): File extension.

    Returns:
        str: Generated filename.
    """
    original_stem = sanitize_filename_part(Path(original_filename).stem[:20] if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

# Create AdvancedEditing service instance
service = AdvancedEditingService()

# Router, prefix consistent with API JSON definition
router = APIRouter(prefix="/api/v1/video", tags=["Advanced Editing"])

@router.post("/add-video-text")  
async def add_text_overlay(  
    fileInput: UploadFile = File(..., description="Input video file to process."),  
    text: str = Body(..., description="Text content to display"),  
    startTime: float = Body(0.0, description="Start time in seconds for text display"),  
    endTime: float = Body(0.0, description="End time in seconds for text display (0 means end of video)"),  
    fontName: str = Body("Arial", description="Font to use for text"),  
    fontSize: int = Body(32, description="Font size in points"),  
    textColor: str = Body("white", description="Color of text (hex code or color name)"),  
    position: str = Body("BOTTOM", description="Position of text overlay", enum=["TOP", "BOTTOM", "CENTER", "CUSTOM"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Add text overlay or subtitle to video interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        text (str): Text to display.
        startTime (float): Text display start time.
        endTime (float): Text display end time (0 means end of video).
        fontName (str): Font to use.
        fontSize (int): Font size.
        textColor (str): Text color.
        position (str): Display position.
        background_tasks (BackgroundTasks): Background tasks object for deleting temporary files.

    Returns:
        FileResponse: Processed video file response with business filename and correct suffix.
    """
    try:  
        # Validate position parameter
        valid_positions = ["TOP", "BOTTOM", "CENTER", "CUSTOM"]  
        if position not in valid_positions:  
            raise HTTPException(status_code=400, detail=f"Invalid position: {position}. Must be one of {valid_positions}")  
        
        # 1. Read and detect uploaded video file MIME
        video_bytes = await fileInput.read()  
        if not video_bytes:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        in_mime = mime_detector.from_buffer(video_bytes)  
        logger.info(f"[add_text_overlay] Input MIME: {in_mime}")  

        # 2. Call service layer to execute text overlay processing
        result = await service.add_text_overlay(  
            video_bytes=video_bytes,  
            text=text,  
            start_time=startTime,  
            end_time=endTime,  
            font_name=fontName,  
            font_size=fontSize,  
            text_color=textColor,  
            position=position  
        )  

        # 3. Output file MIME detection
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[add_text_overlay] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # 4. Generate business filename (take first 10 characters of text as key information)
        key_params = f"{text[:10]}_st{startTime}_et{endTime}"  
        final_filename = generate_filename(fileInput.filename, "add_video_text", key_params, extension)  

        # 5. Write to temporary file and register background deletion task
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            media_type=get_media_type(extension.replace(".", "")),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in add_text_overlay", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/create-video-pictureinpicture")  
async def create_picture_in_picture(  
    mainVideo: UploadFile = File(..., description="Main (background) video file."),  
    pipVideo: UploadFile = File(..., description="Picture-in-picture (overlay) video file."),  
    pipPosition: str = Body("BOTTOM_RIGHT", description="Position of the PiP video", enum=["TOP_LEFT", "TOP_RIGHT", "BOTTOM_LEFT", "BOTTOM_RIGHT", "CENTER"]),  
    pipSize: float = Body(0.25, description="Size of PiP as fraction of main video (0.1-0.5)"),  
    startTime: float = Body(0.0, description="Start time in seconds for PiP effect"),  
    endTime: float = Body(0.0, description="End time in seconds for PiP effect (0 means end of video)"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Create picture-in-picture effect interface.

    Args:
        mainVideo (UploadFile): Main video file.
        pipVideo (UploadFile): Picture-in-picture video file.
        pipPosition (str): Picture-in-picture position.
        pipSize (float): Picture-in-picture size ratio.
        startTime (float): Picture-in-picture start time.
        endTime (float): Picture-in-picture end time (0 means end of video).
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return picture-in-picture processed video response.
    """
    try:  
        # Validate size parameter
        if pipSize < 0.1 or pipSize > 0.5:  
            raise HTTPException(status_code=400, detail=f"Invalid size: {pipSize}. Must be between 0.1 and 0.5")  

        # 1. Read and detect uploaded video file MIME
        main_video_bytes = await mainVideo.read()  
        pip_video_bytes = await pipVideo.read()  
        if not main_video_bytes or not pip_video_bytes:  
            raise HTTPException(status_code=400, detail="Uploaded video file is empty")
        logger.info("[create_picture_in_picture] Read main and PiP video")  

        # 2. Call service layer to handle picture-in-picture effect
        result = await service.create_picture_in_picture(  
            main_video_bytes=main_video_bytes,  
            pip_video_bytes=pip_video_bytes,  
            pip_position=pipPosition,  
            pip_size=pipSize,  
            start_time=startTime,  
            end_time=endTime  
        )  

        # 3. Output file MIME detection
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[create_picture_in_picture] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # 4. Generate business filename
        key_params = f"{pipPosition}_s{pipSize}_st{startTime}_et{endTime}"  
        final_filename = generate_filename(mainVideo.filename, "create_video_pictureinpicture", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            media_type=get_media_type(extension.replace(".", "")),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in create_picture_in_picture", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/reverse-video")  
async def reverse_video(  
    fileInput: UploadFile = File(..., description="Input video file to reverse."),  
    reverseAudio: bool = Body(True, description="Whether to reverse audio too"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Create video reverse version interface.

    Args:
        fileInput (UploadFile): Uploaded video file.
        reverseAudio (bool): Whether to reverse audio simultaneously.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return reversed video file response.
    """
    try:  
        # 1. Read and detect uploaded file
        video_bytes = await fileInput.read()  
        if not video_bytes:  
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        logger.info("[reverse_video] Read input video")  

        # 2. Call service layer for video reverse processing
        result = await service.reverse_video(  
            video_bytes=video_bytes,  
            reverse_audio=reverseAudio  
        )  

        # 3. Output MIME detection
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[reverse_video] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # 4. Generate business filename
        key_params = f"audio_{reverseAudio}"  
        final_filename = generate_filename(fileInput.filename, "reverse_video", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            media_type=get_media_type(extension.replace(".", "")),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in reverse_video", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/splitscreen-video")  
async def create_splitscreen(  
    fileInputs: List[UploadFile] = File(..., description="Array of input video files for split screen (2-4 videos)."),  
    layout: str = Body("HORIZONTAL_2", description="Split-screen layout configuration", enum=["HORIZONTAL_2", "VERTICAL_2", "QUAD"]),  
    borderWidth: int = Body(2, description="Width of borders between videos in pixels"),  
    borderColor: str = Body("black", description="Color of borders (hex code or color name)"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Create split-screen composite video interface.

    Args:
        fileInputs (List[UploadFile]): Array of uploaded multiple video files (2-4 files).
        layout (str): Split-screen layout.
        borderWidth (int): Separator border width.
        borderColor (str): Border color.
        background_tasks (BackgroundTasks): Background tasks object.

    Returns:
        FileResponse: Return split-screen processed video file response.
    """
    try:  
        # 1. Validate file count
        if len(fileInputs) < 2 or len(fileInputs) > 4:  
            raise HTTPException(status_code=400, detail="Split screen requires 2-4 videos")  
        
        # 2. Read all uploaded files
        video_bytes_list = []  
        for video_file in fileInputs:  
            video_bytes = await video_file.read()  
            if not video_bytes:  
                raise HTTPException(status_code=400, detail="Empty video file exists")
            video_bytes_list.append(video_bytes)  
        logger.info("[create_splitscreen] Read input videos")  

        # 3. Call service layer for split-screen processing
        result = await service.create_splitscreen(  
            video_bytes_list=video_bytes_list,  
            layout=layout,  
            border_width=borderWidth,  
            border_color=borderColor  
        )  

        # 4. Output MIME detection
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[create_splitscreen] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), ".mp4")  

        # 5. Generate business filename
        key_params = f"{layout}_bw{borderWidth}_{borderColor}"  
        final_filename = generate_filename("splitscreen", "splitscreen_video", key_params, extension)  

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  

        return FileResponse(  
            path=tmp_path,  
            media_type=get_media_type(extension.replace(".", "")),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in create_splitscreen", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  