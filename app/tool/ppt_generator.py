"""PPT generation tool for creating PowerPoint presentations."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import config
from app.tool.base import BaseTool, ToolResult
from app.utils.logger import logger


class PPTGenerator(BaseTool):
    """A tool for generating PowerPoint presentations."""

    name: str = "ppt_generator"
    description: str = """生成PowerPoint演示文稿(PPT)。可以创建包含文本、标题、列表、图片等内容的幻灯片。

功能包括：
1. 创建新的PPT文件 (action="create")
2. 添加幻灯片（标题页、内容页、标题+内容页等）(action="add_slide")
3. 添加文本内容 (action="add_text")
4. 添加列表（有序/无序）(action="add_list")
5. 保存PPT文件到workspace目录 (action="save")

⚠️ 重要提示：
- 在完成PPT创建和内容添加后，必须使用 action="save" 保存PPT文件
- 如果不保存，所有内容将丢失
- 保存操作应该在所有幻灯片和内容添加完成后执行
- 对于全自动生成，建议使用 ppt_auto_generator 工具，它会自动完成所有步骤

输出：生成的PPT文件路径"""

    parameters: dict = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "description": "操作类型：'create'创建新PPT，'add_slide'添加幻灯片，'add_text'添加文本，'add_list'添加列表，'add_image'添加图片，'save'保存PPT",
                "enum": ["create", "add_slide", "add_text", "add_list", "add_image", "save"],
            },
            "image_path": {
                "type": "string",
                "description": "图片文件路径（相对于workspace目录）",
            },
            "image_url": {
                "type": "string",
                "description": "图片URL地址（如果使用网络图片）",
            },
            "file_name": {
                "type": "string",
                "description": "PPT文件名（不含扩展名），例如：'presentation'",
            },
            "slide_type": {
                "type": "string",
                "description": "幻灯片类型：'title'标题页，'content'内容页，'title_content'标题+内容页，'blank'空白页",
                "enum": ["title", "content", "title_content", "blank"],
                "default": "title_content",
            },
            "title": {
                "type": "string",
                "description": "幻灯片标题文本",
            },
            "content": {
                "type": "string",
                "description": "幻灯片内容文本（可以是多行）",
            },
            "slide_index": {
                "type": "integer",
                "description": "要操作的幻灯片索引（从0开始，-1表示最后一页）",
                "default": -1,
            },
            "text": {
                "type": "string",
                "description": "要添加的文本内容",
            },
            "list_items": {
                "type": "array",
                "items": {"type": "string"},
                "description": "列表项数组",
            },
            "list_type": {
                "type": "string",
                "description": "列表类型：'bullet'无序列表，'number'有序列表",
                "enum": ["bullet", "number"],
                "default": "bullet",
            },
            "position": {
                "type": "object",
                "properties": {
                    "left": {"type": "number", "description": "左边距（英寸）"},
                    "top": {"type": "number", "description": "上边距（英寸）"},
                    "width": {"type": "number", "description": "宽度（英寸）"},
                    "height": {"type": "number", "description": "高度（英寸）"},
                },
                "description": "文本/列表的位置和大小（可选）",
            },
        },
        "required": ["action", "file_name"],
    }

    def __init__(self, **data):
        super().__init__(**data)
        self._presentations: Dict[str, Any] = {}  # 存储正在编辑的PPT对象

    def _normalize_file_name(self, file_name: str) -> str:
        """规范化文件名，去掉扩展名，用于字典key"""
        if file_name.endswith(".pptx"):
            return file_name[:-5]  # 去掉 .pptx
        return file_name

    async def cleanup(self):
        """清理资源时自动保存所有未保存的PPT"""
        if not self._presentations:
            return

        logger.warning(f"⚠️ 检测到 {len(self._presentations)} 个未保存的PPT，正在自动保存...")
        for file_name, prs in list(self._presentations.items()):
            try:
                workspace_dir = config.workspace_root
                workspace_dir.mkdir(parents=True, exist_ok=True)

                save_file_name = file_name
                if not save_file_name.endswith(".pptx"):
                    save_file_name = f"{save_file_name}.pptx"

                file_path = workspace_dir / save_file_name
                absolute_path = file_path.resolve()

                prs.save(str(absolute_path))

                # 验证文件
                import time
                time.sleep(0.1)
                if absolute_path.exists():
                    file_size = absolute_path.stat().st_size
                    logger.info(f"✅ 自动保存PPT: {absolute_path}, 大小: {file_size} 字节, 共 {len(prs.slides)} 张幻灯片")
                else:
                    logger.error(f"❌ 自动保存失败: {absolute_path}")
            except Exception as e:
                logger.error(f"❌ 自动保存PPT '{file_name}' 时出错: {str(e)}", exc_info=True)

        self._presentations.clear()

    async def execute(
        self,
        action: str,
        file_name: str,
        slide_type: Optional[str] = None,
        title: Optional[str] = None,
        content: Optional[str] = None,
        slide_index: int = -1,
        text: Optional[str] = None,
        list_items: Optional[List[str]] = None,
        list_type: str = "bullet",
        position: Optional[Dict[str, float]] = None,
        image_path: Optional[str] = None,
        image_url: Optional[str] = None,
        **kwargs
    ) -> ToolResult:
        """执行PPT生成操作"""
        try:
            # 确保workspace目录存在
            workspace_dir = config.workspace_root
            workspace_dir.mkdir(parents=True, exist_ok=True)

            if action == "create":
                return await self._create_presentation(file_name)
            elif action == "add_slide":
                return await self._add_slide(
                    file_name, slide_type or "title_content", title, content
                )
            elif action == "add_text":
                return await self._add_text(file_name, slide_index, text, position)
            elif action == "add_list":
                return await self._add_list(
                    file_name, slide_index, list_items or [], list_type, position
                )
            elif action == "add_image":
                return await self._add_image(
                    file_name, slide_index,
                    image_path=image_path or kwargs.get("image_path"),
                    image_url=image_url or kwargs.get("image_url"),
                    position=position
                )
            elif action == "save":
                return await self._save_presentation(file_name)
            else:
                return self.fail_response(f"未知操作: {action}")

        except Exception as e:
            logger.error(f"PPT生成错误: {str(e)}")
            return self.fail_response(f"PPT生成失败: {str(e)}")

    async def _create_presentation(self, file_name: str) -> ToolResult:
        """创建新的PPT演示文稿"""
        try:
            from pptx import Presentation
            from pptx.enum.shapes import MSO_SHAPE_TYPE
            from pptx.dml.color import RGBColor
            from pptx.util import Inches

            # 规范化文件名（去掉扩展名）作为字典key
            normalized_name = self._normalize_file_name(file_name)

            prs = Presentation()

            # 设置幻灯片尺寸为16:9
            prs.slide_width = Inches(10)
            prs.slide_height = Inches(5.625)

            # 设置默认主题颜色（蓝色系，类似Manus）
            # 主色调：蓝色 #1890ff
            # 辅助色：深蓝 #0050b3, 浅蓝 #40a9ff

            self._presentations[normalized_name] = prs
            return self.success_response(
                f"已创建PPT文件 '{normalized_name}'，可以开始添加幻灯片"
            )
        except ImportError:
            return self.fail_response(
                "未安装python-pptx库，请运行: pip install python-pptx"
            )
        except Exception as e:
            return self.fail_response(f"创建PPT失败: {str(e)}")

    async def _add_slide(
        self,
        file_name: str,
        slide_type: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
    ) -> ToolResult:
        """添加幻灯片"""
        try:
            from pptx import Presentation
            from pptx.enum.shapes import MSO_SHAPE_TYPE
            from pptx.util import Inches, Pt

            # 规范化文件名
            normalized_name = self._normalize_file_name(file_name)

            if normalized_name not in self._presentations:
                return self.fail_response(f"PPT文件 '{normalized_name}' 不存在，请先使用create操作")

            prs = self._presentations[normalized_name]

            # 根据slide_type选择布局
            if slide_type == "title":
                slide_layout = prs.slide_layouts[0]  # 标题幻灯片
            elif slide_type == "content":
                slide_layout = prs.slide_layouts[1]  # 标题和内容
            elif slide_type == "title_content":
                slide_layout = prs.slide_layouts[1]  # 标题和内容
            else:  # blank
                slide_layout = prs.slide_layouts[6]  # 空白

            slide = prs.slides.add_slide(slide_layout)

            # 添加标题（带样式）
            if title and slide_type != "blank":
                from pptx.dml.color import RGBColor

                if slide.shapes.title:
                    title_shape = slide.shapes.title
                    title_shape.text = title
                    # 设置标题样式
                    title_paragraph = title_shape.text_frame.paragraphs[0]
                    title_paragraph.font.size = Pt(44 if slide_type == "title" else 36)
                    title_paragraph.font.bold = True
                    title_paragraph.font.color.rgb = RGBColor(24, 144, 255)  # 蓝色 #1890ff
                    title_paragraph.alignment = 1  # 居中
                else:
                    # 如果没有标题占位符，手动添加
                    left = Inches(0.5)
                    top = Inches(0.5)
                    width = Inches(9)
                    height = Inches(1)
                    text_box = slide.shapes.add_textbox(left, top, width, height)
                    text_frame = text_box.text_frame
                    text_frame.text = title
                    para = text_frame.paragraphs[0]
                    para.font.size = Pt(44 if slide_type == "title" else 36)
                    para.font.bold = True
                    para.font.color.rgb = RGBColor(24, 144, 255)  # 蓝色
                    para.alignment = 1  # 居中

            # 添加内容（带样式）
            if content:
                from pptx.dml.color import RGBColor

                if slide_type == "content" or slide_type == "title_content":
                    # 尝试使用内容占位符
                    content_added = False
                    for shape in slide.shapes:
                        if (
                            hasattr(shape, "placeholder_format")
                            and shape.placeholder_format.idx == 1
                        ):
                            shape.text = content
                            # 设置内容样式
                            if hasattr(shape, "text_frame"):
                                for paragraph in shape.text_frame.paragraphs:
                                    paragraph.font.size = Pt(18)
                                    paragraph.font.color.rgb = RGBColor(51, 51, 51)  # 深灰色
                                    paragraph.space_after = Pt(12)
                            content_added = True
                            break

                    if not content_added:
                        # 如果没有内容占位符，手动添加
                        left = Inches(0.5)
                        top = Inches(2)
                        width = Inches(9)
                        height = Inches(4.5)
                        text_box = slide.shapes.add_textbox(left, top, width, height)
                        text_frame = text_box.text_frame
                        text_frame.text = content
                        text_frame.word_wrap = True
                        # 设置样式
                        for paragraph in text_frame.paragraphs:
                            paragraph.font.size = Pt(18)
                            paragraph.font.color.rgb = RGBColor(51, 51, 51)  # 深灰色
                            paragraph.space_after = Pt(12)
                elif slide_type == "blank":
                    # 空白页添加内容
                    left = Inches(0.5)
                    top = Inches(1)
                    width = Inches(9)
                    height = Inches(5.5)
                    text_box = slide.shapes.add_textbox(left, top, width, height)
                    text_frame = text_box.text_frame
                    text_frame.text = content
                    text_frame.word_wrap = True
                    # 设置样式
                    for paragraph in text_frame.paragraphs:
                        paragraph.font.size = Pt(18)
                        paragraph.font.color.rgb = RGBColor(51, 51, 51)  # 深灰色
                        paragraph.space_after = Pt(12)

            slide_count = len(prs.slides)
            return self.success_response(
                f"已添加第 {slide_count} 张幻灯片（类型: {slide_type}）"
            )
        except Exception as e:
            return self.fail_response(f"添加幻灯片失败: {str(e)}")

    async def _add_text(
        self,
        file_name: str,
        slide_index: int,
        text: str,
        position: Optional[Dict[str, float]] = None,
    ) -> ToolResult:
        """在指定幻灯片添加文本"""
        try:
            from pptx import Presentation
            from pptx.util import Inches, Pt

            # 规范化文件名
            normalized_name = self._normalize_file_name(file_name)

            if normalized_name not in self._presentations:
                return self.fail_response(f"PPT文件 '{normalized_name}' 不存在")

            prs = self._presentations[normalized_name]
            if len(prs.slides) == 0:
                return self.fail_response("PPT中没有幻灯片，请先添加幻灯片")

            # 处理索引
            if slide_index == -1:
                slide_index = len(prs.slides) - 1
            if slide_index < 0 or slide_index >= len(prs.slides):
                return self.fail_response(f"幻灯片索引 {slide_index} 无效")

            slide = prs.slides[slide_index]

            # 设置位置
            if position:
                left = Inches(position.get("left", 0.5))
                top = Inches(position.get("top", 2))
                width = Inches(position.get("width", 9))
                height = Inches(position.get("height", 1))
            else:
                left = Inches(0.5)
                top = Inches(2)
                width = Inches(9)
                height = Inches(1)

            text_box = slide.shapes.add_textbox(left, top, width, height)
            text_frame = text_box.text_frame
            text_frame.text = text
            text_frame.word_wrap = True

            return self.success_response(
                f"已在第 {slide_index + 1} 张幻灯片添加文本"
            )
        except Exception as e:
            return self.fail_response(f"添加文本失败: {str(e)}")

    async def _add_list(
        self,
        file_name: str,
        slide_index: int,
        list_items: List[str],
        list_type: str,
        position: Optional[Dict[str, float]] = None,
    ) -> ToolResult:
        """在指定幻灯片添加列表"""
        try:
            from pptx import Presentation
            from pptx.enum.text import PP_ALIGN
            from pptx.util import Inches, Pt

            # 规范化文件名
            normalized_name = self._normalize_file_name(file_name)

            if normalized_name not in self._presentations:
                return self.fail_response(f"PPT文件 '{normalized_name}' 不存在")

            prs = self._presentations[normalized_name]
            if len(prs.slides) == 0:
                return self.fail_response("PPT中没有幻灯片，请先添加幻灯片")

            # 处理索引
            if slide_index == -1:
                slide_index = len(prs.slides) - 1
            if slide_index < 0 or slide_index >= len(prs.slides):
                return self.fail_response(f"幻灯片索引 {slide_index} 无效")

            slide = prs.slides[slide_index]

            # 设置位置
            if position:
                left = Inches(position.get("left", 0.5))
                top = Inches(position.get("top", 2))
                width = Inches(position.get("width", 9))
                height = Inches(position.get("height", len(list_items) * 0.6))
            else:
                left = Inches(0.5)
                top = Inches(2)
                width = Inches(9)
                height = Inches(len(list_items) * 0.6)

            text_box = slide.shapes.add_textbox(left, top, width, height)
            text_frame = text_box.text_frame
            text_frame.word_wrap = True

            # 添加列表项
            from pptx.dml.color import RGBColor

            for i, item in enumerate(list_items):
                if i == 0:
                    p = text_frame.paragraphs[0]
                else:
                    p = text_frame.add_paragraph()

                if list_type == "bullet":
                    p.text = f"• {item}"
                else:  # number
                    p.text = f"{i + 1}. {item}"

                p.level = 0
                p.font.size = Pt(18)
                p.font.color.rgb = RGBColor(51, 51, 51)  # 深灰色
                p.space_after = Pt(8)

            return self.success_response(
                f"已在第 {slide_index + 1} 张幻灯片添加列表（{len(list_items)}项）"
            )
        except Exception as e:
            return self.fail_response(f"添加列表失败: {str(e)}")

    async def _add_image(
        self,
        file_name: str,
        slide_index: int,
        image_path: Optional[str] = None,
        image_url: Optional[str] = None,
        position: Optional[Dict[str, float]] = None,
    ) -> ToolResult:
        """在指定幻灯片添加图片"""
        try:
            from pptx import Presentation
            from pptx.util import Inches
            import requests
            from io import BytesIO
            from pathlib import Path

            # 规范化文件名
            normalized_name = self._normalize_file_name(file_name)

            if normalized_name not in self._presentations:
                return self.fail_response(f"PPT文件 '{normalized_name}' 不存在")

            prs = self._presentations[normalized_name]
            if len(prs.slides) == 0:
                return self.fail_response("PPT中没有幻灯片，请先添加幻灯片")

            # 处理索引
            if slide_index == -1:
                slide_index = len(prs.slides) - 1
            if slide_index < 0 or slide_index >= len(prs.slides):
                return self.fail_response(f"幻灯片索引 {slide_index} 无效")

            slide = prs.slides[slide_index]

            # 获取图片数据
            image_data = None
            if image_path:
                # 从本地文件读取
                workspace_dir = config.workspace_root
                full_path = workspace_dir / image_path
                if not full_path.exists():
                    return self.fail_response(f"图片文件不存在: {image_path}")
                with open(full_path, 'rb') as f:
                    image_data = f.read()
            elif image_url:
                # 从URL下载
                try:
                    response = requests.get(image_url, timeout=10)
                    response.raise_for_status()
                    image_data = response.content
                except Exception as e:
                    return self.fail_response(f"下载图片失败: {str(e)}")
            else:
                return self.fail_response("必须提供 image_path 或 image_url")

            # 设置位置
            if position:
                left = Inches(position.get("left", 1))
                top = Inches(position.get("top", 2))
                width = Inches(position.get("width", 4))
                height = Inches(position.get("height", 3))
            else:
                # 默认位置：右侧
                left = Inches(5.5)
                top = Inches(2)
                width = Inches(4)
                height = Inches(3)

            # 添加图片
            slide.shapes.add_picture(BytesIO(image_data), left, top, width, height)

            return self.success_response(
                f"已在第 {slide_index + 1} 张幻灯片添加图片"
            )
        except Exception as e:
            logger.error(f"添加图片失败: {str(e)}", exc_info=True)
            return self.fail_response(f"添加图片失败: {str(e)}")

    async def _save_presentation(self, file_name: str) -> ToolResult:
        """保存PPT文件"""
        try:
            # 规范化文件名（去掉扩展名）用于查找字典
            normalized_name = self._normalize_file_name(file_name)

            if normalized_name not in self._presentations:
                return self.fail_response(f"PPT文件 '{normalized_name}' 不存在")

            prs = self._presentations[normalized_name]
            workspace_dir = config.workspace_root

            # 确保workspace目录存在
            workspace_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"保存PPT到目录: {workspace_dir}")

            # 确保保存的文件名有.pptx扩展名
            save_file_name = normalized_name
            if not save_file_name.endswith(".pptx"):
                save_file_name = f"{save_file_name}.pptx"

            file_path = workspace_dir / save_file_name
            logger.info(f"准备保存PPT文件到: {file_path}")

            # 保存文件 - 使用绝对路径确保正确保存
            absolute_path = file_path.resolve()
            logger.info(f"保存PPT到绝对路径: {absolute_path}")

            # 确保父目录存在
            absolute_path.parent.mkdir(parents=True, exist_ok=True)

            # 保存文件
            try:
                prs.save(str(absolute_path))
                logger.info(f"python-pptx save() 调用完成")
            except Exception as save_error:
                logger.error(f"python-pptx save() 出错: {save_error}", exc_info=True)
                raise

            # 等待一下确保文件系统同步
            import time
            time.sleep(0.1)

            # 验证文件是否真的保存成功
            if not absolute_path.exists():
                error_msg = f"文件保存后不存在: {absolute_path} (原始路径: {file_path})"
                logger.error(error_msg)
                raise FileNotFoundError(error_msg)

            file_size = absolute_path.stat().st_size
            if file_size == 0:
                error_msg = f"文件大小为0: {absolute_path}"
                logger.error(error_msg)
                raise ValueError(error_msg)

            logger.info(f"PPT文件保存成功: {absolute_path}, 大小: {file_size} 字节")

            # 清理内存中的PPT对象
            del self._presentations[normalized_name]

            return self.success_response(
                f"PPT已保存到: {absolute_path}\n共 {len(prs.slides)} 张幻灯片\n文件大小: {file_size} 字节"
            )
        except Exception as e:
            logger.error(f"保存PPT详细错误: {str(e)}", exc_info=True)
            return self.fail_response(f"保存PPT失败: {str(e)}")

