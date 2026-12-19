"""Photo Editor - Image processing and manipulation."""

from __future__ import annotations

import asyncio
import logging
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, BinaryIO, Tuple
from datetime import datetime
from PIL import Image, ImageFilter, ImageEnhance, ImageOps, ImageDraw, ImageFont, ExifTags
from PIL.Image import Resampling

from .processor import (
    MediaProcessorBase,
    MediaMetadata,
    ProcessingOptions,
    ProcessingResult,
    MediaMetadata,
    ProcessingOptions,
    ProcessingResult,
    MediaType,
)

logger = logging.getLogger(__name__)


@dataclass
class ImageTransformOptions:
    """Options for image transformation."""
    resize: Optional[Tuple[int, int]] = None
    crop: Optional[Tuple[int, int, int, int]] = None  # left, top, right, bottom
    rotation: int = 0
    flip_horizontal: bool = False
    flip_vertical: bool = False
    brightness: float = 1.0
    contrast: float = 1.0
    saturation: float = 1.0
    sharpness: float = 1.0
    blur_radius: float = 0
    format: Optional[str] = None
    quality: int = 85
    background_color: Tuple[int, int, int] = (255, 255, 255)


@dataclass
class FilterOptions:
    """Pre-defined filter presets."""
    name: str
    function: callable


class PhotoEditor:
    """Advanced photo editing capabilities."""

    # Built-in filters
    FILTERS = {
        "grayscale": lambda img: img.convert("L").convert("RGB"),
        "sepia": lambda img: ImageOps.colorize(img.convert("L"), "#704214", "#C0C0C0"),
        "vintage": lambda img: ImageOps.colorize(img.convert("L"), "#4a3728", "#f5f0e1"),
        "bw": lambda img: img.convert("L").convert("RGB"),
        "invert": lambda img: ImageOps.invert(img),
        "posterize": lambda img: ImageOps.posterize(img, 4),
        "solarize": lambda img: ImageOps.solarize(img, threshold=128),
        "blur": lambda img: img.filter(ImageFilter.GaussianBlur(radius=2)),
        "sharpen": lambda img: img.filter(ImageFilter.SHARPEN),
        "edge_enhance": lambda img: img.filter(ImageFilter.EDGE_ENHANCE),
        "emboss": lambda img: img.filter(ImageFilter.EMBOSS),
        "contour": lambda img: img.filter(ImageFilter.CONTOUR),
        "smooth": lambda img: img.filter(ImageFilter.SMOOTH),
        "detail": lambda img: img.filter(ImageFilter.DETAIL),
    }

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self._cache_dir = Path(tempfile.gettempdir()) / "vyom_photo_cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    async def get_metadata(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Extract metadata from image file."""
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Image not found: {input_path}")

        try:
            with Image.open(path) as img:
                metadata = {
                    "width": img.width,
                    "height": img.height,
                    "format": img.format,
                    "mode": img.mode,
                    "size_bytes": path.stat().st_size,
                }

                # EXIF data
                if hasattr(img, '_getexif') and img._getexif():
                    exif = {}
                    for tag_id, value in img._getexif().items():
                        tag = ExifTags.TAGS.get(tag_id, tag_id)
                        exif[tag] = value
                    return {"exif": exif}

                return {
                    "width": img.width,
                    "height": img.height,
                    "format": img.format,
                    "mode": img.mode,
                    "size_bytes": path.stat().st_size,
                }
        except Exception as e:
            logger.error(f"Failed to extract metadata: {e}")
            return {}

    async def process(
        self,
        input_path: Union[str, Path, BinaryIO],
        options: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Process image with given options."""
        from .processor import ProcessingOptions, ProcessingResult
        from .processor import MediaProcessorBase, MediaType, ProcessingResult

        options = options or {}
        input_path = Path(input_path) if isinstance(input_path, str) else input_path

        start_time = datetime.now()
        try:
            with Image.open(input_path) as img:
                # Apply transformations
                img = await self._apply_transformations(img, options)

                # Save output
                output_path = options.get("output_path") or self._get_temp_path(".jpg")
                save_kwargs = {"quality": options.get("quality", 85)}
                if options.get("format"):
                    save_format = options["format"].upper()
                else:
                    save_format = "JPEG"
                img.save(output_path, format=save_format.upper() if options.get("format") else "JPEG", quality=options.get("quality", 85))

                processing_time = (datetime.now() - start_time).total_seconds() * 1000

                return {
                    "success": True,
                    "output_path": str(output_path),
                    "metadata": await self.get_metadata(output_path),
                    "processing_time_ms": (datetime.now() - start_time).total_seconds() * 1000,
                }

        except Exception as e:
            logger.error(f"Photo processing failed: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    async def _apply_transformations(self, img: Image.Image, options: Dict) -> Image.Image:
        """Apply all transformations to image."""
        img = img.convert("RGB") if img.mode not in ("RGB", "RGBA") else img

        # Resize
        if options.get("width") or options.get("height"):
            width = options.get("width") or img.width
            height = options.get("height") or img.height
            img = img.resize((width, height), Image.Resampling.LANCZOS)

        # Crop
        if options.get("crop"):
            crop = options["crop"]
            if isinstance(crop, dict):
                left = crop.get("x", 0)
                top = crop.get("y", 0)
                right = left + crop.get("width", img.width)
                bottom = top + crop.get("height", img.height)
            else:
                left, top, right, bottom = options["crop"]
            img = img.crop((left, top, right, bottom))

        # Rotation
        if options.get("rotation"):
            img = img.rotate(options["rotation"], expand=True)

        # Flip
        if options.get("flip_horizontal"):
            img = ImageOps.mirror(img)
        if options.get("flip_vertical"):
            img = ImageOps.flip(img)

        # Brightness
        if options.get("brightness", 1.0) != 1.0:
            img = ImageEnhance.Brightness(img).enhance(options["brightness"])

        # Contrast
        if options.get("contrast", 1.0) != 1.0:
            img = ImageEnhance.Contrast(img).enhance(options["contrast"])

        # Saturation
        if options.get("saturation", 1.0) != 1.0:
            img = ImageEnhance.Color(img).enhance(options["saturation"])

        # Sharpness
        if options.get("sharpness", 1.0) != 1.0:
            img = ImageEnhance.Sharpness(img).enhance(options["sharpness"])

        # Blur
        if options.get("blur_radius", 0) > 0:
            img = img.filter(ImageFilter.GaussianBlur(radius=options["blur_radius"]))

        # Filters
        for filter_name in options.get("filters", []):
            if filter_name in self.FILTERS:
                img = self.FILTERS[filter_name](img)

        # Rotation
        if options.get("rotation"):
            img = img.rotate(options["rotation"], expand=True)

        # Flip
        if options.get("flip_horizontal"):
            img = ImageOps.mirror(img)
        if options.get("flip_vertical"):
            img = ImageOps.flip(img)

        return img

    async def apply_filter(self, input_path: Union[str, Path], filter_name: str, **kwargs) -> Dict[str, Any]:
        """Apply a named filter to image."""
        if filter_name not in self.FILTERS:
            return {"success": False, "error": f"Unknown filter: {filter_name}"}

        options = {"filters": [filter_name], **kwargs}
        return await self.process(input_path, options)

    async def resize(
        self,
        input_path: Union[str, Path],
        width: int,
        height: int,
        maintain_aspect: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """Resize image."""
        options = {
            "width": width,
            "height": height,
            "maintain_aspect": maintain_aspect,
            **kwargs
        }
        return await self.process(input_path, options)

    async def crop(
        self,
        input_path: Union[str, Path],
        left: int,
        top: int,
        right: int,
        bottom: int,
        **kwargs
    ) -> Dict[str, Any]:
        """Crop image."""
        options = {
            "crop": {"left": left, "top": top, "right": right, "bottom": bottom},
            **kwargs
        }
        return await self.process(input_path, options)

    async def apply_watermark(
        self,
        input_path: Union[str, Path],
        watermark_path: Union[str, Path],
        position: str = "bottom-right",
        opacity: float = 0.5,
        **kwargs
    ) -> Dict[str, Any]:
        """Apply watermark to image."""
        try:
            with Image.open(input_path) as base_img:
                with Image.open(watermark_path) as watermark:
                    # Resize watermark if needed
                    wm_width = base_img.width // 4
                    watermark = watermark.resize((wm_width, int(watermark.height * wm_width / watermark.width)))

                    # Adjust opacity
                    if watermark.mode != 'RGBA':
                        watermark = watermark.convert('RGBA')
                    alpha = watermark.split()[-1]
                    alpha = alpha.point(lambda p: int(p * opacity))
                    watermark.putalpha(alpha)

                    # Position watermark
                    base_w, base_h = base_img.size
                    wm_w, wm_h = watermark.size

                    positions = {
                        "top-left": (10, 10),
                        "top-right": (base_w - wm_width - 10, 10),
                        "bottom-left": (10, base_h - wm_h - 10),
                        "bottom-right": (base_w - wm_width - 10, base_h - wm_h - 10),
                        "center": ((base_w - wm_width) // 2, (base_h - wm_h) // 2),
                    }

                    pos = positions.get(position, positions["bottom-right"])
                    base_img.paste(watermark, pos, watermark)

                    output_path = self._get_temp_path(".png")
                    base_img.save(output_path, quality=95)

                    return {
                        "success": True,
                        "output_path": str(output_path),
                    }
        except Exception as e:
            logger.error(f"Watermark failed: {e}")
            return {"success": False, "error": str(e)}

    async def create_thumbnail(
        self,
        input_path: Union[str, Path],
        size: Tuple[int, int] = (256, 256),
        **kwargs
    ) -> Dict[str, Any]:
        """Create thumbnail."""
        return await self.resize(input_path, size[0], size[1], **kwargs)

    async def convert_format(
        self,
        input_path: Union[str, Path],
        format: str,
        quality: int = 85,
        **kwargs
    ) -> Dict[str, Any]:
        """Convert image format."""
        options = {"format": format.upper(), "quality": quality, **kwargs}
        return await self.process(input_path, options)

    async def get_metadata(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Extract metadata from image."""
        try:
            with Image.open(input_path) as img:
                return {
                    "width": img.width,
                    "height": img.height,
                    "format": img.format,
                    "mode": img.mode,
                    "size_bytes": Path(input_path).stat().st_size if isinstance(input_path, (str, Path)) else None,
                }
        except Exception as e:
            logger.error(f"Failed to get metadata: {e}")
            return {}

    def _get_temp_path(self, suffix: str = ".jpg") -> Path:
        """Generate temporary file path."""
        import tempfile
        unique = hashlib.md5(f"{datetime.now().isoformat()}{os.urandom(8)}".encode()).hexdigest()[:12]
        return Path(tempfile.gettempdir()) / f"vyom_{unique}{suffix}"


class BatchPhotoProcessor:
    """Batch process multiple images."""

    def __init__(self, editor: PhotoEditor):
        self.editor = editor

    async def process_batch(
        self,
        input_paths: List[Union[str, Path]],
        operations: List[Dict],
        output_dir: Union[str, Path],
        max_concurrent: int = 4,
    ) -> List[Dict[str, Any]]:
        """Process multiple images with same operations."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        semaphore = asyncio.Semaphore(4)

        async def process_one(path: Path, idx: int) -> Dict:
            async with asyncio.Semaphore(4):
                output_path = Path(output_dir) / f"{path.stem}_processed{path.suffix}"
                return await self.editor.process(
                    path,
                    {**operations[0], "output_path": output_path} if operations else {}
                )

        tasks = [process_one(Path(p), i) for i, p in enumerate(input_paths)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        results_list = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                results_list.append({"input": str(input_paths[i]), "success": False, "error": str(result)})
            else:
                results_list.append(result)

        return results_list


async def create_photo_editor(config: Optional[Dict] = None) -> PhotoEditor:
    """Factory function to create photo editor."""
    return PhotoEditor(config)