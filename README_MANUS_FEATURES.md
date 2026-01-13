# OpenManus - Manus 风格功能说明

本文档说明 OpenManus 中实现的类似 Manus 产品的功能特性。

## 🎯 已实现的功能

### 1. 项目管理功能 (Projects)

类似 Manus Projects，现在支持：

- ✅ **项目创建和管理**
  - 创建新项目
  - 查看项目列表
  - 更新项目信息
  - 删除项目

- ✅ **任务管理**
  - 将任务关联到项目
  - 跟踪任务状态和文件
  - 任务历史记录

- ✅ **工作流模板**
  - 保存成功的工作流为模板
  - 重用工作流模板
  - 模板管理

**API 端点：**
- `GET /api/projects` - 获取所有项目
- `POST /api/projects` - 创建新项目
- `GET /api/projects/{project_id}` - 获取项目详情
- `PUT /api/projects/{project_id}` - 更新项目
- `DELETE /api/projects/{project_id}` - 删除项目
- `POST /api/projects/{project_id}/tasks` - 添加任务到项目
- `GET /api/projects/{project_id}/tasks` - 获取项目任务
- `POST /api/projects/{project_id}/templates` - 创建工作流模板
- `GET /api/templates` - 列出所有模板

### 2. 多模态支持

支持处理多种媒体类型：

- ✅ **图像处理**
  - 自动检测图像格式
  - Base64 编码
  - 大小限制检查
  - 支持格式：JPG, PNG, GIF, WEBP, BMP

- ✅ **视频处理**
  - 视频文件上传
  - 元数据提取
  - 大小限制检查
  - 支持格式：MP4, AVI, MOV, MKV, WEBM

- ✅ **音频处理**
  - 音频文件上传
  - 元数据提取
  - 大小限制检查
  - 支持格式：MP3, WAV, OGG, M4A, FLAC

**使用方式：**
通过 Web UI 上传文件，系统会自动检测文件类型并处理。

### 3. 改进的 Web UI

- ✅ **项目侧边栏**
  - 项目列表显示
  - 快速创建项目
  - 项目切换

- ✅ **导航菜单**
  - 新建任务
  - 项目管理
  - 模板库
  - 搜索功能

- ✅ **文件管理**
  - 文件上传预览
  - 文件类型识别
  - 文件下载
  - 文件列表对话框

### 4. 一体化工作流

- ✅ **任务跟踪**
  - 自动跟踪任务执行过程
  - 记录创建/修改的文件
  - 任务状态管理

- ✅ **实时更新**
  - WebSocket 实时通信
  - 步骤进度显示
  - 工具调用可视化

## 🚀 使用指南

### 创建项目

1. 点击侧边栏的 "+" 按钮创建新项目
2. 输入项目名称和描述
3. 项目会自动保存

### 使用工作流模板

1. 完成一个任务后，可以将其保存为模板
2. 在"模板"菜单中查看所有模板
3. 选择模板快速创建类似任务

### 上传多模态文件

1. 点击输入框旁的 "+" 按钮
2. 选择"从本地文件添加"
3. 选择图像、视频或音频文件
4. 文件会自动处理并添加到消息中

## 📝 技术实现

### 项目管理

- **存储位置**: `workspace/projects/projects.json`
- **模板存储**: `workspace/projects/templates.json`
- **数据格式**: JSON

### 多模态处理

- **处理器**: `app/multimodal_processor.py`
- **支持格式**: 自动检测
- **大小限制**:
  - 图像: 10MB
  - 视频: 100MB
  - 音频: 50MB

## 🔮 未来计划

- [ ] 视频关键帧提取
- [ ] 音频转文本（语音识别）
- [ ] 实时预览功能
- [ ] 文件版本控制
- [ ] 协作功能
- [ ] 更多工作流模板

## 📚 相关文档

- [主 README](README.md)
- [中文 README](README_zh.md)
- [API 文档](docs/api.md)

