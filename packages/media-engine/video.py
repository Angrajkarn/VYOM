"""Video Editor - Video processing and editing capabilities."""

from __future__ import annotations

import asyncio
import logging
import hashlib
import json
import os
import subprocess
import tempfile
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, Tuple, List
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class VideoCodec(Enum):
    H264 = "h264"
    H265 = "hevc"
    VP8 = "vp8"
    VP9 = "vp9"
    AV1 = "av1"
    PRORES = "prores"
    DNXHD = "dnxhd"


class VideoFormat(Enum):
    MP4 = "mp4"
    MOV = "mov"
    MKV = "mkv"
    AVI = "avi"
    WEBM = "webm"


@dataclass
class VideoInfo:
    """Video metadata."""
    width: int
    height: int
    duration: float
    fps: float
    codec: str
    format: str
    bitrate: int
    size_bytes: int
    has_audio: bool
    audio_codec: Optional[str] = None
    audio_channels: Optional[int] = None
    audio_sample_rate: Optional[int] = None


@dataclass
class VideoClip:
    """Video clip segment."""
    path: Path
    start_time: float = 0.0
    end_time: Optional[float] = None
    speed: float = 1.0
    volume: float = 1.0
    filters: List[str] = field(default_factory=list)


@dataclass
class VideoExportOptions:
    """Video export options."""
    output_format: VideoFormat = VideoFormat.MP4
    codec: VideoCodec = VideoCodec.H264
    resolution: Optional[Tuple[int, int]] = None
    fps: Optional[float] = None
    bitrate: Optional[str] = None
    crf: int = 23
    preset: str = "medium"
    audio_codec: str = "aac"
    audio_bitrate: str = "128k"
    threads: int = 0


class VideoEditor:
    """Advanced video editing capabilities."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self._ffmpeg_path = self._find_ffmpeg()
        self._ffprobe_path = self._find_ffprobe()
        self._temp_dir = Path(tempfile.gettempdir()) / "vyom_video"
        self._temp_dir.mkdir(parents=True, exist_ok=True)

    def _find_ffmpeg(self) -> str:
        """Find ffmpeg executable."""
        for cmd in ["ffmpeg", "ffmpeg.exe"]:
            if shutil.which(cmd):
                return cmd
        raise RuntimeError("ffmpeg not found in PATH. Please install ffmpeg.")

    def _find_ffprobe(self) -> str:
        """Find ffprobe executable."""
        for cmd in ["ffprobe", "ffprobe.exe"]:
            if shutil.which(cmd):
                return cmd
        raise RuntimeError("ffprobe not found in PATH. Please install ffmpeg.")

    async def _run_ffmpeg(self, args: List[str], timeout: int = 300) -> subprocess.CompletedProcess:
        """Run ffmpeg command asynchronously."""
        cmd = [self._ffmpeg_path, "-y", *args]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg failed: {stderr.decode()}")
            return proc
        except asyncio.TimeoutError:
            raise TimeoutError(f"FFmpeg timeout after 300s")

    async def get_info(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Get video metadata using ffprobe."""
        path = Path(input_path)
        if not Path(input_path).exists():
            raise FileNotFoundError(f"Video not found: {input_path}")

        cmd = [
            self._ffprobe_path,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(input_path)
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)

        if proc.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {stderr.decode()}")

        data = json.loads(stdout.decode())
        return data

    async def get_info(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Get simplified video info."""
        data = await self.get_info(input_path)

        video_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
        audio_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
        format_info = data.get("format", {})

        return {
            "width": int(video_stream.get("width", 0)) if video_stream else 0,
            "height": int(video_stream.get("height", 0)) if video_stream else 0,
            "duration": float(format_info.get("duration", 0)),
            "fps": eval(video_stream.get("r_frame_rate", "0/1")) if video_stream else 0,
            "codec": video_stream.get("codec_name", "") if video_stream else "",
            "format": format_info.get("format_name", ""),
            "bitrate": int(format_info.get("bit_rate", 0)),
            "size_bytes": int(format_info.get("size", 0)),
            "has_audio": audio_stream is not None,
            "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
            "audio_channels": audio_stream.get("channels") if audio_stream else None,
            "audio_sample_rate": audio_stream.get("sample_rate") if audio_stream else None,
        }

    async def transcode(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        options: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Transcode video to different format/codec."""
        options = options or {}
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-i", str(input_path),
            "-c:v", options.get("codec", "libx264"),
            "-crf", str(options.get("crf", 23)),
            "-preset", options.get("preset", "medium"),
        ]

        if options.get("width") and options.get("height"):
            cmd.extend(["-vf", f"scale={options['width']}:{options['height']}"])

        if options.get("fps"):
            cmd.extend(["-r", str(options["fps"])])

        if options.get("bitrate"):
            cmd.extend(["-b:v", options["bitrate"]])

        if options.get("audio_codec"):
            cmd.extend(["-c:a", options.get("audio_codec", "aac")])
            cmd.extend(["-b:a", options.get("audio_bitrate", "128k")])

        if options.get("preset"):
            cmd.extend(["-preset", options["preset"]])

        cmd.extend(["-y", str(output_path)])

        start = datetime.now()
        try:
            await self._run_ffmpeg(cmd)
            return {
                "success": True,
                "output_path": str(output_path),
                "duration_ms": (datetime.now() - datetime.now()).total_seconds() * 1000,
            }
        except Exception as e:
            logger.error(f"Transcode failed: {e}")
            return {"success": False, "error": str(e)}

    async def extract_audio(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        codec: str = "aac",
        bitrate: str = "128k",
    ) -> Dict[str, Any]:
        """Extract audio from video."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-i", str(input_path),
            "-vn",
            "-c:a", "aac",
            "-b:a", "128k",
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def extract_frames(
        self,
        input_path: Union[str, Path],
        output_dir: Union[str, Path],
        fps: float = 1.0,
        format: str = "png",
        prefix: str = "frame_",
    ) -> Dict[str, Any]:
        """Extract frames from video."""
        output_dir = Path(output_path)
        output_dir.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-i", str(input_path),
            "-vf", f"fps={fps}",
            "-q:v", "2",
            "-f", "image2",
            str(output_dir / f"{prefix}%04d.{format}"),
        ]

        try:
            await self._run_ffmpeg(cmd)
            frames = list(Path(output_dir).glob(f"{prefix}*.png"))
            return {
                "success": True,
                "frames": len(list(Path(output_dir).glob(f"{prefix}*.{format}"))),
                "output_dir": str(output_dir),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def create_thumbnail(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        time: float = 1.0,
        size: Tuple[int, int] = (320, 180),
    ) -> Dict[str, Any]:
        """Generate video thumbnail."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-ss", str(time),
            "-i", str(input_path),
            "-vframes", "1",
            "-vf", f"scale={size[0]}:{size[1]}",
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def create_preview(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        duration: float = 10.0,
        start_time: float = 0.0,
    ) -> Dict[str, Any]:
        """Create short preview clip."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-ss", str(start_time),
            "-t", str(duration),
            "-i", str(input_path),
            "-c", "copy",
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def concat_videos(
        self,
        input_paths: List[Union[str, Path]],
        output_path: Union[str, Path],
    ) -> Dict[str, Any]:
        """Concatenate multiple videos."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Create concat file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            for path in input_paths:
                f.write(f"file '{Path(path).absolute()}'\n")
            concat_file = f.name

        try:
            cmd = [
                "-f", "concat",
                "-safe", "0",
                "-i", concat_file,
                "-c", "copy",
                "-y", str(output_path),
            ]
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            try:
                os.unlink(concat_file)
            except:
                pass

    async def trim_video(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        start_time: float,
        end_time: float,
    ) -> Dict[str, Any]:
        """Trim video to time range."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-ss", str(start_time),
            "-to", str(end_time),
            "-i", str(input_path),
            "-c", "copy",
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def add_subtitles(
        self,
        input_path: Union[str, Path],
        subtitle_path: Union[str, Path],
        output_path: Union[str, Path],
    ) -> Dict[str, Any]:
        """Burn subtitles into video."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-i", str(input_path),
            "-vf", f"subtitles={subtitle_path}",
            "-c:a", "copy",
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def extract_audio(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        codec: str = "mp3",
        bitrate: str = "192k",
    ) -> Dict[str, Any]:
        """Extract audio from video."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-i", str(input_path),
            "-vn",
            "-c:a", "libmp3lame" if codec == "mp3" else "aac",
            "-b:a", bitrate,
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_video_info(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Get comprehensive video information."""
        return await self.get_info(input_path)

    async def create_gif(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        start_time: float = 0,
        duration: float = 5.0,
        fps: int = 10,
        width: int = 480,
    ) -> Dict[str, Any]:
        """Create animated GIF from video."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "-ss", str(start_time),
            "-t", str(duration),
            "-i", str(input_path),
            "-vf", f"fps={fps},scale={width}:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
            "-y", str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def extract_frames(
        self,
        input_path: Union[str, Path],
        output_dir: Union[str, Path],
        interval: float = 1.0,
        format: str = "jpg",
    ) -> Dict[str, Any]:
        """Extract frames at interval."""
        return await self.extract_frames(input_path, output_dir, fps=1/interval, format="jpg")