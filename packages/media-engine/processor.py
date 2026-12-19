"""Core Media Processor - Base class and orchestration."""

from __future__ import annotations

import asyncio
import logging
import tempfile
import shutil
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, BinaryIO, Callable, Awaitable
from abc import ABC, abstractmethod
from datetime import datetime
import mimetypes
import hashlib
import json
import os

logger = logging.getLogger(__name__)


class MediaType(Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"


class ProcessingStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class MediaMetadata:
    """Metadata extracted from media files."""
    file_path: Path
    file_size: int
    mime_type: str
    media_type: MediaType
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = None  # seconds for video/audio
    format: Optional[str] = None
    codec: Optional[str] = None
    bitrate: Optional[int] = None
    frame_rate: Optional[float] = None
    channels: Optional[int] = None
    sample_rate: Optional[int] = None
    exif: Dict[str, Any] = field(default_factory=dict)
    color_profile: Optional[str] = None
    has_audio: bool = False
    has_video: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    modified_at: datetime = field(default_factory=datetime.now)
    checksum: Optional[str] = None


@dataclass
class ProcessingOptions:
    """Options for media processing operations."""
    output_path: Optional[Path] = None
    output_format: Optional[str] = None
    quality: int = 85  # 1-100
    width: Optional[int] = None
    height: Optional[int] = None
    maintain_aspect_ratio: bool = True
    crop: Optional[Dict[str, int]] = None  # x, y, width, height
    rotation: int = 0  # degrees
    filters: List[str] = field(default_factory=list)
    watermark: Optional[Dict] = None
    preserve_metadata: bool = True
    overwrite: bool = False
    timeout_seconds: int = 300


@dataclass
class ProcessingResult:
    """Result of a media processing operation."""
    success: bool
    input_path: Path
    output_path: Optional[Path] = None
    metadata: Optional[MediaMetadata] = None
    error: Optional[str] = None
    processing_time_ms: float = 0
    warnings: List[str] = field(default_factory=list)


class MediaProcessorBase(ABC):
    """Abstract base class for media processors."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self._temp_dir = Path(tempfile.gettempdir()) / "vyom_media"
        self._temp_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    async def process(
        self,
        input_path: Union[str, Path, BinaryIO],
        options: ProcessingOptions,
    ) -> ProcessingResult:
        """Process media file."""
        pass

    @abstractmethod
    async def get_metadata(self, input_path: Union[str, Path]) -> MediaMetadata:
        """Extract metadata from media file."""
        pass

    @abstractmethod
    def validate_input(self, input_path: Union[str, Path]) -> bool:
        """Validate if input can be processed."""
        pass

    def _get_temp_path(self, suffix: str = "") -> Path:
        """Generate temporary file path."""
        unique = hashlib.md5(f"{datetime.now().isoformat()}{os.urandom(8)}".encode()).hexdigest()[:12]
        return self._temp_dir / f"vyom_{unique}{suffix}"

    async def cleanup(self):
        """Cleanup temporary files."""
        try:
            shutil.rmtree(self._temp_dir, ignore_errors=True)
        except Exception:
            pass


class MediaProcessor:
    """Main orchestrator for media processing operations."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self._photo_editor: Optional['PhotoEditor'] = None
        self._video_editor: Optional['VideoEditor'] = None
        self._audio_processor: Optional['AudioProcessor'] = None
        self._pipeline: Optional['MediaPipeline'] = None
        self._temp_dir = Path(tempfile.gettempdir()) / "vyom_media"
        self._temp_dir.mkdir(parents=True, exist_ok=True)

    @property
    def photo(self) -> 'PhotoEditor':
        if self._photo_editor is None:
            from .photo import PhotoEditor
            self._photo_editor = PhotoEditor()
        return self._photo_editor

    @property
    def video(self) -> 'VideoEditor':
        if self._video_editor is None:
            from .video import VideoEditor
            self._video_editor = VideoEditor()
        return self._video_editor

    @property
    def audio(self) -> 'AudioProcessor':
        if self._audio_processor is None:
            from .audio import AudioProcessor
            self._audio_processor = AudioProcessor()
        return self._audio_processor

    @property
    def pipeline(self) -> 'MediaPipeline':
        if self._pipeline is None:
            from .pipeline import MediaPipeline
            self._pipeline = MediaPipeline()
        return self._pipeline

    async def detect_media_type(self, input_path: Union[str, Path]) -> MediaType:
        """Detect media type from file."""
        path = Path(input_path)
        mime_type, _ = mimetypes.guess_type(str(input_path))
        if not mime_type:
            raise ValueError(f"Cannot determine media type for {input_path}")

        if mime_type.startswith("image/"):
            return MediaType.IMAGE
        elif mime_type.startswith("video/"):
            return MediaType.VIDEO
        elif mime_type.startswith("audio/"):
            return MediaType.AUDIO
        else:
            return MediaType.DOCUMENT

    async def process(
        self,
        input_path: Union[str, Path, BinaryIO],
        operation: str,
        options: Optional[Dict] = None,
        output_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """High-level media processing."""
        input_path = Path(input_path) if isinstance(input_path, str) else input_path
        media_type = await self.detect_media_type(input_path)

        options = options or {}

        if media_type == MediaType.IMAGE:
            return await self.photo.process(input_path, options)
        elif media_type == MediaType.VIDEO:
            return await self.video.process(input_path, options)
        elif media_type == MediaType.AUDIO:
            return await self.audio.process(input_path, options)
        else:
            raise ValueError(f"Unsupported media type: {media_type}")

    async def get_metadata(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Get metadata for any media file."""
        input_path = Path(input_path) if isinstance(input_path, str) else input_path
        media_type = await self.detect_media_type(input_path)

        if media_type == MediaType.IMAGE:
            return await self.photo.get_metadata(input_path)
        elif media_type == MediaType.VIDEO:
            return await self.video.get_metadata(input_path)
        elif media_type == MediaType.AUDIO:
            return await self.audio.get_metadata(input_path)
        else:
            return {}

    async def batch_process(
        self,
        input_paths: List[Union[str, Path]],
        operation: str,
        options: Optional[Dict] = None,
        max_concurrent: int = 4,
    ) -> List[Dict]:
        """Process multiple files in parallel."""
        semaphore = asyncio.Semaphore(4)

        async def process_one(path):
            async with asyncio.Semaphore(4):
                return await self.process(path, operation, options)

        tasks = [self.process(path, operation, {}) for path in input_paths]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        results_list = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                results_list.append({
                    "input": str(input_paths[i]),
                    "success": False,
                    "error": str(result)
                })
            else:
                results_list.append(result)
        return results_list


def create_media_processor(config: Optional[Dict] = None) -> MediaProcessor:
    """Factory function to create media processor."""
    return MediaProcessor(config)