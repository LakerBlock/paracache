import cv2  
import numpy as np  
import colorsys  

class ColorTransformService:  
    def _bytes_to_cv2(self, image_bytes: bytes) -> np.ndarray:  
        """Convert image bytes to OpenCV format.  
        
        Args:  
            image_bytes (bytes): Input image as bytes.  
        
        Returns:  
            np.ndarray: OpenCV image format.  
        """  
        # Convert bytes to numpy array  
        nparr = np.frombuffer(image_bytes, np.uint8)  
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)  

    def _cv2_to_bytes(self, image: np.ndarray) -> bytes:  
        """Convert OpenCV image to bytes.  
        
        Args:  
            image (np.ndarray): OpenCV image.  
        
        Returns:  
            bytes: Image in bytes format.  
        """  
        # Encode image to PNG  
        _, buffer = cv2.imencode('.png', image)  
        return buffer.tobytes()  

    async def adjust_brightness(  
        self,   
        image_bytes: bytes,   
        brightness_level: float = 1.0  
    ) -> bytes:  
        """Adjust image brightness.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            brightness_level (float): Brightness scaling factor.  
        
        Returns:  
            bytes: Brightness-adjusted image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Adjust brightness  
        adjusted_image = np.clip(image.astype(np.float32) * brightness_level, 0, 255).astype(np.uint8)  
        
        return self._cv2_to_bytes(adjusted_image)  

    async def adjust_contrast(  
            self,  
            image_bytes: bytes,  
            contrast_level: float = 1.0  
        ) -> bytes:  
            """Modify image contrast.  
            
            Args:  
                image_bytes (bytes): Input image bytes.  
                contrast_level (float): Contrast modification factor.  
            
            Returns:  
                bytes: Contrast-adjusted image bytes.  
            """  
            import time  
            print(f"[{time.time()}] Starting contrast adjustment with level: {contrast_level}")  
            
            try:  
                # Check input data  
                if not image_bytes:  
                    raise ValueError("Input image is empty")  
                
                print(f"[{time.time()}] Input image size: {len(image_bytes)} bytes")  
                
                # Convert to OpenCV image  
                image = self._bytes_to_cv2(image_bytes)  
                print(f"[{time.time()}] Image loaded successfully, shape: {image.shape}")  
                
                # Convert to float for contrast adjustment  
                image_float = image.astype(np.float32)  
                
                # Calculate mean pixel value  
                mean = np.mean(image_float)  
                print(f"[{time.time()}] Image mean pixel value: {mean:.2f}")  
                
                # Adjust contrast  
                print(f"[{time.time()}] Applying contrast adjustment factor: {contrast_level}")  
                adjusted_image = np.clip(  
                    mean + contrast_level * (image_float - mean),  
                    0,  
                    255  
                ).astype(np.uint8)  
                
                print(f"[{time.time()}] Contrast adjustment completed, converting back to bytes")  
                
                # Convert back to bytes  
                result = self._cv2_to_bytes(adjusted_image)  
                print(f"[{time.time()}] Conversion completed, result size: {len(result)} bytes")  
                
                return result  
                
            except Exception as e:  
                import traceback  
                print(f"[{time.time()}] Error during contrast adjustment: {str(e)}")  
                print(traceback.format_exc())  
                raise  

    async def adjust_saturation(  
        self,   
        image_bytes: bytes,   
        saturation_level: float = 1.0  
    ) -> bytes:  
        """Adjust color saturation.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            saturation_level (float): Saturation intensity adjustment.  
        
        Returns:  
            bytes: Saturation-adjusted image bytes.  
        """  
        # Convert bytes to OpenCV image (BGR format)  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Convert BGR to HSV  
        hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)  
        
        # Adjust saturation  
        hsv_image[:,:,1] = np.clip(hsv_image[:,:,1] * saturation_level, 0, 255)  
        
        # Convert back to BGR  
        adjusted_image = cv2.cvtColor(hsv_image, cv2.COLOR_HSV2BGR)  
        
        return self._cv2_to_bytes(adjusted_image)  

    async def rotate_hue(  
        self,   
        image_bytes: bytes,   
        hue_angle: float  
    ) -> bytes:  
        """Rotate image hue.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            hue_angle (float): Hue rotation angle in degrees.  
        
        Returns:  
            bytes: Hue-rotated image bytes.  
        """  
        # Convert bytes to OpenCV image (BGR format)  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Convert BGR to HSV  
        hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)  
        
        # Rotate hue (OpenCV uses 0-179 range for hue)  
        hsv_image[:,:,0] = (hsv_image[:,:,0] + (hue_angle / 2)) % 180  
        
        # Convert back to BGR  
        adjusted_image = cv2.cvtColor(hsv_image, cv2.COLOR_HSV2BGR)  
        
        return self._cv2_to_bytes(adjusted_image)  

    async def adjust_temperature(  
        self,   
        image_bytes: bytes,   
        temperature_level: float = 0.0  
    ) -> bytes:  
        """Adjust image color temperature.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            temperature_level (float): Color temperature shift.  
        
        Returns:  
            bytes: Temperature-adjusted image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Convert to float for precise manipulation  
        image_float = image.astype(np.float32) / 255.0  
        
        # Adjust color temperature  
        if temperature_level > 0:  
            # Warm shift (more yellow/red)  
            warm_factor = 1 + temperature_level  
            image_float[:,:,0] = np.clip(image_float[:,:,0] * warm_factor, 0, 1)  # Blue  
            image_float[:,:,1] = np.clip(image_float[:,:,1] * (1 + temperature_level/2), 0, 1)  # Green  
        elif temperature_level < 0:  
            # Cool shift (more blue)  
            cool_factor = 1 - temperature_level  
            image_float[:,:,2] = np.clip(image_float[:,:,2] * cool_factor, 0, 1)  # Red  
        
        # Convert back to 8-bit image  
        adjusted_image = (image_float * 255).astype(np.uint8)  
        
        return self._cv2_to_bytes(adjusted_image)  

    async def invert_colors(  
        self,   
        image_bytes: bytes,   
        channel_mode: str = "RGB"  
    ) -> bytes:  
        """Invert image colors.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            channel_mode (str): Color inversion strategy.  
        
        Returns:  
            bytes: Color-inverted image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        if channel_mode == "RGB":  
            # Invert entire image  
            inverted_image = 255 - image  
        elif channel_mode == "GRAYSCALE":  
            # Convert to grayscale and invert  
            gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  
            inverted_image = 255 - gray_image  
            # Convert back to 3-channel  
            inverted_image = cv2.cvtColor(inverted_image, cv2.COLOR_GRAY2BGR)  
        elif channel_mode == "INDIVIDUAL_CHANNELS":  
            # Invert each channel separately  
            inverted_image = image.copy()  
            for i in range(3):  
                inverted_image[:,:,i] = 255 - inverted_image[:,:,i]  
        else:  
            raise ValueError(f"Invalid channel mode: {channel_mode}")  
        
        return self._cv2_to_bytes(inverted_image)  

    async def colorize(  
        self,   
        image_bytes: bytes,   
        tint_color: str,   
        intensity: float = 0.5  
    ) -> bytes:  
        """Apply color tint to the image.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            tint_color (str): Hex color code for tinting.  
            intensity (float): Tinting color intensity.  
        
        Returns:  
            bytes: Colorized image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Convert hex to BGR  
        tint_color = tint_color.lstrip('#')  
        # Handle 3-digit and 6-digit hex codes  
        if len(tint_color) == 3:  
            tint_color = ''.join([c*2 for c in tint_color])  
        
        # Convert hex to BGR  
        tint_b = int(tint_color[4:], 16)  
        tint_g = int(tint_color[2:4], 16)  
        tint_r = int(tint_color[0:2], 16)  
        
        # Create tint image  
        tint_image = np.full_like(image, (tint_b, tint_g, tint_r), dtype=np.uint8)  
        
        # Blend original and tint images  
        colorized_image = cv2.addWeighted(  
            image,   
            1 - intensity,   
            tint_image,   
            intensity,   
            0  
        )  
        
        return self._cv2_to_bytes(colorized_image)  