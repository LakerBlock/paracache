import cv2  
import numpy as np  
import base64  
from typing import List

class CompositeTransformService:  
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
    
    async def blend_images(  
        self,   
        base_contents: bytes,   
        overlay_contents: bytes,   
        blend_mode: str = "NORMAL",   
        opacity: float = 0.5  
    ) -> bytes:  
        """Blend two images using different algorithms.  
        
        Args:  
            base_contents (bytes): Base image bytes.  
            overlay_contents (bytes): Overlay image bytes.  
            blend_mode (str): Blending algorithm.  
            opacity (float): Overlay transparency.  
        
        Returns:  
            bytes: Blended image bytes.  
        """  
        try:  
            print(f"Blending with mode: {blend_mode}, opacity: {opacity} ({type(opacity)})")  
            
            # Convert input images to OpenCV format  
            base_image = self._bytes_to_cv2(base_contents)  
            overlay_image = self._bytes_to_cv2(overlay_contents)  
            
            print(f"Base image shape: {base_image.shape}")  
            print(f"Overlay image shape: {overlay_image.shape}")  
            
            # Ensure opacity is float  
            opacity = float(opacity)  
            
            # Resize overlay to base image size if different  
            overlay_image = cv2.resize(overlay_image, (base_image.shape[1], base_image.shape[0]))  
            print(f"Resized overlay shape: {overlay_image.shape}")  

            # Implement different blending modes  
            if blend_mode == "NORMAL":  
                print("Applying NORMAL blend")  
                blended = cv2.addWeighted(base_image, 1 - opacity, overlay_image, opacity, 0)  
            elif blend_mode == "MULTIPLY":  
                print("Applying MULTIPLY blend")  
                blended = cv2.multiply(base_image, overlay_image, scale=1/255)  
            elif blend_mode == "SCREEN":  
                print("Applying SCREEN blend")  
                blended = 255 - cv2.multiply(255 - base_image, 255 - overlay_image, scale=1/255)  
            elif blend_mode == "OVERLAY":  
                print("Applying OVERLAY blend")  
                blended = base_image.copy()  
                # Fix chained indexing issue
                if len(base_image.shape) == 3:  
                    for c in range(base_image.shape[2]):  
                        # Create temporary array
                        channel = blended[:,:,c]  
                        base_channel = base_image[:,:,c]  
                        overlay_channel = overlay_image[:,:,c]  
                        
                        # Process different regions separately
                        mask = base_channel < 128  
                        channel[mask] = np.clip(base_channel[mask] * overlay_channel[mask] * 2 / 255, 0, 255)  
                        channel[~mask] = np.clip(255 - (255 - base_channel[~mask]) * (255 - overlay_channel[~mask]) * 2 / 255, 0, 255)  
                        
                        # Update result
                        blended[:,:,c] = channel  
                else:  
                    # Process grayscale image
                    mask = base_image < 128  
                    blended[mask] = np.clip(base_image[mask] * overlay_image[mask] * 2 / 255, 0, 255)  
                    blended[~mask] = np.clip(255 - (255 - base_image[~mask]) * (255 - overlay_image[~mask]) * 2 / 255, 0, 255)  
            elif blend_mode == "DARKEN":  
                print("Applying DARKEN blend")  
                blended = np.minimum(base_image, overlay_image)  
            elif blend_mode == "LIGHTEN":  
                print("Applying LIGHTEN blend")  
                blended = np.maximum(base_image, overlay_image)  
            elif blend_mode == "COLOR_DODGE":  
                print("Applying COLOR_DODGE blend")  
                # Prevent division by zero error
                divisor = np.maximum(255 - overlay_image, 1)  
                blended = np.clip(base_image.astype(np.float32) * 255 / divisor, 0, 255).astype(np.uint8)  
            elif blend_mode == "COLOR_BURN":  
                print("Applying COLOR_BURN blend")  
                # Prevent division by zero error
                divisor = np.maximum(overlay_image, 1)  
                blended = 255 - np.clip((255 - base_image).astype(np.float32) * 255 / divisor, 0, 255).astype(np.uint8)  
            elif blend_mode == "HARD_LIGHT":  
                print("Applying HARD_LIGHT blend")  
                blended = base_image.copy()  
                # Fix chained indexing issue
                if len(overlay_image.shape) == 3:  
                    for c in range(overlay_image.shape[2]):  
                        # Create temporary array
                        channel = blended[:,:,c]  
                        base_channel = base_image[:,:,c]  
                        overlay_channel = overlay_image[:,:,c]  
                        
                        # Process different regions separately
                        mask = overlay_channel < 128  
                        channel[mask] = np.clip(base_channel[mask] * overlay_channel[mask] * 2 / 255, 0, 255)  
                        channel[~mask] = np.clip(255 - (255 - base_channel[~mask]) * (255 - overlay_channel[~mask]) * 2 / 255, 0, 255)  
                        
                        # Update result
                        blended[:,:,c] = channel  
                else:  
                    # Process grayscale image
                    mask = overlay_image < 128  
                    blended[mask] = np.clip(base_image[mask] * overlay_image[mask] * 2 / 255, 0, 255)  
                    blended[~mask] = np.clip(255 - (255 - base_image[~mask]) * (255 - overlay_image[~mask]) * 2 / 255, 0, 255)  
            elif blend_mode == "SOFT_LIGHT":  
                print("Applying SOFT_LIGHT blend")  
                blended = base_image.astype(np.float32) + (overlay_image.astype(np.float32) - 128) * 0.5  
                blended = np.clip(blended, 0, 255).astype(np.uint8)  
            elif blend_mode == "DIFFERENCE":  
                print("Applying DIFFERENCE blend")  
                blended = np.abs(base_image.astype(np.int16) - overlay_image.astype(np.int16)).astype(np.uint8)  
            elif blend_mode == "EXCLUSION":  
                print("Applying EXCLUSION blend")  
                # Convert to float for calculation first to avoid overflow and precision issues
                base_float = base_image.astype(np.float32)  
                overlay_float = overlay_image.astype(np.float32)  
                prod_float = base_float * overlay_float / 255.0  
                blended = base_float + overlay_float - 2 * prod_float  
                blended = np.clip(blended, 0, 255).astype(np.uint8)  
            else:  
                print(f"Unknown blend mode: {blend_mode}, falling back to base image")  
                blended = base_image  
                
            print(f"Blend completed, output shape: {blended.shape}")  
            return self._cv2_to_bytes(blended)  
            
        except Exception as e:  
            import traceback  
            print(f"Error in blend_images: {str(e)}")  
            print(traceback.format_exc())  
            raise  

    async def add_overlay(  
        self,   
        base_contents: bytes,   
        overlay_contents: bytes,   
        position: str = "CENTER",   
        custom_position: dict = None  
    ) -> bytes:  
        """Add watermark or overlay to base image.  
        
        Args:  
            base_contents (bytes): Base image bytes.  
            overlay_contents (bytes): Overlay image bytes.  
            position (str): Predefined positioning.  
            custom_position (dict): Custom X and Y coordinates.  
        
        Returns:  
            bytes: Image with overlay.  
        """  
        # Convert input images to OpenCV format  
        base_image = self._bytes_to_cv2(base_contents)  
        overlay_image = self._bytes_to_cv2(overlay_contents)  

        # Resize overlay if it's larger than base image  
        overlay_height, overlay_width = overlay_image.shape[:2]  
        base_height, base_width = base_image.shape[:2]  

        # Calculate overlay position  
        if position == "TOP_LEFT":  
            x, y = 0, 0  
        elif position == "TOP_RIGHT":  
            x, y = base_width - overlay_width, 0  
        elif position == "BOTTOM_LEFT":  
            x, y = 0, base_height - overlay_height  
        elif position == "BOTTOM_RIGHT":  
            x, y = base_width - overlay_width, base_height - overlay_height  
        elif position == "CENTER":  
            x = (base_width - overlay_width) // 2  
            y = (base_height - overlay_height) // 2  
        elif position == "CUSTOM" and custom_position:  
            x = custom_position.get('x', 0)  
            y = custom_position.get('y', 0)  
        else:  
            raise ValueError("Invalid position or custom position")  

        # Ensure overlay fits within base image  
        x = max(0, min(x, base_width - overlay_width))  
        y = max(0, min(y, base_height - overlay_height))  

        # Create overlay mask  
        overlay_gray = cv2.cvtColor(overlay_image, cv2.COLOR_BGR2GRAY)  
        _, mask = cv2.threshold(overlay_gray, 1, 255, cv2.THRESH_BINARY)  

        # Region of interest  
        roi = base_image[y:y+overlay_height, x:x+overlay_width]  

        # Combine images  
        roi_bg = cv2.bitwise_and(roi, roi, mask=cv2.bitwise_not(mask))  
        roi_fg = cv2.bitwise_and(overlay_image, overlay_image, mask=mask)  
        dst = cv2.add(roi_bg, roi_fg)  

        # Update base image  
        base_image[y:y+overlay_height, x:x+overlay_width] = dst  

        return self._cv2_to_bytes(base_image)  

    async def merge_images(  
        self,   
        image_contents: List[bytes],   
        merge_mode: str = "HORIZONTAL",   
        spacing: int = 0  
    ) -> bytes:  
        """Merge multiple images.  
        
        Args:  
            image_contents (List[bytes]): List of image bytes to merge.  
            merge_mode (str): Merging strategy.  
            spacing (int): Spacing between images.  
        
        Returns:  
            bytes: Merged image bytes.  
        """  
        # Convert images to OpenCV format  
        images = [self._bytes_to_cv2(img) for img in image_contents]  

        # Normalize image sizes (resize to smallest image)  
        min_height = min(img.shape[0] for img in images)  
        min_width = min(img.shape[1] for img in images)  
        images = [cv2.resize(img, (min_width, min_height)) for img in images]  

        if merge_mode == "HORIZONTAL":  
            # Add spacing between images  
            spacing_img = np.zeros((min_height, spacing, 3), dtype=np.uint8)  
            merged = images[0]  
            for img in images[1:]:  
                merged = np.hstack([merged, spacing_img, img])  
        elif merge_mode == "VERTICAL":  
            # Add spacing between images  
            spacing_img = np.zeros((spacing, min_width, 3), dtype=np.uint8)  
            merged = images[0]  
            for img in images[1:]:  
                merged = np.vstack([merged, spacing_img, img])  
        elif merge_mode == "GRID":  
            # Calculate grid dimensions  
            grid_size = int(np.ceil(np.sqrt(len(images))))  
            grid = []  
            for i in range(0, len(images), grid_size):  
                row = images[i:i+grid_size]  
                # Pad row if needed  
                row += [np.zeros_like(images[0])] * (grid_size - len(row))  
                row_merged = np.hstack(row)  
                grid.append(row_merged)  
            merged = np.vstack(grid)  
        elif merge_mode == "STACK":  
            # Simple stacking of images  
            merged = np.dstack(images)  
        else:  
            raise ValueError("Invalid merge mode")  

        return self._cv2_to_bytes(merged)  

    async def split_image_channels(  
        self,   
        contents: bytes,   
        channel_mode: str = "RGB"  
    ):  
        """Split image into color channels.  
        
        Args:  
            contents (bytes): Input image bytes.  
            channel_mode (str): Channel separation method.  
        
        Returns:  
            List[str] or bytes: Separated color channels.  
        """  
        # Convert input image to OpenCV format  
        image = self._bytes_to_cv2(contents)  

        if channel_mode == "RGB":  
            # Split RGB channels  
            r, g, b = cv2.split(image)  
            channels = [  
                base64.b64encode(self._cv2_to_bytes(ch)).decode('utf-8')  
                for ch in [r, g, b]  
            ]  
        elif channel_mode == "RGBA":  
            # Split RGBA channels (assuming 4-channel image)  
            if image.shape[2] == 4:  
                r, g, b, a = cv2.split(image)  
                channels = [  
                    base64.b64encode(self._cv2_to_bytes(ch)).decode('utf-8')  
                    for ch in [r, g, b, a]  
                ]  
            else:  
                raise ValueError("Image does not have an alpha channel")  
        elif channel_mode == "HSV":  
            # Convert to HSV and split  
            hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)  
            h, s, v = cv2.split(hsv_image)  
            channels = [  
                base64.b64encode(self._cv2_to_bytes(ch)).decode('utf-8')  
                for ch in [h, s, v]  
            ]  
        elif channel_mode == "CMYK":  
            # Convert BGR to CMYK  
            cmyk_image = cv2.cvtColor(image, cv2.COLOR_BGR2CMYK)  
            c, m, y, k = cv2.split(cmyk_image)  
            channels = [  
                base64.b64encode(self._cv2_to_bytes(ch)).decode('utf-8')  
                for ch in [c, m, y, k]  
            ]  
        else:  
            raise ValueError("Invalid channel mode")  

        return channels  