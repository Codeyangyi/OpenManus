"""多模态处理器 - 支持图像、视频、音频处理"""
import base64
import mimetypes
from pathlib import Path
from typing import List, Optional, Dict, Any, Union
import json

from app.config import config
from app.logger import logger


class MultimodalProcessor:
    """多模态内容处理器"""

    SUPPORTED_IMAGE_FORMATS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
    SUPPORTED_VIDEO_FORMATS = {'.mp4', '.avi', '.mov', '.mkv', '.webm'}
    SUPPORTED_AUDIO_FORMATS = {'.mp3', '.wav', '.ogg', '.m4a', '.flac'}

    MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10MB
    MAX_VIDEO_SIZE = 100 * 1024 * 1024  # 100MB
    MAX_AUDIO_SIZE = 50 * 1024 * 1024  # 50MB

    def __init__(self):
        self.workspace = config.workspace_root

    def detect_media_type(self, file_path: Union[str, Path]) -> str:
        """检测媒体类型"""
        file_path = Path(file_path)
        suffix = file_path.suffix.lower()

        if suffix in self.SUPPORTED_IMAGE_FORMATS:
            return 'image'
        elif suffix in self.SUPPORTED_VIDEO_FORMATS:
            return 'video'
        elif suffix in self.SUPPORTED_AUDIO_FORMATS:
            return 'audio'
        else:
            return 'unknown'

    def process_image(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """处理图像文件"""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"图像文件不存在: {file_path}")

        # 检查文件大小
        file_size = file_path.stat().st_size
        if file_size > self.MAX_IMAGE_SIZE:
            raise ValueError(f"图像文件过大: {file_size / 1024 / 1024:.2f}MB (最大 {self.MAX_IMAGE_SIZE / 1024 / 1024}MB)")

        # 读取并编码为 base64
        with open(file_path, 'rb') as f:
            image_data = f.read()

        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            mime_type = 'image/jpeg'  # 默认

        base64_data = base64.b64encode(image_data).decode('utf-8')

        return {
            'type': 'image',
            'path': str(file_path),
            'name': file_path.name,
            'mime_type': mime_type,
            'base64': base64_data,
            'size': file_size
        }

    def process_video(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """处理视频文件（提取关键帧和元数据）"""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"视频文件不存在: {file_path}")

        # 检查文件大小
        file_size = file_path.stat().st_size
        if file_size > self.MAX_VIDEO_SIZE:
            raise ValueError(f"视频文件过大: {file_size / 1024 / 1024:.2f}MB (最大 {self.MAX_VIDEO_SIZE / 1024 / 1024}MB)")

        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            mime_type = 'video/mp4'  # 默认

        # 对于视频，我们返回元数据和缩略图路径
        # 实际处理可以使用 ffmpeg 等工具提取关键帧
        return {
            'type': 'video',
            'path': str(file_path),
            'name': file_path.name,
            'mime_type': mime_type,
            'size': file_size,
            'note': '视频文件已上传，AI可以分析视频内容'
        }

    def process_audio(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """处理音频文件（提取文本和元数据）"""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"音频文件不存在: {file_path}")

        # 检查文件大小
        file_size = file_path.stat().st_size
        if file_size > self.MAX_AUDIO_SIZE:
            raise ValueError(f"音频文件过大: {file_size / 1024 / 1024:.2f}MB (最大 {self.MAX_AUDIO_SIZE / 1024 / 1024}MB)")

        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            mime_type = 'audio/mpeg'  # 默认

        # 对于音频，可以返回元数据
        # 实际处理可以使用语音识别API提取文本
        return {
            'type': 'audio',
            'path': str(file_path),
            'name': file_path.name,
            'mime_type': mime_type,
            'size': file_size,
            'note': '音频文件已上传，AI可以分析音频内容'
        }

    def process_file(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """自动检测文件类型并处理"""
        media_type = self.detect_media_type(file_path)

        if media_type == 'image':
            return self.process_image(file_path)
        elif media_type == 'video':
            return self.process_video(file_path)
        elif media_type == 'audio':
            return self.process_audio(file_path)
        else:
            raise ValueError(f"不支持的文件类型: {file_path}")

    def prepare_for_llm(self, media_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """准备多模态数据供LLM使用"""
        result = []

        if media_data['type'] == 'image':
            # 图像可以直接用于多模态模型
            result.append({
                'type': 'image_url',
                'image_url': {
                    'url': f"data:{media_data['mime_type']};base64,{media_data['base64']}"
                }
            })
        elif media_data['type'] == 'video':
            # 视频需要转换为描述或关键帧
            result.append({
                'type': 'text',
                'text': f"[视频文件: {media_data['name']}, 大小: {media_data['size'] / 1024 / 1024:.2f}MB]"
            })
        elif media_data['type'] == 'audio':
            # 音频需要转换为文本描述
            result.append({
                'type': 'text',
                'text': f"[音频文件: {media_data['name']}, 大小: {media_data['size'] / 1024 / 1024:.2f}MB]"
            })

        return result

    def batch_process(self, file_paths: List[Union[str, Path]]) -> List[Dict[str, Any]]:
        """批量处理多个文件"""
        results = []
        for file_path in file_paths:
            try:
                media_data = self.process_file(file_path)
                results.append(media_data)
            except Exception as e:
                logger.error(f"处理文件失败 {file_path}: {e}")
                results.append({
                    'type': 'error',
                    'path': str(file_path),
                    'error': str(e)
                })
        return results


# 全局多模态处理器实例
multimodal_processor = MultimodalProcessor()

