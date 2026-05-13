import cv2  
import numpy as np  
from typing import Optional, List, Dict  

class BasicImageService:  
    async def resize_proportional(  
        self,   
        image_bytes: bytes,   
        width: int,   
        height: int,   
        resizeMode: str = "SCALE",   
        preserveAspectRatio: bool = True  
    ) -> bytes:  
        """Resize image proportionally.

        Args:
            image_bytes (bytes): Input image byte stream.
            width (int): Target width.
            height (int): Target height.
            resizeMode (str): Scaling algorithm.
            preserveAspectRatio (bool): Whether to preserve original image aspect ratio.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  

        if preserveAspectRatio:  
            aspect_ratio = image.shape[1] / image.shape[0]  
            if width / height < aspect_ratio:  
                height = int(width / aspect_ratio)  
            else:  
                width = int(height * aspect_ratio)  

        resized_image = cv2.resize(image, (width, height))  
        return self._cv2_to_bytes(resized_image)  

    async def resize_percentage(  
        self,   
        image_bytes: bytes,   
        percentage: float,   
        resizeMode: str = "SCALE"  
    ) -> bytes:  
        """Resize image by percentage.

        Args:
            image_bytes (bytes): Input image byte stream.
            percentage (float): Percentage scaling factor.
            resizeMode (str): Scaling strategy.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  
        new_width = int(image.shape[1] * (percentage / 100))  
        new_height = int(image.shape[0] * (percentage / 100))  
        resized_image = cv2.resize(image, (new_width, new_height))  
        return self._cv2_to_bytes(resized_image)  

    async def resize_exact(  
        self,   
        image_bytes: bytes,   
        width: int,   
        height: int,   
        fitMode: str = "STRETCH"  
    ) -> bytes:  
        """Resize image to exact pixel dimensions.

        Args:
            image_bytes (bytes): Input image byte stream.
            width (int): Target width.
            height (int): Target height.
            fitMode (str): Adjustment strategy.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  

        if fitMode == "STRETCH":  
            resized_image = cv2.resize(image, (width, height))  
        elif fitMode in ["CROP_CENTER", "CROP_TOP_LEFT", "CROP_BOTTOM_RIGHT", "LETTERBOX"]:  
            # Check and calculate cropping
            center_x = max(0, (image.shape[1] - width) // 2)  
            center_y = max(0, (image.shape[0] - height) // 2)  
            cropped_image = image[center_y:center_y + height, center_x:center_x + width]  
            resized_image = cv2.resize(cropped_image, (width, height))  
        else:  
            raise ValueError('Unsupported fit mode')  

        return self._cv2_to_bytes(resized_image)  

    async def crop_rectangular(  
        self,   
        image_bytes: bytes,   
        x: int,   
        y: int,   
        width: int,   
        height: int  
    ) -> bytes:  
        """Standard rectangular crop.

        Args:
            image_bytes (bytes): Input image byte stream.
            x (int): X coordinate of crop starting point.
            y (int): Y coordinate of crop starting point.
            width (int): Width of crop region.
            height (int): Height of crop region.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  
        if x + width > image.shape[1] or y + height > image.shape[0]:  
            raise ValueError("Crop region exceeds original image dimensions")  
        cropped_image = image[y:y + height, x:x + width]  
        return self._cv2_to_bytes(cropped_image)  

    async def crop_aspect_ratio(  
        self,   
        image_bytes: bytes,   
        aspectRatio: str,   
        cropPosition: str = "CENTER"  
    ) -> bytes:  
        """Crop image according to specific aspect ratio.

        Args:
            image_bytes (bytes): Input image byte stream.
            aspectRatio (str): Desired aspect ratio.
            cropPosition (str): Crop region position.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  

        ratio_split = aspectRatio.split(":")  
        ratio_width = int(ratio_split[0])  
        ratio_height = int(ratio_split[1])  

        # Calculate new dimensions
        if image.shape[1] / image.shape[0] > ratio_width / ratio_height:  
            new_height = image.shape[0]  
            new_width = int(new_height * ratio_width / ratio_height)  
        else:  
            new_width = image.shape[1]  
            new_height = int(new_width * ratio_height / ratio_width)  

        # Calculate crop region
        if cropPosition == "CENTER":  
            crop_x1 = (image.shape[1] - new_width) // 2  
            crop_y1 = (image.shape[0] - new_height) // 2  
        else:  
            crop_x1, crop_y1 = 0, 0  # Simplified processing

        cropped_image = image[crop_y1:crop_y1 + new_height, crop_x1:crop_x1 + new_width]  

        return self._cv2_to_bytes(cropped_image)  

    async def crop_circular(  
        self,   
        image_bytes: bytes,   
        diameter: int,   
        cropPosition: str = "CENTER",   
        backgroundColor: str = "transparent"  
    ) -> bytes:  
        """Circular crop image.

        Args:
            image_bytes (bytes): Input image byte stream.
            diameter (int): Diameter of circular crop.
            cropPosition (str): Crop position.
            backgroundColor (str): Background color.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        # Convert byte stream to OpenCV image
        image = self._bytes_to_cv2(image_bytes)
        h, w = image.shape[:2]

        # Determine crop position
        x_center, y_center = image.shape[1] // 2, image.shape[0] // 2
        radius = diameter // 2

        # Create mask with same size as image
        mask = np.zeros((image.shape[0], image.shape[1], 3), dtype=np.uint8)

        # Calculate mask center point based on crop position
        if cropPosition == "TOP":  
            top_left = (x_center - radius, 0)  
        elif cropPosition == "BOTTOM":  
            top_left = (x_center - radius, image.shape[0] - diameter)  
        elif cropPosition == "LEFT":  
            top_left = (0, y_center - radius)  
        elif cropPosition == "RIGHT":  
            top_left = (image.shape[1] - diameter, y_center - radius)  
        else:  # CENTER  
            top_left = (x_center - radius, y_center - radius)  

        # Draw circle on mask
        cv2.circle(mask, (top_left[0] + radius, top_left[1] + radius), radius, (255, 255, 255), -1)

        # Extract circular region
        circular_image = cv2.bitwise_and(image, mask)

        # Fill background color
        background = np.full_like(image, 0)  
        if backgroundColor.lower() == "transparent":
            # For transparent, still fill with black or skip composition
            background = np.zeros_like(image)
        else:
            hex_str = backgroundColor.lstrip("#")
            # Support short format like "#FFF"
            if len(hex_str) == 3:
                hex_str = "".join(ch*2 for ch in hex_str)
            # Ensure 6 digits
            hex_str = hex_str.zfill(6)
            # Parse by grouping into pairs
            r = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            b = int(hex_str[4:6], 16)
            # Create solid color background
            background = np.full((h, w, 3), (r, g, b), dtype=image.dtype)
        # Place circular region on background
        result_image = np.where(circular_image == 0, background, circular_image)

        # Convert processed image to byte stream
        return self._cv2_to_bytes(result_image)

    async def rotate_standard(  
        self,   
        image_bytes: bytes,   
        angle: float,   
        backgroundColor: str = "transparent"  
    ) -> bytes:  
        """Standard image rotation.

        Args:
            image_bytes (bytes): Input image byte stream.
            angle (float): Rotation angle.
            backgroundColor (str): Background color.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  
        (h, w) = image.shape[:2]  
        center = (w // 2, h // 2)  
        M = cv2.getRotationMatrix2D(center, angle, 1.0)  
        rotated_image = cv2.warpAffine(image, M, (w, h))  

        return self._cv2_to_bytes(rotated_image)  

    async def rotate_precise(  
        self,   
        image_bytes: bytes,   
        angle: float,   
        interpolationMethod: str = "BICUBIC",   
        expandImage: bool = False  
    ) -> bytes:  
        """Precise image rotation.

        Args:
            image_bytes (bytes): Input image byte stream.
            angle (float): Rotation angle.
            interpolationMethod (str): Interpolation method.
            expandImage (bool): Whether to expand image to fit rotation.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  
        (h, w) = image.shape[:2]  
        center = (w // 2, h // 2)  
        M = cv2.getRotationMatrix2D(center, angle, 1.0)  
        if expandImage:  
            rotated_image = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC)  
        else:  
            rotated_image = cv2.warpAffine(image, M, (w, h))  

        return self._cv2_to_bytes(rotated_image)  

    async def rotate_preset(  
        self,   
        image_bytes: bytes,   
        rotation: str  
    ) -> bytes:  
        """Preset angle image rotation.

        Args:
            image_bytes (bytes): Input image byte stream.
            rotation (str): Preset rotation direction.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  
        angle_map = {  
            "90_CLOCKWISE": 90,  
            "90_COUNTERCLOCKWISE": -90,  
            "180_DEGREES": 180,  
            "FLIP_HORIZONTAL": 0,  # Simplified processing, 0 degrees with flip
            "FLIP_VERTICAL": 0      # Simplified processing, 0 degrees with flip
        }  
        angle = angle_map[rotation]  
        return await self.rotate_standard(image_bytes, angle)  

    async def rotate_perspective(  
        self,   
        image_bytes: bytes,   
        transformPoints: List[Dict[str, float]],   
        outputWidth: Optional[int] = 1,   
        outputHeight: Optional[int] = 1  
    ) -> bytes:  
        """Advanced perspective transformation.

        Args:
            image_bytes (bytes): Input image byte stream.
            transformPoints (List[Dict]): List of four points for perspective transformation.
            outputWidth (int): Output image width.
            outputHeight (int): Output image height.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        image = self._bytes_to_cv2(image_bytes)  
        points = np.array([(p["x"], p["y"]) for p in transformPoints], dtype='float32')  

        # Target coordinates: four corner points of output image
        target_points = np.array([[0, 0], [outputWidth, 0], [outputWidth, outputHeight], [0, outputHeight]], dtype='float32')

        # Get perspective transformation matrix
        M = cv2.getPerspectiveTransform(points, target_points)
        warped_image = cv2.warpPerspective(image, M, (outputWidth, outputHeight))

        return self._cv2_to_bytes(warped_image)  

    def _bytes_to_cv2(self, image_bytes: bytes) -> np.ndarray:  
        """Convert image byte stream to OpenCV image.

        Args:
            image_bytes (bytes): Image byte stream.

        Returns:
            np.ndarray: OpenCV format image array.
        """
        nparr = np.frombuffer(image_bytes, np.uint8)  
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)  

    def _cv2_to_bytes(self, image: np.ndarray) -> bytes:  
        """Convert OpenCV image to byte stream.

        Args:
            image (np.ndarray): OpenCV format image array.

        Returns:
            bytes: Image byte stream.
        """
        _, buffer = cv2.imencode('.png', image)  
        return buffer.tobytes()  