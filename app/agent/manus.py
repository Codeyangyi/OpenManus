from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import Field, model_validator

from app.agent.browser import BrowserContextHelper
from app.agent.toolcall import ToolCallAgent
from app.config import config
from app.logger import logger
from app.prompt.manus import NEXT_STEP_PROMPT, SYSTEM_PROMPT
from app.tool import Terminate, ToolCollection
from app.tool.ask_human import AskHuman
from app.tool.browser_use_tool import BrowserUseTool
from app.tool.crawl4ai import Crawl4aiTool
from app.tool.mcp import MCPClients, MCPClientTool
from app.tool.ppt_generator import PPTGenerator
from app.tool.ppt_auto_generator import PPTAutoGenerator
from app.tool.python_execute import PythonExecute
from app.tool.str_replace_editor import StrReplaceEditor
from app.tool.web_search import WebSearch


class Manus(ToolCallAgent):
    """A versatile general-purpose agent with support for both local and MCP tools."""

    name: str = "Manus"
    description: str = "A versatile agent that can solve various tasks using multiple tools including MCP-based tools"

    system_prompt: str = SYSTEM_PROMPT.format(directory=config.workspace_root)
    next_step_prompt: str = NEXT_STEP_PROMPT

    max_observe: int = 10000
    max_steps: int = 20

    # MCP clients for remote tool access
    mcp_clients: MCPClients = Field(default_factory=MCPClients)

    # Add general-purpose tools to the tool collection
    available_tools: ToolCollection = Field(
        default_factory=lambda: ToolCollection(
            PythonExecute(),
            BrowserUseTool(),
            StrReplaceEditor(),
            PPTGenerator(),
            PPTAutoGenerator(),  # 添加全自动PPT生成工具
            Crawl4aiTool(),  # 添加爬虫工具
            WebSearch(),  # 添加网络搜索工具
            AskHuman(),
            Terminate(),
        )
    )

    special_tool_names: list[str] = Field(default_factory=lambda: [Terminate().name])
    browser_context_helper: Optional[BrowserContextHelper] = None

    # Track connected MCP servers
    connected_servers: Dict[str, str] = Field(
        default_factory=dict
    )  # server_id -> url/command
    _initialized: bool = False

    # Track files created/modified during task execution
    task_files: List[Dict] = Field(
        default_factory=list,
        description="Files created or modified during the current task"
    )

    @model_validator(mode="after")
    def initialize_helper(self) -> "Manus":
        """Initialize basic components synchronously."""
        self.browser_context_helper = BrowserContextHelper(self)
        return self

    @classmethod
    async def create(cls, **kwargs) -> "Manus":
        """Factory method to create and properly initialize a Manus instance."""
        instance = cls(**kwargs)
        await instance.initialize_mcp_servers()
        instance._initialized = True
        return instance

    async def initialize_mcp_servers(self) -> None:
        """Initialize connections to configured MCP servers."""
        for server_id, server_config in config.mcp_config.servers.items():
            try:
                if server_config.type == "sse":
                    if server_config.url:
                        await self.connect_mcp_server(server_config.url, server_id)
                        logger.info(
                            f"Connected to MCP server {server_id} at {server_config.url}"
                        )
                elif server_config.type == "stdio":
                    if server_config.command:
                        await self.connect_mcp_server(
                            server_config.command,
                            server_id,
                            use_stdio=True,
                            stdio_args=server_config.args,
                        )
                        logger.info(
                            f"Connected to MCP server {server_id} using command {server_config.command}"
                        )
            except Exception as e:
                logger.error(f"Failed to connect to MCP server {server_id}: {e}")

    async def connect_mcp_server(
        self,
        server_url: str,
        server_id: str = "",
        use_stdio: bool = False,
        stdio_args: List[str] = None,
    ) -> None:
        """Connect to an MCP server and add its tools."""
        if use_stdio:
            await self.mcp_clients.connect_stdio(
                server_url, stdio_args or [], server_id
            )
            self.connected_servers[server_id or server_url] = server_url
        else:
            await self.mcp_clients.connect_sse(server_url, server_id)
            self.connected_servers[server_id or server_url] = server_url

        # Update available tools with only the new tools from this server
        new_tools = [
            tool for tool in self.mcp_clients.tools if tool.server_id == server_id
        ]
        self.available_tools.add_tools(*new_tools)

    async def disconnect_mcp_server(self, server_id: str = "") -> None:
        """Disconnect from an MCP server and remove its tools."""
        await self.mcp_clients.disconnect(server_id)
        if server_id:
            self.connected_servers.pop(server_id, None)
        else:
            self.connected_servers.clear()

        # Rebuild available tools without the disconnected server's tools
        base_tools = [
            tool
            for tool in self.available_tools.tools
            if not isinstance(tool, MCPClientTool)
        ]
        self.available_tools = ToolCollection(*base_tools)
        self.available_tools.add_tools(*self.mcp_clients.tools)

    async def cleanup(self):
        """Clean up Manus agent resources."""
        if self.browser_context_helper:
            await self.browser_context_helper.cleanup_browser()
        # Disconnect from all MCP servers only if we were initialized
        if self._initialized:
            await self.disconnect_mcp_server()
            self._initialized = False

    async def run(self, request: Optional[str] = None) -> str:
        """Run the agent and track files."""
        # Clear file tracking for new task
        if request:
            previous_count = len(self.task_files)
            self.task_files = []
            logger.info(f"🔄 Starting new task, cleared {previous_count} previous files from tracking")

        result = await super().run(request)

        # Log tracked files after task completion
        if self.task_files:
            logger.info(f"📁 Task completed with {len(self.task_files)} tracked files: {[f.get('name') for f in self.task_files]}")

        return result

    async def think(self) -> bool:
        """Process current state and decide next actions with appropriate context."""
        if not self._initialized:
            await self.initialize_mcp_servers()
            self._initialized = True

        original_prompt = self.next_step_prompt
        recent_messages = self.memory.messages[-3:] if self.memory.messages else []
        browser_in_use = any(
            tc.function.name == BrowserUseTool().name
            for msg in recent_messages
            if msg.tool_calls
            for tc in msg.tool_calls
        )

        if browser_in_use:
            self.next_step_prompt = (
                await self.browser_context_helper.format_next_step_prompt()
            )

        result = await super().think()

        # Restore original prompt
        self.next_step_prompt = original_prompt

        return result

    async def execute_tool(self, command) -> str:
        """Execute a tool and track file operations."""
        from app.agent.toolcall import ToolCall
        from app.schema import ToolCall as ToolCallSchema

        result = await super().execute_tool(command)

        # Track file operations
        tool_name = command.function.name if hasattr(command, 'function') else None
        if tool_name:
            try:
                import json
                import re
                args = json.loads(command.function.arguments) if hasattr(command, 'function') and command.function.arguments else {}

                # Track files from str_replace_editor
                if tool_name == "str_replace_editor":
                    if "path" in args:
                        await self._track_file(args["path"], args.get("command", "modify"))

                # Track files from ppt_generator
                elif tool_name == "ppt_generator":
                    # 检查参数中的文件信息
                    if "file_name" in args:
                        file_name = args.get("file_name", "")
                        if file_name:
                            # 添加 .pptx 扩展名（如果没有）
                            if not file_name.endswith('.pptx'):
                                file_name += '.pptx'
                            await self._track_file(file_name, "create")
                    # 从结果中提取文件路径
                    if result and ("保存" in result or "saved" in result.lower() or ".pptx" in result):
                        # 尝试从结果中提取文件路径
                        path_match = re.search(r'([\w\-_/]+\.pptx)', result)
                        if path_match:
                            await self._track_file(path_match.group(1), "create")

                # Track files from ppt_auto_generator
                elif tool_name == "ppt_auto_generator":
                    # 从参数中获取文件名
                    if "file_name" in args:
                        file_name = args.get("file_name", "")
                        if file_name:
                            if not file_name.endswith('.pptx'):
                                file_name += '.pptx'
                            await self._track_file(file_name, "create")
                    elif "topic" in args:
                        # 如果没有 file_name，使用 topic 作为文件名
                        topic = args.get("topic", "")
                        if topic:
                            file_name = topic.replace(" ", "_").replace("/", "_")[:50] + ".pptx"
                            await self._track_file(file_name, "create")
                    # 从结果中提取文件路径（ppt_auto_generator 返回结果中包含文件路径）
                    if result and ("文件:" in result or "文件：" in result or ".pptx" in result):
                        path_match = re.search(r'文件[：:]\s*([\w\-_/]+\.pptx)', result)
                        if path_match:
                            await self._track_file(path_match.group(1), "create")
                        else:
                            # 尝试其他格式
                            path_match = re.search(r'([\w\-_/]+\.pptx)', result)
                            if path_match:
                                await self._track_file(path_match.group(1), "create")

                # Track files from python_execute (if it creates files)
                elif tool_name == "python_execute":
                    # Check if result mentions file creation
                    if result and ("created" in result.lower() or "saved" in result.lower() or "写入" in result):
                        # Try to extract file path from result
                        path_match = re.search(r'([/\w\-_\.]+\.(py|html|txt|md|json|xml|csv|xlsx|pptx))', result)
                        if path_match:
                            await self._track_file(path_match.group(1), "create")

            except Exception as e:
                logger.debug(f"Error tracking file: {e}")

        return result

    async def _track_file(self, file_path: str, operation: str = "create"):
        """Track a file operation."""
        try:
            from pathlib import Path
            import os

            # Resolve file path relative to workspace
            workspace_path = config.workspace_root
            full_path = workspace_path / file_path if not Path(file_path).is_absolute() else Path(file_path)

            # Check if file exists
            if full_path.exists() and full_path.is_file():
                # Get file info
                stat = full_path.stat()
                file_size = stat.st_size
                modified_time = datetime.fromtimestamp(stat.st_mtime)

                # Determine file type
                suffix = full_path.suffix.lower()
                file_type = self._get_file_type(suffix, full_path.name)

                # Check if file already tracked
                existing = next((f for f in self.task_files if f.get("path") == str(file_path)), None)
                if existing:
                    # Update existing entry
                    existing["size"] = self._format_file_size(file_size)
                    existing["modified"] = modified_time.strftime("%m/%d")
                    existing["operation"] = operation
                else:
                    # Add new file entry
                    self.task_files.append({
                        "name": full_path.name,
                        "path": str(file_path),
                        "size": self._format_file_size(file_size),
                        "type": file_type,
                        "modified": modified_time.strftime("%m/%d"),
                        "operation": operation,
                        "full_path": str(full_path)
                    })
                    logger.info(f"📁 Tracked file: {file_path} ({file_type})")
        except Exception as e:
            logger.debug(f"Error tracking file {file_path}: {e}")

    def _get_file_type(self, suffix: str, filename: str) -> str:
        """Determine file type category."""
        # Document types
        doc_extensions = {'.doc', '.docx', '.pdf', '.txt', '.md', '.rtf', '.odt'}
        # Image types
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.webp', '.ico'}
        # Code types
        code_extensions = {'.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.html', '.css', '.json', '.xml', '.yaml', '.yml', '.sh', '.bat', '.ps1'}
        # Link types (URLs)
        if filename.startswith('http://') or filename.startswith('https://'):
            return 'link'

        if suffix in doc_extensions or 'ppt' in suffix or 'xls' in suffix:
            return 'document'
        elif suffix in image_extensions:
            return 'image'
        elif suffix in code_extensions:
            return 'code'
        else:
            return 'document'  # Default to document

    def _format_file_size(self, size_bytes: int) -> str:
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} TB"

    async def get_task_files(self) -> List[Dict]:
        """Get list of files tracked for the current task."""
        # 只返回在任务执行过程中通过工具操作跟踪的文件
        # 不扫描整个 workspace，避免包含之前任务的文件
        return self.task_files
