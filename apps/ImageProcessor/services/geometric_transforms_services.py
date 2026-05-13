import cv2  
import numpy as np  
import io  
from PIL import Image  
from typing import List, Dict, Optional  

class GeometricTransformService:  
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

    async def skew(  
        self,   
        image_bytes: bytes,   
        x_shear: float = 0,   
        y_shear: float = 0,   
        interpolation_method: str = "BILINEAR"  
    ) -> bytes:  
        """Apply skew/shear transformation to the image.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            x_shear (float): Horizontal shear factor.  
            y_shear (float): Vertical shear factor.  
            interpolation_method (str): Interpolation method.  
        
        Returns:  
            bytes: Skewed image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Get image dimensions  
        height, width = image.shape[:2]  
        
        # Create transformation matrix  
        shear_matrix = np.float32([  
            [1, x_shear, 0],  
            [y_shear, 1, 0]  
        ])  
        
        # Map interpolation method  
        interpolation_map = {  
            "NEAREST": cv2.INTER_NEAREST,  
            "BILINEAR": cv2.INTER_LINEAR,  
            "BICUBIC": cv2.INTER_CUBIC  
        }  
        
        # Apply perspective transformation  
        skewed_image = cv2.warpAffine(  
            image,   
            shear_matrix,   
            (width, height),   
            flags=interpolation_map.get(interpolation_method, cv2.INTER_LINEAR)  
        )  
        
        return self._cv2_to_bytes(skewed_image)  

    async def perspective(  
        self,   
        image_bytes: bytes,   
        transform_points: List[Dict[str, float]]  
    ) -> bytes:  
        """Perform perspective transformation.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            transform_points (List[Dict]): Four points for perspective transform.  
        
        Returns:  
            bytes: Transformed image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Extract points from input  
        points = np.array([(p["x"], p["y"]) for p in transform_points], dtype='float32')  
        
        # Get image dimensions  
        height, width = image.shape[:2]  
        
        # Define destination points (default to image dimensions)  
        target_points = np.array([  
            [0, 0],   
            [width, 0],   
            [width, height],   
            [0, height]  
        ], dtype='float32')  
        
        # Compute perspective transform  
        M = cv2.getPerspectiveTransform(points, target_points)  
        warped_image = cv2.warpPerspective(image, M, (width, height))  
        
        return self._cv2_to_bytes(warped_image)  

    async def mirror(  
        self,   
        image_bytes: bytes,   
        mirror_axis: str  
    ) -> bytes:  
        """Mirror the image along specified axis.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            mirror_axis (str): Axis of mirroring.  
        
        Returns:  
            bytes: Mirrored image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Apply mirroring based on axis  
        if mirror_axis == "VERTICAL":  
            mirrored_image = cv2.flip(image, 1)  # Horizontal flip  
        elif mirror_axis == "HORIZONTAL":  
            mirrored_image = cv2.flip(image, 0)  # Vertical flip  
        elif mirror_axis == "DIAGONAL_TOP_LEFT":  
            mirrored_image = cv2.transpose(image)  
        elif mirror_axis == "DIAGONAL_TOP_RIGHT":  
            mirrored_image = cv2.transpose(cv2.flip(image, 1))  
        else:  
            raise ValueError(f"Invalid mirror axis: {mirror_axis}")  
        
        return self._cv2_to_bytes(mirrored_image)  

    async def distort(  
        self,   
        image_bytes: bytes,   
        distortion_type: str,   
        intensity: float = 0.5  
    ) -> bytes:  
        """Apply complex image distortion.  
        
        Args:  
            image_bytes (bytes): Input image bytes.  
            distortion_type (str): Type of distortion.  
            intensity (float): Distortion intensity.  
        
        Returns:  
            bytes: Distorted image bytes.  
        """  
        # Convert bytes to OpenCV image  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Get image dimensions  
        height, width = image.shape[:2]  
        
        # Create a copy of the image to modify  
        distorted_image = image.copy()  
        
        # Implement different distortion types  
        if distortion_type == "WAVE":  
            # Sine wave distortion  
            for x in range(width):  
                for y in range(height):  
                    offset_x = int(20 * np.sin(2 * 3.14 * y / 150) * intensity)  
                    if 0 <= x + offset_x < width:  
                        distorted_image[y, x] = image[y, x + offset_x]  
        
        elif distortion_type == "RIPPLE":  
            # Radial ripple distortion  
            center_x, center_y = width // 2, height // 2  
            for x in range(width):  
                for y in range(height):  
                    dx = x - center_x  
                    dy = y - center_y  
                    
                    # Add a small epsilon to avoid division by zero  
                    distance = np.sqrt(dx*dx + dy*dy) + 1e-8  
                    
                    offset = int(20 * np.sin(distance / 10) * intensity)  
                    
                    # Safer calculation of new coordinates  
                    new_x = x + int(offset * dx / distance) if distance != 0 else x  
                    new_y = y + int(offset * dy / distance) if distance != 0 else y  
                    
                    if 0 <= new_x < width and 0 <= new_y < height:  
                        distorted_image[y, x] = image[new_y, new_x]  
        
        # Add more distortion types
        elif distortion_type == "SPHERIZE":
            # Spherical distortion effect
            center_x, center_y = width // 2, height // 2  
            max_radius = min(width, height) / 2  
            
            for x in range(width):  
                for y in range(height):  
                    dx = x - center_x  
                    dy = y - center_y  
                    distance = np.sqrt(dx*dx + dy*dy) + 1e-8  
                    
                    # Non-linear mapping
                    scale = 1 - (distance / max_radius) * intensity  
                    
                    new_x = int(center_x + dx * scale)  
                    new_y = int(center_y + dy * scale)  
                    
                    if 0 <= new_x < width and 0 <= new_y < height:  
                        distorted_image[y, x] = image[new_y, new_x]  
        
        elif distortion_type == "TWIRL":  
            # Rotation distortion effect
            center_x, center_y = width // 2, height // 2  
            max_radius = min(width, height) / 2  
            
            for x in range(width):  
                for y in range(height):  
                    dx = x - center_x  
                    dy = y - center_y  
                    distance = np.sqrt(dx*dx + dy*dy) + 1e-8  
                    
                    # Calculate rotation angle
                    angle = intensity * (max_radius - distance) * (np.pi / 180)

                    # Rotation transformation
                    rotated_x = int(dx * np.cos(angle) - dy * np.sin(angle))  
                    rotated_y = int(dx * np.sin(angle) + dy * np.cos(angle))  
                    
                    new_x = rotated_x + center_x  
                    new_y = rotated_y + center_y  
                    
                    if 0 <= new_x < width and 0 <= new_y < height:  
                        distorted_image[y, x] = image[new_y, new_x]  
        
        elif distortion_type == "PINCH":  
            # Squeeze/expand effect
            center_x, center_y = width // 2, height // 2  
            max_radius = min(width, height) / 2  
            
            for x in range(width):  
                for y in range(height):  
                    dx = x - center_x  
                    dy = y - center_y  
                    distance = np.sqrt(dx*dx + dy*dy) + 1e-8  
                    
                    # Non-linear mapping, adjust based on distance from center
                    if distance < max_radius:
                        # Create squeeze/expand effect based on intensity
                        scale = 1 - (distance / max_radius) ** (1 + intensity * 2)  
                        
                        new_x = int(center_x + dx * scale)  
                        new_y = int(center_y + dy * scale)  
                        
                        if 0 <= new_x < width and 0 <= new_y < height:  
                            distorted_image[y, x] = image[new_y, new_x]  
        
        return self._cv2_to_bytes(distorted_image)  