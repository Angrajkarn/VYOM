"""Audio Processor - Audio processing and manipulation capabilities."""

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


class AudioCodec(Enum):
    MP3 = "mp3"
    WAV = "wav"
    FLAC = "flac"
    AAC = "aac"
    OGG = "ogg"
    OPUS = "opus"
    M4A = "m4a"


class AudioFormat(Enum):
    MP3 = "mp3"
    WAV = "wav"
    FLAC = "flac"
    AAC = "aac"
    OGG = "ogg"
    OPUS = "opus"
    M4A = "m4a"


@dataclass
class AudioInfo:
    """Audio metadata."""
    duration: float
    sample_rate: int
    channels: int
    bitrate: int
    codec: str
    format: str
    size_bytes: int
    channels: int


@dataclass
class AudioSegment:
    """Audio segment for editing."""
    path: Path
    start_time: float = 0.0
    end_time: Optional[float] = None
    volume: float = 1.0
    fade_in: float = 0.0
    fade_out: float = 0.0


@dataclass
class AudioExportOptions:
    """Audio export options."""
    format: str = "mp3"
    bitrate: str = "192k"
    sample_rate: int = 44100
    channels: int = 2
    codec: str = "libmp3lame"


class AudioProcessor:
    """Audio processing and manipulation capabilities."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self._ffmpeg_path = self._find_ffmpeg()
        self._ffprobe_path = self._find_ffprobe()
        self._temp_dir = Path(tempfile.gettempdir()) / "vyom_audio"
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
            raise TimeoutError(f"FFmpeg timeout after {timeout}s")

    async def get_info(self, input_path: Union[str, Path]) -> Dict[str, Any]:
        """Get audio metadata using ffprobe."""
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {input_path}")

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
        """Get simplified audio info."""
        data = await self.get_info(input_path)

        format_info = data.get("format", {})
        audio_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)

        return {
            "duration": float(format_info.get("duration", 0)),
            "bitrate": int(format_info.get("bit_rate", 0)),
            "format": format_info.get("format_name", ""),
            "codec": audio_stream.get("codec_name") if audio_stream else "",
            "sample_rate": int(audio_stream.get("sample_rate", 0)) if audio_stream else 0,
            "channels": audio_stream.get("channels", 0) if audio_stream else 0,
            "codec": audio_stream.get("codec_name", "") if audio_stream else "",
        }

    async def convert(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        format: str = "mp3",
        bitrate: str = "192k",
        sample_rate: int = 44100,
        channels: int = 2,
    ) -> Dict[str, Any]:
        """Convert audio to different format."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        format_map = {
            "mp3": "libmp3lame",
            "aac": "aac",
            "ogg": "libvorbis",
            "flac": "flac",
            "wav": "pcm_s16le",
        }

        codec = {
            "mp3": "libmp3lame",
            "aac": "aac",
            "ogg": "libvorbis",
            "flac": "flac",
            "wav": "pcm_s16le",
        }.get(format.lower(), "libmp3lame")

        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-c:a", format,
            "-b:a", bitrate,
            "-ar", str(sample_rate),
            "-ac", str(channels),
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def extract_audio(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        format: str = "mp3",
        bitrate: str = "192k",
    ) -> Dict[str, Any]:
        """Extract audio from video file."""
        return await self.convert(input_path, output_path, format, "192k", 44100, 2)

    async def trim(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        start_time: float,
        end_time: float,
    ) -> Dict[str, Any]:
        """Trim audio to time range."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            self._ffmpeg_path, "-y",
            "-ss", str(start_time),
            "-to", str(end_time),
            "-i", str(input_path),
            "-c", "copy",
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def concatenate(
        self,
        input_paths: List[Union[str, Path]],
        output_path: Union[str, Path],
    ) -> Dict[str, Any]:
        """Concatenate multiple audio files."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Create concat file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            for path in input_paths:
                f.write(f"file '{Path(path).absolute()}'\n")
            concat_file = f.name

        try:
            cmd = [
                self._ffmpeg_path, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_file,
                "-c", "copy",
                "-y", str(output_path),
            ]

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            try:
                os.unlink(concat_file)
            except:
                pass

    async def adjust_volume(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        volume_factor: float,  # 1.0 = normal, 2.0 = double, 0.5 = half
    ) -> Dict[str, Any]:
        """Adjust audio volume."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Volume filter: volume=2.0 doubles volume, 0.5 halves it
        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-af", f"volume={volume_factor}",
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def change_speed(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        speed: float,  # 1.0 = normal, 2.0 = double speed, 0.5 = half speed
    ) -> Dict[str, Any]:
        """Change audio speed without changing pitch."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # atempo filter: 0.5 to 2.0
        atempo = max(0.5, min(2.0, speed))
        if speed > 2.0:
            # Chain atempo filters for higher speeds
            filters = []
            remaining = speed
            while remaining > 2.0:
                filters.append("atempo=2.0")
                remaining /= 2.0
            filters.append(f"atempo={remaining}")
            filter_str = ",".join(filters)
        else:
            filter_str = f"atempo={speed}"

        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-af", filter_str,
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def normalize_audio(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        target_level: float = -16.0,  # LUFS
    ) -> Dict[str, Any]:
        """Normalize audio to target loudness (LUFS)."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-af", f"loudnorm=I={target_level}:TP=-1.5:LRA=11",
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def remove_silence(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        threshold: float = -50.0,  # dB
        min_silence: float = 0.5,  # seconds
    ) -> Dict[str, Any]:
        """Remove silence from audio."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # silenceremove filter
        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-af", f"silenceremove=start_periods=1:start_threshold={threshold}dB:start_duration={min_silence}:detection=peak,asetpts=PTS-STARTPTS",
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def add_fade(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        fade_in: float = 0.0,
        fade_out: float = 0.0,
    ) -> Dict[str, Any]:
        """Add fade in/out to audio."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        filters = []
        if fade_in > 0:
            filters.append(f"afade=t=in:st=0:d={fade_in}")
        if fade_out > 0:
            filters.append(f"afade=t=out:st={fade_out}:d={fade_out}")

        if not filters:
            return {"success": False, "error": "No fade specified"}

        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-af", ",".join(filters),
            "-y", str(output_path),
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            return {"success": True, "output_path": str(output_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_waveform_data(
        self,
        input_path: Union[str, Path],
        width: int = 800,
        height: int = 200,
    ) -> Dict[str, Any]:
        """Generate waveform visualization data."""
        # Use ffmpeg to generate waveform data
        cmd = [
            self._ffmpeg_path, "-y",
            "-i", str(input_path),
            "-filter_complex", f"showwavespic=s={width}x{height}:colors=#6366f1",
            "-y", "-f", "png",
            "-",
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)

            if proc.returncode != 0:
                return {"success": False, "error": stderr.decode()}

            # Convert to base64
            import base64
            b64 = base64.b64encode(stdout).decode()

            return {"success": True, "waveform_base64": b64}
        except Exception as e:
            return {"success": False, "error": str(e)}


async def create_audio_processor(config: Optional[Dict] = None) -> AudioProcessor:
    """Factory function to create audio processor."""
    return AudioProcessor(config)