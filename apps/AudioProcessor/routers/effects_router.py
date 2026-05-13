import os  
import uuid  
import tempfile  
import logging  
from pathlib import Path  
from typing import Optional  

import magic  
from fastapi import APIRouter, UploadFile, File, Body, HTTPException, BackgroundTasks  
from fastapi.responses import FileResponse  
from services.effects_service import EffectsService  

logger = logging.getLogger("effects")
logging.basicConfig(level=logging.INFO)

mime_detector = magic.Magic(mime=True)
mime_ext_map = {
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/flac": ".flac",
    "audio/aac": ".aac",
    "audio/ogg": ".ogg"
}

def get_audio_mime_type(format: str) -> str:
    """
    Get MIME type based on audio format.
    """
    format = format.upper()
    mime_types = {
        "MP3": "audio/mpeg",
        "WAV": "audio/wav",
        "FLAC": "audio/flac",
        "AAC": "audio/aac",
        "OGG": "audio/ogg"
    }
    return mime_types.get(format, "application/octet-stream")

def get_extension_from_mime(mime_str: str, default: str) -> str:
    """
    Get file extension from MIME string, use default if not found.
    """
    return mime_ext_map.get(mime_str.lower(), default)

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

service = EffectsService()
router = APIRouter()

@router.post("/denoise-audio", summary="Reduce noise and enhance audio quality")
async def denoise_audio(
    fileInput: UploadFile = File(..., description="Input audio file to be denoised"),
    noiseReductionLevel: float = Body(0.5, ge=0.0, le=1.0, description="Strength of noise reduction (0.0-1.0)"),
    preserveVoice: bool = Body(True, description="Preserve voice frequencies during denoise"),
    outputFormat: str = Body("WAV", description="Optional output audio format",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Reduce noise and enhance audio quality."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[denoise_audio] Input MIME: {in_mime}")

        result = await service.denoise_audio(contents, noiseReductionLevel, preserveVoice, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[denoise_audio] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "denoise", f"{noiseReductionLevel}_{preserveVoice}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in denoise_audio", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))
    
@router.post("/apply-reverb", summary="Apply reverb effect to the audio")
async def add_reverb(
    fileInput: UploadFile = File(..., description="Input audio file for reverb effect"),
    reverbLevel: float = Body(0.5, ge=0.0, le=1.0, description="Intensity of reverb (0.0-1.0)"),
    outputFormat: str = Body("WAV", description="Optional output format after applying reverb",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Apply reverb effect to audio."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[apply-reverb] Input MIME: {in_mime}")

        result = await service.add_reverb(contents, reverbLevel, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[apply-reverb] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "reverb", f"{reverbLevel}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in add_reverb", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/shift-pitch", summary="Adjust the pitch of the audio file")
async def shift_pitch(
    fileInput: UploadFile = File(..., description="Input audio file for pitch shifting"),
    semitones: float = Body(..., description="Number of semitones to shift (positive for higher pitch, negative for lower)"),
    outputFormat: str = Body("WAV", description="Optional output format after pitch shifting",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Adjust audio pitch."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[shift_pitch] Input MIME: {in_mime}")

        result = await service.shift_pitch(contents, semitones, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[shift_pitch] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "pitch", f"{semitones}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in shift_pitch", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/change-tempo", summary="Change the tempo of the audio without altering the pitch")
async def change_tempo(
    fileInput: UploadFile = File(..., description="Input audio file for tempo adjustment"),
    tempoFactor: float = Body(..., gt=0.0, description="Factor to adjust tempo (e.g., 1.2 for 20% faster)"),
    outputFormat: str = Body("WAV", description="Optional output format after tempo change",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Change audio tempo without altering pitch."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[change_tempo] Input MIME: {in_mime}")

        result = await service.change_tempo(contents, tempoFactor, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[change_tempo] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "tempo", f"{tempoFactor}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in change_tempo", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/apply-fade", summary="Apply fade in and fade out effects to the audio")
async def apply_fade(
    fileInput: UploadFile = File(..., description="Input audio file for fade effects"),
    fadeInDuration: float = Body(0.0, ge=0.0, description="Fade in duration in seconds"),
    fadeOutDuration: float = Body(0.0, ge=0.0, description="Fade out duration in seconds"),
    outputFormat: str = Body("WAV", description="Optional output format after fade effects",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Apply fade in and fade out effects to audio."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[apply_fade] Input MIME: {in_mime}")

        result = await service.apply_fade(contents, fadeInDuration, fadeOutDuration, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[apply_fade] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "fade", f"{fadeInDuration}_{fadeOutDuration}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in apply_fade", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/silence/remove-silence", summary="Remove silent segments from an audio file")
async def remove_silence(
    fileInput: UploadFile = File(..., description="Input audio file for silence removal"),
    silenceThreshold: float = Body(-40.0, description="Volume threshold in dB for silence"),
    minSilenceDuration: float = Body(0.5, gt=0.0, description="Minimum duration in seconds to treat as silence"),
    outputFormat: str = Body("WAV", description="Optional output format after silence removal",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Remove silent segments from audio."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[remove_silence] Input MIME: {in_mime}")

        result = await service.remove_silence(contents, silenceThreshold, minSilenceDuration, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[remove_silence] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "removeSilence", f"{silenceThreshold}_{minSilenceDuration}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in remove_silence", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/apply-equalizer", summary="Adjust frequency bands to equalize the audio")
async def equalize_audio(
    fileInput: UploadFile = File(..., description="Input audio file for equalization"),
    lowGain: float = Body(0.0, description="Gain adjustment for low frequencies (in dB)"),
    midGain: float = Body(0.0, description="Gain adjustment for mid frequencies (in dB)"),
    highGain: float = Body(0.0, description="Gain adjustment for high frequencies (in dB)"),
    outputFormat: str = Body("WAV", description="Optional output format after equalization",
                             enum=["MP3", "WAV", "FLAC", "AAC", "OGG"]),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Adjust audio frequency equalization."""
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[apply-equalizer] Input MIME: {in_mime}")

        result = await service.equalize_audio(contents, lowGain, midGain, highGain, outputFormat)
        out_mime = mime_detector.from_buffer(result)
        logger.info(f"[apply-equalizer] Output MIME: {out_mime}")
        extension = get_extension_from_mime(out_mime, default=f".{outputFormat.lower()}")
        final_filename = generate_business_filename(fileInput.filename, "equalizer", f"{lowGain}_{midGain}_{highGain}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_path)
        return FileResponse(tmp_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in equalize_audio", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))