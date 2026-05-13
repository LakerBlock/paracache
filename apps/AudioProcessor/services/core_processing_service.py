import io
import uuid
from pydub import AudioSegment
import zipfile

class CoreProcessingService:  
    async def convert_audio(self, audio_bytes: bytes, targetFormat: str, bitrate: int = 192, sampleRate: int = 44100) -> bytes:
        """
        Convert audio format.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            targetFormat (str): Target audio format like "MP3", "WAV", "FLAC", "AAC", "OGG".
            bitrate (int): Target bitrate (kbps).
            sampleRate (int): Target sample rate (Hz).

        Returns:
            bytes: Converted audio byte stream.

        Raises:
            ValueError: If conversion fails.
        """
        valid_formats = ["mp3", "wav", "flac", "aac", "ogg"]
        if targetFormat.lower() not in valid_formats:
            raise ValueError(f"Unsupported format: {targetFormat}. Supported formats are: {', '.join(valid_formats)}")

        if bitrate <= 0:
            raise ValueError(f"Invalid bitrate: {bitrate}. Bitrate must be positive.")

        if sampleRate <= 0:
            raise ValueError(f"Invalid sample rate: {sampleRate}. Sample rate must be positive.")

        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
        except Exception as e:
            raise ValueError(f"Failed to load audio file: {str(e)}")

        audio = audio.set_frame_rate(sampleRate)
        out_io = io.BytesIO()
        audio.export(out_io, format=targetFormat.lower(), bitrate=f"{bitrate}k")
        return out_io.getvalue()

    async def trim_audio(self, audio_bytes: bytes, startTime: float, endTime: float, fadeIn: float = 0.0, fadeOut: float = 0.0) -> bytes:
        """
        Trim audio file.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            startTime (float): Start time in seconds.
            endTime (float): End time in seconds.
            fadeIn (float): Fade in duration in seconds.
            fadeOut (float): Fade out duration in seconds.

        Returns:
            bytes: Trimmed audio byte stream.

        Raises:
            ValueError: If trimming fails.
        """
        if startTime < 0:
            raise ValueError(f"Start time cannot be negative: {startTime}")

        if endTime <= startTime:
            raise ValueError(f"End time ({endTime}) must be greater than start time ({startTime})")

        if fadeIn < 0:
            raise ValueError(f"Fade in duration cannot be negative: {fadeIn}")

        if fadeOut < 0:
            raise ValueError(f"Fade out duration cannot be negative: {fadeOut}")

        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))

            duration_ms = len(audio)
            if startTime * 1000 >= duration_ms:
                raise ValueError(f"Start time ({startTime}s) exceeds audio duration ({duration_ms/1000}s)")

            if endTime * 1000 > duration_ms:
                raise ValueError(f"End time ({endTime}s) exceeds audio duration ({duration_ms/1000}s)")

            trimmed = audio[startTime * 1000:endTime * 1000]

            if fadeIn > 0:
                trimmed = trimmed.fade_in(int(fadeIn * 1000))
            if fadeOut > 0:
                trimmed = trimmed.fade_out(int(fadeOut * 1000))

            out_io = io.BytesIO()
            trimmed.export(out_io, format="mp3")
            return out_io.getvalue()
        except Exception as e:
            raise ValueError(f"Failed to trim audio: {str(e)}")

    async def merge_audio(self, audio_bytes_list: list, crossfadeDuration: float = 0.0, outputFormat: str = "MP3") -> bytes:
        """
        Merge multiple audio files.

        Args:
            audio_bytes_list (list): List of input audio byte streams.
            crossfadeDuration (float): Crossfade duration in seconds between audio files.
            outputFormat (str): Output format of merged audio.

        Returns:
            bytes: Merged audio byte stream.

        Raises:
            ValueError: If merging fails.
        """
        if not audio_bytes_list or len(audio_bytes_list) < 1:
            raise ValueError("At least one audio file is required for merging")

        if crossfadeDuration < 0:
            raise ValueError(f"Crossfade duration cannot be negative: {crossfadeDuration}")

        valid_formats = ["mp3", "wav", "flac", "aac", "ogg"]
        if outputFormat.lower() not in valid_formats:
            raise ValueError(f"Unsupported format: {outputFormat}. Supported formats are: {', '.join(valid_formats)}")

        try:
            merged = None
            for audio_bytes in audio_bytes_list:
                audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
                if merged is None:
                    merged = audio
                else:
                    if crossfadeDuration > 0:
                        merged = merged.append(audio, crossfade=int(crossfadeDuration * 1000))
                    else:
                        merged += audio

            if merged is None:
                raise ValueError("Failed to merge audio files")

            out_io = io.BytesIO()
            merged.export(out_io, format=outputFormat.lower())
            return out_io.getvalue()
        except Exception as e:
            raise ValueError(f"Failed to merge audio files: {str(e)}")

    async def split_audio(self, audio_bytes: bytes, segmentDuration: float, overlapDuration: float = 0.0) -> bytes:
        """
        Split audio file into segments and package as zip file.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            segmentDuration (float): Duration of each segment in seconds.
            overlapDuration (float): Overlap duration in seconds between segments.

        Returns:
            bytes: ZIP file byte stream containing all audio segments

        Raises:
            ValueError: If splitting fails.
        """
        if segmentDuration <= 0:
            raise ValueError(f"Segment duration must be positive: {segmentDuration}")

        if overlapDuration < 0:
            raise ValueError(f"Overlap duration cannot be negative: {overlapDuration}")

        if overlapDuration >= segmentDuration:
            raise ValueError(f"Overlap duration ({overlapDuration}) must be less than segment duration ({segmentDuration})")

        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
            segment_ms = segmentDuration * 1000
            overlap_ms = overlapDuration * 1000

            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w') as zipf:
                total_duration = len(audio)
                start = 0
                segment_number = 1

                while start < total_duration:
                    end = min(start + segment_ms, total_duration)
                    segment = audio[start:end]

                    segment_io = io.BytesIO()
                    segment.export(segment_io, format="mp3")
                    segment_io.seek(0)

                    zipf.writestr(f"example1_split_seg{segment_number}__{uuid.uuid4().hex[:4]}.mp3", segment_io.getvalue())

                    start += segment_ms - overlap_ms
                    segment_number += 1

            zip_buffer.seek(0)
            return zip_buffer.getvalue()
        except Exception as e:
            raise ValueError(f"Failed to split audio: {str(e)}")

    async def normalize_volume(self, audio_bytes: bytes, targetLevel: float = -3.0, normalizationType: str = "LUFS") -> bytes:
        """
        Normalize audio volume.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            targetLevel (float): Target volume level in dB.
            normalizationType (str): Normalization type, currently supports simple dBFS adjustment.

        Returns:
            bytes: Volume normalized audio byte stream.

        Raises:
            ValueError: If normalization fails.
        """
        if targetLevel > 0:
            raise ValueError(f"Target level should be negative: {targetLevel}")

        valid_types = ["LUFS", "RMS", "PEAK"]
        if normalizationType not in valid_types:
            raise ValueError(f"Invalid normalization type: {normalizationType}. Supported types: {', '.join(valid_types)}")

        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
            change_in_dBFS = targetLevel - audio.dBFS
            normalized = audio.apply_gain(change_in_dBFS)
            out_io = io.BytesIO()
            normalized.export(out_io, format="mp3")
            return out_io.getvalue()
        except Exception as e:
            raise ValueError(f"Failed to normalize audio: {str(e)}")

    async def convert_channel(self, audio_bytes: bytes, targetChannels: str, mixingMethod: str = "AVERAGE") -> bytes:
        """
        Convert audio channels.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            targetChannels (str): Target channel configuration, supports "MONO" or "STEREO".
            mixingMethod (str): Mixing method when converting to mono, currently placeholder parameter.

        Returns:
            bytes: Channel converted audio byte stream.

        Raises:
            ValueError: If conversion fails.
        """
        valid_channels = ["MONO", "STEREO"]
        if targetChannels not in valid_channels:
            raise ValueError(f"Invalid target channels: {targetChannels}. Supported values: {', '.join(valid_channels)}")

        valid_methods = ["AVERAGE", "LEFT_ONLY", "RIGHT_ONLY"]
        if mixingMethod not in valid_methods:
            raise ValueError(f"Invalid mixing method: {mixingMethod}. Supported values: {', '.join(valid_methods)}")

        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
            if targetChannels == "MONO":
                converted = audio.set_channels(1)
            else:
                converted = audio.set_channels(2)
            out_io = io.BytesIO()
            converted.export(out_io, format="mp3")
            return out_io.getvalue()
        except Exception as e:
            raise ValueError(f"Failed to convert channels: {str(e)}")

    async def optimize_compression(self, audio_bytes: bytes, qualityLevel: float = 0.7, targetSizeMB: float = 0.0, outputFormat: str = "MP3") -> bytes:
        """
        Optimize audio compression while maintaining high quality.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            qualityLevel (float): Quality factor (0.0-1.0, 1.0 is highest quality).
            targetSizeMB (float): Target file size in MB, currently placeholder parameter.
            outputFormat (str): Output format after compression.

        Returns:
            bytes: Compression optimized audio byte stream.

        Raises:
            ValueError: If compression fails.
        """
        if qualityLevel < 0 or qualityLevel > 1:
            raise ValueError(f"Quality level must be between 0.0 and 1.0: {qualityLevel}")

        if targetSizeMB < 0:
            raise ValueError(f"Target size cannot be negative: {targetSizeMB}")

        valid_formats = ["mp3", "wav", "flac", "aac", "ogg"]
        if outputFormat.lower() not in valid_formats:
            raise ValueError(f"Unsupported format: {outputFormat}. Supported formats are: {', '.join(valid_formats)}")

        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
            bitrate_val = int(320 * qualityLevel)
            out_io = io.BytesIO()
            audio.export(out_io, format=outputFormat.lower(), bitrate=f"{bitrate_val}k")
            return out_io.getvalue()
        except Exception as e:
            raise ValueError(f"Failed to compress audio: {str(e)}")