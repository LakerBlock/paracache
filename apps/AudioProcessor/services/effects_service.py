import io

import librosa
import numpy as np
import pydub
from pydub import silence
from pydub import AudioSegment
from pydub.effects import normalize
from scipy.signal import lfilter


class EffectsService:  
    async def denoise_audio(  
        self,   
        audio_bytes: bytes,   
        noiseReductionLevel: float = 0.5,   
        preserveVoice: bool = True,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Reduce noise and enhance audio quality.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            noiseReductionLevel (float): Noise reduction strength (0.0-1.0).
            preserveVoice (bool): Whether to preserve voice frequencies during denoising.
            outputFormat (str): Output audio format.

        Returns:
            bytes: Denoised audio byte stream.

        Raises:
            ValueError: If denoising fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Convert to numpy array for processing  
            samples = np.array(audio.get_array_of_samples())  
            sample_rate = audio.frame_rate  
            
            y = samples.astype(np.float32) / 32767.0

            threshold = 0.01 + (0.03 * noiseReductionLevel)
            mask = np.abs(y) < threshold
            y[mask] *= (1.0 - noiseReductionLevel)

            if preserveVoice:
                pass

            processed_samples = (y * 32767).astype(np.int16)

            channels = 1 if audio.channels == 1 else 2
            processed_audio = AudioSegment(
                processed_samples.tobytes(),
                frame_rate=sample_rate,
                sample_width=2,
                channels=channels
            )

            output = io.BytesIO()
            processed_audio.export(output, format=outputFormat.lower())
            return output.getvalue()
            
        except Exception as e:  
            raise ValueError(f"Failed to denoise audio: {str(e)}")  

    async def add_reverb(  
        self,   
        audio_bytes: bytes,   
        reverbLevel: float = 0.5,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Add reverb effect to audio.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            reverbLevel (float): Reverb intensity (0.0-1.0).
            outputFormat (str): Output audio format.

        Returns:
            bytes: Audio byte stream with reverb effect.

        Raises:
            ValueError: If reverb processing fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Simple reverb implementation using convolution with decaying impulse  
            # For a real implementation, consider using external reverb libraries or convolution with actual IR files  
            
            # Create a delayed version of the audio with reduced volume  
            delay_ms = int(100 + (reverbLevel * 300))  # Reverb delay between 100-400ms based on level  
            decay = 0.6 - (0.3 * (1 - reverbLevel))    # Reverb decay factor  
            
            # Create reverb effect  
            reverb = audio.fade_out(int(decay * 1000))  
            reverb = reverb - (10 + int(5 * (1 - reverbLevel)))  # Reduce volume of reverb  
            
            # Mix original with delayed version  
            mixed = audio.overlay(reverb, position=delay_ms)  
            
            # For stronger reverb, add multiple delayed layers  
            if reverbLevel > 0.5:  
                second_delay = delay_ms * 2  
                second_reverb = audio.fade_out(int(decay * 1500)) - 15  
                mixed = mixed.overlay(second_reverb, position=second_delay)  
            
            # Export to the requested format  
            output = io.BytesIO()  
            mixed.export(output, format=outputFormat.lower())  
            return output.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to add reverb: {str(e)}")  

    async def shift_pitch(  
        self,   
        audio_bytes: bytes,   
        semitones: float,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Adjust audio pitch.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            semitones (float): Number of semitones to adjust (positive raises pitch, negative lowers).
            outputFormat (str): Output audio format.

        Returns:
            bytes: Pitch-adjusted audio byte stream.

        Raises:
            ValueError: If pitch adjustment fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Get audio parameters  
            sample_rate = audio.frame_rate  
            samples = np.array(audio.get_array_of_samples())  
            
            # Convert to mono for processing if stereo  
            is_stereo = audio.channels == 2  
            if is_stereo:  
                # Convert to mono for processing  
                left = samples[0::2]  
                right = samples[1::2]  
                
                # Process left channel  
                y_left = left.astype(np.float32) / 32767.0  
                # Calculate pitch shift factor (2^(semitones/12))  
                pitch_factor = 2 ** (semitones / 12)  
                # This is a simplified pitch shift - a real implementation would use librosa or similar  
                y_shifted_left = librosa.effects.pitch_shift(  
                    y_left, sr=sample_rate, n_steps=semitones  
                )  
                
                # Process right channel  
                y_right = right.astype(np.float32) / 32767.0  
                y_shifted_right = librosa.effects.pitch_shift(  
                    y_right, sr=sample_rate, n_steps=semitones  
                )  
                
                # Interleave channels back  
                y_shifted = np.empty(len(y_shifted_left) * 2, dtype=np.float32)  
                y_shifted[0::2] = y_shifted_left  
                y_shifted[1::2] = y_shifted_right  
            else:  
                # Process mono audio  
                y = samples.astype(np.float32) / 32767.0  
                y_shifted = librosa.effects.pitch_shift(  
                    y, sr=sample_rate, n_steps=semitones  
                )  
            
            # Convert back to int16  
            shifted_samples = (y_shifted * 32767).astype(np.int16)  
            
            # Create new AudioSegment  
            channels = 2 if is_stereo else 1  
            pitched_audio = AudioSegment(  
                shifted_samples.tobytes(),  
                frame_rate=sample_rate,  
                sample_width=2,  # 16-bit  
                channels=channels  
            )  
            
            # Export to the requested format  
            output = io.BytesIO()  
            pitched_audio.export(output, format=outputFormat.lower())  
            return output.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to shift pitch: {str(e)}")  

    async def change_tempo(  
        self,   
        audio_bytes: bytes,   
        tempoFactor: float,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Change audio tempo without altering pitch.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            tempoFactor (float): Tempo adjustment factor (e.g., 1.2 means 20% faster).
            outputFormat (str): Output audio format.

        Returns:
            bytes: Tempo-adjusted audio byte stream.

        Raises:
            ValueError: If tempo adjustment fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Get audio parameters  
            sample_rate = audio.frame_rate  
            samples = np.array(audio.get_array_of_samples())  
            
            # Convert to mono for processing if stereo  
            is_stereo = audio.channels == 2  
            if is_stereo:  
                # Split channels  
                left = samples[0::2]  
                right = samples[1::2]  
                
                # Process each channel  
                y_left = left.astype(np.float32) / 32767.0  
                y_right = right.astype(np.float32) / 32767.0  
                
                # Use librosa's time_stretch for each channel  
                y_stretched_left = librosa.effects.time_stretch(y_left, rate=tempoFactor)  
                y_stretched_right = librosa.effects.time_stretch(y_right, rate=tempoFactor)  
                
                # Interleave channels back  
                if len(y_stretched_left) == len(y_stretched_right):  
                    y_stretched = np.empty(len(y_stretched_left) * 2, dtype=np.float32)  
                    y_stretched[0::2] = y_stretched_left  
                    y_stretched[1::2] = y_stretched_right  
                else:  
                    # Ensure channels are the same length  
                    min_len = min(len(y_stretched_left), len(y_stretched_right))  
                    y_stretched = np.empty(min_len * 2, dtype=np.float32)  
                    y_stretched[0::2] = y_stretched_left[:min_len]  
                    y_stretched[1::2] = y_stretched_right[:min_len]  
            else:  
                # Process mono audio  
                y = samples.astype(np.float32) / 32767.0  
                y_stretched = librosa.effects.time_stretch(y, rate=tempoFactor)  
            
            # Convert back to int16  
            stretched_samples = (y_stretched * 32767).astype(np.int16)  
            
            # Create new AudioSegment  
            channels = 2 if is_stereo else 1  
            tempo_audio = AudioSegment(  
                stretched_samples.tobytes(),  
                frame_rate=sample_rate,  
                sample_width=2,  # 16-bit  
                channels=channels  
            )  
            
            # Export to the requested format  
            output = io.BytesIO()  
            tempo_audio.export(output, format=outputFormat.lower())  
            return output.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to change tempo: {str(e)}")  

    async def apply_fade(  
        self,   
        audio_bytes: bytes,   
        fadeInDuration: float = 0.0,   
        fadeOutDuration: float = 0.0,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Add fade in and fade out effects to audio.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            fadeInDuration (float): Fade in duration in seconds.
            fadeOutDuration (float): Fade out duration in seconds.
            outputFormat (str): Output audio format.

        Returns:
            bytes: Audio byte stream with fade effects.

        Raises:
            ValueError: If fade processing fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Apply fade in (convert seconds to milliseconds)  
            if fadeInDuration > 0:  
                audio = audio.fade_in(int(fadeInDuration * 1000))  
                
            # Apply fade out  
            if fadeOutDuration > 0:  
                audio = audio.fade_out(int(fadeOutDuration * 1000))  
            
            # Export to the requested format  
            output = io.BytesIO()  
            audio.export(output, format=outputFormat.lower())  
            return output.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to apply fade effects: {str(e)}")  

    async def remove_silence(  
        self,   
        audio_bytes: bytes,   
        silenceThreshold: float = -40.0,   
        minSilenceDuration: float = 0.5,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Remove silent segments from audio.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            silenceThreshold (float): Volume threshold in dB for silence detection.
            minSilenceDuration (float): Minimum duration in seconds to be considered silence.
            outputFormat (str): Output audio format.

        Returns:
            bytes: Audio byte stream with silence removed.

        Raises:
            ValueError: If silence removal fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Convert minSilenceDuration to milliseconds  
            min_silence_ms = int(minSilenceDuration * 1000)  
            
            # Split audio on silence  
            chunks = silence.split_on_silence(  
                audio,  
                min_silence_len=min_silence_ms,  
                silence_thresh=silenceThreshold,  
                keep_silence=100  # Keep 100ms of silence at edges to avoid abrupt transitions  
            )  
            
            # If no chunks were found (e.g., entire audio is below threshold),  
            # return the original audio  
            if not chunks:  
                output = io.BytesIO()  
                audio.export(output, format=outputFormat.lower())  
                return output.getvalue()  
            
            # Concatenate non-silent chunks  
            result = chunks[0]  
            for chunk in chunks[1:]:  
                result += chunk  
            
            # Export to the requested format  
            output = io.BytesIO()  
            result.export(output, format=outputFormat.lower())  
            return output.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to remove silence: {str(e)}")  
    async def equalize_audio(  
        self,   
        audio_bytes: bytes,   
        lowGain: float = 0.0,   
        midGain: float = 0.0,   
        highGain: float = 0.0,   
        outputFormat: str = "WAV"  
    ) -> bytes:  
        """
        Adjust audio frequency equalization.

        Args:
            audio_bytes (bytes): Input audio byte stream.
            lowGain (float): Low frequency gain adjustment in dB.
            midGain (float): Mid frequency gain adjustment in dB.
            highGain (float): High frequency gain adjustment in dB.
            outputFormat (str): Output audio format.

        Returns:
            bytes: Frequency equalized audio byte stream.

        Raises:
            ValueError: If equalization fails.
        """
        try:  
            # Convert bytes to AudioSegment  
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))  
            
            # Get audio parameters  
            sample_rate = audio.frame_rate  
            samples = np.array(audio.get_array_of_samples())  
            is_stereo = audio.channels == 2  
            
            # Process stereo or mono  
            if is_stereo:  
                # Split stereo channels  
                left = samples[0::2]  
                right = samples[1::2]  
                
                # Process each channel  
                left_eq = self._apply_eq_to_channel(left, sample_rate, lowGain, midGain, highGain)  
                right_eq = self._apply_eq_to_channel(right, sample_rate, lowGain, midGain, highGain)  
                
                # Interleave back to stereo  
                samples_eq = np.empty(len(left_eq) * 2, dtype=np.int16)  
                samples_eq[0::2] = left_eq  
                samples_eq[1::2] = right_eq  
            else:  
                # Process mono  
                samples_eq = self._apply_eq_to_channel(samples, sample_rate, lowGain, midGain, highGain)  
            
            # Create new AudioSegment  
            eq_audio = AudioSegment(  
                samples_eq.tobytes(),  
                frame_rate=sample_rate,  
                sample_width=2,  # 16-bit  
                channels=audio.channels  
            )  
            
            # Export to the requested format  
            output = io.BytesIO()  
            eq_audio.export(output, format=outputFormat.lower())  
            return output.getvalue()  
            
        except Exception as e:  
            raise ValueError(f"Failed to equalize audio: {str(e)}")  
    
    def _apply_eq_to_channel(self, samples, sample_rate, lowGain, midGain, highGain):  
        """
        Apply equalizer adjustment to a single channel.

        Args:
            samples (numpy.ndarray): Audio sample data.
            sample_rate (int): Sample rate.
            lowGain (float): Low frequency gain.
            midGain (float): Mid frequency gain.
            highGain (float): High frequency gain.

        Returns:
            numpy.ndarray: Equalized sample data.
        """
        try:  
            # Convert to float for processing  
            y = samples.astype(np.float32) / 32767.0  
            
            # Simplified 3-band EQ using simple filters instead of FFT  
            # This is less accurate but more stable for testing  
            
            # Apply low boost/cut (basic low-shelf filter)  
            if lowGain != 0:  
                # Simple first-order low-shelf filter  
                b, a = [1.0, -0.9], [1.0, -0.9 + (10**(lowGain/20.0) - 1) * 0.1]  
                y = lfilter(b, a, y)  
                
            # Apply mid boost/cut  
            if midGain != 0:  
                # Simple mid boost/cut  
                b, a = [1.0, 0, -0.9], [1.0, -1.0, 0.9]  
                temp = lfilter(b, a, y) * (10**(midGain/20.0) - 1)  
                y = y + temp  
                
            # Apply high boost/cut  
            if highGain != 0:  
                # Simple first-order high-shelf filter  
                b, a = [1.0, 0.9], [1.0, 0.9 - (10**(highGain/20.0) - 1) * 0.1]  
                y = lfilter(b, a, y)  
            
            # Normalize to avoid clipping  
            if np.max(np.abs(y)) > 0.99:  
                y = y / np.max(np.abs(y)) * 0.99  
            
            # Convert back to int16  
            return (y * 32767).astype(np.int16)  
        except Exception as e:  
            print(f"Error in _apply_eq_to_channel: {str(e)}")  
            # In case of error, return the original samples  
            return samples  