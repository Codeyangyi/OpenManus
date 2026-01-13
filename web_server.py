"""Web server for OpenManus with frontend interface."""
import warnings

# 1. 屏蔽paramiko的加密算法弃用警告（若还有）
from cryptography.utils import CryptographyDeprecationWarning
warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)

# 2. 精准屏蔽pydantic的underscore_attrs_are_private警告（模糊匹配关键词）
warnings.filterwarnings(
    "ignore",
    category=UserWarning,
    message=r".*underscore_attrs_are_private.*has been removed.*"  # 正则模糊匹配
)
import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app.agent.manus import Manus
from app.config import config
from app.logger import logger
from app.project_manager import project_manager, Project, ProjectTask, ProjectFile
from app.multimodal_processor import multimodal_processor


# 存储活跃的agent会话
active_sessions: Dict[str, Manus] = {}

# 存储任务列表（可以持久化到文件）
tasks_storage: List[Dict] = []
tasks_file = Path(__file__).parent / "tasks.json"


def load_tasks():
    """从文件加载任务列表"""
    global tasks_storage
    try:
        if tasks_file.exists():
            with open(tasks_file, 'r', encoding='utf-8') as f:
                tasks_storage = json.load(f)
            logger.info(f"加载了 {len(tasks_storage)} 个任务")
    except Exception as e:
        logger.error(f"加载任务列表失败: {e}")
        tasks_storage = []


def save_tasks():
    """保存任务列表到文件"""
    global tasks_storage
    try:
        with open(tasks_file, 'w', encoding='utf-8') as f:
            json.dump(tasks_storage, f, ensure_ascii=False, indent=2)
        logger.debug(f"保存了 {len(tasks_storage)} 个任务")
    except Exception as e:
        logger.error(f"保存任务列表失败: {e}")


def add_task(title: str, task_type: str = "general", session_id: str = None, files: List[Dict] = None):
    """添加新任务到列表"""
    global tasks_storage
    task = {
        "id": str(uuid.uuid4()),
        "title": title,
        "type": task_type,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "session_id": session_id,
        "files": files or []
    }
    tasks_storage.insert(0, task)  # 新任务添加到最前面
    # 限制任务数量，只保留最近100个
    if len(tasks_storage) > 100:
        tasks_storage = tasks_storage[:100]
    save_tasks()
    return task


# 启动时加载任务
load_tasks()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    yield
    # 关闭时执行
    logger.info("正在清理所有会话...")
    for session_id, agent in list(active_sessions.items()):
        try:
            await agent.cleanup()
        except Exception as e:
            logger.error(f"清理会话 {session_id} 时出错: {str(e)}")
    active_sessions.clear()


app = FastAPI(title="OpenManus Web Interface", version="1.0.0", lifespan=lifespan)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件服务
web_dir = Path(__file__).parent / "web"
if web_dir.exists():
    app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")


class ChatRequest(BaseModel):
    """聊天请求模型"""
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    """聊天响应模型"""
    session_id: str
    response: str
    status: str
    step: Optional[int] = None
    max_steps: Optional[int] = None


@app.get("/.well-known/appspecific/com.chrome.devtools.json")
async def chrome_devtools():
    """处理 Chrome DevTools 的请求，避免 404 错误"""
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def read_root():
    """返回前端页面"""
    html_file = web_dir / "index.html"
    if html_file.exists():
        return FileResponse(str(html_file))
    return HTMLResponse(
        """
        <html>
            <head><title>OpenManus</title></head>
            <body>
                <h1>OpenManus Web Interface</h1>
                <p>前端文件未找到，请确保web/index.html存在</p>
            </body>
        </html>
        """
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """处理聊天请求"""
    try:
        # 获取或创建会话
        session_id = request.session_id or str(uuid.uuid4())

        if session_id not in active_sessions:
            agent = await Manus.create()
            active_sessions[session_id] = agent
            logger.info(f"创建新会话: {session_id}")
        else:
            agent = active_sessions[session_id]

        # 运行agent
        logger.info(f"处理消息 (会话 {session_id}): {request.message}")
        result = await agent.run(request.message)

        return ChatResponse(
            session_id=session_id,
            response=result or "任务已完成",
            status="success",
            step=agent.current_step,
            max_steps=agent.max_steps,
        )
    except Exception as e:
        logger.error(f"处理聊天请求时出错: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理请求时出错: {str(e)}")


@app.post("/api/session/new")
async def create_session():
    """创建新会话"""
    session_id = str(uuid.uuid4())
    agent = await Manus.create()
    active_sessions[session_id] = agent
    logger.info(f"创建新会话: {session_id}")
    return {"session_id": session_id}


@app.delete("/api/session/{session_id}")
async def delete_session(session_id: str):
    """删除会话"""
    if session_id in active_sessions:
        agent = active_sessions[session_id]
        await agent.cleanup()
        del active_sessions[session_id]
        logger.info(f"删除会话: {session_id}")
        return {"status": "success", "message": "会话已删除"}
    return {"status": "error", "message": "会话不存在"}


@app.get("/api/tasks")
async def get_tasks():
    """获取任务列表"""
    return {
        "tasks": tasks_storage
    }


@app.post("/api/tasks")
async def create_task(task_data: dict):
    """创建新任务"""
    title = task_data.get("title", "未命名任务")
    task_type = task_data.get("type", "general")
    session_id = task_data.get("session_id")
    files = task_data.get("files", [])

    task = add_task(title, task_type, session_id, files)
    return {"task": task, "status": "success"}


@app.get("/api/session/{session_id}/files")
async def get_session_files(session_id: str):
    """获取会话/任务中的文件列表"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="会话不存在")

    agent = active_sessions[session_id]
    if hasattr(agent, 'get_task_files'):
        files = await agent.get_task_files()
        return {"files": files}
    else:
        return {"files": []}


@app.post("/api/session/{session_id}/files/upload")
async def upload_file(session_id: str):
    """上传文件到会话"""
    from fastapi import UploadFile, File, Form

    try:
        # 获取或创建会话
        if session_id not in active_sessions:
            agent = await Manus.create()
            active_sessions[session_id] = agent

        # 这里需要从请求中获取文件
        # 由于 FastAPI 的文件上传需要特殊处理，我们需要修改函数签名
        return {"status": "success", "message": "文件上传功能需要实现"}
    except Exception as e:
        logger.error(f"上传文件失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"上传文件失败: {str(e)}")


@app.post("/api/files/upload")
async def upload_file_endpoint(file: UploadFile = File(...)):
    """上传文件到服务器并处理多模态内容"""
    try:
        from pathlib import Path
        from app.config import config
        import os

        # 创建上传目录
        upload_dir = config.workspace_root / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)

        # 保存文件
        file_path = upload_dir / file.filename
        content = await file.read()

        with open(file_path, "wb") as f:
            f.write(content)

        # 获取文件大小
        file_size = os.path.getsize(file_path)

        # 检测并处理多模态内容
        media_type = multimodal_processor.detect_media_type(file_path)
        processed_data = None

        try:
            if media_type == 'image':
                processed_data = multimodal_processor.process_image(file_path)
            elif media_type == 'video':
                processed_data = multimodal_processor.process_video(file_path)
            elif media_type == 'audio':
                processed_data = multimodal_processor.process_audio(file_path)
        except Exception as e:
            logger.warning(f"处理多模态内容失败: {e}")

        # 返回文件信息
        file_info = {
            "name": file.filename,
            "path": str(file_path.relative_to(config.workspace_root)),
            "size": file_size,
            "type": file.content_type or "application/octet-stream",
            "media_type": media_type
        }

        if processed_data:
            file_info["processed"] = {
                "type": processed_data.get("type"),
                "mime_type": processed_data.get("mime_type"),
                "note": processed_data.get("note")
            }
            # 如果是图像，包含base64数据（可选，如果前端需要）
            if processed_data.get("type") == "image" and processed_data.get("base64"):
                file_info["processed"]["base64"] = processed_data["base64"]

        return {
            "status": "success",
            "file": file_info
        }
    except Exception as e:
        logger.error(f"上传文件失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"上传文件失败: {str(e)}")


@app.get("/api/session/{session_id}/files/download")
async def download_session_file(session_id: str, file_path: str):
    """下载会话/任务中的文件"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="会话不存在")

    try:
        from pathlib import Path
        from app.config import config

        # 构建文件完整路径
        workspace_path = config.workspace_root
        if Path(file_path).is_absolute():
            full_path = Path(file_path)
        else:
            full_path = workspace_path / file_path

        # 安全检查：确保文件在workspace目录内
        try:
            full_path = full_path.resolve()
            workspace_path = workspace_path.resolve()
            if not str(full_path).startswith(str(workspace_path)):
                raise HTTPException(status_code=403, detail="文件路径不安全")
        except Exception:
            raise HTTPException(status_code=403, detail="无效的文件路径")

        # 检查文件是否存在
        if not full_path.exists() or not full_path.is_file():
            raise HTTPException(status_code=404, detail="文件不存在")

        # 返回文件
        return FileResponse(
            path=str(full_path),
            filename=full_path.name,
            media_type='application/octet-stream'
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"下载文件失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"下载文件失败: {str(e)}")


# ==================== 项目管理 API ====================

@app.get("/api/projects")
async def get_projects():
    """获取所有项目列表"""
    projects = project_manager.list_projects()
    return {
        "projects": [project.dict() for project in projects]
    }


@app.post("/api/projects")
async def create_project(project_data: dict):
    """创建新项目"""
    name = project_data.get("name", "未命名项目")
    description = project_data.get("description")
    tags = project_data.get("tags", [])

    project = project_manager.create_project(name, description, tags)
    return {"project": project.dict(), "status": "success"}


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    """获取项目详情"""
    project = project_manager.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    return {"project": project.dict()}


@app.put("/api/projects/{project_id}")
async def update_project(project_id: str, project_data: dict):
    """更新项目"""
    success = project_manager.update_project(project_id, **project_data)
    if not success:
        raise HTTPException(status_code=404, detail="项目不存在")
    project = project_manager.get_project(project_id)
    return {"project": project.dict(), "status": "success"}


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    """删除项目"""
    success = project_manager.delete_project(project_id)
    if not success:
        raise HTTPException(status_code=404, detail="项目不存在")
    return {"status": "success", "message": "项目已删除"}


@app.post("/api/projects/{project_id}/tasks")
async def add_task_to_project(project_id: str, task_data: dict):
    """添加任务到项目"""
    task = ProjectTask(**task_data)
    success = project_manager.add_task_to_project(project_id, task)
    if not success:
        raise HTTPException(status_code=404, detail="项目不存在")
    return {"task": task.dict(), "status": "success"}


@app.get("/api/projects/{project_id}/tasks")
async def get_project_tasks(project_id: str):
    """获取项目的所有任务"""
    tasks = project_manager.get_project_tasks(project_id)
    return {"tasks": [task.dict() for task in tasks]}


@app.post("/api/projects/{project_id}/templates")
async def create_workflow_template(project_id: str, template_data: dict):
    """创建工作流模板"""
    template_name = template_data.get("name", "未命名模板")
    description = template_data.get("description")

    template = project_manager.create_workflow_template(project_id, template_name, description)
    return {"template": template, "status": "success"}


@app.get("/api/templates")
async def list_workflow_templates():
    """列出所有工作流模板"""
    templates = project_manager.list_workflow_templates()
    return {"templates": templates}


@app.get("/api/templates/{template_id}")
async def get_workflow_template(template_id: str):
    """获取工作流模板"""
    template = project_manager.load_workflow_template(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    return {"template": template}


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """WebSocket端点，支持实时通信"""
    await websocket.accept()

    try:
        # 获取或创建会话
        if session_id not in active_sessions:
            agent = await Manus.create()
            active_sessions[session_id] = agent
            await websocket.send_json({
                "type": "info",
                "message": f"已连接到会话: {session_id}",
            })
        else:
            agent = active_sessions[session_id]
            await websocket.send_json({
                "type": "info",
                "message": f"已重新连接到会话: {session_id}",
            })

        # 监听消息
        while True:
            try:
                data = await websocket.receive_text()
            except WebSocketDisconnect:
                logger.info(f"WebSocket客户端断开连接: {session_id}")
                break
            except Exception as e:
                logger.error(f"接收WebSocket消息时出错: {str(e)}")
                break

            try:
                message_data = json.loads(data)
                user_message = message_data.get("message", "")
                files = message_data.get("files", [])

                if not user_message and not files:
                    continue

                # 处理多模态文件
                multimodal_content = []
                if files:
                    for file_info in files:
                        file_path = config.workspace_root / file_info.get("path", "")
                        if file_path.exists():
                            try:
                                processed = multimodal_processor.process_file(file_path)
                                llm_content = multimodal_processor.prepare_for_llm(processed)
                                multimodal_content.extend(llm_content)
                            except Exception as e:
                                logger.warning(f"处理多模态文件失败: {e}")
                                # 如果处理失败，至少添加文件路径信息
                                multimodal_content.append({
                                    'type': 'text',
                                    'text': f"[文件: {file_info.get('name', '未知')}]"
                                })

                # 发送开始处理消息（检查连接状态）
                try:
                    await websocket.send_json({
                        "type": "status",
                        "status": "processing",
                        "message": "正在处理您的请求...",
                    })
                except Exception as e:
                    logger.warning(f"发送状态消息失败，连接可能已关闭: {e}")
                    break

                # 设置回调以发送实时更新
                from app.agent.callback import WebSocketCallback
                agent.callback = WebSocketCallback(websocket)

                # 如果有多模态内容，需要特殊处理
                if multimodal_content:
                    # 构建包含多模态内容的消息
                    # 这里需要修改 agent.run 方法以支持多模态，或者使用特殊的方式
                    # 暂时将多模态内容添加到消息中
                    if user_message:
                        user_message = user_message + "\n\n[包含多模态附件]"
                    else:
                        user_message = "请处理以下多模态内容"

                # 运行agent并实时发送更新
                result = await agent.run(user_message)

                # 获取任务文件列表
                task_files = []
                if hasattr(agent, 'get_task_files'):
                    try:
                        task_files = await agent.get_task_files()
                    except Exception as e:
                        logger.debug(f"获取任务文件列表时出错: {e}")

                # 保存任务到列表
                try:
                    # 从用户消息中提取任务标题（取前50个字符）
                    task_title = user_message[:50] if len(user_message) > 50 else user_message
                    # 判断任务类型
                    task_type = "general"
                    if "ppt" in user_message.lower() or "幻灯片" in user_message or "演示" in user_message:
                        task_type = "presentation"
                    elif "网站" in user_message or "web" in user_message.lower():
                        task_type = "website"
                    elif "应用" in user_message or "app" in user_message.lower():
                        task_type = "app"
                    elif "设计" in user_message or "design" in user_message.lower():
                        task_type = "design"

                    add_task(task_title, task_type, session_id, task_files)
                    logger.info(f"任务已保存: {task_title}")
                except Exception as e:
                    logger.error(f"保存任务失败: {e}")

                # 发送最终结果（检查连接状态）
                try:
                    # 始终发送 taskComplete 对象，即使文件列表为空
                    await websocket.send_json({
                        "type": "complete",
                        "response": result or "任务已完成",
                        "step": agent.current_step,
                        "max_steps": agent.max_steps,
                        "taskComplete": {
                            "files": task_files if task_files else []
                        },
                    })
                except Exception as e:
                    logger.warning(f"发送完成消息失败，连接可能已关闭: {e}")
                    break

            except json.JSONDecodeError:
                try:
                    await websocket.send_json({
                        "type": "error",
                        "message": "无效的JSON格式",
                    })
                except Exception:
                    logger.warning("发送错误消息失败，连接可能已关闭")
                    break
            except Exception as e:
                logger.error(f"WebSocket处理错误: {str(e)}", exc_info=True)
                try:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"处理请求时出错: {str(e)}",
                    })
                except Exception:
                    logger.warning("发送错误消息失败，连接可能已关闭")
                    break

    except WebSocketDisconnect:
        logger.info(f"WebSocket断开连接: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket错误: {str(e)}", exc_info=True)




if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008)

