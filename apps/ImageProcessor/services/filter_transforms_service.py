import cv2  
import numpy as np  
from typing import Tuple  
import io  
import asyncio  
from matplotlib import colors  
import random  

class FilterTransformsService:  
    async def apply_classic_filter(  
        self,   
        image_bytes: bytes,   
        filter_type: str,   
        intensity: float = 0.7  
    ) -> bytes:  
        """Apply classic photography filter effects.

        Args:
            image_bytes (bytes): Input image byte stream.
            filter_type (str): Filter type (SEPIA, NOIR, VINTAGE, etc.).
            intensity (float): Filter effect intensity, between 0 and 1.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        # Convert image bytes to OpenCV format  
        image = self._bytes_to_cv2(image_bytes)  
        result = None  

        # Apply different filters based on filter_type  
        if filter_type == "SEPIA":  
            result = self._apply_sepia(image, intensity)  
        elif filter_type == "NOIR":  
            result = self._apply_noir(image, intensity)  
        elif filter_type == "VINTAGE":  
            result = self._apply_vintage(image, intensity)  
        elif filter_type == "POLAROID":  
            result = self._apply_polaroid(image, intensity)  
        elif filter_type == "AGED_FILM":  
            result = self._apply_aged_film(image, intensity)  
        elif filter_type == "SOFT_FOCUS":  
            result = self._apply_soft_focus(image, intensity)  
        elif filter_type == "CROSS_PROCESS":  
            result = self._apply_cross_process(image, intensity)  
        else:  
            raise ValueError(f"Unsupported filter type: {filter_type}")  

        # Convert back to bytes  
        return self._cv2_to_bytes(result)  

    async def apply_artistic_filter(  
        self,   
        image_bytes: bytes,   
        filter_type: str,   
        detail_level: str = "MEDIUM"  
    ) -> bytes:  
        """Apply artistic and creative filter effects.

        Args:
            image_bytes (bytes): Input image byte stream.
            filter_type (str): Artistic filter type.
            detail_level (str): Detail level of artistic effect (LOW, MEDIUM, HIGH).

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        print(f"Starting apply_artistic_filter - Type: {filter_type}, Detail Level: {detail_level}")  
        
        try:  
            # Convert image bytes to OpenCV format  
            print(f"Converting image bytes to OpenCV format, bytes length: {len(image_bytes)}")  
            image = self._bytes_to_cv2(image_bytes)  
            print(f"Image shape: {image.shape}, dtype: {image.dtype}")  
            
            # Map detail level to numerical values  
            detail_map = {  
                "LOW": 0.3,  
                "MEDIUM": 0.6,  
                "HIGH": 0.9  
            }  
            detail_value = detail_map.get(detail_level, 0.6)  
            print(f"Detail level {detail_level} mapped to value: {detail_value}")  
            
            # Apply different artistic filters  
            result = None  
            
            if filter_type == "WATERCOLOR":  
                print("Calling _apply_watercolor method...")  
                result = self._apply_watercolor(image, detail_value)  
                print("_apply_watercolor completed")  
                
            elif filter_type == "PENCIL_SKETCH":  
                print("Calling _apply_pencil_sketch method...")  
                result = self._apply_pencil_sketch(image, detail_value)  
                print("_apply_pencil_sketch completed")  
                
            elif filter_type == "COMIC_BOOK":  
                print("Calling _apply_comic_book method...")  
                result = self._apply_comic_book(image, detail_value)  
                print("_apply_comic_book completed")  
                
            elif filter_type == "MOSAIC":  
                print("Calling _apply_mosaic method...")  
                result = self._apply_mosaic(image, detail_value)  
                print("_apply_mosaic completed")  
                
            elif filter_type == "POINTILLISM":  
                print("Calling _apply_pointillism method...")  
                result = self._apply_pointillism(image, detail_value)  
                print("_apply_pointillism completed")  
                
            elif filter_type == "CUBIST":  
                print("Calling _apply_cubist method...")  
                result = self._apply_cubist(image, detail_value)  
                print("_apply_cubist completed")  
                
            elif filter_type == "GLITCH":  
                print("Calling _apply_glitch method...")  
                result = self._apply_glitch(image, detail_value)  
                print("_apply_glitch completed")  
                
            else:  
                print(f"Unsupported filter type: {filter_type}")  
                raise ValueError(f"Unsupported artistic filter type: {filter_type}")  
            
            if result is None:  
                print("WARNING: Filter method returned None!")  
                raise ValueError(f"Filter processing failed for type: {filter_type}")  
                
            print(f"Filter result shape: {result.shape}, dtype: {result.dtype}")  
            
            # Convert back to bytes  
            print("Converting result back to bytes...")  
            bytes_result = self._cv2_to_bytes(result)  
            print(f"Conversion completed, bytes length: {len(bytes_result)}")  
            
            return bytes_result  
            
        except Exception as e:  
            import traceback  
            print(f"Error in apply_artistic_filter: {str(e)}")  
            print(traceback.format_exc())  
            raise  

    async def apply_edge_detection(  
        self,   
        image_bytes: bytes,   
        edge_algorithm: str = "CANNY",   
        edge_color: str = "#000000"  
    ) -> bytes:  
        """Apply advanced edge detection and tracing.

        Args:
            image_bytes (bytes): Input image byte stream.
            edge_algorithm (str): Edge detection algorithm.
            edge_color (str): Color of detected edges (hexadecimal format).

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        # Convert image bytes to OpenCV format  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Convert to grayscale for edge detection  
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  
        
        # Apply edge detection based on selected algorithm  
        if edge_algorithm == "SOBEL":  
            sobelx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)  
            sobely = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)  
            edges = cv2.magnitude(sobelx, sobely)  
            edges = cv2.normalize(edges, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)  
        elif edge_algorithm == "CANNY":  
            edges = cv2.Canny(gray, 100, 200)  
        elif edge_algorithm == "LAPLACIAN":  
            edges = cv2.Laplacian(gray, cv2.CV_64F)  
            edges = cv2.normalize(np.abs(edges), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)  
        elif edge_algorithm == "PREWITT":  
            kernelx = np.array([[1, 1, 1], [0, 0, 0], [-1, -1, -1]])  
            kernely = np.array([[-1, 0, 1], [-1, 0, 1], [-1, 0, 1]])  
            img_prewittx = cv2.filter2D(gray, -1, kernelx)  
            img_prewitty = cv2.filter2D(gray, -1, kernely)  
            edges = cv2.magnitude(img_prewittx.astype(np.float32), img_prewitty.astype(np.float32))  
            edges = cv2.normalize(edges, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)  
        elif edge_algorithm == "ROBERTS":  
            kernelx = np.array([[1, 0], [0, -1]])  
            kernely = np.array([[0, 1], [-1, 0]])  
            img_robertsx = cv2.filter2D(gray, -1, kernelx)  
            img_robertsy = cv2.filter2D(gray, -1, kernely)  
            edges = cv2.magnitude(img_robertsx.astype(np.float32), img_robertsy.astype(np.float32))  
            edges = cv2.normalize(edges, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)  
        else:  
            raise ValueError(f"Unsupported edge detection algorithm: {edge_algorithm}")  
        
        # Convert hex color to BGR  
        rgb_color = colors.hex2color(edge_color)  
        bgr_color = (int(rgb_color[2]*255), int(rgb_color[1]*255), int(rgb_color[0]*255))  
        
        # Create colored edge image  
        result = np.zeros_like(image)  
        for i in range(3):  
            result[:,:,i] = edges * bgr_color[i] / 255  
            
        # Convert back to bytes  
        return self._cv2_to_bytes(result.astype(np.uint8))  

    async def apply_convolution_filter(  
        self,   
        image_bytes: bytes,   
        kernel_type: str,   
        kernel_size: int = 3  
    ) -> bytes:  
        """Apply advanced image convolution filters.

        Args:
            image_bytes (bytes): Input image byte stream.
            kernel_type (str): Convolution kernel type.
            kernel_size (int): Convolution kernel size.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        # Convert image bytes to OpenCV format  
        image = self._bytes_to_cv2(image_bytes)  
        
        # Define kernels based on type and size  
        if kernel_type == "SHARPEN":  
            if kernel_size == 3:  
                kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])  
            elif kernel_size == 5:  
                kernel = np.array([  
                    [-1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1],  
                    [-1, -1, 25, -1, -1],  
                    [-1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1]  
                ])  
            else:  # kernel_size == 7  
                kernel = np.array([  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, 49, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1]  
                ])  
        elif kernel_type == "BLUR":  
            kernel = np.ones((kernel_size, kernel_size), np.float32) / (kernel_size * kernel_size)  
        elif kernel_type == "EDGE_ENHANCE":  
            if kernel_size == 3:  
                kernel = np.array([[-1, -1, -1], [-1, 8, -1], [-1, -1, -1]])  
            elif kernel_size == 5:  
                kernel = np.array([  
                    [-1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1],  
                    [-1, -1, 24, -1, -1],  
                    [-1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1]  
                ])  
            else:  # kernel_size == 7  
                kernel = np.array([  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, 48, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1],  
                    [-1, -1, -1, -1, -1, -1, -1]  
                ])  
        elif kernel_type == "EMBOSS":  
            if kernel_size == 3:  
                kernel = np.array([[-2, -1, 0], [-1, 1, 1], [0, 1, 2]])  
            elif kernel_size == 5:  
                kernel = np.array([  
                    [-2, -2, -2, -1, 0],  
                    [-2, -2, -1, 0, 0],  
                    [-2, -1, 1, 1, 0],  
                    [-1, 0, 1, 2, 2],  
                    [0, 0, 1, 2, 2]  
                ])  
            else:  # kernel_size == 7  
                kernel = np.array([  
                    [-3, -3, -3, -2, -1, 0, 0],  
                    [-3, -3, -2, -2, -1, 0, 0],  
                    [-3, -2, -2, -1, 0, 0, 0],  
                    [-2, -2, -1, 1, 1, 1, 2],  
                    [-1, -1, 0, 1, 2, 2, 3],  
                    [0, 0, 0, 1, 2, 3, 3],  
                    [0, 0, 1, 2, 3, 3, 3]  
                ])  
        elif kernel_type == "GAUSSIAN_BLUR":  
            result = cv2.GaussianBlur(image, (kernel_size, kernel_size), 0)  
            return self._cv2_to_bytes(result)  
        elif kernel_type == "MOTION_BLUR":  
            # Create motion blur kernel  
            kernel = np.zeros((kernel_size, kernel_size))  
            kernel[int((kernel_size-1)/2), :] = np.ones(kernel_size)  
            kernel = kernel / kernel_size  
        else:  
            raise ValueError(f"Unsupported kernel type: {kernel_type}")  
        
        # Apply convolution  
        result = cv2.filter2D(image, -1, kernel)  
        
        # Convert back to bytes  
        return self._cv2_to_bytes(result)  

    async def apply_noise_filter(  
        self,   
        image_bytes: bytes,   
        noise_type: str = "GAUSSIAN",   
        noise_intensity: float = 0.3  
    ) -> bytes:  
        """Apply noise and grain effect filters.

        Args:
            image_bytes (bytes): Input image byte stream.
            noise_type (str): Noise effect type.
            noise_intensity (float): Noise effect intensity, between 0 and 1.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing fails.
        """
        try:  
            # Debug info  
            print(f"Applying noise filter - Type: {noise_type}, Intensity: {noise_intensity} (type: {type(noise_intensity)})")  
            print(f"Input image bytes length: {len(image_bytes)}")  
            
            # Ensure noise_intensity is float  
            if isinstance(noise_intensity, str):  
                print(f"Converting intensity from string: '{noise_intensity}' to float")  
                noise_intensity = float(noise_intensity)  
            
            # Convert image bytes to OpenCV format  
            image = self._bytes_to_cv2(image_bytes)  
            print(f"Image shape: {image.shape}, dtype: {image.dtype}")  
            
            # Check for empty or invalid image  
            if image is None or image.size == 0:  
                raise ValueError("Invalid or empty image data")  
                
            # Create a copy of the image for adding noise  
            noisy_image = image.copy().astype(np.float32)  
            print(f"Converted to float32. Range: {np.min(noisy_image)} to {np.max(noisy_image)}")  
            
            # Apply different noise types  
            if noise_type == "GAUSSIAN":  
                print("Applying GAUSSIAN noise")  
                # Generate Gaussian noise  
                mean = 0  
                stddev = noise_intensity * 50  
                print(f"Gaussian parameters - mean: {mean}, stddev: {stddev}")  
                
                noise = np.random.normal(mean, stddev, image.shape).astype(np.float32)  
                print(f"Noise shape: {noise.shape}, range: {np.min(noise)} to {np.max(noise)}")  
                
                noisy_image = cv2.add(noisy_image, noise)  
                print(f"After adding noise: range {np.min(noisy_image)} to {np.max(noisy_image)}")  
                
            elif noise_type == "SALT_PEPPER":  
                print("Applying SALT_PEPPER noise")  
                # Salt and pepper noise  
                s_vs_p = 0.5  
                amount = noise_intensity * 0.2  
                print(f"Salt vs Pepper ratio: {s_vs_p}, amount: {amount}")  
                
                # Calculate number of salt & pepper points  
                num_salt = int(amount * image.size * s_vs_p)  
                num_pepper = int(amount * image.size * (1. - s_vs_p))  
                print(f"Number of salt points: {num_salt}, pepper points: {num_pepper}")  
                
                try:  
                    # Salt (white) noise  
                    if num_salt > 0:  
                        # Generate random coordinate arrays for each dimension  
                        coords_y = np.random.randint(0, image.shape[0], num_salt)  
                        coords_x = np.random.randint(0, image.shape[1], num_salt)  
                        
                        # Apply salt  
                        for i in range(num_salt):  
                            if i < len(coords_y) and i < len(coords_x):  
                                y, x = coords_y[i], coords_x[i]  
                                if y < image.shape[0] and x < image.shape[1]:  
                                    noisy_image[y, x, :] = 255  
                    
                    # Pepper (black) noise  
                    if num_pepper > 0:  
                        # Generate random coordinate arrays for each dimension  
                        coords_y = np.random.randint(0, image.shape[0], num_pepper)  
                        coords_x = np.random.randint(0, image.shape[1], num_pepper)  
                        
                        # Apply pepper  
                        for i in range(num_pepper):  
                            if i < len(coords_y) and i < len(coords_x):  
                                y, x = coords_y[i], coords_x[i]  
                                if y < image.shape[0] and x < image.shape[1]:  
                                    noisy_image[y, x, :] = 0  
                    
                    print("Salt and pepper applied successfully")  
                except Exception as e:  
                    print(f"Error in salt & pepper noise: {e}")  
                    # Fallback to simple approach  
                    mask = np.random.random(image.shape[:2])  
                    # Salt  
                    noisy_image[mask < amount * s_vs_p] = 255  
                    # Pepper  
                    noisy_image[mask > 1 - amount * (1 - s_vs_p)] = 0  
                    
            elif noise_type == "FILM_GRAIN":  
                print("Applying FILM_GRAIN effect")  
                # Film grain effect (more subtle grain pattern)  
                grain_size = max(1, int((1 - noise_intensity) * 10))  
                print(f"Grain size: {grain_size}")  
                
                try:  
                    # Generate smaller noise pattern and resize  
                    small_shape = (max(1, image.shape[0]//grain_size),   
                                max(1, image.shape[1]//grain_size),   
                                image.shape[2])  
                    print(f"Small noise shape: {small_shape}")  
                    
                    noise = np.random.normal(0, noise_intensity * 30, small_shape).astype(np.float32)  
                    print(f"Initial noise range: {np.min(noise)} to {np.max(noise)}")  
                    
                    noise = cv2.resize(noise, (image.shape[1], image.shape[0]))  
                    print(f"Resized noise shape: {noise.shape}")  
                    
                    noisy_image = cv2.add(noisy_image, noise)  
                    print(f"After adding grain: range {np.min(noisy_image)} to {np.max(noisy_image)}")  
                except Exception as e:  
                    print(f"Error in film grain: {e}")  
                    # Fallback to simpler noise  
                    noise = np.random.normal(0, noise_intensity * 30, image.shape).astype(np.float32)  
                    noisy_image = cv2.add(noisy_image, noise)  
                    
            elif noise_type == "DIGITAL_NOISE":  
                print("Applying DIGITAL_NOISE effect")  
                # Digital noise (color channel noise)  
                try:  
                    for c in range(image.shape[2]):  
                        print(f"Processing channel {c}")  
                        noise = np.random.normal(0, noise_intensity * 50, (image.shape[0], image.shape[1])).astype(np.float32)  
                        print(f"Channel {c} noise range: {np.min(noise)} to {np.max(noise)}")  
                        
                        channel = noisy_image[:,:,c]  
                        channel = cv2.add(channel, noise)  
                        noisy_image[:,:,c] = channel  
                        
                    print(f"After digital noise: range {np.min(noisy_image)} to {np.max(noisy_image)}")  
                except Exception as e:  
                    print(f"Error in digital noise: {e}")  
                    # Fallback  
                    noise = np.random.normal(0, noise_intensity * 30, image.shape).astype(np.float32)  
                    noisy_image = cv2.add(noisy_image, noise)  
                    
            elif noise_type == "MONOCHROME_GRAIN":  
                print("Applying MONOCHROME_GRAIN effect")  
                # Monochrome grain (same noise pattern for all channels)  
                try:  
                    noise = np.random.normal(0, noise_intensity * 40, (image.shape[0], image.shape[1])).astype(np.float32)  
                    print(f"Monochrome noise shape: {noise.shape}, range: {np.min(noise)} to {np.max(noise)}")  
                    
                    for c in range(image.shape[2]):  
                        print(f"Applying to channel {c}")  
                        channel = noisy_image[:,:,c]  
                        channel = cv2.add(channel, noise)  
                        noisy_image[:,:,c] = channel  
                        
                    print(f"After monochrome grain: range {np.min(noisy_image)} to {np.max(noisy_image)}")  
                except Exception as e:  
                    print(f"Error in monochrome grain: {e}")  
                    # Fallback  
                    noise = np.random.normal(0, noise_intensity * 20, image.shape).astype(np.float32)  
                    noisy_image = cv2.add(noisy_image, noise)  
            else:  
                print(f"Unsupported noise type: {noise_type}")  
                raise ValueError(f"Unsupported noise type: {noise_type}")  
                
            # Clip values to valid range  
            print(f"Before clipping: range {np.min(noisy_image)} to {np.max(noisy_image)}")  
            noisy_image = np.clip(noisy_image, 0, 255).astype(np.uint8)  
            print(f"After clipping: range {np.min(noisy_image)} to {np.max(noisy_image)}")  
            
            # Convert back to bytes  
            result = self._cv2_to_bytes(noisy_image)  
            print(f"Output bytes length: {len(result)}")  
            return result  
            
        except Exception as e:  
            import traceback  
            print(f"Error in apply_noise_filter: {str(e)}")  
            print(traceback.format_exc())  
            raise  

    def _bytes_to_cv2(self, image_bytes: bytes) -> np.ndarray:  
        """Convert byte stream to OpenCV image.

        Args:
            image_bytes (bytes): Image byte stream.

        Returns:
            np.ndarray: OpenCV format image.
        """
        nparr = np.frombuffer(image_bytes, np.uint8)  
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)  
        return image  

    def _cv2_to_bytes(self, image: np.ndarray) -> bytes:  
        """Convert OpenCV image to byte stream.

        Args:
            image (np.ndarray): OpenCV format image.

        Returns:
            bytes: Image byte stream.
        """
        success, encoded_image = cv2.imencode(".png", image)  
        if not success:  
            raise ValueError("Failed to encode image")  
        return encoded_image.tobytes()  

    # Classic filter implementations  
    def _apply_sepia(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply sepia filter."""
        sepia_filter = np.array([  
            [0.393, 0.769, 0.189],  
            [0.349, 0.686, 0.168],  
            [0.272, 0.534, 0.131]  
        ])  
        
        # Apply sepia transformation  
        sepia_img = cv2.transform(image, sepia_filter)  
        sepia_img = np.clip(sepia_img, 0, 255).astype(np.uint8)  
        
        # Blend with original based on intensity  
        return cv2.addWeighted(image, 1 - intensity, sepia_img, intensity, 0)  

    def _apply_noir(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply black and white film style filter."""
        # Convert to grayscale  
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  
        
        # Increase contrast  
        gray = cv2.convertScaleAbs(gray, alpha=1.1, beta=10)  
        
        # Add grain based on intensity  
        if intensity > 0.2:  
            grain = np.random.normal(0, 15 * intensity, gray.shape).astype(np.float32)  
            gray = np.clip(gray.astype(np.float32) + grain, 0, 255).astype(np.uint8)  
        
        # Convert back to color (but still grayscale values)  
        noir = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)  
        
        # Blend with original based on intensity  
        return cv2.addWeighted(image, 1 - intensity, noir, intensity, 0)  

    def _apply_vintage(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply vintage style filter."""
        # Apply slight sepia tone  
        sepia = self._apply_sepia(image, intensity * 0.7)  
        
        # Add vignette effect  
        rows, cols = image.shape[:2]  
        kernel_x = cv2.getGaussianKernel(cols, cols/2)  
        kernel_y = cv2.getGaussianKernel(rows, rows/2)  
        kernel = kernel_y * kernel_x.T  
        mask = kernel / np.linalg.norm(kernel)  
        mask = mask * 0.8 + 0.2  # scale to avoid too dark corners  
        
        # Apply vignette and reduce saturation  
        vintage = np.copy(sepia)  
        for i in range(3):  
            vintage[:,:,i] = vintage[:,:,i] * mask  
            
        # Reduce saturation slightly  
        hsv = cv2.cvtColor(vintage, cv2.COLOR_BGR2HSV)  
        hsv[:,:,1] = hsv[:,:,1] * 0.8  
        vintage = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)  
        
        # Blend based on intensity  
        return cv2.addWeighted(image, 1 - intensity, vintage, intensity, 0)  

    def _apply_polaroid(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply Polaroid camera style filter."""
        # Increase contrast and add warm tone  
        polaroid = cv2.convertScaleAbs(image, alpha=1.2, beta=10)  
        
        # Add white border  
        border_size = int(min(image.shape[0], image.shape[1]) * 0.05)  
        polaroid = cv2.copyMakeBorder(  
            polaroid,  
            top=border_size,   
            bottom=border_size*5,   
            left=border_size,   
            right=border_size,  
            borderType=cv2.BORDER_CONSTANT,   
            value=[255, 255, 255]  
        )  
        
        # Slight vignette effect  
        rows, cols = polaroid.shape[:2]  
        kernel_x = cv2.getGaussianKernel(cols, cols/2)  
        kernel_y = cv2.getGaussianKernel(rows, rows/2)  
        kernel = kernel_y * kernel_x.T  
        mask = kernel / np.linalg.norm(kernel)  
        mask = mask * 0.5 + 0.5  # less strong vignette  
        
        # Apply vignette to non-border areas only  
        for i in range(3):  
            temp = polaroid[:,:,i].astype(np.float32)  
            temp[:image.shape[0]+border_size, border_size:border_size+image.shape[1]] *= mask[:image.shape[0]+border_size, :image.shape[1]]  
            polaroid[:,:,i] = temp.astype(np.uint8)  
            
        # No need to blend with original since we added borders  
        # If blending is required, we would need to handle the different sizes  
        return polaroid  

    def _apply_aged_film(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply old film style filter."""
        # Reduce saturation and add color shift toward yellow/brown  
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)  
        hsv[:,:,1] = hsv[:,:,1] * (1 - intensity * 0.3)  # reduce saturation  
        aged = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)  
        
        # Add warm/yellow tint  
        aged = aged.astype(np.float32)  
        aged[:,:,0] *= 0.9  # reduce blue channel  
        aged[:,:,1] *= 1.0  # keep green channel  
        aged[:,:,2] *= 1.1  # increase red channel  
        aged = np.clip(aged, 0, 255).astype(np.uint8)  
        
        # Add film grain  
        noise = np.random.normal(0, 20 * intensity, image.shape).astype(np.float32)  
        aged = np.clip(aged.astype(np.float32) + noise, 0, 255).astype(np.uint8)  
        
        # Add scratches (vertical lines)  
        if intensity > 0.5:  
            num_scratches = int(5 * intensity)  
            for _ in range(num_scratches):  
                x = np.random.randint(0, image.shape[1])  
                aged[10:image.shape[0]-10, x:x+1, :] = 255  
                
        # Blend with original based on intensity  
        return cv2.addWeighted(image, 1 - intensity, aged, intensity, 0)  

    def _apply_soft_focus(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply soft focus effect filter."""
        # Create blurred version  
        blur_amount = int(5 + 10 * intensity)  
        if blur_amount % 2 == 0:  
            blur_amount += 1  # ensure odd kernel size  
        blurred = cv2.GaussianBlur(image, (blur_amount, blur_amount), 0)  
        
        # Blend original with blurred version  
        soft_focus = cv2.addWeighted(image, 1 - intensity * 0.8, blurred, intensity * 0.8, 0)  
        
        # Add slight brightness  
        soft_focus = cv2.convertScaleAbs(soft_focus, alpha=1.0, beta=intensity * 10)  
        
        return soft_focus  

    def _apply_cross_process(self, image: np.ndarray, intensity: float) -> np.ndarray:  
        """Apply cross-processing effect filter."""
        # Increase contrast  
        cross = cv2.convertScaleAbs(image, alpha=1.1, beta=10)  
        
        # Manipulate color channels for cross-processing effect  
        cross = cross.astype(np.float32)  
        
        # Increase green in shadows, blue in highlights  
        cross[:,:,1] = np.minimum(cross[:,:,1] * 1.1, 255)  # boost green  
        cross[:,:,0] = np.minimum(cross[:,:,0] * 1.2, 255)  # boost blue  
        
        # Adjust red channel curve  
        red_channel = cross[:,:,2]  
        red_channel = red_channel * 0.9  # reduce red slightly  
        cross[:,:,2] = red_channel  
        
        cross = np.clip(cross, 0, 255).astype(np.uint8)  
        
        # Apply color curve adjustments  
        lut = np.zeros((1, 256, 3), dtype=np.uint8)  
        
        # Blue channel curve (S-curve for more blue in highlights)  
        for i in range(256):  
            val = int(255 * (np.sin((i/255 - 0.5) * np.pi) * 0.5 + 0.5))  
            lut[0,i,0] = np.clip(int(i * 0.7 + val * 0.3), 0, 255)  
        
        # Green channel (slight boost)  
        for i in range(256):  
            lut[0,i,1] = np.clip(int(i * 1.1), 0, 255)  
            
        # Red channel (reduce slightly)  
        for i in range(256):  
            lut[0,i,2] = np.clip(int(i * 0.95), 0, 255)  
            
        cross = cv2.LUT(cross, lut)  
        
        # Blend with original based on intensity  
        return cv2.addWeighted(image, 1 - intensity, cross, intensity, 0)  

    # Artistic filter implementations  
    def _apply_watercolor(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply watercolor painting filter effect."""
        # Bilateral filter to smooth while preserving edges  
        d = int(9 * (1 - detail_level) + 5)  # diameter of each pixel neighborhood  
        sigmaColor = 150 * (1 - detail_level) + 75  # filter sigma in the color space  
        sigmaSpace = 150 * (1 - detail_level) + 75  # filter sigma in the coordinate space  
        
        # Apply bilateral filter multiple times for stronger effect  
        filtered = image.copy()  
        for _ in range(2):  
            filtered = cv2.bilateralFilter(filtered, d, sigmaColor, sigmaSpace)  
        
        # Enhance edges  
        edges = cv2.Canny(filtered, 150, 300)  
        edges = cv2.dilate(edges, np.ones((2, 2), np.uint8), iterations=1)  
        edges_inv = 255 - edges  
        
        # Create mask for edge overlay  
        edges_3channel = cv2.cvtColor(edges_inv, cv2.COLOR_GRAY2BGR)  
        
        # Blend with original  
        watercolor = cv2.bitwise_and(filtered, edges_3channel)  
        
        # Enhance saturation for watercolor look  
        hsv = cv2.cvtColor(watercolor, cv2.COLOR_BGR2HSV)  
        hsv[:,:,1] = hsv[:,:,1] * 1.2  # increase saturation  
        watercolor = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)  
        
        return watercolor  

    def _apply_pencil_sketch(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply pencil sketch filter effect."""
        # Convert to grayscale  
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  
        
        # Invert the grayscale image  
        inverted = 255 - gray  
        
        # Apply Gaussian blur  
        blur_amount = int((1 - detail_level) * 15 + 5)  
        if blur_amount % 2 == 0:  
            blur_amount += 1  # ensure odd kernel size  
            
        blurred = cv2.GaussianBlur(inverted, (blur_amount, blur_amount), 0)  
        
        # Blend using color dodge  
        sketch = cv2.divide(gray, 255 - blurred, scale=256)  
        
        # Adjust contrast based on detail level  
        sketch = cv2.convertScaleAbs(sketch, alpha=1 + detail_level, beta=0)  
        
        # Convert back to BGR  
        sketch_bgr = cv2.cvtColor(sketch, cv2.COLOR_GRAY2BGR)  
        
        return sketch_bgr  

    def _apply_comic_book(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply comic book style filter effect."""
        # Bilateral filter to smooth while preserving edges  
        d = int(9 * (1 - detail_level) + 5)  
        sigmaColor = 150 * (1 - detail_level) + 75  
        sigmaSpace = 150 * (1 - detail_level) + 75  
        
        # Apply bilateral filter  
        filtered = cv2.bilateralFilter(image, d, sigmaColor, sigmaSpace)  
        
        # Quantize colors (reduce color palette)  
        Z = filtered.reshape((-1, 3))  
        Z = np.float32(Z)  
        
        # Define criteria, number of clusters(K) and apply kmeans()  
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)  
        K = int(4 + detail_level * 4)  # Number of colors based on detail level  
        _, label, center = cv2.kmeans(Z, K, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)  
        
        # Convert back to uint8  
        center = np.uint8(center)  
        res = center[label.flatten()]  
        quantized = res.reshape((image.shape))  
        
        # Find edges  
        edges = cv2.Canny(filtered, 100, 200)  
        edges = cv2.dilate(edges, np.ones((2, 2), np.uint8), iterations=1)  
        
        # Convert edges to 3-channel  
        edges_bgr = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)  
        
        # Combine quantized image with edges (black edges)  
        comic = cv2.subtract(quantized, edges_bgr)  
        
        return comic  

    def _apply_mosaic(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply mosaic filter effect."""
        # Determine cell size based on detail level (smaller cell = more detail)  
        height, width = image.shape[:2]  
        cell_size = int((1 - detail_level) * 30 + 5)  # 5 to 35 pixels  
        
        # Calculate number of cells  
        h_cells = height // cell_size  
        w_cells = width // cell_size  
        
        # Resize down and then back up to create mosaic effect  
        small = cv2.resize(image, (w_cells, h_cells), interpolation=cv2.INTER_LINEAR)  
        result = cv2.resize(small, (width, height), interpolation=cv2.INTER_NEAREST)  
        
        return result  

    def _apply_pointillism(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply pointillism style filter effect."""
        # Create a blank canvas  
        canvas = np.ones_like(image) * 255  
        
        # Determine dot size and density based on detail level  
        dot_size_max = int((1 - detail_level) * 10 + 3)  # 3 to 13 pixels  
        dot_size_min = max(1, dot_size_max // 2)  
        
        # Determine number of dots based on detail level  
        height, width = image.shape[:2]  
        area = height * width  
        num_dots = int(area * detail_level * 0.01)  # 0.1% to 1% of pixels as dots  
        
        # Place random dots  
        for _ in range(num_dots):  
            # Random position  
            x = np.random.randint(0, width)  
            y = np.random.randint(0, height)  
            
            # Random size  
            size = np.random.randint(dot_size_min, dot_size_max + 1)  
            
            # Get color from original image  
            color = image[y, x].tolist()  
            
            # Draw the dot  
            cv2.circle(canvas, (x, y), size, color, -1)  
            
        return canvas  

    def _apply_cubist(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply cubism style filter effect."""
        height, width = image.shape[:2]  
        result = np.zeros_like(image)  
        
        # Determine number and size of segments based on detail level  
        num_segments = int(10 + detail_level * 30)  # 10 to 40 segments  
        
        # Create random segments  
        for _ in range(num_segments):  
            # Random position and size for segment  
            x1 = np.random.randint(0, width)  
            y1 = np.random.randint(0, height)  
            w = np.random.randint(width // 10, width // 3)  
            h = np.random.randint(height // 10, height // 3)  
            x2 = min(x1 + w, width)  
            y2 = min(y1 + h, height)  
            
            # Random position to sample from original  
            sx = np.random.randint(0, width - (x2 - x1) + 1)  
            sy = np.random.randint(0, height - (y2 - y1) + 1)  
            
            # Copy segment  
            segment = image[sy:sy+(y2-y1), sx:sx+(x2-x1)].copy()  
            
            # Apply random transformation  
            if np.random.random() > 0.5:  
                segment = cv2.flip(segment, 1)  # horizontal flip  
                
            # Paste segment  
            result[y1:y2, x1:x2] = segment  
            
        # Fill any remaining black areas with original image  
        mask = np.all(result == 0, axis=2)  
        result[mask] = image[mask]  
        
        return result  

    def _apply_glitch(self, image: np.ndarray, detail_level: float) -> np.ndarray:  
        """Apply glitch art style filter effect."""
        try:  
            print(f"_apply_glitch - Starting with detail_level: {detail_level}")  
            print(f"Input image shape: {image.shape}, dtype: {image.dtype}")  
            
            result = image.copy()  
            height, width = image.shape[:2]  
            print(f"Image dimensions: height={height}, width={width}")  
            
            # Number of glitch effects based on detail level  
            num_glitches = int(5 + detail_level * 15)  # 5 to 20 glitches  
            print(f"Applying {num_glitches} glitch effects")  
            
            for i in range(num_glitches):  
                # Determine glitch type  
                glitch_type = np.random.randint(0, 4)  
                print(f"Glitch {i+1}/{num_glitches}: Type {glitch_type}")  
                
                if glitch_type == 0:  
                    # Horizontal shift  
                    y1 = np.random.randint(0, height)  
                    y2 = min(y1 + np.random.randint(5, 40), height)  
                    shift = np.random.randint(10, min(100, width//2))  # Ensure shift isn't too large  
                    
                    direction = np.random.choice([-1, 1])  
                    print(f"Horizontal shift: region y1={y1}, y2={y2}, shift={shift}, direction={direction}")  
                    
                    if y2 > y1 and shift > 0:  # Ensure valid regions  
                        if direction == 1:  
                            result[y1:y2, :-shift] = result[y1:y2, shift:]  
                        else:  
                            result[y1:y2, shift:] = result[y1:y2, :-shift]  
                    
                elif glitch_type == 1:  
                    # Color channel shift  
                    y1 = np.random.randint(0, height)  
                    y2 = min(y1 + np.random.randint(5, 40), height)  
                    shift = np.random.randint(5, min(30, width//3))  # Ensure shift isn't too large  
                    
                    channel = np.random.randint(0, 3)  
                    direction = np.random.choice([-1, 1])  
                    print(f"Channel shift: region y1={y1}, y2={y2}, shift={shift}, channel={channel}, direction={direction}")  
                    
                    if y2 > y1 and shift > 0:  # Ensure valid regions  
                        if direction == 1:  
                            result[y1:y2, :-shift, channel] = result[y1:y2, shift:, channel]  
                        else:  
                            result[y1:y2, shift:, channel] = result[y1:y2, :-shift, channel]  
                    
                elif glitch_type == 2:  
                    # Noise bar  
                    y1 = np.random.randint(0, height)  
                    y2 = min(y1 + np.random.randint(2, 10), height)  
                    
                    print(f"Noise bar: region y1={y1}, y2={y2}")  
                    
                    if y2 > y1:  # Ensure valid region  
                        noise = np.random.randint(0, 255, (y2-y1, width, 3), dtype=np.uint8)  
                        result[y1:y2, :] = noise  
                    
                elif glitch_type == 3:  
                    # Pixelation  
                    y1 = np.random.randint(0, height)  
                    y2 = min(y1 + np.random.randint(10, 50), height)  
                    
                    # Fix: Ensure we have a reasonable section to pixelate  
                    if y2 - y1 < 10:  
                        print(f"Skipping pixelation: region too small ({y2-y1} pixels)")  
                        continue  
                        
                    print(f"Pixelation: region y1={y1}, y2={y2}")  
                    
                    cell_size = np.random.randint(5, 20)  
                    temp = result[y1:y2, :]  
                    h, w = temp.shape[:2]  
                    print(f"Region dimensions: h={h}, w={w}, cell_size={cell_size}")  
                    
                    # Fix: Ensure target dimensions are at least 1x1  
                    target_width = max(1, w // cell_size)  
                    target_height = max(1, h // cell_size)  
                    print(f"Target resize dimensions: {target_width}x{target_height}")  
                    
                    # Resize down and back up  
                    small = cv2.resize(temp, (target_width, target_height))  
                    pixelated = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)  
                    
                    result[y1:y2, :] = pixelated  
            
            print("Glitch effect completed successfully")  
            return result  
            
        except Exception as e:  
            import traceback  
            print(f"Error in _apply_glitch: {str(e)}")  
            print(traceback.format_exc())  
            # Return original image as fallback  
            return image.copy()  