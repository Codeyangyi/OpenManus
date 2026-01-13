"""Automatic PPT generation tool that creates complete presentations from user requirements."""

import json
import os
from typing import Any, Dict, List, Optional

from app.config import config
from app.llm import LLM
from app.logger import logger
from app.tool.base import BaseTool, ToolResult
from app.tool.ppt_generator import PPTGenerator


class PPTAutoGenerator(BaseTool):
    """Automatic PPT generator that creates complete presentations from requirements."""

    name: str = "ppt_auto_generator"
    description: str = """全自动生成PowerPoint演示文稿。根据用户需求自动规划PPT结构、生成内容并创建完整的演示文稿。

功能特点：
- 自动分析用户需求并规划PPT结构
- 自动生成每页幻灯片的内容
- 自动创建标题页、目录页、内容页等
- 自动保存PPT文件

使用方法：
只需提供PPT主题和需求，工具会自动完成所有工作。"""

    parameters: dict = {
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "description": "PPT主题或标题，例如：'人工智能发展趋势'",
            },
            "requirements": {
                "type": "string",
                "description": "PPT的具体要求和内容需求，例如：'需要包含AI的历史、现状、未来趋势、应用场景等内容，共10页左右'",
            },
            "file_name": {
                "type": "string",
                "description": "生成的PPT文件名（不含扩展名），如果不提供则使用主题作为文件名",
            },
            "slide_count": {
                "type": "integer",
                "description": "期望的幻灯片数量，如果不提供则根据内容自动决定",
                "default": None,
            },
        },
        "required": ["topic", "requirements"],
    }

    def __init__(self, **data):
        super().__init__(**data)
        # 延迟初始化，避免Pydantic字段验证问题
        self._ppt_generator = None
        self._llm = None

    @property
    def ppt_generator(self):
        """延迟初始化PPT生成器"""
        if self._ppt_generator is None:
            self._ppt_generator = PPTGenerator()
        return self._ppt_generator

    @property
    def llm(self):
        """延迟初始化LLM"""
        if self._llm is None:
            self._llm = LLM()
        return self._llm

    async def execute(
        self,
        topic: str,
        requirements: str,
        file_name: Optional[str] = None,
        slide_count: Optional[int] = None,
    ) -> ToolResult:
        """Execute automatic PPT generation."""
        try:
            # 确定文件名
            if not file_name:
                file_name = topic.replace(" ", "_").replace("/", "_")[:50]

            logger.info(f"开始自动生成PPT: {topic}")

            # 步骤1: 规划PPT结构
            structure = await self._plan_ppt_structure(topic, requirements, slide_count)
            logger.info(f"PPT结构规划完成: {len(structure.get('slides', []))} 页")

            # 步骤2: 创建PPT文件
            create_result = await self.ppt_generator.execute(
                action="create",
                file_name=file_name,
            )
            if create_result.error:
                return self.fail_response(f"创建PPT失败: {create_result.error}")

            # 步骤3: 生成每页内容并添加幻灯片
            slides_info = structure.get("slides", [])
            for i, slide_info in enumerate(slides_info):
                logger.info(f"正在生成第 {i+1}/{len(slides_info)} 页: {slide_info.get('title', '')}")

                # 添加幻灯片
                slide_type = slide_info.get("type", "title_content")
                if i == 0:
                    slide_type = "title"  # 第一页通常是标题页

                # 判断是否有列表项
                has_list_items = slide_info.get("list_items") and len(slide_info.get("list_items", [])) > 0

                # 如果有列表项，生成列表项的详细内容；否则生成普通内容
                if has_list_items:
                    # 为列表项生成详细内容
                    list_items = await self._generate_list_items_content(
                        topic, slide_info, i, len(slides_info)
                    )
                    # 添加幻灯片（不添加content，因为会用列表）
                    add_result = await self.ppt_generator.execute(
                        action="add_slide",
                        file_name=file_name,
                        slide_type=slide_type,
                        title=slide_info.get("title", ""),
                        content="",  # 列表页不添加文本内容
                    )

                    if add_result.error:
                        logger.warning(f"添加第 {i+1} 页失败: {add_result.error}")
                    else:
                        # 添加列表
                        list_result = await self.ppt_generator.execute(
                            action="add_list",
                            file_name=file_name,
                            slide_index=-1,
                            list_items=list_items,
                            list_type=slide_info.get("list_type", "bullet"),
                        )
                else:
                    # 生成详细内容
                    content = await self._generate_slide_content(
                        topic, slide_info, i, len(slides_info)
                    )

                    # 添加幻灯片
                    add_result = await self.ppt_generator.execute(
                        action="add_slide",
                        file_name=file_name,
                        slide_type=slide_type,
                        title=slide_info.get("title", ""),
                        content=content,
                    )

                    if add_result.error:
                        logger.warning(f"添加第 {i+1} 页失败: {add_result.error}")
                    else:
                        # 为某些类型的幻灯片自动添加图片（非标题页和目录页）
                        if slide_type not in ["title"] and i > 0:  # 跳过第一页标题页
                            # 尝试搜索并添加相关图片
                            await self._try_add_image_to_slide(
                                file_name, topic, slide_info.get("title", ""), i
                            )

            # 步骤4: 保存PPT
            save_result = await self.ppt_generator.execute(
                action="save",
                file_name=file_name,
            )

            if save_result.error:
                return self.fail_response(f"保存PPT失败: {save_result.error}")

            return self.success_response(
                f"PPT自动生成完成！\n"
                f"主题: {topic}\n"
                f"共生成 {len(slides_info)} 页幻灯片\n"
                f"文件: {save_result.output}"
            )

        except Exception as e:
            logger.error(f"自动生成PPT失败: {str(e)}", exc_info=True)
            return self.fail_response(f"自动生成PPT失败: {str(e)}")

    async def _plan_ppt_structure(
        self, topic: str, requirements: str, slide_count: Optional[int] = None
    ) -> Dict[str, Any]:
        """使用LLM规划PPT结构"""
        planning_prompt = f"""你是一个专业的PPT结构规划专家。请根据以下信息规划一个完整的PPT结构。

主题: {topic}
需求: {requirements}
期望页数: {slide_count if slide_count else '根据内容自动决定（建议5-15页）'}

请规划PPT结构，包括：
1. 标题页（主题）
2. 目录页（如果页数超过5页，建议添加）
3. 内容页（根据主题和需求规划，每页一个主题）
4. 总结页（可选）

请以JSON格式返回，格式如下：
{{
    "slides": [
        {{
            "type": "title" | "title_content" | "content" | "blank",
            "title": "幻灯片标题（简洁，不超过20字）",
            "content": "幻灯片主要内容描述（用于生成内容，50-100字）",
            "list_items": ["列表项1", "列表项2"] (可选，如果这页适合用列表展示),
            "list_type": "bullet" | "number" (可选，默认"bullet")
        }},
        ...
    ]
}}

重要规则：
1. 第一页必须是type="title"的标题页
2. 如果页数>=6，第二页应该是目录页，使用list_items列出主要内容
3. 内容页应该使用type="title_content"，每页聚焦一个主题
4. 如果一页内容适合用列表展示（如要点、步骤、特点等），使用list_items；否则使用content
5. 不要同时使用content和list_items，选择一种方式
6. 每页标题要简洁有力，不超过20字
7. content字段用于描述这页要讲什么，不是最终展示的文本
8. 页数要合理，根据内容深度决定（通常5-15页）

现在请规划PPT结构："""

        try:
            from app.schema import Message

            response = await self.llm.ask(
                messages=[Message.user_message(planning_prompt)],
                temperature=0.7,
                stream=False,
            )

            if not response:
                raise ValueError("LLM返回空响应")

            # 尝试从响应中提取JSON
            content = response.strip()

            # 尝试提取JSON部分（可能在代码块中）
            if "```json" in content:
                json_start = content.find("```json") + 7
                json_end = content.find("```", json_start)
                content = content[json_start:json_end].strip()
            elif "```" in content:
                json_start = content.find("```") + 3
                json_end = content.find("```", json_start)
                content = content[json_start:json_end].strip()

            # 尝试找到JSON对象（从第一个 { 开始）
            if "{" in content:
                json_start = content.find("{")
                # 找到匹配的最后一个 }
                brace_count = 0
                json_end = -1
                for i in range(json_start, len(content)):
                    if content[i] == "{":
                        brace_count += 1
                    elif content[i] == "}":
                        brace_count -= 1
                        if brace_count == 0:
                            json_end = i + 1
                            break
                if json_end > json_start:
                    content = content[json_start:json_end]

            # 清理和修复常见的JSON格式问题
            content = self._fix_json_format(content)

            # 解析JSON
            structure = json.loads(content)

            # 验证结构
            if "slides" not in structure or not isinstance(structure["slides"], list):
                raise ValueError("返回的结构格式不正确")

            return structure

        except json.JSONDecodeError as e:
            logger.error(f"解析PPT结构JSON失败: {e}")
            # 记录更多调试信息
            error_pos = getattr(e, 'pos', None)
            error_line = getattr(e, 'lineno', None)
            error_col = getattr(e, 'colno', None)

            logger.debug(f"错误位置: pos={error_pos}, line={error_line}, col={error_col}")
            logger.debug(f"原始响应内容: {response[:2000] if len(response) > 2000 else response}")

            # 如果知道错误位置，记录错误位置附近的内容
            if error_pos is not None and error_pos < len(content):
                start = max(0, error_pos - 100)
                end = min(len(content), error_pos + 100)
                logger.debug(f"错误位置附近的内容: ...{content[start:end]}...")

            # 尝试更激进的修复
            try:
                # 尝试修复缺少逗号等常见问题
                fixed_content = self._fix_json_format_aggressive(content, e)
                structure = json.loads(fixed_content)
                if "slides" in structure and isinstance(structure["slides"], list):
                    logger.info("使用激进修复方法成功解析JSON")
                    return structure
            except Exception as fix_error:
                logger.debug(f"激进修复也失败: {fix_error}")

            # 尝试基于错误位置的修复
            try:
                if error_pos is not None:
                    fixed_content = self._fix_json_at_position(content, error_pos)
                    structure = json.loads(fixed_content)
                    if "slides" in structure and isinstance(structure["slides"], list):
                        logger.info("使用位置修复方法成功解析JSON")
                        return structure
            except Exception as pos_error:
                logger.debug(f"位置修复也失败: {pos_error}")

            # 尝试使用ast.literal_eval（更宽松）
            try:
                import ast
                fixed_content = self._fix_json_format(content)
                # 尝试使用ast.literal_eval（更安全）
                structure = ast.literal_eval(fixed_content)
                if isinstance(structure, dict) and "slides" in structure:
                    logger.info("使用ast.literal_eval成功解析JSON")
                    return structure
            except Exception:
                pass

            # 返回默认结构
            logger.warning("使用默认PPT结构")
            return self._get_default_structure(topic, requirements)
        except Exception as e:
            logger.error(f"规划PPT结构失败: {e}", exc_info=True)
            return self._get_default_structure(topic, requirements)

    async def _generate_slide_content(
        self, topic: str, slide_info: Dict[str, Any], slide_index: int, total_slides: int
    ) -> str:
        """使用LLM生成单页幻灯片的详细内容"""
        content_prompt = f"""你正在为PPT生成第 {slide_index + 1}/{total_slides} 页的内容。

PPT主题: {topic}
幻灯片标题: {slide_info.get('title', '')}
幻灯片类型: {slide_info.get('type', 'title_content')}
内容要求: {slide_info.get('content', '')}

请生成适合在PPT上展示的内容，要求：
1. 内容简洁明了，每页不超过150字
2. 适合口头讲解，语言通俗易懂
3. 重点突出，逻辑清晰，分段落呈现
4. 使用简洁的句子，避免冗长的段落
5. 如果是介绍性内容，可以分2-3个要点
6. 不要使用列表符号（如•、-、1.等），直接使用段落文本

直接返回内容文本，不要包含标题（标题已经单独处理）。
不要使用markdown格式，直接返回纯文本。"""

        try:
            from app.schema import Message

            response = await self.llm.ask(
                messages=[Message.user_message(content_prompt)],
                temperature=0.8,
                stream=False,
            )

            if response:
                content = response.strip()
                # 清理内容：移除markdown格式、列表符号等
                content = self._clean_content(content)
                return content
            else:
                # 返回默认内容
                return self._clean_content(slide_info.get("content", ""))

        except Exception as e:
            logger.warning(f"生成幻灯片内容失败: {e}")
            return self._clean_content(slide_info.get("content", ""))

    async def _generate_list_items_content(
        self, topic: str, slide_info: Dict[str, Any], slide_index: int, total_slides: int
    ) -> List[str]:
        """使用LLM生成列表项的详细内容"""
        list_items = slide_info.get("list_items", [])
        if not list_items:
            return []

        # 如果列表项已经有内容，直接使用；否则为每个列表项生成详细内容
        if all(len(item.strip()) > 5 for item in list_items):
            # 列表项已经有足够的内容，直接返回
            return [self._clean_list_item(item) for item in list_items]

        # 为列表项生成详细内容
        list_prompt = f"""你正在为PPT生成第 {slide_index + 1}/{total_slides} 页的列表内容。

PPT主题: {topic}
幻灯片标题: {slide_info.get('title', '')}
原始列表项: {', '.join(list_items)}

请为每个列表项生成简洁明了的详细内容，要求：
1. 每个列表项内容控制在20-40字之间
2. 内容要具体、有价值，不要只是重复标题
3. 适合在PPT上展示和口头讲解
4. 保持列表项之间的逻辑关系

请以JSON数组格式返回，例如：
["列表项1的详细内容", "列表项2的详细内容", ...]

只返回JSON数组，不要其他说明文字。"""

        try:
            from app.schema import Message

            response = await self.llm.ask(
                messages=[Message.user_message(list_prompt)],
                temperature=0.8,
                stream=False,
            )

            if response:
                content = response.strip()
                # 尝试提取JSON数组
                if "```json" in content:
                    json_start = content.find("```json") + 7
                    json_end = content.find("```", json_start)
                    content = content[json_start:json_end].strip()
                elif "```" in content:
                    json_start = content.find("```") + 3
                    json_end = content.find("```", json_start)
                    content = content[json_start:json_end].strip()

                try:
                    generated_items = json.loads(content)
                    if isinstance(generated_items, list) and len(generated_items) == len(list_items):
                        return [self._clean_list_item(item) for item in generated_items]
                except json.JSONDecodeError:
                    pass

            # 如果生成失败，返回原始列表项（清理后）
            return [self._clean_list_item(item) for item in list_items]

        except Exception as e:
            logger.warning(f"生成列表内容失败: {e}")
            return [self._clean_list_item(item) for item in list_items]

    def _clean_content(self, content: str) -> str:
        """清理内容文本，移除markdown格式等"""
        if not content:
            return ""

        # 移除markdown代码块
        content = content.replace("```", "")

        # 移除列表符号
        lines = content.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            # 移除常见的列表符号
            if line.startswith(('•', '-', '*', '1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.')):
                line = line[1:].strip()
                if line.startswith('.'):
                    line = line[1:].strip()
            cleaned_lines.append(line)

        # 合并为段落
        content = '\n'.join(cleaned_lines).strip()

        # 移除多余的空白行
        while '\n\n\n' in content:
            content = content.replace('\n\n\n', '\n\n')

        return content

    def _clean_list_item(self, item: str) -> str:
        """清理列表项文本"""
        if not item:
            return ""

        item = item.strip()
        # 移除列表符号
        if item.startswith(('•', '-', '*', '1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.')):
            item = item[1:].strip()
            if item.startswith('.'):
                item = item[1:].strip()

        return item

    def _fix_json_format(self, json_str: str) -> str:
        """修复常见的JSON格式问题"""
        if not json_str:
            return json_str

        import re

        # 移除单行注释（// 注释）
        lines = json_str.split('\n')
        cleaned_lines = []
        for line in lines:
            # 检查是否是注释行
            stripped = line.strip()
            if stripped.startswith('//'):
                continue
            # 移除行内注释（但要注意字符串内的//）
            if '//' in line:
                comment_pos = line.find('//')
                # 简单检查：如果//前有引号，可能是在字符串内，跳过
                before_comment = line[:comment_pos]
                # 计算引号数量（简单方法）
                quote_count = before_comment.count('"') - before_comment.count('\\"')
                if quote_count % 2 == 0:  # 偶数个引号，说明不在字符串内
                    line = line[:comment_pos]
            cleaned_lines.append(line)
        json_str = '\n'.join(cleaned_lines)

        # 移除多行注释（/* */）
        json_str = re.sub(r'/\*.*?\*/', '', json_str, flags=re.DOTALL)

        # 修复尾随逗号（在对象和数组中）
        # 移除对象中的尾随逗号：}, 或 ,}
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)

        # 修复常见的引号问题
        # 注意：这个处理要小心，避免破坏字符串内的引号
        # 只处理键名（在冒号前的单引号）
        json_str = re.sub(r"'(\w+)'(\s*):", r'"\1"\2:', json_str)

        return json_str.strip()

    def _fix_json_format_aggressive(self, json_str: str, error: json.JSONDecodeError) -> str:
        """更激进的JSON格式修复，针对特定错误"""
        if not json_str:
            return json_str

        import re

        # 先执行基本修复
        json_str = self._fix_json_format(json_str)

        # 根据错误信息进行针对性修复
        error_msg = str(error)
        error_pos = getattr(error, 'pos', None)
        error_line = getattr(error, 'lineno', None)

        # 修复缺少逗号的问题（更智能的方法）
        if "Expecting ','" in error_msg or "delimiter" in error_msg:
            # 使用更智能的方法：在特定模式后添加逗号
            # 但要注意不要破坏字符串内的内容

            # 模式1：对象或数组结束后缺少逗号
            # }" 或 }" 或 }{
            json_str = re.sub(r'}\s+"', r'}, "', json_str)
            json_str = re.sub(r'}\s+{', r'}, {', json_str)
            json_str = re.sub(r'}\s+\[', r'}, [', json_str)
            json_str = re.sub(r']\s+"', r'], "', json_str)
            json_str = re.sub(r']\s+{', r'], {', json_str)
            json_str = re.sub(r']\s+\[', r'], [', json_str)

            # 模式2：字符串值后缺少逗号（但不在字符串内）
            # 使用更安全的方法：只在特定上下文中添加
            # "key": "value" 后面跟 " 或 { 或 [
            json_str = re.sub(r'":\s*"([^"]*)"\s+"', r'": "\1", "', json_str)
            json_str = re.sub(r'":\s*"([^"]*)"\s+{', r'": "\1", {', json_str)
            json_str = re.sub(r'":\s*"([^"]*)"\s+\[', r'": "\1", [', json_str)

            # 模式3：数组元素之间缺少逗号
            # "item1" "item2" 或 "item1" { 或 "item1" [
            json_str = re.sub(r'"\s+"', r'", "', json_str)  # 两个字符串之间
            json_str = re.sub(r'"\s+{', r'", {', json_str)  # 字符串后跟对象
            json_str = re.sub(r'"\s+\[', r'", [', json_str)  # 字符串后跟数组

            # 模式4：数字值后缺少逗号
            # 数字后跟 " 或 { 或 [
            json_str = re.sub(r'(\d+)\s+"', r'\1, "', json_str)
            json_str = re.sub(r'(\d+)\s+{', r'\1, {', json_str)
            json_str = re.sub(r'(\d+)\s+\[', r'\1, [', json_str)

            # 模式5：布尔值或null后缺少逗号
            json_str = re.sub(r'(true|false|null)\s+"', r'\1, "', json_str)
            json_str = re.sub(r'(true|false|null)\s+{', r'\1, {', json_str)
            json_str = re.sub(r'(true|false|null)\s+\[', r'\1, [', json_str)

            # 如果知道错误位置，在错误位置附近进行更精确的修复
            if error_pos is not None and error_pos < len(json_str):
                # 在错误位置前查找可能的修复点
                search_start = max(0, error_pos - 50)
                search_end = min(len(json_str), error_pos + 10)
                search_area = json_str[search_start:search_end]

                # 查找常见的缺少逗号的模式
                # 值后面直接跟另一个键或值
                patterns = [
                    (r'"\s*"', r'", "'),  # 两个字符串之间
                    (r'"\s*{', r'", {'),  # 字符串后跟对象
                    (r'}\s*"', r'}, "'),  # 对象后跟字符串
                    (r']\s*"', r'], "'),  # 数组后跟字符串
                    (r'"\s*\[', r'", ['),  # 字符串后跟数组
                ]

                for pattern, replacement in patterns:
                    if re.search(pattern, search_area):
                        json_str = json_str[:search_start] + re.sub(pattern, replacement, search_area) + json_str[search_end:]
                        break

        # 修复多余的逗号
        json_str = re.sub(r',\s*,+', ',', json_str)  # 连续逗号

        # 修复缺少引号的问题（键名）
        # 但要注意不要破坏已经正确的键名
        # { key: 或 , key: （key是标识符）
        json_str = re.sub(r'{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'{"\1":', json_str)
        json_str = re.sub(r',\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r', "\1":', json_str)

        return json_str.strip()

    def _fix_json_at_position(self, json_str: str, error_pos: int) -> str:
        """在错误位置附近尝试修复JSON"""
        if not json_str or error_pos is None or error_pos >= len(json_str):
            return json_str

        import re

        # 在错误位置前后查找可能的修复点
        start = max(0, error_pos - 100)
        end = min(len(json_str), error_pos + 100)
        context = json_str[start:end]

        logger.debug(f"错误位置上下文: {context}")

        # 尝试在错误位置附近添加逗号
        fixed_json = json_str

        # 方法1: 在错误位置前查找可能的修复点（向后查找）
        for i in range(max(0, error_pos - 50), error_pos):
            if i >= len(fixed_json):
                break
            char = fixed_json[i]
            # 如果遇到 } 或 ] 或 "，且后面没有逗号，尝试添加
            if char in ['}', ']', '"']:
                # 检查后面是否有逗号
                next_start = i + 1
                next_end = min(len(fixed_json), i + 20)
                next_chars = fixed_json[next_start:next_end].strip()

                if next_chars and next_chars[0] not in [',', '}', ']', '\n', '\r', ' ', '\t']:
                    # 尝试在当前位置后添加逗号
                    if char == '"':
                        # 检查是否在字符串内（简单检查）
                        quote_count_before = fixed_json[:i].count('"') - fixed_json[:i].count('\\"')
                        if quote_count_before % 2 == 1:  # 在字符串内
                            continue
                    # 添加逗号
                    fixed_json = fixed_json[:i+1] + ',' + fixed_json[i+1:]
                    logger.debug(f"在位置 {i+1} 后添加逗号")
                    break

        # 方法2: 如果方法1失败，尝试在错误位置直接添加逗号（更激进）
        if fixed_json == json_str:
            # 在错误位置前查找数字、字符串等值的结束位置
            for i in range(max(0, error_pos - 30), error_pos):
                if i >= len(fixed_json):
                    break
                # 查找值的结束模式：数字、true/false/null、字符串、对象、数组
                if fixed_json[i] in ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', 'e', 'E', 't', 'f', 'n', '}', ']', '"']:
                    # 检查后面是否有逗号或结束符
                    next_start = i + 1
                    next_end = min(len(fixed_json), error_pos + 10)
                    next_chars = fixed_json[next_start:next_end].strip()
                    if next_chars and next_chars[0] not in [',', '}', ']', '\n', '\r', ' ', '\t']:
                        # 尝试添加逗号
                        fixed_json = fixed_json[:i+1] + ',' + fixed_json[i+1:]
                        logger.debug(f"在位置 {i+1} 后添加逗号（方法2）")
                        break

        return fixed_json

    async def _try_add_image_to_slide(
        self, file_name: str, topic: str, slide_title: str, slide_index: int
    ):
        """尝试为幻灯片自动添加相关图片。

        优先级：
        1. Unsplash API （通过环境变量 UNSPLASH_ACCESS_KEY）
        2. Pexels API （通过环境变量 PEXELS_API_KEY）
        3. WebSearch 工具（web_search）作为兜底，尝试直接找到图片链接

        如果都没有配置，将直接跳过，不影响整体生成流程。
        """
        import requests

        # 延迟导入，避免循环依赖
        try:
            from app.tool.web_search import WebSearch  # type: ignore
        except Exception:  # noqa: BLE001
            WebSearch = None  # noqa: N806

        try:
            # 组合搜索关键词
            query_parts = [topic.strip()]
            if slide_title and slide_title.strip():
                query_parts.append(slide_title.strip())
            query = " ".join(query_parts)

            unsplash_key = os.getenv("UNSPLASH_ACCESS_KEY")
            pexels_key = os.getenv("PEXELS_API_KEY")

            image_url: Optional[str] = None

            # 优先使用 Unsplash
            if unsplash_key:
                resp = requests.get(
                    "https://api.unsplash.com/search/photos",
                    params={
                        "query": query,
                        "per_page": 1,
                        "orientation": "landscape",
                    },
                    headers={
                        "Accept-Version": "v1",
                        "Authorization": f"Client-ID {unsplash_key}",
                    },
                    timeout=10,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    results = data.get("results") or []
                    if results:
                        image_url = results[0].get("urls", {}).get("regular")
                        logger.debug(
                            f"从 Unsplash 获取到图片: {image_url} （关键词: {query}）"
                        )
                else:
                    logger.debug(
                        f"Unsplash API 调用失败: {resp.status_code} {resp.text[:200]}"
                    )

            # 其次尝试 Pexels
            if not image_url and pexels_key:
                resp = requests.get(
                    "https://api.pexels.com/v1/search",
                    params={
                        "query": query,
                        "per_page": 1,
                        "orientation": "landscape",
                    },
                    headers={"Authorization": pexels_key},
                    timeout=10,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    photos = data.get("photos") or []
                    if photos:
                        image_url = photos[0].get("src", {}).get("large")
                        logger.debug(
                            f"从 Pexels 获取到图片: {image_url} （关键词: {query}）"
                        )
                else:
                    logger.debug(
                        f"Pexels API 调用失败: {resp.status_code} {resp.text[:200]}"
                    )

            # 最后尝试使用 WebSearch 工具搜索图片链接
            if not image_url and WebSearch is not None:
                search_tool = WebSearch()
                # 尝试用中文 + 图片 关键词，提高找到图片结果的概率
                search_query = f"{query} 图片"
                search_result = await search_tool.execute(
                    query=search_query,
                    num_results=5,
                    lang="zh",
                    country="cn",
                    fetch_content=False,
                )

                # SearchResponse 结构：有 results 列表，每项是 SearchResult
                results = getattr(search_result, "results", []) or []

                for item in results:
                    url = getattr(item, "url", "") or ""
                    if not url:
                        continue

                    # 直接尝试请求这个 URL，如果返回的是图片，就用它
                    try:
                        resp = requests.get(url, stream=True, timeout=8)
                        content_type = resp.headers.get("Content-Type", "")
                        if resp.status_code == 200 and content_type.startswith(
                            "image/"
                        ):
                            image_url = url
                            logger.debug(
                                f"从 WebSearch 找到图片链接: {image_url} （关键词: {search_query}）"
                            )
                            break
                    except Exception as e:  # noqa: BLE001
                        logger.debug(
                            f"尝试使用 WebSearch 结果作为图片失败（忽略）: url={url}, err={e}"
                        )

            # 如果没有拿到图片，直接返回，不中断主流程
            if not image_url:
                logger.debug(
                    f"未从 Unsplash / Pexels / WebSearch 获取到图片，跳过本页图片添加。关键词: {query}"
                )
                return

            # 调用 PPT 生成器，在当前页添加图片
            add_image_result = await self.ppt_generator.execute(
                action="add_image",
                file_name=file_name,
                slide_index=slide_index,
                image_url=image_url,
            )

            if add_image_result.error:
                logger.debug(
                    f"为第 {slide_index + 1} 页添加图片失败（可忽略）: {add_image_result.error}"
                )
            else:
                logger.info(f"已为第 {slide_index + 1} 页自动添加图片: {image_url}")

        except Exception as e:  # noqa: BLE001
            # 所有图片相关错误都只打 debug 日志，不影响主流程
            logger.debug(f"为幻灯片添加图片失败（可忽略）: {e}")

    def _get_default_structure(
        self, topic: str, requirements: str
    ) -> Dict[str, Any]:
        """获取默认的PPT结构（当LLM规划失败时使用）"""
        return {
            "slides": [
                {
                    "type": "title",
                    "title": topic,
                    "content": "",
                },
                {
                    "type": "title_content",
                    "title": "目录",
                    "content": "内容概览",
                    "list_items": [
                        "主题介绍",
                        "核心内容",
                        "案例分析",
                        "总结展望",
                    ],
                    "list_type": "bullet",
                },
                {
                    "type": "title_content",
                    "title": "主题介绍",
                    "content": requirements[:200] if len(requirements) > 200 else requirements,
                },
                {
                    "type": "title_content",
                    "title": "核心内容",
                    "content": "详细阐述核心观点和主要内容",
                },
                {
                    "type": "title_content",
                    "title": "总结",
                    "content": "总结要点和展望未来",
                },
            ]
        }

