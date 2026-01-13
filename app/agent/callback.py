"""Callback mechanism for agent execution progress updates."""

import re
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class AgentCallback(ABC):
    """Abstract base class for agent execution callbacks."""

    @abstractmethod
    async def on_step_start(self, step: int, max_steps: int, description: Optional[str] = None):
        """Called when a step starts."""
        pass

    @abstractmethod
    async def on_step_progress(self, step: int, status: str, message: str, details: Optional[Dict[str, Any]] = None):
        """Called during step execution with progress updates."""
        pass

    @abstractmethod
    async def on_step_complete(self, step: int, result: str):
        """Called when a step completes."""
        pass

    @abstractmethod
    async def on_tool_call(self, tool_name: str, arguments: Dict[str, Any]):
        """Called when a tool is about to be executed."""
        pass

    @abstractmethod
    async def on_tool_result(self, tool_name: str, result: str):
        """Called when a tool execution completes."""
        pass

    @abstractmethod
    async def on_think(self, thoughts: str):
        """Called when agent is thinking."""
        pass


class WebSocketCallback(AgentCallback):
    """WebSocket-based callback for real-time updates."""

    def __init__(self, websocket):
        self.websocket = websocket
        self._closed = False

    def _is_connected(self) -> bool:
        """检查WebSocket连接状态"""
        if self._closed:
            return False
        try:
            # 检查WebSocket状态
            # FastAPI WebSocket 的状态检查
            if hasattr(self.websocket, 'client_state'):
                state = self.websocket.client_state
                if hasattr(state, 'name'):
                    return state.name == 'CONNECTED'
                elif hasattr(state, 'value'):
                    # 某些版本可能使用value
                    return state.value == 1  # CONNECTED通常是1
            # 如果没有client_state属性，假设连接正常（由_safe_send捕获实际错误）
            return not self._closed
        except Exception:
            # 如果检查状态时出错，假设连接正常，让实际发送时捕获错误
            return not self._closed

    async def _safe_send(self, data: dict):
        """安全地发送WebSocket消息，捕获连接错误"""
        if not self._is_connected():
            return False

        try:
            await self.websocket.send_json(data)
            return True
        except Exception as e:
            # 连接已关闭或其他错误
            self._closed = True
            return False

    async def on_step_start(self, step: int, max_steps: int, description: Optional[str] = None):
        """Send step start notification."""
        await self._safe_send({
            "type": "step_start",
            "step": step,
            "max_steps": max_steps,
            "description": description or f"执行步骤 {step}/{max_steps}",
        })

    async def on_step_progress(self, step: int, status: str, message: str, details: Optional[Dict[str, Any]] = None):
        """Send step progress update."""
        payload = {
            "type": "step_progress",
            "step": step,
            "status": status,  # "thinking", "executing", "waiting"
            "message": message,
        }
        if details:
            payload["details"] = details
        await self._safe_send(payload)

    async def on_step_complete(self, step: int, result: str):
        """Send step completion notification."""
        await self._safe_send({
            "type": "step_complete",
            "step": step,
            "result": result,
        })

    async def on_tool_call(self, tool_name: str, arguments: Dict[str, Any]):
        """Send tool call notification."""
        await self._safe_send({
            "type": "tool_call",
            "tool_name": tool_name,
            "arguments": arguments,
        })

    async def on_tool_result(self, tool_name: str, result: str):
        """Send tool result notification."""
        # 对于 PPT 生成相关的工具，过滤掉步骤信息
        if tool_name in ["ppt_auto_generator", "ppt_generator", "str_replace_editor"]:
            # 移除步骤信息和 Observed output 前缀
            lines = result.split('\n')
            cleaned_lines = []
            for line in lines:
                # 跳过包含步骤信息或 Observed output 的行
                if any(skip in line for skip in [
                    "Step ", "步骤", "Observed output", "cmd `", "executed"
                ]):
                    # 但如果这行包含重要信息（错误、完成等），保留它
                    if not any(important in line for important in [
                        "Error", "错误", "完成", "成功", "saved", "保存", "文件"
                    ]):
                        continue
                cleaned_lines.append(line)

            if cleaned_lines:
                result = '\n'.join(cleaned_lines).strip()

        # 过滤掉冗长的文档内容（包含"文档内容："、"文档剩余内容"等标记）
        if "文档内容：" in result or "文档剩余内容" in result or "==================================================" in result:
            # 这是文档处理的结果，不显示完整内容
            # 直接返回，不发送给前端
            return  # 不显示文档处理过程中的详细内容

        # 过滤掉包含大量编号的长文本（如"1. 深学笃行..."这种格式的文档内容）
        # 检查是否包含大量连续编号的行（超过10行）
        if result.count('\n') > 10:
            lines = result.split('\n')
            numbered_lines = 0
            content_markers = 0

            # 检查是否包含文档内容标记
            for line in lines[:30]:  # 检查前30行
                if "文档内容" in line or "==================================================" in line:
                    content_markers += 1
                # 检查是否是编号行（以数字开头，如"1. ", "12. "等）
                stripped = line.strip()
                if stripped and (stripped[0].isdigit() or stripped.startswith(('一', '二', '三', '四', '五', '六', '七', '八', '九', '十'))):
                    numbered_lines += 1

            # 如果包含文档内容标记，或者有大量编号行，很可能是文档内容
            if content_markers > 0 or (numbered_lines > 10 and len(lines) > 20):
                # 不显示文档内容，直接返回
                return  # 不显示冗长的文档内容

        # 优化PPT生成完成的消息，只显示关键信息
        if "PPT自动生成完成" in result or "PPT生成完成" in result:
            lines = result.split('\n')
            key_info = []
            for line in lines:
                # 只保留关键信息行
                if any(keyword in line for keyword in [
                    "PPT自动生成完成", "PPT生成完成", "主题:", "共生成", "页幻灯片",
                    "文件:", "文件：", "PPT已保存", "共", "张幻灯片", "文件大小"
                ]):
                    key_info.append(line)

            if key_info:
                result = '\n'.join(key_info).strip()

        # 处理文件列表和目录列表：提供简洁摘要
        if "Here's the files and directories" in result:
            # 检查是否是workspace根目录的列表（用户通常不需要看到这个）
            # 匹配模式：路径以workspace结尾（可能是绝对路径或相对路径）
            # 例如: F:\OpenManus\workspace 或 workspace
            first_line = result.split('\n')[0] if result else ""
            workspace_patterns = [
                r'[A-Z]:[\\/].*workspace["\']?\s*,?\s*excluding',  # Windows绝对路径: F:\OpenManus\workspace
                r'workspace["\']?\s*,?\s*excluding',  # 相对路径: workspace
            ]
            is_workspace_root = any(re.search(pattern, first_line, re.IGNORECASE) for pattern in workspace_patterns)

            if is_workspace_root:
                # 这是workspace根目录列表，不显示给用户（这是AI自动查看的，用户不需要看到）
                # 直接返回，不发送给前端
                return  # 不显示workspace根目录列表
            else:
                # 其他目录列表，保留前10行作为预览
                lines = result.split('\n')
                preview_lines = lines[:10]
                remaining_count = len(lines) - 10
                if remaining_count > 0:
                    result = '\n'.join(preview_lines) + f'\n... (还有 {remaining_count} 行，点击展开查看完整内容)'
                else:
                    result = '\n'.join(preview_lines)

        # 处理 cat -n 等长文件内容输出
        elif "Here's the result of running" in result or (result.count('\n') > 20 and ('cat -n' in result or result.strip().startswith('     1\t') or result.strip().startswith('     '))):
            lines = result.split('\n')
            # 保留前15行作为预览
            preview_lines = lines[:15]
            remaining_count = len(lines) - 15
            if remaining_count > 0:
                result = '\n'.join(preview_lines) + f'\n... (还有 {remaining_count} 行，点击展开查看完整内容)'
            else:
                result = '\n'.join(preview_lines)

        # 对于其他长内容，如果超过800字符，提供摘要
        if len(result) > 800:
            result = result[:800] + f'\n... (内容已截断，共 {len(result)} 字符，点击展开查看完整内容)'

        await self._safe_send({
            "type": "tool_result",
            "tool_name": tool_name,
            "result": result,
        })

    async def on_think(self, thoughts: str):
        """Send thinking status."""
        await self._safe_send({
            "type": "think",
            "thoughts": thoughts,
        })

