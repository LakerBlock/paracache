import cv2  
import numpy as np  
from PIL import Image, ExifTags, ImageFont, ImageDraw  
import piexif  
import io  
import random  
import string  
from typing import Dict, List, Any, Tuple, Optional  
import datetime  
import logging  

# Configure logging
logger = logging.getLogger(__name__)  

class MetadataTransformsService:  
    async def read_exif_metadata(self, image_bytes: bytes, detail_level: str = "STANDARD") -> Dict:  
        """Read EXIF metadata from image.

        Args:
            image_bytes (bytes): Input image byte stream.
            detail_level (str): Depth of metadata extraction (BASIC, STANDARD, COMPREHENSIVE).

        Returns:
            Dict: Dictionary containing extracted metadata.

        Raises:
            ValueError: If image processing or metadata extraction fails.
        """
        try:  
            # Create image from bytes  
            image = Image.open(io.BytesIO(image_bytes))  
            
            # Initialize result dictionary  
            metadata = {"Format": image.format}  
            
            # Check if image has exif data  
            if hasattr(image, '_getexif') and image._getexif() is not None:  
                exif_data = image._getexif()  
                
                # Process exif data based on detail level  
                if detail_level == "BASIC":  
                    # Basic info: image dimensions, format, creation date  
                    if 306 in exif_data:  # 306 is the tag for DateTime  
                        metadata["DateTime"] = exif_data[306]  
                    metadata["Dimensions"] = image.size  
                
                elif detail_level == "STANDARD":  
                    # Standard info: all basic + camera info, exposure, etc.  
                    for tag_id, value in exif_data.items():  
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))  
                        
                        # Skip binary data and convert to string for JSON serialization  
                        if isinstance(value, bytes):  
                            value = "binary data"  
                        elif not isinstance(value, (str, int, float, bool, type(None))):  
                            value = str(value)  
                            
                        metadata[tag_name] = value  
                
                elif detail_level == "COMPREHENSIVE":  
                    # Comprehensive: all standard + GPS, detailed maker notes if available  
                    for tag_id, value in exif_data.items():  
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))  
                        
                        # Handle GPS info specially  
                        if tag_name == 'GPSInfo':  
                            gps_data = {}  
                            for gps_tag_id, gps_value in value.items():  
                                gps_tag_name = ExifTags.GPSTAGS.get(gps_tag_id, str(gps_tag_id))  
                                if isinstance(gps_value, bytes):  
                                    gps_data[gps_tag_name] = "binary data"  
                                elif not isinstance(gps_value, (str, int, float, bool, type(None))):  
                                    gps_data[gps_tag_name] = str(gps_value)  
                                else:  
                                    gps_data[gps_tag_name] = gps_value  
                            metadata[tag_name] = gps_data  
                        else:  
                            # Skip binary data and convert to string for JSON serialization  
                            if isinstance(value, bytes):  
                                value = "binary data"  
                            elif not isinstance(value, (str, int, float, bool, type(None))):  
                                value = str(value)  
                                
                            metadata[tag_name] = value  
            
            # Add basic image info regardless of EXIF availability  
            metadata["Filename"] = "uploaded_image"  
            metadata["ImageSize"] = {"Width": image.width, "Height": image.height}  
            metadata["ImageMode"] = image.mode  
            
            return metadata  
            
        except Exception as e:  
            logger.error(f"Failed to extract metadata: {str(e)}")  
            raise ValueError(f"Failed to extract metadata: {str(e)}")  

    async def modify_exif_metadata(self, image_bytes: bytes, metadata_updates: Dict[str, Any]) -> bytes:  
        """Modify or add EXIF metadata to image.

        Args:
            image_bytes (bytes): Input image byte stream.
            metadata_updates (Dict[str, Any]): EXIF metadata key-value pairs to update.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing or metadata update fails.
        """
        try:  
            # Open image from bytes  
            img = Image.open(io.BytesIO(image_bytes))  
            
            # Check if image format supports EXIF  
            if img.format not in ["JPEG", "TIFF"]:  
                # Convert to JPEG if not supported  
                output = io.BytesIO()  
                img.convert("RGB").save(output, format="JPEG")  
                img = Image.open(output)  
            
            # Get existing EXIF data or create new  
            exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}  
            
            try:  
                # Try to get existing exif data  
                exif_bytes = piexif.dump(piexif.load(img.info.get("exif", b"")))  
                exif_dict = piexif.load(exif_bytes)  
            except:  
                # Continue with empty exif if failed  
                pass  
                
            # Process metadata updates  
            for key, value in metadata_updates.items():  
                if key == "Artist":  
                    exif_dict["0th"][piexif.ImageIFD.Artist] = str(value)  
                elif key == "Copyright":  
                    exif_dict["0th"][piexif.ImageIFD.Copyright] = str(value)  
                elif key == "DateTime":  
                    exif_dict["0th"][piexif.ImageIFD.DateTime] = str(value)  
                elif key == "ImageDescription":  
                    exif_dict["0th"][piexif.ImageIFD.ImageDescription] = str(value)  
                elif key == "GPSInfo" and isinstance(value, dict):  
                    # Handle GPS information  
                    if "Latitude" in value and "Longitude" in value:  
                        lat = float(value["Latitude"])  
                        lng = float(value["Longitude"])  
                        
                        # Convert decimal coordinates to DMS format  
                        lat_ref = "N" if lat >= 0 else "S"  
                        lng_ref = "E" if lng >= 0 else "W"  
                        lat = abs(lat)  
                        lng = abs(lng)  
                        
                        lat_deg = int(lat)  
                        lat_min = int((lat - lat_deg) * 60)  
                        lat_sec = int(((lat - lat_deg) * 60 - lat_min) * 60 * 100)  
                        
                        lng_deg = int(lng)  
                        lng_min = int((lng - lng_deg) * 60)  
                        lng_sec = int(((lng - lng_deg) * 60 - lng_min) * 60 * 100)  
                        
                        exif_dict["GPS"][piexif.GPSIFD.GPSLatitudeRef] = lat_ref  
                        exif_dict["GPS"][piexif.GPSIFD.GPSLatitude] = [(lat_deg, 1), (lat_min, 1), (lat_sec, 100)]  
                        exif_dict["GPS"][piexif.GPSIFD.GPSLongitudeRef] = lng_ref  
                        exif_dict["GPS"][piexif.GPSIFD.GPSLongitude] = [(lng_deg, 1), (lng_min, 1), (lng_sec, 100)]  
            
            # Prepare image for saving with updated EXIF  
            output = io.BytesIO()  
            
            # Dump updated EXIF data  
            exif_bytes = piexif.dump(exif_dict)  
            
            # Save with updated EXIF  
            if img.mode in ["RGBA", "LA"]:  
                background = Image.new(img.mode[:-1], img.size, (255, 255, 255))  
                background.paste(img, img.split()[-1])  
                background.save(output, format="JPEG", exif=exif_bytes)  
            else:  
                img.save(output, format=img.format, exif=exif_bytes)  
            
            return output.getvalue()  
            
        except Exception as e:  
            logger.error(f"Failed to modify metadata: {str(e)}")  
            raise ValueError(f"Failed to modify metadata: {str(e)}")  

    async def add_watermark(  
        self,   
        image_bytes: bytes,   
        watermark_type: str,   
        watermark_content: Dict[str, Any],   
        placement: str = "BOTTOM_RIGHT"  
    ) -> bytes:  
        """Add digital watermark to image.

        Args:
            image_bytes (bytes): Input image byte stream.
            watermark_type (str): Watermark type (TEXT, IMAGE, COPYRIGHT, DIGITAL_SIGNATURE).
            watermark_content (Dict[str, Any]): Watermark details.
            placement (str): Watermark position (TOP_LEFT, TOP_RIGHT, BOTTOM_LEFT, BOTTOM_RIGHT, CENTER).

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing or watermark addition fails.
        """
        try:  
            # Open image from bytes using PIL  
            img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")  
            
            # Create watermark based on type  
            if watermark_type == "TEXT":  
                # Extract text watermark parameters  
                text = watermark_content.get("text", "Watermark")  
                font_family = watermark_content.get("fontFamily", "Arial")  
                font_size = int(watermark_content.get("fontSize", 36))  
                color = watermark_content.get("color", "#FFFFFF")  
                opacity = float(watermark_content.get("opacity", 0.7))  
                
                # Create temporary text watermark image  
                watermark = Image.new("RGBA", img.size, (255, 255, 255, 0))  
                draw = ImageDraw.Draw(watermark)  
                
                # Try to load font, use default if fails  
                try:  
                    font = ImageFont.load_default()  
                except:  
                    font = ImageFont.load_default()  
                
                # Calculate text size  
                text_width, text_height = draw.textsize(text, font=font) if hasattr(draw, 'textsize') else (font_size * len(text) * 0.6, font_size * 1.2)  
                
                # Calculate position based on placement  
                if placement == "TOP_LEFT":  
                    position = (10, 10)  
                elif placement == "TOP_RIGHT":  
                    position = (img.width - text_width - 10, 10)  
                elif placement == "BOTTOM_LEFT":  
                    position = (10, img.height - text_height - 10)  
                elif placement == "BOTTOM_RIGHT":  
                    position = (img.width - text_width - 10, img.height - text_height - 10)  
                else:  # CENTER  
                    position = ((img.width - text_width) // 2, (img.height - text_height) // 2)  
                
                # Convert hex color to RGB  
                if color.startswith('#'):  
                    color_rgb = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))  
                else:  
                    color_rgb = (255, 255, 255)  # Default white  
                
                # Draw text on watermark  
                draw.text(position, text, font=font, fill=color_rgb + (int(255 * opacity),))  
                
            elif watermark_type == "COPYRIGHT":  
                # Create copyright symbol watermark  
                text = "© " + watermark_content.get("text", str(datetime.datetime.now().year))  
                font_size = int(watermark_content.get("fontSize", 24))  
                opacity = float(watermark_content.get("opacity", 0.7))  
                
                # Create watermark image  
                watermark = Image.new("RGBA", img.size, (255, 255, 255, 0))  
                draw = ImageDraw.Draw(watermark)  
                
                # Use default font  
                font = ImageFont.load_default()  
                
                # Calculate text size  
                text_width, text_height = draw.textsize(text, font=font) if hasattr(draw, 'textsize') else (font_size * len(text) * 0.6, font_size * 1.2)  
                
                # Calculate position based on placement  
                if placement == "BOTTOM_RIGHT":  # Default for copyright  
                    position = (img.width - text_width - 10, img.height - text_height - 10)  
                elif placement == "TOP_LEFT":  
                    position = (10, 10)  
                elif placement == "TOP_RIGHT":  
                    position = (img.width - text_width - 10, 10)  
                elif placement == "BOTTOM_LEFT":  
                    position = (10, img.height - text_height - 10)  
                else:  # CENTER  
                    position = ((img.width - text_width) // 2, (img.height - text_height) // 2)  
                
                # Draw copyright symbol on watermark  
                draw.text(position, text, font=font, fill=(255, 255, 255, int(255 * opacity)))  
                
            elif watermark_type == "DIGITAL_SIGNATURE":  
                # Generate a unique signature code  
                signature = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))  
                opacity = float(watermark_content.get("opacity", 0.3))  
                
                # Create watermark image  
                watermark = Image.new("RGBA", img.size, (255, 255, 255, 0))  
                draw = ImageDraw.Draw(watermark)  
                
                # Use default font  
                font = ImageFont.load_default()  
                
                # Calculate text size  
                text_width, text_height = draw.textsize(signature, font=font) if hasattr(draw, 'textsize') else (len(signature) * 8, 12)  
                
                # Calculate position based on placement  
                if placement == "TOP_LEFT":  
                    position = (10, 10)  
                elif placement == "TOP_RIGHT":  
                    position = (img.width - text_width - 10, 10)  
                elif placement == "BOTTOM_LEFT":  
                    position = (10, img.height - text_height - 10)  
                elif placement == "BOTTOM_RIGHT":  
                    position = (img.width - text_width - 10, img.height - text_height - 10)  
                else:  # CENTER  
                    position = ((img.width - text_width) // 2, (img.height - text_height) // 2)  
                
                # Draw signature on watermark  
                draw.text(position, signature, font=font, fill=(255, 255, 255, int(255 * opacity)))  
                
            elif watermark_type == "IMAGE":  
                # For demo purposes, we'll create a simple image watermark  
                watermark_size = (100, 100)  
                watermark = Image.new("RGBA", watermark_size, (255, 0, 0, 128))  
                
                # Calculate position based on placement  
                if placement == "TOP_LEFT":  
                    position = (10, 10)  
                elif placement == "TOP_RIGHT":  
                    position = (img.width - watermark_size[0] - 10, 10)  
                elif placement == "BOTTOM_LEFT":  
                    position = (10, img.height - watermark_size[1] - 10)  
                elif placement == "BOTTOM_RIGHT":  
                    position = (img.width - watermark_size[0] - 10, img.height - watermark_size[1] - 10)  
                else:  # CENTER  
                    position = ((img.width - watermark_size[0]) // 2, (img.height - watermark_size[1]) // 2)  
                
                # Create full-sized transparent image and paste watermark  
                full_watermark = Image.new("RGBA", img.size, (255, 255, 255, 0))  
                full_watermark.paste(watermark, position)  
                watermark = full_watermark  
            
            # Composite the watermark with the original image  
            watermarked = Image.alpha_composite(img, watermark)  
            
            # Convert back to original format (if not supporting transparency)  
            img_format = "PNG"  # Default format supporting transparency  
            if Image.open(io.BytesIO(image_bytes)).format:  
                img_format = Image.open(io.BytesIO(image_bytes)).format  
                
            if img_format != "PNG":  
                watermarked = watermarked.convert("RGB")  
            
            # Save to bytes  
            output = io.BytesIO()  
            watermarked.save(output, format=img_format)  
            return output.getvalue()  
            
        except Exception as e:  
            logger.error(f"Failed to add watermark: {str(e)}")  
            raise ValueError(f"Failed to add watermark: {str(e)}")  

    async def apply_copyright_protection(  
        self,   
        image_bytes: bytes,   
        protection_level: str = "MODERATE",   
        protection_methods: Optional[List[str]] = None  
    ) -> bytes:  
        """Apply advanced copyright protection to image.

        Args:
            image_bytes (bytes): Input image byte stream.
            protection_level (str): Copyright protection strength (LIGHT, MODERATE, AGGRESSIVE).
            protection_methods (Optional[List[str]]): List of copyright protection techniques.

        Returns:
            bytes: Processed image byte stream.

        Raises:
            ValueError: If image processing or copyright protection application fails.
        """
        try:  
            # Open the image  
            img = Image.open(io.BytesIO(image_bytes))  
            img_format = img.format or "PNG"  
            img = img.convert("RGBA")  
            
            # If no protection methods specified, set defaults based on protection level  
            if not protection_methods:  
                if protection_level == "LIGHT":  
                    protection_methods = ["METADATA_TRACKING"]  
                elif protection_level == "MODERATE":  
                    protection_methods = ["VISIBLE_WATERMARK", "METADATA_TRACKING"]  
                else:  # AGGRESSIVE  
                    protection_methods = [  
                        "VISIBLE_WATERMARK",   
                        "INVISIBLE_WATERMARK",   
                        "DIGITAL_SIGNATURE",   
                        "METADATA_TRACKING"  
                    ]  
            
            # Apply selected protection methods  
            for method in protection_methods:  
                if method == "VISIBLE_WATERMARK":  
                    # Apply visible watermark  
                    opacity = 0.3 if protection_level == "LIGHT" else 0.5 if protection_level == "MODERATE" else 0.7  
                    
                    # Create copyright watermark  
                    watermark = Image.new("RGBA", img.size, (255, 255, 255, 0))  
                    draw = ImageDraw.Draw(watermark)  
                    
                    # Use default font  
                    font = ImageFont.load_default()  
                    text = f"© {datetime.datetime.now().year} Protected"  
                    
                    # Calculate text size  
                    text_width, text_height = draw.textsize(text, font=font) if hasattr(draw, 'textsize') else (len(text) * 8, 12)  
                    
                    # For AGGRESSIVE, add multiple watermarks in a grid pattern  
                    if protection_level == "AGGRESSIVE":  
                        for y in range(0, img.height, text_height * 4):  
                            for x in range(0, img.width, text_width * 4):  
                                draw.text((x, y), text, font=font, fill=(255, 255, 255, int(255 * opacity)))  
                    else:  
                        # Add watermark in bottom right  
                        position = (img.width - text_width - 10, img.height - text_height - 10)  
                        draw.text(position, text, font=font, fill=(255, 255, 255, int(255 * opacity)))  
                    
                    img = Image.alpha_composite(img, watermark)  
                
                elif method == "INVISIBLE_WATERMARK":  
                    # Apply steganographic watermark (simplified implementation)  
                    img_array = np.array(img)  
                    
                    # Generate a simple watermark pattern in the least significant bits  
                    signature = "COPYRIGHT"  
                    signature_bin = ''.join(format(ord(c), '08b') for c in signature)  
                    
                    # Determine how many pixels to modify based on protection level  
                    factor = 0.01 if protection_level == "LIGHT" else 0.05 if protection_level == "MODERATE" else 0.1  
                    mod_count = int(img.width * img.height * factor)  
                    
                    # Modify least significant bits  
                    bit_index = 0  
                    for i in range(min(mod_count, img_array.shape[0] * img_array.shape[1])):  
                        row = i // img_array.shape[1]  
                        col = i % img_array.shape[1]  
                        
                        if bit_index < len(signature_bin) and row < img_array.shape[0] and col < img_array.shape[1]:  
                            # Set LSB of the R channel according to watermark bit  
                            img_array[row, col, 0] = (img_array[row, col, 0] & 0xFE) | int(signature_bin[bit_index])  
                            bit_index = (bit_index + 1) % len(signature_bin)  
                    
                    img = Image.fromarray(img_array)  
                
                elif method == "DIGITAL_SIGNATURE":  
                    # Add a digital signature to metadata  
                    import hashlib  
                    
                    # Calculate a hash of the image data  
                    img_hash = hashlib.sha256(image_bytes).hexdigest()  
                    
                    # Save as custom metadata  
                    img.info["digital_signature"] = img_hash  
                
                elif method == "METADATA_TRACKING":  
                    # Add tracking data to metadata  
                    timestamp = datetime.datetime.now().isoformat()  
                    tracking_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))  
                    
                    # Store in image info dictionary  
                    img.info["tracking_id"] = tracking_id  
                    img.info["timestamp"] = timestamp  
                    img.info["copyright"] = f"© {datetime.datetime.now().year} Protected"  
                
                elif method == "PIXEL_NOISE":  
                    # Add subtle noise pattern to image  
                    img_array = np.array(img)  
                    
                    # Determine noise strength based on protection level  
                    noise_strength = 2 if protection_level == "LIGHT" else 5 if protection_level == "MODERATE" else 10  
                    
                    # Create a noise pattern  
                    noise = np.random.randint(-noise_strength, noise_strength + 1, img_array.shape[:2])  
                    
                    # Apply noise to each channel  
                    for c in range(3):  # Apply to RGB channels but not alpha  
                        img_array[:,:,c] = np.clip(img_array[:,:,c] + noise, 0, 255)  
                    
                    img = Image.fromarray(img_array)  
            
            # Convert back to original format if not supporting transparency  
            if img_format != "PNG":  
                img = img.convert("RGB")  
            
            # Save to bytes  
            output = io.BytesIO()  
            img.save(output, format=img_format)  
            return output.getvalue()  
            
        except Exception as e:  
            logger.error(f"Failed to apply copyright protection: {str(e)}")  
            raise ValueError(f"Failed to apply copyright protection: {str(e)}")  

    async def convert_image_format(  
        self,   
        image_bytes: bytes,   
        target_format: str,   
        metadata_handling: str = "PRESERVE"  
    ) -> Tuple[bytes, str]:  
        """Convert image format while preserving metadata.

        Args:
            image_bytes (bytes): Input image byte stream.
            target_format (str): Target image format.
            metadata_handling (str): How to handle metadata during conversion.

        Returns:
            Tuple[bytes, str]: Processed image byte stream and new content type.

        Raises:
            ValueError: If image processing or format conversion fails.
        """
        try:  
            # Open the image  
            img = Image.open(io.BytesIO(image_bytes))  
            
            # Get original metadata if preservation is requested  
            metadata = {}  
            if metadata_handling != "STRIP" and hasattr(img, '_getexif') and img._getexif() is not None:  
                exif_data = img._getexif()  
                
                for tag_id, value in exif_data.items():  
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))  
                    
                    # Skip binary data and convert to string for processing  
                    if isinstance(value, bytes):  
                        continue  
                    elif not isinstance(value, (str, int, float, bool, type(None))):  
                        value = str(value)  
                        
                    metadata[tag_name] = value  
            
            # Handle format conversion  
            output = io.BytesIO()  
            
            # Map target format to PIL format  
            format_mapping = {  
                "JPEG": "JPEG",  
                "PNG": "PNG",  
                "WEBP": "WEBP",  
                "TIFF": "TIFF",  
                "BMP": "BMP",  
                "AVIF": "WEBP"  # PIL doesn't support AVIF natively, use WEBP as fallback  
            }  
            
            pil_format = format_mapping.get(target_format, "JPEG")  
            
            # Set content type based on target format  
            content_type_mapping = {  
                "JPEG": "image/jpeg",  
                "PNG": "image/png",  
                "WEBP": "image/webp",  
                "TIFF": "image/tiff",  
                "BMP": "image/bmp",  
                "AVIF": "image/avif"  
            }  
            
            new_content_type = content_type_mapping.get(target_format, "image/jpeg")  
            
            # Handle alpha channel for formats that don't support it  
            if pil_format in ["JPEG", "BMP"] and img.mode in ["RGBA", "LA"]:  
                background = Image.new(img.mode[:-1], img.size, (255, 255, 255))  
                background.paste(img, img.split()[-1])  
                img = background  
            
            # Prepare save parameters  
            save_args = {}  
            
            # Quality for lossy formats  
            if pil_format in ["JPEG", "WEBP"]:  
                save_args["quality"] = 90  
            
            # Handle metadata based on preference  
            if metadata_handling == "PRESERVE":  
                # For formats that support EXIF  
                if pil_format in ["JPEG", "TIFF"]:  
                    try:  
                        # Try to preserve EXIF data  
                        exif_bytes = piexif.dump(piexif.load(img.info.get("exif", b"")))  
                        save_args["exif"] = exif_bytes  
                    except:  
                        # Continue without EXIF if failed  
                        pass  
                
                # Copy other metadata where possible  
                for key, value in img.info.items():  
                    if key not in ["exif"] and isinstance(value, (str, int, float)):  
                        save_args[key] = value  
                        
            elif metadata_handling == "MINIMAL":  
                # Only preserve essential metadata  
                essential_fields = ["copyright", "author", "title", "comment"]  
                for key, value in img.info.items():  
                    if key in essential_fields and isinstance(value, (str, int, float)):  
                        save_args[key] = value  
            
            # Save in the target format  
            img.save(output, format=pil_format, **save_args)  
            
            return output.getvalue(), new_content_type  
            
        except Exception as e:  
            logger.error(f"Failed to convert image format: {str(e)}")  
            raise ValueError(f"Failed to convert image format: {str(e)}")  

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