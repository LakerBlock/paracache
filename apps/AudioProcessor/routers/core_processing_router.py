import os  
import uuid  
import tempfile  
import logging  
from pathlib import Path  

import magic  
from fastapi import APIRouter, UploadFile, File, Body, HTTPException, BackgroundTasks  
from fastapi.responses import FileResponse

from services.core_processing_service import CoreProcessingService  

logger = logging.getLogger("audio_api")
logging.basicConfig(level=logging.INFO)

mime_detector = magic.Magic(mime=True)
mime_ext_map = {
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/flac": ".flac",
    "audio/aac": ".aac",
    "audio/ogg": ".ogg"
}

def get_extension_from_mime(mime_str: str, default: str = ".dat") -> str:
    return mime_ext_map.get(mime_str.lower(), default)

def get_audio_mime_type(format: str) -> str:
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
    original_stem = sanitize_filename_part(Path(original_filename).stem or "unknown")
    operation_clean = sanitize_filename_part(operation)
    key_params_clean = sanitize_filename_part(key_params)
    rand_id = uuid.uuid4().hex[:4]
    return f"{original_stem}_{operation_clean}_{key_params_clean}_{rand_id}{extension}"

service = CoreProcessingService()
router = APIRouter()

@router.post("/convert-audio-files", summary="Convert audio files between different formats")
async def convert_audio(
    fileInput: UploadFile = File(..., description="Input audio file to be converted"),
    targetFormat: str = Body(..., description="Target audio format for conversion"),
    bitrate: int = Body(192, description="Target bitrate in kbps for the converted audio"),
    sampleRate: int = Body(44100, description="Target sample rate in Hz"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Convert audio format.

    Args:
        fileInput (UploadFile): Input audio file to be converted.
        targetFormat (str): Target audio format.
        bitrate (int): Target bitrate (kbps).
        sampleRate (int): Target sample rate (Hz).
        background_tasks (BackgroundTasks): For cleaning up temporary files after response.

    Returns:
        FileResponse: File response with business filename and correct MIME type.
    """
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        detected_in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[convert_audio] Input MIME: {detected_in_mime}")

        result = await service.convert_audio(contents, targetFormat, bitrate, sampleRate)
        detected_out_mime = mime_detector.from_buffer(result)
        logger.info(f"[convert_audio] Output MIME: {detected_out_mime}")

        extension = get_extension_from_mime(detected_out_mime, default="." + targetFormat.lower())
        final_filename = generate_business_filename(fileInput.filename, "convert", targetFormat, extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_file_path)
        return FileResponse(tmp_file_path, filename=final_filename, media_type=get_audio_mime_type(targetFormat))
    except Exception as e:
        logger.error("Error in convert_audio", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/edit/trim-audio", summary="Trim audio to extract a specific section")
async def trim_audio(
    fileInput: UploadFile = File(..., description="Input audio file to trim"),
    startTime: float = Body(..., description="Start time in seconds"),
    endTime: float = Body(..., description="End time in seconds"),
    fadeIn: float = Body(0.0, description="Fade in duration in seconds"),
    fadeOut: float = Body(0.0, description="Fade out duration in seconds"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Trim audio file.

    Args:
        fileInput (UploadFile): Input audio file to trim.
        startTime (float): Start time in seconds.
        endTime (float): End time in seconds.
        fadeIn (float): Fade in duration in seconds.
        fadeOut (float): Fade out duration in seconds.
        background_tasks (BackgroundTasks): For cleaning up temporary files.

    Returns:
        FileResponse: Trimmed audio response with business filename.
    """
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        detected_in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[trim_audio] Input MIME: {detected_in_mime}")

        result = await service.trim_audio(contents, startTime, endTime, fadeIn, fadeOut)
        detected_out_mime = mime_detector.from_buffer(result)
        logger.info(f"[trim_audio] Output MIME: {detected_out_mime}")

        extension = get_extension_from_mime(detected_out_mime, default=".mp3")
        final_filename = generate_business_filename(fileInput.filename, "trim", f"{startTime}_{endTime}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_file_path)
        return FileResponse(tmp_file_path, filename=final_filename, media_type=detected_out_mime)
    except Exception as e:
        logger.error("Error in trim_audio", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/edit/merge-audio-files", summary="Merge multiple audio files into one")
async def merge_audio(
    fileInputs: list[UploadFile] = File(..., description="Array of input audio files to merge"),
    crossfadeDuration: float = Body(0.0, description="Crossfade duration in seconds between files"),
    outputFormat: str = Body("MP3", description="Format of the merged output file"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Merge multiple audio files.

    Args:
        fileInputs (list[UploadFile]): Multiple audio files to merge.
        crossfadeDuration (float): Crossfade duration in seconds between files.
        outputFormat (str): Output format of merged file.
        background_tasks (BackgroundTasks): For deleting temporary files.

    Returns:
        FileResponse: Merged audio output with business filename.
    """
    try:
        contents_list = []
        for file in fileInputs:
            file_bytes = await file.read()
            if not file_bytes:
                raise HTTPException(status_code=400, detail="At least one uploaded file is empty")
            contents_list.append(file_bytes)
            logger.info(f"[merge_audio] Input MIME from {file.filename}: {mime_detector.from_buffer(file_bytes)}")

        result = await service.merge_audio(contents_list, crossfadeDuration, outputFormat)
        detected_out_mime = mime_detector.from_buffer(result)
        logger.info(f"[merge_audio] Output MIME: {detected_out_mime}")

        extension = get_extension_from_mime(detected_out_mime, default="." + outputFormat.lower())
        final_filename = generate_business_filename("merge", "merge", f"{crossfadeDuration}_{outputFormat}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_file_path)
        return FileResponse(tmp_file_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in merge_audio", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/segment/split-audio", summary="Split an audio file into segments")
async def split_audio(
    fileInput: UploadFile = File(..., description="Input audio file to be segmented"),
    segmentDuration: float = Body(..., description="Duration in seconds for each segment"),
    overlapDuration: float = Body(0.0, description="Optional overlap duration in seconds between segments"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Split audio file into segments and package as ZIP file for download.

    Args:
        fileInput (UploadFile): Audio file to be segmented.
        segmentDuration (float): Duration in seconds for each segment.
        overlapDuration (float): Overlap duration in seconds between segments.
        background_tasks (BackgroundTasks): For cleaning up temporary files.

    Returns:
        FileResponse: ZIP file response with business filename.
    """
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        detected_in_mime = mime_detector.from_buffer(contents)
        logger.info(f"[split_audio] Input MIME: {detected_in_mime}")

        original_filename = Path(fileInput.filename).stem if fileInput.filename else "audio"
        zip_data = await service.split_audio(contents, segmentDuration, overlapDuration)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_zip_file:
            tmp_zip_file.write(zip_data)
            zip_path = tmp_zip_file.name

        background_tasks.add_task(os.remove, zip_path)
        final_filename = generate_business_filename(original_filename, "split", f"{segmentDuration}_{overlapDuration}", ".zip")
        return FileResponse(zip_path, filename=final_filename, media_type="application/zip")
    except ValueError as e:
        logger.error("Value error in split_audio", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Error in split_audio", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to split audio: {str(e)}")

@router.post("/normalize/normalize-volume", summary="Normalize audio volume to a standard level")
async def normalize_volume(
    fileInput: UploadFile = File(..., description="Input audio file to normalize"),
    targetLevel: float = Body(-3.0, description="Target dB level for normalization"),
    normalizationType: str = Body("LUFS", description="Type of normalization"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Normalize audio volume.

    Args:
        fileInput (UploadFile): Audio file to normalize.
        targetLevel (float): Target dB level.
        normalizationType (str): Type of normalization.
        background_tasks (BackgroundTasks): For deleting temporary files.

    Returns:
        FileResponse: Normalized audio response with business filename.
    """
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        logger.info(f"[normalize_volume] Input MIME: {mime_detector.from_buffer(contents)}")

        result = await service.normalize_volume(contents, targetLevel, normalizationType)
        detected_out_mime = mime_detector.from_buffer(result)
        logger.info(f"[normalize_volume] Output MIME: {detected_out_mime}")

        extension = get_extension_from_mime(detected_out_mime, default=os.path.splitext(fileInput.filename)[1] or ".mp3")
        final_filename = generate_business_filename(fileInput.filename, "normalize", f"{targetLevel}_{normalizationType}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_file_path)
        return FileResponse(tmp_file_path, filename=final_filename, media_type=detected_out_mime)
    except Exception as e:
        logger.error("Error in normalize_volume", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/channel/convert-channels", summary="Convert audio between mono and stereo")
async def convert_channel(
    fileInput: UploadFile = File(..., description="Input audio file for channel conversion"),
    targetChannels: str = Body(..., description="Desired channel configuration"),
    mixingMethod: str = Body("AVERAGE", description="Method for converting stereo to mono"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Convert audio channels.

    Args:
        fileInput (UploadFile): Audio file to process.
        targetChannels (str): Target channel configuration.
        mixingMethod (str): Mixing method.
        background_tasks (BackgroundTasks): For deleting temporary files.

    Returns:
        FileResponse: Channel converted audio response with business filename.
    """
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        logger.info(f"[convert_channel] Input MIME: {mime_detector.from_buffer(contents)}")

        result = await service.convert_channel(contents, targetChannels, mixingMethod)
        detected_out_mime = mime_detector.from_buffer(result)
        logger.info(f"[convert_channel] Output MIME: {detected_out_mime}")

        extension = get_extension_from_mime(detected_out_mime, default=os.path.splitext(fileInput.filename)[1] or ".mp3")
        final_filename = generate_business_filename(fileInput.filename, "channel", targetChannels, extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_file_path)
        return FileResponse(tmp_file_path, filename=final_filename, media_type=detected_out_mime)
    except Exception as e:
        logger.error("Error in convert_channel", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/compress/optimize-compression", summary="Optimize audio compression while maintaining quality")
async def optimize_compression(
    fileInput: UploadFile = File(..., description="Input audio file to compress"),
    qualityLevel: float = Body(0.7, description="Quality level (0.0-1.0, where 1.0 is highest)"),
    targetSizeMB: float = Body(0.0, description="Approximate target file size in MB"),
    outputFormat: str = Body("MP3", description="Format for the compressed output"),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Optimize audio compression.

    Args:
        fileInput (UploadFile): Audio file to compress.
        qualityLevel (float): Quality level (0.0-1.0).
        targetSizeMB (float): Target file size in MB.
        outputFormat (str): Output format.
        background_tasks (BackgroundTasks): For deleting temporary files.

    Returns:
        FileResponse: Compression optimized audio response with business filename.
    """
    try:
        contents = await fileInput.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        logger.info(f"[optimize_compression] Input MIME: {mime_detector.from_buffer(contents)}")

        result = await service.optimize_compression(contents, qualityLevel, targetSizeMB, outputFormat)
        detected_out_mime = mime_detector.from_buffer(result)
        logger.info(f"[optimize_compression] Output MIME: {detected_out_mime}")

        extension = get_extension_from_mime(detected_out_mime, default="." + outputFormat.lower())
        final_filename = generate_business_filename(fileInput.filename, "compress", f"{qualityLevel}_{targetSizeMB}_{outputFormat}", extension)

        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp_file:
            tmp_file.write(result)
            tmp_file_path = tmp_file.name

        background_tasks.add_task(os.remove, tmp_file_path)
        return FileResponse(tmp_file_path, filename=final_filename, media_type=get_audio_mime_type(outputFormat))
    except Exception as e:
        logger.error("Error in optimize_compression", exc_info=True)
        raise HTTPException(status_code=400, detail=str(e))