"""FFmpeg 封装模块：负责调用 ffmpeg 进行格式转换"""

import json
import os
import re
import subprocess
from typing import Callable

from .formats import get_format_info, get_media_type


class FFmpegError(Exception):
    """FFmpeg 执行异常"""
    pass


class FFmpegWrapper:

    @staticmethod
    def get_media_info(file_path: str) -> dict:
        """使用 ffprobe 获取媒体文件信息"""
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            file_path
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                raise FFmpegError(f'ffprobe failed: {result.stderr}')
            return json.loads(result.stdout)
        except subprocess.TimeoutExpired:
            raise FFmpegError('ffprobe timeout')
        except json.JSONDecodeError:
            raise FFmpegError('Failed to parse ffprobe output')

    @staticmethod
    def get_duration(file_path: str) -> float:
        """获取媒体文件时长（秒）"""
        try:
            info = FFmpegWrapper.get_media_info(file_path)
            duration = info.get('format', {}).get('duration')
            if duration:
                return float(duration)
        except (FFmpegError, ValueError):
            pass
        return 0.0

    @staticmethod
    def convert(
        input_path: str,
        output_path: str,
        target_ext: str,
        progress_callback: Callable[[float], None] | None = None,
    ) -> bool:
        """
        执行格式转换。
        progress_callback 接收 0.0 ~ 100.0 的进度值。
        """
        fmt_info = get_format_info(target_ext)
        if not fmt_info:
            raise FFmpegError(f'Unsupported target format: {target_ext}')

        duration = FFmpegWrapper.get_duration(input_path)

        cmd = ['ffmpeg', '-y', '-i', input_path, '-progress', 'pipe:1', '-nostats']

        # 根据目标格式设置编码器
        media_type = get_media_type(target_ext)
        codec = fmt_info.get('codec')

        if media_type == 'audio':
            if codec:
                cmd += ['-acodec', codec]
            # 音频转换时不需要视频流
            cmd += ['-vn']
        elif media_type == 'video':
            if codec:
                cmd += ['-vcodec', codec]
            # 音频编码使用 aac 保证兼容性
            cmd += ['-acodec', 'aac']

        cmd.append(output_path)

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
            )

            # 解析 ffmpeg 进度输出
            if process.stdout:
                for line in process.stdout:
                    line = line.strip()
                    if line.startswith('out_time_ms='):
                        try:
                            time_ms = int(line.split('=')[1])
                            if duration > 0 and progress_callback:
                                progress = min((time_ms / 1_000_000) / duration * 100, 99.0)
                                progress_callback(progress)
                        except (ValueError, IndexError):
                            pass

            process.wait(timeout=600)  # 最长10分钟

            if process.returncode != 0:
                stderr = process.stderr.read() if process.stderr else ''
                raise FFmpegError(f'FFmpeg failed (code {process.returncode}): {stderr[:500]}')

            if progress_callback:
                progress_callback(100.0)

            return True

        except subprocess.TimeoutExpired:
            process.kill()
            raise FFmpegError('Conversion timeout (10 min)')
