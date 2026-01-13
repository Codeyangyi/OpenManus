"""项目管理模块 - 类似 Manus Projects 功能"""
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

from pydantic import BaseModel, Field
from app.config import config
from app.logger import logger


class ProjectFile(BaseModel):
    """项目文件模型"""
    name: str
    path: str
    type: str
    size: str
    modified: str
    operation: str = "create"


class ProjectTask(BaseModel):
    """项目任务模型"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: Optional[str] = None
    type: str = "general"
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    completed_at: Optional[str] = None
    files: List[ProjectFile] = Field(default_factory=list)
    session_id: Optional[str] = None
    status: str = "pending"  # pending, in_progress, completed, failed


class Project(BaseModel):
    """项目模型"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    tasks: List[ProjectTask] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    workspace_path: Optional[str] = None

    def add_task(self, task: ProjectTask) -> None:
        """添加任务到项目"""
        self.tasks.append(task)
        self.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def get_task(self, task_id: str) -> Optional[ProjectTask]:
        """获取任务"""
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None

    def update_task(self, task_id: str, **kwargs) -> bool:
        """更新任务"""
        task = self.get_task(task_id)
        if task:
            for key, value in kwargs.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            self.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            return True
        return False


class ProjectManager:
    """项目管理器"""

    def __init__(self, projects_dir: Optional[Path] = None):
        self.projects_dir = projects_dir or (config.workspace_root / "projects")
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.projects: Dict[str, Project] = {}
        self._load_projects()

    def _load_projects(self) -> None:
        """加载所有项目"""
        try:
            projects_file = self.projects_dir / "projects.json"
            if projects_file.exists():
                with open(projects_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for project_id, project_data in data.get("projects", {}).items():
                        self.projects[project_id] = Project(**project_data)
            logger.info(f"加载了 {len(self.projects)} 个项目")
        except Exception as e:
            logger.error(f"加载项目失败: {e}")
            self.projects = {}

    def _save_projects(self) -> None:
        """保存所有项目"""
        try:
            projects_file = self.projects_dir / "projects.json"
            data = {
                "projects": {
                    project_id: project.dict()
                    for project_id, project in self.projects.items()
                }
            }
            with open(projects_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"保存了 {len(self.projects)} 个项目")
        except Exception as e:
            logger.error(f"保存项目失败: {e}")

    def create_project(self, name: str, description: Optional[str] = None, tags: Optional[List[str]] = None) -> Project:
        """创建新项目"""
        project = Project(
            name=name,
            description=description,
            tags=tags or []
        )
        self.projects[project.id] = project
        self._save_projects()
        logger.info(f"创建项目: {name} ({project.id})")
        return project

    def get_project(self, project_id: str) -> Optional[Project]:
        """获取项目"""
        return self.projects.get(project_id)

    def list_projects(self) -> List[Project]:
        """列出所有项目"""
        return list(self.projects.values())

    def update_project(self, project_id: str, **kwargs) -> bool:
        """更新项目"""
        project = self.projects.get(project_id)
        if project:
            for key, value in kwargs.items():
                if hasattr(project, key):
                    setattr(project, key, value)
            project.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._save_projects()
            return True
        return False

    def delete_project(self, project_id: str) -> bool:
        """删除项目"""
        if project_id in self.projects:
            del self.projects[project_id]
            self._save_projects()
            logger.info(f"删除项目: {project_id}")
            return True
        return False

    def add_task_to_project(self, project_id: str, task: ProjectTask) -> bool:
        """添加任务到项目"""
        project = self.projects.get(project_id)
        if project:
            project.add_task(task)
            self._save_projects()
            return True
        return False

    def get_project_tasks(self, project_id: str) -> List[ProjectTask]:
        """获取项目的所有任务"""
        project = self.projects.get(project_id)
        if project:
            return project.tasks
        return []

    def create_workflow_template(self, project_id: str, template_name: str, description: Optional[str] = None) -> Dict[str, Any]:
        """创建工作流模板（可重用）"""
        project = self.projects.get(project_id)
        if not project:
            raise ValueError(f"项目不存在: {project_id}")

        template = {
            "id": str(uuid.uuid4()),
            "name": template_name,
            "description": description,
            "project_id": project_id,
            "tasks": [task.dict() for task in project.tasks],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        # 保存模板
        templates_file = self.projects_dir / "templates.json"
        templates = {}
        if templates_file.exists():
            with open(templates_file, 'r', encoding='utf-8') as f:
                templates = json.load(f)

        templates[template["id"]] = template

        with open(templates_file, 'w', encoding='utf-8') as f:
            json.dump(templates, f, ensure_ascii=False, indent=2)

        logger.info(f"创建工作流模板: {template_name} ({template['id']})")
        return template

    def load_workflow_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """加载工作流模板"""
        templates_file = self.projects_dir / "templates.json"
        if not templates_file.exists():
            return None

        try:
            with open(templates_file, 'r', encoding='utf-8') as f:
                templates = json.load(f)
                return templates.get(template_id)
        except Exception as e:
            logger.error(f"加载工作流模板失败: {e}")
            return None

    def list_workflow_templates(self) -> List[Dict[str, Any]]:
        """列出所有工作流模板"""
        templates_file = self.projects_dir / "templates.json"
        if not templates_file.exists():
            return []

        try:
            with open(templates_file, 'r', encoding='utf-8') as f:
                templates = json.load(f)
                return list(templates.values())
        except Exception as e:
            logger.error(f"列出工作流模板失败: {e}")
            return []


# 全局项目管理器实例
project_manager = ProjectManager()

