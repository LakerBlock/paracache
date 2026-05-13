import os  
import tempfile  
import uuid  
import logging  
from pathlib import Path  
from typing import Optional  

import magic  
from fastapi import APIRouter, BackgroundTasks, Body, File, HTTPException, UploadFile  
from fastapi.responses import FileResponse, JSONResponse  

from services.audio_manipulation_service import AudioManipulationService  

logger = logging.getLogger("AudioManipulation")
logging.basicConfig(level=logging.INFO)
mime_detector = magic.Magic(mime=True)

audio_mime_ext_map = {
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/aac": ".aac",
    "audio/ogg": ".ogg",
    "audio/flac": ".flac"
}

video_mime_ext_map = {
    "video/mp4": ".mp4",
    "video/x-msvideo": ".avi",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
    "video/x-matroska": ".mkv"
}

def get_audio_media_type(format: str) -> str:
    """Get media type based on output audio format."""
    format_to_media = {
        "MP3": "audio/mpeg",
        "WAV": "audio/wav",
        "AAC": "audio/aac",
        "OGG": "audio/ogg",
        "FLAC": "audio/flac"
    }
    return format_to_media.get(format.upper(), "audio/mpeg")

def get_video_media_type(format: str) -> str:
    """Get media type based on output video format."""
    format_to_media = {
        "MP4": "video/mp4",
        "AVI": "video/x-msvideo",
        "MOV": "video/quicktime",
        "WEBM": "video/webm",
        "MKV": "video/x-matroska"
    }
    return format_to_media.get(format.upper(), "video/mp4")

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

def generate_filename(original_filename: str, operation: str, key_params: str, ext: str) -> str:
    """Generate business filename with original stem, operation type, key info and random ID."""
    original_stem = sanitize_filename_part(Path(original_filename).stem[:20] if original_filename else "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{ext}"

service = AudioManipulationService()

router = APIRouter(prefix="/api/v1/video", tags=["Audio Manipulation"])  

@router.post("/extract-audio-track")  
async def extract_audio(  
    fileInput: UploadFile = File(..., description="Input video file to extract audio from"),  
    audioFormat: Optional[str] = Body("MP3", description="Output audio format", enum=["MP3", "WAV", "AAC", "OGG", "FLAC"]),  
    audioBitrate: Optional[int] = Body(192, description="Audio bitrate in kbps"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Extract audio from video file.
    """
    try:  
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[extract_audio] Input MIME: {in_mime}")

        result = await service.extract_audio(contents, audioFormat, audioBitrate)

        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[extract_audio] Output MIME: {out_mime}")
        extension = audio_mime_ext_map.get(out_mime.lower(), f".{audioFormat.lower()}")

        final_filename = generate_filename(fileInput.filename, "extract_audio", audioFormat, extension)
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  
        
        return FileResponse(  
            tmp_path,  
            media_type=get_audio_media_type(audioFormat),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in extract_audio", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/replace-audio-track")  
async def replace_audio(  
    videoInput: UploadFile = File(..., description="Input video file to modify"),  
    audioInput: UploadFile = File(..., description="Audio file to use as new soundtrack"),  
    mixAudio: Optional[bool] = Body(False, description="Whether to mix with existing audio or completely replace it"),  
    audioVolume: Optional[float] = Body(1.0, ge=0.0, le=2.0, description="Volume adjustment factor for new audio (0.0-2.0)"),  
    outputFormat: Optional[str] = Body("MP4", description="Format of output video", enum=["MP4", "AVI", "MOV", "WEBM", "MKV"]),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Replace video audio track with new audio file.
    """
    try:  
        video_contents = await videoInput.read()  
        audio_contents = await audioInput.read()  
        if not video_contents or not audio_contents:  
            raise HTTPException(status_code=400, detail="Video or audio file is empty")
        in_video_mime = mime_detector.from_buffer(video_contents)  
        in_audio_mime = mime_detector.from_buffer(audio_contents)  
        logger.info(f"[replace_audio] Input video MIME: {in_video_mime}, audio MIME: {in_audio_mime}")  
        
        result = await service.replace_audio(video_contents, audio_contents, mixAudio, audioVolume, outputFormat)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[replace_audio] Output MIME: {out_mime}")  
        extension = video_mime_ext_map.get(out_mime.lower(), f".{outputFormat.lower()}")  
        final_filename = generate_filename(videoInput.filename, "replace_audio", f"{outputFormat}", extension)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  
        
        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(outputFormat),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in replace_audio", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/adjust-audio-volume")  
async def adjust_volume(  
    fileInput: UploadFile = File(..., description="Input video file to process"),  
    volumeFactor: float = Body(..., ge=0.0, le=2.0, description="Volume multiplier (0.0-2.0, where 1.0 is original volume)"),  
    normalizeAudio: Optional[bool] = Body(False, description="Whether to normalize audio after adjustment"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Adjust audio volume in video.
    """
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[adjust_volume] Input MIME: {in_mime}")  
        
        result = await service.adjust_volume(contents, volumeFactor, normalizeAudio)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[adjust_volume] Output MIME: {out_mime}")  
        

        file_ext = Path(fileInput.filename).suffix or ".mp4"  
        final_filename = generate_filename(fileInput.filename, "adjust_volume", f"{volumeFactor}", file_ext)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  
        
        return FileResponse(  
            tmp_path,  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in adjust_volume", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/add-background-music")  
async def add_background_music(  
    videoInput: UploadFile = File(..., description="Input video file to process"),  
    musicInput: UploadFile = File(..., description="Music file to add as background"),  
    musicVolume: Optional[float] = Body(0.3, ge=0.0, le=1.0, description="Volume of background music (0.0-1.0)"),  
    originalAudioVolume: Optional[float] = Body(1.0, ge=0.0, le=1.0, description="Volume of original audio (0.0-1.0)"),  
    loopMusic: Optional[bool] = Body(True, description="Whether to loop music if shorter than video"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Add background music to video with volume control.
    """
    try:  
        video_contents = await videoInput.read()  
        music_contents = await musicInput.read()  
        if not video_contents or not music_contents:  
            raise HTTPException(status_code=400, detail="Video or music file is empty")
        in_video_mime = mime_detector.from_buffer(video_contents)  
        in_music_mime = mime_detector.from_buffer(music_contents)  
        logger.info(f"[add_background_music] Video MIME: {in_video_mime}, Music MIME: {in_music_mime}")  
        
        result = await service.add_background_music(video_contents, music_contents, musicVolume, originalAudioVolume, loopMusic)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[add_background_music] Output MIME: {out_mime}")  
        file_ext = video_mime_ext_map.get(out_mime.lower(), Path(videoInput.filename).suffix or ".mp4")  
        final_filename = generate_filename(videoInput.filename, "add_music", f"mv{musicVolume}_ov{originalAudioVolume}", file_ext)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  
        
        return FileResponse(  
            tmp_path,  
            media_type=get_video_media_type(final_filename.split('.')[-1]),  
            filename=final_filename  
        )  
    except Exception as exc:  
        logger.error("Error in add_background_music", exc_info=True)  
        raise HTTPException(status_code=500, detail=str(exc))  

@router.post("/fade-audio")  
async def audio_fade(  
    fileInput: UploadFile = File(..., description="Input video file to process"),  
    fadeInDuration: Optional[float] = Body(2.0, ge=0.0, description="Duration of audio fade-in in seconds"),  
    fadeOutDuration: Optional[float] = Body(2.0, ge=0.0, description="Duration of audio fade-out in seconds"),  
    fadeType: str = Body("LINEAR", description="Type of fade curve to apply"),  
    background_tasks: BackgroundTasks = BackgroundTasks()  
) -> FileResponse:  
    """
    Add fade in/out effects to video audio.
    """
    valid_fade_types = ["LINEAR", "EXPONENTIAL", "LOGARITHMIC"]  
    if fadeType not in valid_fade_types:  
        return JSONResponse(  
            status_code=400,  
            content={"detail": f"Invalid fade type. Must be one of: {', '.join(valid_fade_types)}"}  
        )  
    try:  
        contents = await fileInput.read()  
        if not contents:  
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)  
        logger.info(f"[audio_fade] Input MIME: {in_mime}")  

        result = await service.apply_audio_fade(contents, fadeInDuration, fadeOutDuration, fadeType)  
        out_mime = mime_detector.from_buffer(result)  
        logger.info(f"[audio_fade] Output MIME: {out_mime}")  
        file_ext = Path(fileInput.filename).suffix or ".mp4"  
        final_filename = generate_filename(fileInput.filename, "fade_audio", f"in{fadeInDuration}_out{fadeOutDuration}_{fadeType}", file_ext)  
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:  
            tmp_file.write(result)  
            tmp_path = tmp_file.name  
        background_tasks.add_task(os.remove, tmp_path)  
        
        return FileResponse(  
            tmp_path,  
            filename=final_filename  
        )  
    except ValueError as ve:  
        logger.error("ValueError in audio_fade", exc_info=True)  
        return JSONResponse(  
            status_code=400,  
            content={"detail": str(ve)}  
        )  
    except Exception as exc:  
        logger.error("Error in audio_fade", exc_info=True)  
        return JSONResponse(  
            status_code=400,  
            content={"detail": "An error occurred while processing the audio fade effect"}  
        )  