import os  
import uuid  
import tempfile  
import logging  
from pathlib import Path  
from typing import Dict, Any, Optional  

import magic  
from fastapi import APIRouter, UploadFile, File, Body, HTTPException, BackgroundTasks  
from fastapi.responses import FileResponse

from services.metadata_visualization_service import MetadataVisualizationService  

logger = logging.getLogger("metadata_visualization")
logging.basicConfig(level=logging.INFO)

mime_detector = magic.Magic(mime=True)
mime_ext_map = {
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/flac": ".flac",
    "audio/aac": ".aac",
    "audio/ogg": ".ogg"
}

def get_extension_from_mime(mime_str: str, default: str) -> str:
    """Get file extension from detected MIME type, return default if unknown."""
    return mime_ext_map.get(mime_str.lower(), default)

def get_audio_mime_type(format: str) -> str:
    """Get MIME type based on audio format."""
    format = format.upper()
    mime_types = {
        "MP3": "audio/mpeg",
        "WAV": "audio/wav",
        "FLAC": "audio/flac",
        "AAC": "audio/aac",
        "OGG": "audio/ogg"
    }
    return mime_types.get(format, "application/octet-stream")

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
    Generate business filename in format {original_stem}_{operation}_{keyParams}_{randomID}{extension}.
    """
    stem = sanitize_filename_part(Path(original_filename).stem if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

service = MetadataVisualizationService()
router = APIRouter()

@router.post("/metadata/read-metadata", summary="Read metadata from an audio file")
async def read_metadata(
    fileInput: UploadFile = File(..., description="Input audio file to read metadata from"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Read metadata from audio file and return as text file."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[read_metadata] Input MIME: {in_mime}")

        metadata = await service.read_metadata(contents)

        import json
        metadata_text = json.dumps(metadata, indent=2, ensure_ascii=False)
        metadata_bytes = metadata_text.encode('utf-8')

        key_params = "metadata"
        final_filename = generate_business_filename(fileInput.filename, "read_metadata", key_params, ".txt")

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
        logger.error("Error in read_metadata", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/metadata/edit-metadata", summary="Edit metadata of an audio file")  
async def edit_metadata(  
    fileInput: UploadFile = File(..., description="Input audio file to edit metadata"),  
    title: Optional[str] = Body(None, description="Title of the track"),  
    artist: Optional[str] = Body(None, description="Artist name"),  
    album: Optional[str] = Body(None, description="Album name"),  
    year: Optional[str] = Body(None, description="Release year"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """Edit audio file metadata."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[edit_metadata] Input MIME: {in_mime}")

        metadata: Dict[str, Any] = {}
        if title is not None:
            metadata["title"] = title
        if artist is not None:
            metadata["artist"] = artist
        if album is not None:
            metadata["album"] = album
        if year is not None:
            metadata["year"] = year

        result = await service.edit_metadata(contents, metadata)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[edit_metadata] Output MIME: {out_mime}")
        default_ext = os.path.splitext(fileInput.filename)[1] if fileInput.filename else ".mp3"
        extension = get_extension_from_mime(out_mime, default=default_ext)
        key_params = f"{title or ''}_{artist or ''}_{album or ''}_{year or ''}"
        final_filename = generate_business_filename(fileInput.filename, "editMetadata", key_params, extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, media_type=fileInput.content_type, filename=final_filename)
    except Exception as e:
        logger.error("Error in edit_metadata", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/visualization/generate-waveform", summary="Generate a waveform image of the audio file")  
async def generate_waveform(  
    fileInput: UploadFile = File(..., description="Input audio file to generate waveform"),  
    width: int = Body(800, gt=0, description="Width of the waveform image in pixels"),  
    height: int = Body(400, gt=0, description="Height of the waveform image in pixels"),  
    color: str = Body("blue", description="Color of the waveform"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
):  
    """Generate waveform image from audio file."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[generate_waveform] Input MIME: {in_mime}")

        waveform_image = await service.generate_waveform(contents, width, height, color)
        extension = ".png"
        original_stem = sanitize_filename_part(Path(fileInput.filename).stem if fileInput.filename else "audio")
        key_params = f"waveform_{width}x{height}"
        final_filename = generate_business_filename(fileInput.filename, "waveform", key_params, extension)
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(waveform_image)  
            tmp_path = tmp_file.name  
        
        background_tasks.add_task(os.remove, tmp_path)  
        return FileResponse(tmp_path, media_type="image/png", filename=final_filename)  
    except Exception as e:  
        logger.error("Error in generate_waveform", exc_info=True)  
        raise HTTPException(status_code=400, detail=str(e))  