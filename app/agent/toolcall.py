import asyncio
import json
from typing import Any, List, Optional, Union

from pydantic import Field

from app.agent.react import ReActAgent
from app.exceptions import TokenLimitExceeded
from app.logger import logger
from app.prompt.toolcall import NEXT_STEP_PROMPT, SYSTEM_PROMPT
from app.schema import TOOL_CHOICE_TYPE, AgentState, Message, ToolCall, ToolChoice
from app.tool import CreateChatCompletion, Terminate, ToolCollection
from app.agent.callback import AgentCallback


TOOL_CALL_REQUIRED = "Tool calls required but none provided"


class ToolCallAgent(ReActAgent):
    """Base agent class for handling tool/function calls with enhanced abstraction"""

    name: str = "toolcall"
    description: str = "an agent that can execute tool calls."

    system_prompt: str = SYSTEM_PROMPT
    next_step_prompt: str = NEXT_STEP_PROMPT

    available_tools: ToolCollection = ToolCollection(
        CreateChatCompletion(), Terminate()
    )
    tool_choices: TOOL_CHOICE_TYPE = ToolChoice.AUTO  # type: ignore
    special_tool_names: List[str] = Field(default_factory=lambda: [Terminate().name])

    tool_calls: List[ToolCall] = Field(default_factory=list)
    _current_base64_image: Optional[str] = None

    max_steps: int = 30
    max_observe: Optional[Union[int, bool]] = None

    async def think(self) -> bool:
        """Process current state and decide next actions using tools"""
        if self.next_step_prompt:
            user_msg = Message.user_message(self.next_step_prompt)
            self.messages += [user_msg]

        try:
            # Get response with tool options
            response = await self.llm.ask_tool(
                messages=self.messages,
                system_msgs=(
                    [Message.system_message(self.system_prompt)]
                    if self.system_prompt
                    else None
                ),
                tools=self.available_tools.to_params(),
                tool_choice=self.tool_choices,
            )
        except ValueError:
            raise
        except Exception as e:
            # Check if this is a RetryError containing TokenLimitExceeded
            if hasattr(e, "__cause__") and isinstance(e.__cause__, TokenLimitExceeded):
                token_limit_error = e.__cause__
                logger.error(
                    f"🚨 Token limit error (from RetryError): {token_limit_error}"
                )
                self.memory.add_message(
                    Message.assistant_message(
                        f"Maximum token limit reached, cannot continue execution: {str(token_limit_error)}"
                    )
                )
                self.state = AgentState.FINISHED
                return False
            raise

        self.tool_calls = tool_calls = (
            response.tool_calls if response and response.tool_calls else []
        )
        content = response.content if response and response.content else ""

        # Log response info
        logger.info(f"✨ {self.name}'s thoughts: {content}")
        logger.info(
            f"🛠️ {self.name} selected {len(tool_calls) if tool_calls else 0} tools to use"
        )

        # Notify callback of thinking
        if self.callback and content:
            await self.callback.on_think(thoughts=content)

        if tool_calls:
            logger.info(
                f"🧰 Tools being prepared: {[call.function.name for call in tool_calls]}"
            )
            logger.info(f"🔧 Tool arguments: {tool_calls[0].function.arguments}")

        try:
            if response is None:
                raise RuntimeError("No response received from the LLM")

            # Handle different tool_choices modes
            if self.tool_choices == ToolChoice.NONE:
                if tool_calls:
                    logger.warning(
                        f"🤔 Hmm, {self.name} tried to use tools when they weren't available!"
                    )
                if content:
                    self.memory.add_message(Message.assistant_message(content))
                    return True
                return False

            # Create and add assistant message
            assistant_msg = (
                Message.from_tool_calls(content=content, tool_calls=self.tool_calls)
                if self.tool_calls
                else Message.assistant_message(content)
            )
            self.memory.add_message(assistant_msg)

            if self.tool_choices == ToolChoice.REQUIRED and not self.tool_calls:
                return True  # Will be handled in act()

            # For 'auto' mode, continue with content if no commands but content exists
            if self.tool_choices == ToolChoice.AUTO and not self.tool_calls:
                return bool(content)

            return bool(self.tool_calls)
        except Exception as e:
            logger.error(f"🚨 Oops! The {self.name}'s thinking process hit a snag: {e}")
            self.memory.add_message(
                Message.assistant_message(
                    f"Error encountered while processing: {str(e)}"
                )
            )
            return False

    async def act(self) -> str:
        """Execute tool calls and handle their results"""
        if not self.tool_calls:
            if self.tool_choices == ToolChoice.REQUIRED:
                raise ValueError(TOOL_CALL_REQUIRED)

            # Return last message content if no tool calls
            return self.messages[-1].content or "No content or commands to execute"

        results = []
        for command in self.tool_calls:
            # Reset base64_image for each tool call
            self._current_base64_image = None

            # Notify callback of tool call
            if self.callback:
                try:
                    args = json.loads(command.function.arguments) if command.function.arguments else {}
                except:
                    args = {"raw": command.function.arguments[:100]}
                await self.callback.on_tool_call(
                    tool_name=command.function.name,
                    arguments=args
                )

            result = await self.execute_tool(command)

            if self.max_observe:
                result = result[: self.max_observe]

            logger.info(
                f"🎯 Tool '{command.function.name}' completed its mission! Result: {result}"
            )

            # Notify callback of tool result
            # 对于 PPT 相关工具，使用过滤后的结果
            display_result = result
            if command.function.name in ["ppt_auto_generator", "ppt_generator", "str_replace_editor"]:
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
                    display_result = '\n'.join(cleaned_lines).strip()

            if self.callback:
                await self.callback.on_tool_result(
                    tool_name=command.function.name,
                    result=display_result[:500] if len(display_result) > 500 else display_result
                )

            # Add tool response to memory
            tool_msg = Message.tool_message(
                content=result,
                tool_call_id=command.id,
                name=command.function.name,
                base64_image=self._current_base64_image,
            )
            self.memory.add_message(tool_msg)
            results.append(result)

        return "\n\n".join(results)

    async def execute_tool(self, command: ToolCall) -> str:
        """Execute a single tool call with robust error handling"""
        if not command or not command.function or not command.function.name:
            return "Error: Invalid command format"

        name = command.function.name
        if name not in self.available_tools.tool_map:
            return f"Error: Unknown tool '{name}'"

        try:
            # Parse arguments with improved error handling
            arguments_str = command.function.arguments or "{}"
            try:
                args = json.loads(arguments_str)
            except json.JSONDecodeError as e:
                # Try to fix common JSON issues with code containing newlines
                logger.warning(f"JSON parse error, attempting to fix: {e}")
                import re

                # If it's for python_execute and contains code, try to extract it
                if name == "python_execute" and "code" in arguments_str.lower():
                    # Try multiple patterns to extract code
                    patterns = [
                        r'"code"\s*:\s*"((?:[^"\\]|\\.)*)"',  # Standard JSON string
                        r'"code"\s*:\s*"""([^"]*(?:\\.[^"]*)*)"""',  # Triple quotes
                        r'"code"\s*:\s*"([^"]*)"',  # Simple string (may fail with newlines)
                    ]

                    code_content = None
                    for pattern in patterns:
                        match = re.search(pattern, arguments_str, re.DOTALL)
                        if match:
                            code_content = match.group(1)
                            # Unescape common escape sequences
                            code_content = code_content.replace('\\n', '\n').replace('\\r', '\r').replace('\\t', '\t')
                            break

                    if code_content:
                        args = {"code": code_content}
                        logger.info(f"✅ Extracted code from malformed JSON ({len(code_content)} chars)")
                    else:
                        # Last resort: try to extract everything after "code": as raw text
                        code_match = re.search(r'"code"\s*:\s*(.+)', arguments_str, re.DOTALL)
                        if code_match:
                            raw_code = code_match.group(1).strip()
                            # Remove surrounding quotes if present
                            if raw_code.startswith('"') and raw_code.endswith('"'):
                                raw_code = raw_code[1:-1]
                            # Unescape
                            raw_code = raw_code.replace('\\n', '\n').replace('\\r', '\r').replace('\\t', '\t')
                            args = {"code": raw_code}
                            logger.info(f"✅ Extracted code using fallback method ({len(raw_code)} chars)")
                        else:
                            raise ValueError(f"Could not extract code from arguments: {arguments_str[:200]}")
                else:
                    # For other tools, try basic JSON fixes
                    try:
                        # Try fixing common issues
                        fixed = arguments_str.replace('\n', '\\n').replace('\r', '\\r')
                        args = json.loads(fixed)
                    except:
                        raise ValueError(f"Could not parse JSON arguments: {arguments_str[:200]}")

            # Execute the tool
            logger.info(f"🔧 Activating tool: '{name}'...")
            result = await self.available_tools.execute(name=name, tool_input=args)

            # Handle special tools
            await self._handle_special_tool(name=name, result=result)

            # Check if result is a ToolResult with base64_image
            if hasattr(result, "base64_image") and result.base64_image:
                # Store the base64_image for later use in tool_message
                self._current_base64_image = result.base64_image

            # Format result for display (standard case)
            result_str = str(result) if result else ""

            # 对于某些工具，过滤掉中间步骤的输出，只显示最终结果
            # 这些工具会在内部完成多个步骤，用户不需要看到中间过程
            if name in ["ppt_auto_generator", "ppt_generator"]:
                # 提取最终结果，过滤掉中间步骤信息
                lines = result_str.split('\n')
                filtered_lines = []

                # 查找最终结果部分（通常包含"完成"、"文件"等关键词）
                final_result_start = -1
                for i, line in enumerate(lines):
                    # 查找最终结果开始的标识
                    if any(keyword in line for keyword in [
                        "PPT自动生成完成", "PPT生成完成", "完成！", "已保存",
                        "文件:", "文件：", "PPT已保存", "saved to"
                    ]):
                        final_result_start = i
                        break

                # 如果找到最终结果，只保留从那里开始的内容
                if final_result_start >= 0:
                    filtered_lines = lines[final_result_start:]
                else:
                    # 如果没有找到明确的最终结果标识，保留最后几行（通常是最终结果）
                    filtered_lines = lines[-10:] if len(lines) > 10 else lines

                # 清理空行和中间步骤信息
                cleaned_lines = []
                for line in filtered_lines:
                    # 跳过明显的中间步骤信息
                    if any(skip in line for skip in [
                        "Step ", "步骤", "正在", "开始", "规划", "生成中",
                        "Observed output", "cmd `", "executed"
                    ]):
                        # 但如果这行也包含最终结果信息，保留它
                        if not any(final in line for final in [
                            "完成", "文件", "保存", "saved"
                        ]):
                            continue
                    cleaned_lines.append(line)

                # 如果清理后还有内容，使用清理后的内容
                if cleaned_lines:
                    result_str = '\n'.join(cleaned_lines).strip()
                else:
                    # 如果全部被清理掉了，使用原始的最后几行
                    result_str = '\n'.join(lines[-5:]).strip()

                # 对于这些工具，直接返回最终结果，不添加"Observed output"前缀
                # 这样可以让输出更简洁，只显示最终结果
                return result_str if result_str else f"Cmd `{name}` completed with no output"

            # 对于 str_replace_editor，当它在 PPT 生成过程中被调用时，也过滤掉步骤信息
            # 检查是否在 PPT 生成上下文中（通过检查最近的工具调用）
            if name == "str_replace_editor":
                # 移除 "Observed output" 和 "Step" 相关信息
                lines = result_str.split('\n')
                cleaned_lines = []
                for line in lines:
                    # 跳过包含步骤信息或 Observed output 的行
                    if any(skip in line for skip in [
                        "Step ", "Observed output", "cmd `", "executed"
                    ]):
                        # 但如果这行包含错误或重要信息，保留它
                        if not any(important in line for important in [
                            "Error", "错误", "完成", "成功", "saved", "保存"
                        ]):
                            continue
                    cleaned_lines.append(line)

                if cleaned_lines:
                    result_str = '\n'.join(cleaned_lines).strip()
                    # 如果清理后还有内容，直接返回，不添加 "Observed output" 前缀
                    if result_str and not result_str.startswith("Observed output"):
                        return result_str

            observation = (
                f"Observed output of cmd `{name}` executed:\n{result_str}"
                if result_str
                else f"Cmd `{name}` completed with no output"
            )

            return observation
        except json.JSONDecodeError:
            error_msg = f"Error parsing arguments for {name}: Invalid JSON format"
            logger.error(
                f"📝 Oops! The arguments for '{name}' don't make sense - invalid JSON, arguments:{command.function.arguments}"
            )
            return f"Error: {error_msg}"
        except Exception as e:
            error_msg = f"⚠️ Tool '{name}' encountered a problem: {str(e)}"
            logger.exception(error_msg)
            return f"Error: {error_msg}"

    async def _handle_special_tool(self, name: str, result: Any, **kwargs):
        """Handle special tool execution and state changes"""
        if not self._is_special_tool(name):
            return

        if self._should_finish_execution(name=name, result=result, **kwargs):
            # Set agent state to finished
            logger.info(f"🏁 Special tool '{name}' has completed the task!")
            self.state = AgentState.FINISHED

    @staticmethod
    def _should_finish_execution(**kwargs) -> bool:
        """Determine if tool execution should finish the agent"""
        return True

    def _is_special_tool(self, name: str) -> bool:
        """Check if tool name is in special tools list"""
        return name.lower() in [n.lower() for n in self.special_tool_names]

    async def cleanup(self):
        """Clean up resources used by the agent's tools."""
        logger.info(f"🧹 Cleaning up resources for agent '{self.name}'...")
        for tool_name, tool_instance in self.available_tools.tool_map.items():
            if hasattr(tool_instance, "cleanup") and asyncio.iscoroutinefunction(
                tool_instance.cleanup
            ):
                try:
                    logger.debug(f"🧼 Cleaning up tool: {tool_name}")
                    await tool_instance.cleanup()
                except Exception as e:
                    logger.error(
                        f"🚨 Error cleaning up tool '{tool_name}': {e}", exc_info=True
                    )
        logger.info(f"✨ Cleanup complete for agent '{self.name}'.")

    async def run(self, request: Optional[str] = None) -> str:
        """Run the agent with cleanup when done."""
        try:
            return await super().run(request)
        finally:
            await self.cleanup()
