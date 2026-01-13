// OpenManus Web Interface JavaScript

class OpenManusApp {
    constructor() {
        this.sessionId = null;
        this.isProcessing = false;
        this.ws = null;
        this.useWebSocket = true;
        this.currentProjectId = null;
        this.projects = [];

        this.initializeElements();
        this.attachEventListeners();
        this.loadTasks();
        this.loadProjects();
        this.createNewSession();
    }

    initializeElements() {
        this.chatMessages = document.getElementById('chatMessages');
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.newTaskBtn = document.getElementById('newTaskBtn');
        this.projectsBtn = document.getElementById('projectsBtn');
        this.templatesBtn = document.getElementById('templatesBtn');
        this.newProjectBtn = document.getElementById('newProjectBtn');
        this.projectList = document.getElementById('projectList');
        this.taskList = document.getElementById('taskList');
        this.quickActionBtns = document.querySelectorAll('.quick-action-btn');

        // 附件相关元素
        this.attachBtn = document.getElementById('attachBtn');
        this.attachDropdown = document.getElementById('attachDropdown');
        this.attachFileItem = document.getElementById('attachFileItem');
        this.fileInput = document.getElementById('fileInput');
        this.filePreviewContainer = document.getElementById('filePreviewContainer');
        this.filePreviewList = document.getElementById('filePreviewList');

        // 存储已上传的文件列表
        this.uploadedFiles = [];

        // 确保下拉菜单初始状态是隐藏的
        if (this.attachDropdown) {
            this.attachDropdown.classList.remove('show');
            this.attachDropdown.style.display = 'none';
        }

        // 文件对话框相关元素
        const fileDialogClose = document.getElementById('fileDialogClose');
        if (fileDialogClose) {
            fileDialogClose.addEventListener('click', () => this.closeFileDialog());
        }

        // 下载全部按钮
        const downloadAllBtn = document.getElementById('downloadAllBtn');
        if (downloadAllBtn) {
            downloadAllBtn.addEventListener('click', () => this.downloadAllFiles());
        }

        // 点击遮罩层关闭对话框
        const fileDialogOverlay = document.getElementById('fileDialogOverlay');
        if (fileDialogOverlay) {
            fileDialogOverlay.addEventListener('click', (e) => {
                if (e.target === fileDialogOverlay) {
                    this.closeFileDialog();
                }
            });
        }

        // 检查关键元素是否存在
        if (!this.sendBtn) {
            console.error('找不到发送按钮元素 #sendBtn');
        } else {
            console.log('发送按钮元素找到:', this.sendBtn);
            // 确保按钮可点击
            this.sendBtn.style.pointerEvents = 'auto';
            this.sendBtn.style.cursor = 'pointer';
            this.sendBtn.style.zIndex = '1000';
        }

        if (!this.messageInput) {
            console.error('找不到消息输入框元素 #messageInput');
        } else {
            console.log('消息输入框元素找到:', this.messageInput);
        }

        if (!this.newTaskBtn) {
            console.error('找不到新建任务按钮元素 #newTaskBtn');
        } else {
            console.log('新建任务按钮元素找到:', this.newTaskBtn);
            this.newTaskBtn.style.pointerEvents = 'auto';
            this.newTaskBtn.style.cursor = 'pointer';
        }

        if (this.quickActionBtns.length === 0) {
            console.warn('找不到快捷操作按钮');
        } else {
            console.log('找到', this.quickActionBtns.length, '个快捷操作按钮');
            // 确保所有快捷按钮可点击
            this.quickActionBtns.forEach((btn, index) => {
                btn.style.pointerEvents = 'auto';
                btn.style.cursor = 'pointer';
                btn.style.zIndex = '1000';
                console.log(`快捷按钮 ${index + 1} 样式已设置`);
            });
        }
    }

    attachEventListeners() {
        console.log('开始绑定事件监听器...');

        // 发送按钮 - 使用多种方式确保事件绑定
        if (this.sendBtn) {
            console.log('绑定发送按钮事件');

            // 移除所有现有的事件监听器（通过克隆节点）
            const newSendBtn = this.sendBtn.cloneNode(true);
            this.sendBtn.parentNode.replaceChild(newSendBtn, this.sendBtn);
            this.sendBtn = newSendBtn;

            // 方法1: 使用 onclick 属性（最可靠）
            this.sendBtn.onclick = (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('发送按钮被点击 (onclick)');
                this.sendMessage();
                return false;
            };

            // 方法2: 使用 addEventListener
            this.sendBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('发送按钮被点击 (addEventListener)');
                this.sendMessage();
            }, true);

            // 方法3: 使用 mousedown 作为备用
            this.sendBtn.addEventListener('mousedown', (e) => {
                console.log('发送按钮 mousedown 事件');
                e.preventDefault();
            });

            // 方法4: 使用 touchstart（移动端）
            this.sendBtn.addEventListener('touchstart', (e) => {
                e.preventDefault();
                console.log('发送按钮 touchstart 事件');
                this.sendMessage();
            });

            console.log('发送按钮事件绑定完成');
        } else {
            console.error('无法绑定发送按钮事件：按钮元素不存在');
        }

        // 回车发送
        if (this.messageInput) {
            console.log('绑定输入框事件');
            this.messageInput.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    console.log('按 Enter 键发送');
                    this.sendMessage();
                }
            });
        }

        // 新建任务
        if (this.newTaskBtn) {
            console.log('绑定新建任务按钮事件');

            // 使用 onclick 属性
            this.newTaskBtn.onclick = (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('新建任务按钮被点击 (onclick)');
                this.clearChat();
                if (this.messageInput) {
                    this.messageInput.focus();
                }
                return false;
            };

            // 使用 addEventListener
            this.newTaskBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('新建任务按钮被点击 (addEventListener)');
                this.clearChat();
                if (this.messageInput) {
                    this.messageInput.focus();
                }
            }, true);
        }

        // 新建项目按钮
        if (this.newProjectBtn) {
            this.newProjectBtn.addEventListener('click', () => {
                this.showNewProjectDialog();
            });
        }

        // 项目按钮
        if (this.projectsBtn) {
            this.projectsBtn.addEventListener('click', () => {
                this.showProjectsView();
            });
        }

        // 模板按钮
        if (this.templatesBtn) {
            this.templatesBtn.addEventListener('click', () => {
                this.showTemplatesView();
            });
        }

        // 快捷操作按钮
        console.log('绑定快捷操作按钮事件，共', this.quickActionBtns.length, '个');
        this.quickActionBtns.forEach((btn, index) => {
            const action = btn.dataset.action;
            console.log(`绑定快捷按钮 ${index + 1}: ${action}`);

            // 使用 onclick 属性
            btn.onclick = (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('快捷操作按钮被点击 (onclick):', action);
                this.handleQuickAction(action);
                return false;
            };

            // 使用 addEventListener
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('快捷操作按钮被点击 (addEventListener):', action);
                this.handleQuickAction(action);
            }, true);

            // 添加鼠标事件作为调试
            btn.addEventListener('mousedown', (e) => {
                console.log('快捷按钮 mousedown:', action);
            });
        });

        // 附件按钮事件
        this.setupAttachButton();

        console.log('所有事件监听器已绑定完成');
    }

    setupAttachButton() {
        if (!this.attachBtn || !this.attachDropdown) {
            console.warn('附件按钮或下拉菜单元素未找到');
            console.log('attachBtn:', this.attachBtn);
            console.log('attachDropdown:', this.attachDropdown);
            return;
        }

        console.log('开始绑定附件按钮事件');

        // 点击 + 号按钮显示/隐藏下拉菜单 - 使用多种方式确保事件绑定
        // 方法1: 使用 onclick 属性（最可靠）
        this.attachBtn.onclick = (e) => {
            e.preventDefault();
            e.stopPropagation();
            console.log('附件按钮被点击 (onclick)');
            this.toggleAttachDropdown();
            return false;
        };

        // 方法2: 使用 addEventListener
        this.attachBtn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            console.log('附件按钮被点击 (addEventListener)');
            this.toggleAttachDropdown();
        }, true);

        // 方法3: 使用 mousedown 作为备用
        this.attachBtn.addEventListener('mousedown', (e) => {
            console.log('附件按钮 mousedown 事件');
        });

        // 点击"从本地文件添加"选项
        if (this.attachFileItem) {
            this.attachFileItem.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('从本地文件添加被点击');
                this.hideAttachDropdown();
                this.triggerFileInput();
            });
        }

        // 点击"更多"选项（暂时不做处理，可以后续扩展）
        const attachMoreItem = document.getElementById('attachMoreItem');
        if (attachMoreItem) {
            attachMoreItem.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('更多选项被点击');
                // 可以在这里添加更多功能的处理
            });
        }

        // 文件输入变化事件
        if (this.fileInput) {
            this.fileInput.addEventListener('change', (e) => {
                this.handleFileSelect(e.target.files);
            });
        }

        // 点击页面其他地方关闭下拉菜单
        document.addEventListener('click', (e) => {
            if (this.attachDropdown && this.attachBtn) {
                const isClickInside = this.attachBtn.contains(e.target) ||
                                     this.attachDropdown.contains(e.target);
                if (!isClickInside && this.attachDropdown.classList.contains('show')) {
                    this.hideAttachDropdown();
                }
            }
        });
    }

    toggleAttachDropdown() {
        if (this.attachDropdown) {
            const isShowing = this.attachDropdown.classList.contains('show') ||
                             this.attachDropdown.style.display === 'block';
            console.log('切换下拉菜单，当前状态:', isShowing);
            if (isShowing) {
                this.hideAttachDropdown();
            } else {
                this.showAttachDropdown();
            }
        } else {
            console.error('attachDropdown 元素不存在');
        }
    }

    showAttachDropdown() {
        if (this.attachDropdown) {
            console.log('显示下拉菜单');
            this.attachDropdown.classList.add('show');
            // 移除内联样式，让 CSS 类控制显示
            this.attachDropdown.style.display = '';
        } else {
            console.error('attachDropdown 元素不存在，无法显示');
        }
    }

    hideAttachDropdown() {
        if (this.attachDropdown) {
            console.log('隐藏下拉菜单');
            this.attachDropdown.classList.remove('show');
            // 设置内联样式确保隐藏
            this.attachDropdown.style.display = 'none';
        }
    }

    triggerFileInput() {
        if (this.fileInput) {
            this.fileInput.click();
        }
    }

    async handleFileSelect(files) {
        if (!files || files.length === 0) {
            return;
        }

        console.log('选择了', files.length, '个文件');

        // 上传文件到服务器
        for (const file of files) {
            try {
                const fileInfo = await this.uploadFile(file);
                if (fileInfo) {
                    this.uploadedFiles.push(fileInfo);
                    this.addFilePreview(fileInfo);
                }
            } catch (error) {
                console.error('上传文件失败:', error);
                this.addSystemMessage(`上传文件失败: ${file.name}`, 'error');
            }
        }

        // 隐藏下拉菜单
        this.hideAttachDropdown();
    }

    async uploadFile(file) {
        try {
            const formData = new FormData();
            formData.append('file', file);

            const response = await fetch('/api/files/upload', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`上传失败: ${response.statusText}`);
            }

            const data = await response.json();
            console.log('文件上传成功:', data);
            return data.file;
        } catch (error) {
            console.error('上传文件时出错:', error);
            throw error;
        }
    }

    addFilePreview(fileInfo) {
        if (!this.filePreviewContainer || !this.filePreviewList) {
            return;
        }

        // 显示文件预览容器
        this.filePreviewContainer.style.display = 'block';

        // 创建文件预览项
        const fileItem = document.createElement('div');
        fileItem.className = 'file-preview-item';
        fileItem.dataset.fileName = fileInfo.name;

        // 获取文件图标和类型标签
        const fileIcon = this.getFileIcon(fileInfo.name, fileInfo.type);
        const fileTypeLabel = this.getFileTypeLabel(fileInfo.name, fileInfo.type);
        const fileSize = this.formatFileSize(fileInfo.size);

        fileItem.innerHTML = `
            <span class="file-preview-icon">${fileIcon}</span>
                <div class="file-preview-info">
                <div class="file-preview-name">${this.escapeHtml(fileInfo.name)}</div>
                <div class="file-preview-size">${fileTypeLabel}: ${fileSize}</div>
            </div>
            <button class="file-preview-remove">×</button>
        `;

        // 绑定删除按钮事件
        const removeBtn = fileItem.querySelector('.file-preview-remove');
        if (removeBtn) {
            removeBtn.addEventListener('click', () => {
                this.removeFilePreview(fileInfo.name);
            });
        }

        this.filePreviewList.appendChild(fileItem);
    }

    removeFilePreview(fileName) {
        // 从列表中移除文件
        this.uploadedFiles = this.uploadedFiles.filter(f => f.name !== fileName);

        // 从 DOM 中移除预览项 - 查找所有项并匹配文件名
        const fileItems = this.filePreviewList.querySelectorAll('.file-preview-item');
        fileItems.forEach(item => {
            if (item.dataset.fileName === fileName) {
                item.remove();
            }
        });

        // 如果没有文件了，隐藏预览容器
        if (this.uploadedFiles.length === 0) {
            this.filePreviewContainer.style.display = 'none';
        }
    }

    getFileIcon(fileName, fileType) {
        const ext = fileName.split('.').pop()?.toLowerCase() || '';

        // 根据文件扩展名返回字母图标（Manus 风格）
        if (['doc', 'docx'].includes(ext)) {
            return 'W';
        } else if (['xls', 'xlsx'].includes(ext)) {
            return 'X';
        } else if (['ppt', 'pptx'].includes(ext)) {
            return 'P';
        } else if (['pdf'].includes(ext)) {
            return 'P';
        } else if (['jpg', 'jpeg', 'png', 'gif', 'webp'].includes(ext)) {
            return 'I';
        } else if (['txt', 'md'].includes(ext)) {
            return 'T';
        }

        return 'F';
    }

    getFileTypeLabel(fileName, fileType) {
        const ext = fileName.split('.').pop()?.toLowerCase() || '';

        // 根据文件扩展名返回文件类型标签
        if (['doc', 'docx'].includes(ext)) {
            return '文档';
        } else if (['xls', 'xlsx'].includes(ext)) {
            return '表格';
        } else if (['ppt', 'pptx'].includes(ext)) {
            return '演示';
        } else if (['pdf'].includes(ext)) {
            return 'PDF';
        } else if (['jpg', 'jpeg', 'png', 'gif', 'webp'].includes(ext)) {
            return '图片';
        } else if (['txt', 'md'].includes(ext)) {
            return '文本';
        }

        return '文件';
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        const size = Math.round(bytes / Math.pow(k, i) * 100) / 100;
        // 格式化为两位小数，但如果是整数则不显示小数
        const formattedSize = size % 1 === 0 ? size.toString() : size.toFixed(2);
        return formattedSize + ' ' + sizes[i];
    }

    async createNewSession() {
        try {
            const response = await fetch('/api/session/new', {
                method: 'POST',
            });
            const data = await response.json();
            this.sessionId = data.session_id;

            if (this.useWebSocket) {
                this.connectWebSocket();
            }
        } catch (error) {
            console.error('创建会话失败:', error);
        }
    }

    connectWebSocket() {
        if (!this.sessionId) return;

        if (this.ws) {
            this.ws.close();
        }

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/${this.sessionId}`;

        this.ws = new WebSocket(wsUrl);

        this.ws.onopen = () => {
            console.log('WebSocket连接已建立');
        };

        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleWebSocketMessage(data);
        };

        this.ws.onerror = (error) => {
            console.error('WebSocket错误:', error);
            this.useWebSocket = false;
        };

        this.ws.onclose = () => {
            console.log('WebSocket连接已关闭');
        };
    }

    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'status':
                this.showChat();
                this.addSystemMessage(data.message);
                break;
            case 'step_start':
                this.showChat();
                this.addStepMessage(data.step, data.max_steps, data.description);
                break;
            case 'step_progress':
                this.updateStepProgress(data.step, data.status, data.message, data.details);
                break;
            case 'step_complete':
                this.completeStep(data.step, data.result);
                break;
            case 'think':
                // 思考内容可以作为当前步骤的描述更新
                this.updateStepDescriptionFromThoughts(data.thoughts);
                this.addThinkingMessage(data.thoughts);
                break;
            case 'tool_call':
                // 工具调用作为当前步骤的子步骤显示
                this.addToolCallMessage(data.tool_name, data.arguments);
                break;
            case 'tool_result':
                // 工具结果更新对应的子步骤
                this.addToolResultMessage(data.tool_name, data.result);
                break;
            case 'update':
                this.addAssistantMessage(data.message, false);
                break;
            case 'complete':
                this.addAssistantMessage(data.response, true);
                // 如果响应中包含任务完成数据，显示完成样式
                if (data.taskComplete) {
                    this.addTaskCompleteSection(data.taskComplete);
                }
                // 任务完成后刷新任务列表
                this.loadTasks();
                this.setProcessing(false);
                break;
            case 'error':
                this.addSystemMessage(data.message, 'error');
                this.setProcessing(false);
                break;
            case 'info':
                this.addSystemMessage(data.message);
                break;
        }
    }

    addStepMessage(step, maxSteps, description) {
        const stepId = `step-${step}`;
        let stepDiv = document.getElementById(stepId);
        if (!stepDiv) {
            stepDiv = document.createElement('div');
            stepDiv.id = stepId;
            stepDiv.className = 'step-message';
            stepDiv.dataset.expanded = 'true'; // 默认展开
            stepDiv.innerHTML = `
                <div class="step-header" onclick="window.app.toggleStep(${step})">
                    <div class="step-header-left">
                        <div class="step-checkbox">
                            <span class="step-checkbox-icon">○</span>
                        </div>
                        <span class="step-title">${this.escapeHtml(description || `步骤 ${step}`)}</span>
                    </div>
                    <div class="step-header-right">
                        <span class="step-status thinking">进行中</span>
                        <span class="step-toggle">▼</span>
                    </div>
                </div>
                <div class="step-content expanded">
                    <div class="step-description">${this.escapeHtml(description || '')}</div>
                    <div class="step-details"></div>
                </div>
            `;
            this.chatMessages.appendChild(stepDiv);
        }
        this.scrollToBottom();
    }

    updateStepProgress(step, status, message, details) {
        const stepId = `step-${step}`;
        const stepDiv = document.getElementById(stepId);
        if (stepDiv) {
            const statusEl = stepDiv.querySelector('.step-status');
            const detailsEl = stepDiv.querySelector('.step-details');

            if (statusEl) {
                statusEl.textContent = this.getStatusText(status);
                statusEl.className = `step-status ${status}`;
            }

            if (detailsEl && message) {
                // 检查是否已存在相同的子步骤
                const existingItems = detailsEl.querySelectorAll('.step-detail-item');
                let found = false;
                existingItems.forEach(item => {
                    if (item.textContent.trim() === message.trim()) {
                        found = true;
                    }
                });

                if (!found) {
                    const detailItem = document.createElement('div');
                    detailItem.className = 'step-detail-item';

                    // 根据消息类型添加图标
                    let icon = '→';
                    if (message.includes('搜索') || message.includes('search')) {
                        icon = '🔍';
                    } else if (message.includes('浏览') || message.includes('browse')) {
                        icon = '🌐';
                    } else if (message.includes('创建') || message.includes('create') || message.includes('生成')) {
                        icon = '📄';
                    } else if (message.includes('执行') || message.includes('execute')) {
                        icon = '⚙️';
                    } else if (message.includes('保存') || message.includes('save')) {
                        icon = '💾';
                    }

                    detailItem.innerHTML = `
                        <span class="step-detail-icon">${icon}</span>
                        <span class="step-detail-text">${this.escapeHtml(message)}</span>
                    `;
                    detailsEl.appendChild(detailItem);
                }
            }
        }
        this.scrollToBottom();
    }

    completeStep(step, result) {
        const stepId = `step-${step}`;
        const stepDiv = document.getElementById(stepId);
        if (stepDiv) {
            const statusEl = stepDiv.querySelector('.step-status');
            const checkboxIcon = stepDiv.querySelector('.step-checkbox-icon');

            if (statusEl) {
                statusEl.textContent = '已完成';
                statusEl.className = 'step-status completed';
            }

            // 更新复选框为已完成状态
            if (checkboxIcon) {
                checkboxIcon.textContent = '✓';
                checkboxIcon.className = 'step-checkbox-icon completed';
            }
        }
        this.scrollToBottom();
    }

    // 切换步骤展开/折叠
    toggleStep(step) {
        const stepId = `step-${step}`;
        const stepDiv = document.getElementById(stepId);
        if (stepDiv) {
            const content = stepDiv.querySelector('.step-content');
            const toggle = stepDiv.querySelector('.step-toggle');
            const isExpanded = stepDiv.dataset.expanded === 'true';

            if (content && toggle) {
                if (isExpanded) {
                    content.classList.remove('expanded');
                    toggle.textContent = '▶';
                    stepDiv.dataset.expanded = 'false';
                } else {
                    content.classList.add('expanded');
                    toggle.textContent = '▼';
                    stepDiv.dataset.expanded = 'true';
                }
            }
        }
    }

    addThinkingMessage(thoughts) {
        // 思考消息不再单独显示，而是作为步骤描述的一部分
        // 如果需要，可以在这里添加其他处理
    }

    // 从思考内容更新步骤描述
    updateStepDescriptionFromThoughts(thoughts) {
        const currentStep = this.getCurrentStep();
        if (currentStep && thoughts) {
            const stepTitle = currentStep.querySelector('.step-title');
            const stepDesc = currentStep.querySelector('.step-description');

            if (stepTitle) {
                // 尝试从思考内容中提取步骤描述
                // 查找包含动作的描述性句子
                const sentences = thoughts.split(/[。！？\n]/).filter(s => s.trim().length > 0);

                for (const sentence of sentences) {
                    // 查找包含动作词的句子
                    const actionWords = ['搜集', '收集', '搜索', '查找', '准备', '规划', '整理',
                                        '制作', '生成', '创建', '执行', '运行', '处理', '完成',
                                        '分析', '研究', '编写', '设计', '开发'];

                    const hasAction = actionWords.some(word => sentence.includes(word));
                    if (hasAction && sentence.length > 5 && sentence.length < 60) {
                        // 提取描述性句子作为步骤标题
                        const cleanSentence = sentence.trim().replace(/^[，,、]/, '');
                        if (cleanSentence.length > 3) {
                            stepTitle.textContent = cleanSentence;
                            // 更新步骤描述区域
                            if (stepDesc) {
                                stepDesc.textContent = thoughts.substring(0, 300);
                            }
                            break;
                        }
                    }
                }
            }
        }
    }

    addToolCallMessage(toolName, toolArgs) {
        // 将工具调用作为当前步骤的子步骤显示
        const currentStep = this.getCurrentStep();
        if (currentStep) {
            const detailsEl = currentStep.querySelector('.step-details');
            if (detailsEl) {
                const detailItem = document.createElement('div');
                detailItem.className = 'step-detail-item';

                // 根据工具名称显示不同的图标和文本
                let icon = '⚙️';
                let displayText = '';

                if (toolName.includes('search') || toolName === 'web_search') {
                    icon = '🔍';
                    displayText = '正在搜索';
                    if (toolArgs && toolArgs.query) {
                        displayText += `: ${toolArgs.query}`;
                    }
                } else if (toolName.includes('browser') || toolName.includes('crawl')) {
                    icon = '🌐';
                    displayText = '正在浏览网页';
                    if (toolArgs && toolArgs.url) {
                        const url = Array.isArray(toolArgs.url) ? toolArgs.url[0] : toolArgs.url;
                        displayText += `: ${url.substring(0, 50)}${url.length > 50 ? '...' : ''}`;
                    }
                } else if (toolName.includes('file') || toolName.includes('editor') || toolName === 'str_replace_editor') {
                    icon = '📄';
                    if (toolArgs && toolArgs.command === 'create') {
                        displayText = '正在创建文件';
                    } else if (toolArgs && toolArgs.command === 'str_replace') {
                        displayText = '正在修改文件';
                    } else {
                        displayText = '正在操作文件';
                    }
                    if (toolArgs && toolArgs.path) {
                        displayText += `: ${toolArgs.path}`;
                    } else if (toolArgs && toolArgs.file_name) {
                        displayText += `: ${toolArgs.file_name}`;
                    }
                } else if (toolName.includes('ppt_auto_generator')) {
                    icon = '📊';
                    displayText = '正在生成PPT';
                    if (toolArgs && toolArgs.topic) {
                        displayText += `: ${toolArgs.topic}`;
                    }
                } else if (toolName.includes('ppt_generator')) {
                    icon = '📊';
                    displayText = '正在制作PPT';
                    if (toolArgs && toolArgs.file_name) {
                        displayText += `: ${toolArgs.file_name}`;
                    }
                } else if (toolName.includes('python') || toolName.includes('execute')) {
                    icon = '💻';
                    displayText = '正在执行代码';
                } else if (toolName.includes('crawl')) {
                    icon = '🕷️';
                    displayText = '正在爬取网页';
                    if (toolArgs && toolArgs.urls) {
                        const urls = Array.isArray(toolArgs.urls) ? toolArgs.urls : [toolArgs.urls];
                        displayText += ` (${urls.length}个URL)`;
                    }
                } else {
                    displayText = `正在使用工具: ${toolName}`;
                }

                detailItem.innerHTML = `
                    <span class="step-detail-icon">${icon}</span>
                    <span class="step-detail-text">${this.escapeHtml(displayText)}</span>
                `;
                detailsEl.appendChild(detailItem);
                this.scrollToBottom();
                return;
            }
        }

        // 如果没有当前步骤，使用原来的显示方式
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message tool-call';
        const argsStr = JSON.stringify(toolArgs, null, 2).substring(0, 200);
        messageDiv.innerHTML = `
            <div class="tool-header">
                <span class="tool-icon">🔧</span>
                <span class="tool-name">${this.escapeHtml(toolName)}</span>
            </div>
            <div class="tool-arguments">${this.escapeHtml(argsStr)}</div>
        `;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    // 获取当前正在执行的步骤
    getCurrentStep() {
        const steps = this.chatMessages.querySelectorAll('.step-message');
        for (let i = steps.length - 1; i >= 0; i--) {
            const step = steps[i];
            const status = step.querySelector('.step-status');
            if (status && !status.classList.contains('completed')) {
                return step;
            }
        }
        return null;
    }

    addToolResultMessage(toolName, result) {
        // 将工具结果作为当前步骤的子步骤显示
        const currentStep = this.getCurrentStep();
        if (currentStep) {
            const detailsEl = currentStep.querySelector('.step-details');
            if (detailsEl) {
                // 查找对应的工具调用项并更新
                const items = detailsEl.querySelectorAll('.step-detail-item');
                for (let i = items.length - 1; i >= 0; i--) {
                    const item = items[i];
                    if (item.textContent.includes('正在使用工具') || item.textContent.includes(toolName)) {
                        // 更新为完成状态
                        const icon = item.querySelector('.step-detail-icon');
                        if (icon) {
                            icon.textContent = '✓';
                            icon.style.color = '#52c41a';
                        }
                        // 可以添加结果摘要
                        if (result && result.length > 0) {
                            const resultText = result.substring(0, 100);
                            const resultSpan = document.createElement('span');
                            resultSpan.className = 'step-detail-result';
                            resultSpan.textContent = ` - ${resultText}${result.length > 100 ? '...' : ''}`;
                            item.appendChild(resultSpan);
                        }
                        this.scrollToBottom();
                        return;
                    }
                }
            }
        }

        // 如果没有找到对应的步骤，使用原来的显示方式
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message tool-result';

        // 处理长内容：默认折叠，提供展开/收起功能
        const MAX_PREVIEW_LENGTH = 300;
        const isLongContent = result && result.length > MAX_PREVIEW_LENGTH;
        const previewText = isLongContent ? result.substring(0, MAX_PREVIEW_LENGTH) + '...' : result;
        const fullText = result || '';

        // 检查是否是文件列表或目录列表（通常包含路径分隔符）
        const isFileList = result && (
            result.includes('F:\\') ||
            result.includes('C:\\') ||
            result.includes('/') ||
            result.includes('workspace') ||
            result.includes('文件列表') ||
            result.match(/^\s*[\d]+\s+[A-Z]:\\/m) ||
            result.match(/^\s*[\d]+\s+\//m)
        );

        let contentHtml = '';
        if (isFileList && isLongContent) {
            // 文件列表：只显示前几行，提供折叠功能
            const lines = result.split('\n').filter(line => line.trim());
            const previewLines = lines.slice(0, 5);
            const remainingLines = lines.slice(5);

            contentHtml = `
                <div class="tool-result-preview">
                    <pre class="tool-result-text">${this.escapeHtml(previewLines.join('\n'))}</pre>
                    ${remainingLines.length > 0 ? `
                        <div class="tool-result-expand" style="display: none;">
                            <pre class="tool-result-text">${this.escapeHtml(remainingLines.join('\n'))}</pre>
                        </div>
                        <button class="tool-result-toggle" onclick="this.previousElementSibling.style.display = this.previousElementSibling.style.display === 'none' ? 'block' : 'none'; this.textContent = this.previousElementSibling.style.display === 'none' ? '展开更多 (' + ${remainingLines.length} + ' 项)' : '收起'">
                            展开更多 (${remainingLines.length} 项)
                        </button>
                    ` : ''}
                </div>
            `;
        } else if (isLongContent) {
            // 其他长内容：提供折叠功能
            contentHtml = `
                <div class="tool-result-preview">
                    <div class="tool-result-text">${this.escapeHtml(previewText)}</div>
                    <div class="tool-result-expand" style="display: none;">
                        <div class="tool-result-text">${this.escapeHtml(fullText)}</div>
                    </div>
                    <button class="tool-result-toggle" onclick="const expandDiv = this.previousElementSibling; expandDiv.style.display = expandDiv.style.display === 'none' ? 'block' : 'none'; this.textContent = expandDiv.style.display === 'none' ? '展开查看完整内容' : '收起'">
                        展开查看完整内容
                    </button>
                </div>
            `;
        } else {
            // 短内容：直接显示
            contentHtml = `<div class="tool-result-text">${this.escapeHtml(fullText)}</div>`;
        }

        messageDiv.innerHTML = `
            <div class="tool-header">
                <span class="tool-icon">✅</span>
                <span class="tool-name">${this.escapeHtml(toolName)}</span>
            </div>
            <div class="tool-result-content">${contentHtml}</div>
        `;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    getStatusText(status) {
        const statusMap = {
            'thinking': '思考中',
            'executing': '执行中',
            'waiting': '等待中',
            'completed': '已完成'
        };
        return statusMap[status] || status;
    }

    async loadTasks() {
        try {
            const response = await fetch('/api/tasks');
            const data = await response.json();
            this.renderTasks(data.tasks);
        } catch (error) {
            console.error('加载任务失败:', error);
        }
    }

    renderTasks(tasks) {
        this.taskList.innerHTML = '';

        if (tasks.length === 0) {
            const emptyMsg = document.createElement('div');
            emptyMsg.className = 'task-empty';
            emptyMsg.textContent = '暂无任务';
            emptyMsg.style.cssText = 'padding: 20px; text-align: center; color: #999; font-size: 13px;';
            this.taskList.appendChild(emptyMsg);
            return;
        }

        tasks.forEach(task => {
            const taskItem = document.createElement('div');
            taskItem.className = 'task-item';

            // 根据任务类型选择图标
            let icon = '📝';
            if (task.type === 'presentation' || task.title.includes('PPT') || task.title.includes('ppt')) {
                icon = '📊';
            } else if (task.type === 'website' || task.title.includes('网站')) {
                icon = '🌐';
            } else if (task.type === 'app' || task.title.includes('应用')) {
                icon = '📱';
            } else if (task.type === 'design' || task.title.includes('设计')) {
                icon = '🎨';
            }

            // 格式化日期
            const date = this.formatTaskDate(task.created_at);

            taskItem.innerHTML = `
                <div class="task-item-content">
                    <span class="task-icon">${icon}</span>
                    <div class="task-info">
                        <span class="task-title">${this.escapeHtml(task.title)}</span>
                        <span class="task-date">${date}</span>
                    </div>
                </div>
            `;

            taskItem.addEventListener('click', () => {
                // 点击任务时，将任务标题填入输入框
                this.messageInput.value = task.title;
                this.messageInput.focus();
                // 可以在这里添加加载任务历史的功能
            });

            this.taskList.appendChild(taskItem);
        });
    }

    formatTaskDate(dateStr) {
        if (!dateStr) return '';

        try {
            const date = new Date(dateStr);
            const now = new Date();
            const diff = now - date;
            const days = Math.floor(diff / (1000 * 60 * 60 * 24));

            if (days === 0) {
                return '今天';
            } else if (days === 1) {
                return '昨天';
            } else if (days < 7) {
                return `${days}天前`;
            } else if (days < 30) {
                const weeks = Math.floor(days / 7);
                return `${weeks}周前`;
            } else {
                // 显示具体日期
                const month = date.getMonth() + 1;
                const day = date.getDate();
                return `${month}/${day}`;
            }
        } catch (e) {
            return dateStr;
        }
    }

    handleQuickAction(action) {
        const actions = {
            slides: '帮我制作一个PPT演示文稿',
            website: '帮我创建一个网站',
            app: '帮我开发一个应用程序',
            design: '帮我设计一个界面',
            more: '更多功能'
        };

        if (actions[action]) {
            this.messageInput.value = actions[action];
            this.sendMessage();
        }
    }

    async sendMessage() {
        try {
            console.log('=== sendMessage 被调用 ===');
            console.log('isProcessing:', this.isProcessing);
            console.log('messageInput:', this.messageInput);
            console.log('sessionId:', this.sessionId);

            if (!this.messageInput) {
                console.error('❌ messageInput 不存在');
                alert('输入框未找到，请刷新页面');
                return;
            }

            const message = this.messageInput.value.trim();
            console.log('消息内容:', message);

            // 如果没有消息且没有上传文件，不发送
            if (!message && (!this.uploadedFiles || this.uploadedFiles.length === 0)) {
                console.log('⚠️ 消息为空且没有文件，不发送');
                return;
            }

            if (this.isProcessing) {
                console.log('⚠️ 正在处理中，忽略新请求');
                return;
            }

            console.log('✅ 开始处理消息发送');
            this.showChat();

            // 如果有上传的文件，在消息中包含文件信息
            let messageWithFiles = message;
            if (this.uploadedFiles && this.uploadedFiles.length > 0) {
                const fileNames = this.uploadedFiles.map(f => f.name).join(', ');
                messageWithFiles = message ? `${message}\n\n附件: ${fileNames}` : `请处理以下文件: ${fileNames}`;
            }

            this.addUserMessage(messageWithFiles);
            this.messageInput.value = '';
            this.setProcessing(true);

            // 准备发送的数据
            const messageData = {
                message: messageWithFiles,
                files: this.uploadedFiles || []
            };

            if (this.useWebSocket && this.ws && this.ws.readyState === WebSocket.OPEN) {
                console.log('使用 WebSocket 发送消息');
                this.ws.send(JSON.stringify(messageData));
            } else {
                console.log('使用 HTTP 请求发送消息');
                try {
                    const response = await fetch('/api/chat', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            message: messageData.message,
                            session_id: this.sessionId,
                            files: messageData.files,
                        }),
                    });

                    console.log('收到响应，状态码:', response.status);
                    const data = await response.json();

                    if (response.ok) {
                        console.log('✅ 消息发送成功');
                        this.addAssistantMessage(data.response, true);

                        // 发送成功后清空文件列表
                        this.clearFilePreviews();
                    } else {
                        console.error('❌ 消息发送失败:', data);
                        this.addSystemMessage('请求失败: ' + (data.detail || '未知错误'), 'error');
                    }
                } catch (error) {
                    console.error('❌ 发送消息异常:', error);
                    this.addSystemMessage('发送消息失败，请检查网络连接', 'error');
                } finally {
                    this.setProcessing(false);
                }
            }
        } catch (error) {
            console.error('❌ sendMessage 函数执行出错:', error);
            this.setProcessing(false);
            alert('发送消息时出错: ' + error.message);
        }
    }

    clearFilePreviews() {
        // 清空文件列表
        this.uploadedFiles = [];

        // 清空预览区域
        if (this.filePreviewList) {
            this.filePreviewList.innerHTML = '';
        }

        // 隐藏预览容器
        if (this.filePreviewContainer) {
            this.filePreviewContainer.style.display = 'none';
        }
    }

    showChat() {
        this.chatMessages.classList.add('active');
    }

    clearChat() {
        this.chatMessages.innerHTML = '';
        this.chatMessages.classList.remove('active');
    }

    addUserMessage(message) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message user';
        messageDiv.innerHTML = `<div class="message-content">${this.escapeHtml(message)}</div>`;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    addAssistantMessage(message, isComplete = true) {
        const lastMessage = this.chatMessages.lastElementChild;
        if (lastMessage && lastMessage.classList.contains('message') &&
            lastMessage.classList.contains('assistant') &&
            !lastMessage.dataset.complete) {
            const contentDiv = lastMessage.querySelector('.message-content');
            if (contentDiv) {
                contentDiv.textContent = message;
            }
            if (isComplete) {
                lastMessage.dataset.complete = 'true';
            }
        } else {
            const messageDiv = document.createElement('div');
            messageDiv.className = 'message assistant';
            messageDiv.innerHTML = `<div class="message-content">${this.escapeHtml(message)}</div>`;
            if (isComplete) {
                messageDiv.dataset.complete = 'true';
            }
            this.chatMessages.appendChild(messageDiv);
        }
        this.scrollToBottom();
    }

    addSystemMessage(message, type = 'info') {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message system';
        messageDiv.innerHTML = `<div class="message-content">${this.escapeHtml(message)}</div>`;
        if (type === 'error') {
            messageDiv.style.color = '#ff4d4f';
        }
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    setProcessing(processing) {
        this.isProcessing = processing;
        this.sendBtn.disabled = processing;
        this.messageInput.disabled = processing;

        if (processing) {
            this.sendBtn.style.opacity = '0.6';
            this.messageInput.placeholder = '正在处理...';
        } else {
            this.sendBtn.style.opacity = '1';
            this.messageInput.placeholder = '分配一个任务或提问任何问题';
        }
    }

    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }

    // 添加任务完成样式
    addTaskCompleteSection(data) {
        const section = document.createElement('div');
        section.className = 'task-complete-section';

        let html = '<div class="task-complete-header">';
        html += '<span class="task-complete-icon">√</span>';
        html += '<span>任务已完成</span>';
        html += '</div>';

        // 如果有财务表格数据
        if (data.financialTable) {
            html += '<div class="financial-table">';
            html += '<table>';
            html += '<tbody>';
            data.financialTable.rows.forEach(row => {
                html += '<tr>';
                // 第一列：指标名称
                html += `<td class="metric-name">${this.escapeHtml(row[0])}</td>`;
                // 第二列：数值
                html += `<td class="metric-value">${this.escapeHtml(row[1])}</td>`;
                // 第三列：单位
                if (row[2]) {
                    html += `<td class="metric-unit">${this.escapeHtml(row[2])}</td>`;
                }
                // 第四列：备注
                if (row[3]) {
                    html += `<td class="metric-note">${this.escapeHtml(row[3])}</td>`;
                }
                html += '</tr>';
            });
            html += '</tbody></table>';
            html += '</div>';
        }

        // 如果有报表说明
        if (data.reportDescription) {
            html += '<div class="report-description">';
            html += '<div class="report-description-title">报表编制说明</div>';
            // 如果 reportDescription 是数组，转换为有序列表
            if (Array.isArray(data.reportDescription)) {
                html += '<div class="report-description-content"><ol>';
                data.reportDescription.forEach(item => {
                    html += `<li>${this.escapeHtml(item)}</li>`;
                });
                html += '</ol>';
                if (data.reportDescriptionNote) {
                    html += `<p>${this.escapeHtml(data.reportDescriptionNote)}</p>`;
                }
                html += '</div>';
            } else {
                html += `<div class="report-description-content">${this.escapeHtml(data.reportDescription)}</div>`;
            }
            html += '</div>';
        }

        // 文件附件部分 - 显示当前任务的文件
        html += '<div class="file-attachment-section">';
        if (data.files && data.files.length > 0) {
            data.files.forEach(file => {
                const fileType = file.type || this._detectFileType(file.name);
                const iconClass = this._getFileIconClass(fileType);
                const fileIcon = this._getFileIcon(fileType, file.name);
                const typeLabel = this._getFileTypeLabel(fileType);

                html += '<div class="file-item">';
                html += `<div class="file-icon ${iconClass}">`;
                html += fileIcon;
                html += '</div>';
                html += '<div class="file-info">';
                html += `<div class="file-name">${this.escapeHtml(file.name)}</div>`;
                html += `<div class="file-type-size">${typeLabel} - ${this.escapeHtml(file.size || '未知大小')}</div>`;
                html += '</div>';
                html += '</div>';
            });
        } else {
            // 如果没有文件，显示提示信息
            html += '<div style="color: #999; padding: 10px 0;">本次任务未创建文件</div>';
        }
        html += '<button class="view-files-btn" onclick="window.app.openFileDialog()">查看此任务中的所有文件</button>';
        html += '</div>';

        // 评分部分
        html += '<div class="rating-section">';
        html += '<span class="rating-text">这个结果怎么样?</span>';
        html += '<div class="rating-stars">';
        for (let i = 0; i < 5; i++) {
            html += '<span class="star-icon-empty" data-rating="' + (i + 1) + '">★</span>';
        }
        html += '</div>';
        html += '</div>';

        // 如果有推荐追问
        if (data.recommendedQuestions && data.recommendedQuestions.length > 0) {
            html += '<div class="recommended-questions">';
            html += '<div class="recommended-questions-title">推荐追问</div>';
            data.recommendedQuestions.forEach((question, index) => {
                html += '<div class="recommended-question-item" onclick="window.app.handleRecommendedQuestion(\'' +
                    this.escapeHtml(question).replace(/'/g, "\\'") + '\')">';
                html += '<div class="question-radio"></div>';
                html += `<div class="question-text">${this.escapeHtml(question)}</div>`;
                html += '<div class="question-arrow">→</div>';
                html += '</div>';
            });
            html += '</div>';
        }

        section.innerHTML = html;
        this.chatMessages.appendChild(section);
        this.scrollToBottom();
    }

    // 处理推荐追问点击
    handleRecommendedQuestion(question) {
        if (this.messageInput) {
            this.messageInput.value = question;
            this.sendMessage();
        }
    }

    // 处理评分点击
    handleRating(rating) {
        const stars = document.querySelectorAll('.star-icon-empty');
        stars.forEach((star, index) => {
            if (index < rating) {
                star.classList.add('active');
            } else {
                star.classList.remove('active');
            }
        });
        console.log('用户评分:', rating, '星');
        // 这里可以发送评分到服务器
    }

    // 打开文件对话框
    async openFileDialog(files = []) {
        const overlay = document.getElementById('fileDialogOverlay');
        const content = document.getElementById('fileDialogContent');

        if (!overlay || !content) return;

        // 如果没有传入文件，从后端获取
        if (files.length === 0 && this.sessionId) {
            try {
                const response = await fetch(`/api/session/${this.sessionId}/files`);
                if (response.ok) {
                    const data = await response.json();
                    files = data.files || [];
                } else {
                    console.warn('获取文件列表失败，使用空列表');
                    files = [];
                }
            } catch (error) {
                console.error('获取文件列表时出错:', error);
                files = [];
            }
        }

        // 存储原始文件列表用于过滤
        this.allFiles = files;

        // 渲染文件列表
        this.renderFileList(files);

        overlay.classList.add('active');

        // 绑定标签页切换
        this.setupFileDialogTabs();
    }

    // 渲染文件列表
    renderFileList(files) {
        const content = document.getElementById('fileDialogContent');
        if (!content) return;

        if (files.length === 0) {
            content.innerHTML = '<div style="text-align: center; padding: 40px; color: #999;">暂无文件</div>';
            return;
        }

        // 按日期分组
        const groupedFiles = {};
        files.forEach(file => {
            const date = file.modified || file.date || '更早';
            if (!groupedFiles[date]) {
                groupedFiles[date] = [];
            }
            groupedFiles[date].push(file);
        });

        // 渲染文件列表
        let html = '';
        Object.keys(groupedFiles).sort().reverse().forEach(date => {
            html += `<div class="file-group">`;
            html += `<div class="file-group-title">${this.escapeHtml(date)}</div>`;
            groupedFiles[date].forEach(file => {
                const fileType = file.type || this._detectFileType(file.name);
                html += '<div class="file-list-item">';
                html += `<div class="file-icon ${this._getFileIconClass(fileType)}">`;
                html += this._getFileIcon(fileType, file.name);
                html += '</div>';
                html += '<div class="file-info">';
                html += `<div class="file-name">${this.escapeHtml(file.name)}</div>`;
                html += `<div class="file-size">${this.escapeHtml(file.size || '未知大小')}</div>`;
                html += '</div>';
                html += '<div class="file-actions">';
                // 使用 file.path 或 file.full_path，如果都没有则使用 file.name
                const filePath = file.path || file.full_path || file.name;
                // 转义文件路径和文件名用于 HTML 属性（使用 HTML 实体编码）
                const escapedPath = filePath.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
                const escapedName = file.name.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
                html += `<button class="file-action-btn" title="更多选项" data-file-path="${escapedPath}" data-file-name="${escapedName}">⋯</button>`;
                html += '</div>';
                html += '</div>';
            });
            html += `</div>`;
        });

        content.innerHTML = html;

        // 绑定三点菜单点击事件
        this.setupFileActionMenus();
    }

    // 设置文件操作菜单
    setupFileActionMenus() {
        const actionBtns = document.querySelectorAll('.file-action-btn');
        console.log('找到', actionBtns.length, '个三点按钮');
        actionBtns.forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                e.preventDefault();
                const filePath = btn.getAttribute('data-file-path') || '';
                const fileName = btn.getAttribute('data-file-name') || '';
                console.log('点击三点按钮，文件路径:', filePath, '文件名:', fileName);
                if (filePath && fileName) {
                    this.showFileContextMenu(btn, filePath, fileName);
                } else {
                    console.error('文件路径或文件名为空');
                }
            });
        });
    }

    // 显示文件上下文菜单
    showFileContextMenu(button, filePath, fileName) {
        console.log('显示文件上下文菜单:', filePath, fileName);
        // 关闭已存在的菜单
        const existingMenu = document.querySelector('.file-context-menu');
        if (existingMenu) {
            existingMenu.remove();
        }

        // 创建菜单
        const menu = document.createElement('div');
        menu.className = 'file-context-menu';
        menu.innerHTML = `
            <div class="file-menu-item" data-action="preview">
                <span class="file-menu-icon">☀️</span>
                <span class="file-menu-text">预览</span>
            </div>
            <div class="file-menu-item" data-action="locate">
                <span class="file-menu-icon">🔄</span>
                <span class="file-menu-text">在聊天中定位</span>
            </div>
            <div class="file-menu-item" data-action="share">
                <span class="file-menu-icon">🔗</span>
                <span class="file-menu-text">分享</span>
            </div>
            <div class="file-menu-item" data-action="download">
                <span class="file-menu-icon">⬇️</span>
                <span class="file-menu-text">下载</span>
            </div>
            <div class="file-menu-divider"></div>
            <div class="file-menu-item" data-action="convert-google-slides">
                <span class="file-menu-icon" style="color: #F4B400;">📊</span>
                <span class="file-menu-text">转换为 Google Slides</span>
            </div>
            <div class="file-menu-item" data-action="save-google-drive">
                <span class="file-menu-icon" style="color: #4285F4;">☁️</span>
                <span class="file-menu-text">保存到 Google Drive</span>
            </div>
            <div class="file-menu-item" data-action="save-onedrive-personal">
                <span class="file-menu-icon" style="color: #0078D4;">☁️</span>
                <span class="file-menu-text">保存到 OneDrive (个人)</span>
            </div>
            <div class="file-menu-item" data-action="save-onedrive-work">
                <span class="file-menu-icon" style="color: #0078D4;">☁️</span>
                <span class="file-menu-text">保存到 OneDrive (工作/学校)</span>
            </div>
        `;

        // 存储文件信息
        menu.setAttribute('data-file-path', filePath);
        menu.setAttribute('data-file-name', fileName);

        // 绑定菜单项点击事件
        menu.querySelectorAll('.file-menu-item').forEach(item => {
            item.addEventListener('click', (e) => {
                e.stopPropagation();
                e.preventDefault();
                const action = item.getAttribute('data-action');
                console.log('点击菜单项:', action, filePath, fileName);
                this.handleFileMenuAction(action, filePath, fileName);
                menu.remove();
            });
        });

        // 添加到页面
        document.body.appendChild(menu);

        // 计算菜单位置
        const rect = button.getBoundingClientRect();
        const menuRect = menu.getBoundingClientRect();
        let top = rect.bottom + 4;
        let left = rect.left - menuRect.width + rect.width;

        // 确保菜单不超出视口
        if (top + menuRect.height > window.innerHeight) {
            top = rect.top - menuRect.height - 4;
        }
        if (left < 0) {
            left = rect.left;
        }
        if (left + menuRect.width > window.innerWidth) {
            left = window.innerWidth - menuRect.width - 8;
        }

        menu.style.top = `${top}px`;
        menu.style.left = `${left}px`;

        // 点击外部关闭菜单
        const closeMenu = (e) => {
            if (!menu.contains(e.target) && e.target !== button) {
                menu.remove();
                document.removeEventListener('click', closeMenu);
            }
        };
        setTimeout(() => {
            document.addEventListener('click', closeMenu);
        }, 0);
    }

    // 处理文件菜单操作
    handleFileMenuAction(action, filePath, fileName) {
        console.log('处理文件菜单操作:', action, filePath, fileName);
        switch (action) {
            case 'preview':
                this.previewFile(filePath, fileName);
                break;
            case 'locate':
                this.locateFileInChat(filePath, fileName);
                break;
            case 'share':
                this.shareFile(filePath, fileName);
                break;
            case 'download':
                console.log('执行下载操作:', filePath, fileName);
                this.downloadFile(filePath, fileName);
                break;
            case 'convert-google-slides':
                this.convertToGoogleSlides(filePath, fileName);
                break;
            case 'save-google-drive':
                this.saveToGoogleDrive(filePath, fileName);
                break;
            case 'save-onedrive-personal':
                this.saveToOneDrive(filePath, fileName, 'personal');
                break;
            case 'save-onedrive-work':
                this.saveToOneDrive(filePath, fileName, 'work');
                break;
        }
    }

    // 预览文件
    previewFile(filePath, fileName) {
        // TODO: 实现文件预览功能
        console.log('预览文件:', filePath, fileName);
        alert(`预览功能待实现: ${fileName}`);
    }

    // 在聊天中定位文件
    locateFileInChat(filePath, fileName) {
        // TODO: 实现定位功能
        console.log('定位文件:', filePath, fileName);
        alert(`定位功能待实现: ${fileName}`);
    }

    // 分享文件
    shareFile(filePath, fileName) {
        // TODO: 实现分享功能
        console.log('分享文件:', filePath, fileName);
        alert(`分享功能待实现: ${fileName}`);
    }

    // 转换为 Google Slides
    convertToGoogleSlides(filePath, fileName) {
        // TODO: 实现转换功能
        console.log('转换为 Google Slides:', filePath, fileName);
        alert(`转换为 Google Slides 功能待实现: ${fileName}`);
    }

    // 保存到 Google Drive
    saveToGoogleDrive(filePath, fileName) {
        // TODO: 实现保存功能
        console.log('保存到 Google Drive:', filePath, fileName);
        alert(`保存到 Google Drive 功能待实现: ${fileName}`);
    }

    // 保存到 OneDrive
    saveToOneDrive(filePath, fileName, type) {
        // TODO: 实现保存功能
        console.log(`保存到 OneDrive (${type}):`, filePath, fileName);
        alert(`保存到 OneDrive (${type}) 功能待实现: ${fileName}`);
    }

    // 检测文件类型
    _detectFileType(filename) {
        const ext = filename.split('.').pop()?.toLowerCase() || '';
        const docExts = ['doc', 'docx', 'pdf', 'txt', 'md', 'rtf', 'odt', 'ppt', 'pptx', 'xls', 'xlsx'];
        const imageExts = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'svg', 'webp', 'ico'];
        const codeExts = ['py', 'js', 'ts', 'java', 'cpp', 'c', 'h', 'html', 'css', 'json', 'xml', 'yaml', 'yml', 'sh', 'bat', 'ps1'];

        if (filename.startsWith('http://') || filename.startsWith('https://')) {
            return 'link';
        } else if (docExts.includes(ext)) {
            return 'document';
        } else if (imageExts.includes(ext)) {
            return 'image';
        } else if (codeExts.includes(ext)) {
            return 'code';
        }
        return 'document';
    }

    // 获取文件图标类
    _getFileIconClass(fileType) {
        const classMap = {
            'document': 'document',
            'image': 'image',
            'code': 'code',
            'link': 'link',
            'excel': 'excel'
        };
        return classMap[fileType] || 'document';
    }

    // 检测文件类型（用于任务完成显示）
    _detectFileTypeForDisplay(filename) {
        return this._detectFileType(filename);
    }

    // 获取文件图标
    _getFileIcon(fileType, filename) {
        if (fileType === 'document' || filename.match(/\.(ppt|pptx|xls|xlsx|doc|docx|pdf)$/i)) {
            if (filename.match(/\.(ppt|pptx)$/i)) {
                return '📊';
            } else if (filename.match(/\.(xls|xlsx)$/i)) {
                return '<div class="excel-icon-bg">X</div>';
            }
            return '📄';
        } else if (fileType === 'image') {
            return '🖼️';
        } else if (fileType === 'code') {
            return '<span style="font-size: 14px; font-weight: bold;">&lt;/&gt;</span>';
        } else if (fileType === 'link') {
            return '🔗';
        }
        return '📄';
    }

    // 获取文件类型标签
    _getFileTypeLabel(fileType) {
        const typeMap = {
            'document': '文档',
            'image': '图片',
            'code': '代码文件',
            'link': '链接',
            'excel': '电子表格'
        };
        return typeMap[fileType] || '文件';
    }

    // 设置文件对话框标签页
    setupFileDialogTabs() {
        const tabs = document.querySelectorAll('.file-tab');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                tabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                // 这里可以根据标签页过滤文件
                const tabType = tab.dataset.tab;
                this.filterFilesByTab(tabType);
            });
        });
    }

    // 根据标签页过滤文件
    filterFilesByTab(tabType) {
        if (!this.allFiles || this.allFiles.length === 0) {
            return;
        }

        let filteredFiles = [];

        if (tabType === 'all') {
            filteredFiles = this.allFiles;
        } else {
            filteredFiles = this.allFiles.filter(file => {
                const fileType = file.type || this._detectFileType(file.name);
                const typeMap = {
                    'documents': 'document',
                    'images': 'image',
                    'code': 'code',
                    'links': 'link'
                };
                return fileType === typeMap[tabType];
            });
        }

        this.renderFileList(filteredFiles);
    }

    // 关闭文件对话框
    closeFileDialog() {
        const overlay = document.getElementById('fileDialogOverlay');
        if (overlay) {
            overlay.classList.remove('active');
        }
    }

    // 下载单个文件
    async downloadFile(filePath, fileName) {
        console.log('downloadFile 被调用:', filePath, fileName, 'sessionId:', this.sessionId);
        if (!this.sessionId) {
            alert('会话ID不存在，无法下载文件');
            return;
        }

        if (!filePath) {
            alert('文件路径不存在，无法下载文件');
            return;
        }

        try {
            // 构建下载URL
            const downloadUrl = `/api/session/${this.sessionId}/files/download?file_path=${encodeURIComponent(filePath)}`;
            console.log('下载URL:', downloadUrl);

            // 创建临时链接并触发下载
            const link = document.createElement('a');
            link.href = downloadUrl;
            link.download = fileName || filePath.split('/').pop() || filePath.split('\\').pop() || 'file';
            link.style.display = 'none';
            document.body.appendChild(link);
            link.click();
            setTimeout(() => {
                document.body.removeChild(link);
            }, 100);
            console.log('下载链接已触发');
        } catch (error) {
            console.error('下载文件失败:', error);
            alert('下载文件失败: ' + error.message);
        }
    }

    // 下载所有文件
    async downloadAllFiles() {
        if (!this.allFiles || this.allFiles.length === 0) {
            alert('没有可下载的文件');
            return;
        }

        // 逐个下载文件
        for (const file of this.allFiles) {
            const filePath = file.path || file.name;
            const fileName = file.name;
            await this.downloadFile(filePath, fileName);
            // 添加小延迟，避免浏览器阻止多个下载
            await new Promise(resolve => setTimeout(resolve, 300));
        }
    }

    // ==================== 项目管理功能 ====================

    async loadProjects() {
        try {
            const response = await fetch('/api/projects');
            const data = await response.json();
            this.projects = data.projects || [];
            this.renderProjects();
        } catch (error) {
            console.error('加载项目失败:', error);
        }
    }

    renderProjects() {
        if (!this.projectList) return;

        this.projectList.innerHTML = '';

        if (this.projects.length === 0) {
            const emptyMsg = document.createElement('div');
            emptyMsg.className = 'project-empty';
            emptyMsg.textContent = '暂无项目';
            emptyMsg.style.cssText = 'padding: 20px; text-align: center; color: #999; font-size: 13px;';
            this.projectList.appendChild(emptyMsg);
            return;
        }

        this.projects.forEach(project => {
            const projectItem = document.createElement('div');
            projectItem.className = 'project-item';
            if (project.id === this.currentProjectId) {
                projectItem.classList.add('active');
            }

            projectItem.innerHTML = `
                <span class="project-icon">📁</span>
                <span class="project-name">${this.escapeHtml(project.name)}</span>
            `;

            projectItem.addEventListener('click', () => {
                this.selectProject(project.id);
            });

            this.projectList.appendChild(projectItem);
        });
    }

    selectProject(projectId) {
        this.currentProjectId = projectId;
        this.renderProjects();
        // 可以在这里加载项目的任务列表
        this.loadProjectTasks(projectId);
    }

    async loadProjectTasks(projectId) {
        try {
            const response = await fetch(`/api/projects/${projectId}/tasks`);
            const data = await response.json();
            // 可以在这里显示项目的任务
            console.log('项目任务:', data.tasks);
        } catch (error) {
            console.error('加载项目任务失败:', error);
        }
    }

    showNewProjectDialog() {
        const name = prompt('请输入项目名称:');
        if (name && name.trim()) {
            this.createProject(name.trim());
        }
    }

    async createProject(name, description = null) {
        try {
            const response = await fetch('/api/projects', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    name: name,
                    description: description
                }),
            });

            if (response.ok) {
                const data = await response.json();
                await this.loadProjects();
                this.selectProject(data.project.id);
            } else {
                alert('创建项目失败');
            }
        } catch (error) {
            console.error('创建项目失败:', error);
            alert('创建项目失败: ' + error.message);
        }
    }

    showProjectsView() {
        // 切换到项目视图
        console.log('显示项目视图');
        // 可以在这里实现项目列表的详细视图
    }

    async showTemplatesView() {
        try {
            const response = await fetch('/api/templates');
            const data = await response.json();
            const templates = data.templates || [];

            if (templates.length === 0) {
                alert('暂无工作流模板');
                return;
            }

            // 显示模板列表（可以做成对话框）
            console.log('工作流模板:', templates);
            alert(`找到 ${templates.length} 个工作流模板`);
        } catch (error) {
            console.error('加载模板失败:', error);
            alert('加载模板失败');
        }
    }
}

// 初始化应用
function initApp() {
    try {
        console.log('正在初始化 OpenManus 应用...');
        console.log('DOM 已加载，开始查找元素...');

        // 等待一小段时间确保 DOM 完全渲染
        setTimeout(() => {
            // 检查关键元素是否存在
            const sendBtn = document.getElementById('sendBtn');
            const messageInput = document.getElementById('messageInput');
            const newTaskBtn = document.getElementById('newTaskBtn');
            const quickActionBtns = document.querySelectorAll('.quick-action-btn');

            console.log('元素检查结果:');
            console.log('  - sendBtn:', sendBtn ? '找到' : '未找到', sendBtn);
            console.log('  - messageInput:', messageInput ? '找到' : '未找到', messageInput);
            console.log('  - newTaskBtn:', newTaskBtn ? '找到' : '未找到', newTaskBtn);
            console.log('  - quickActionBtns:', quickActionBtns.length, '个');

            if (!sendBtn || !messageInput) {
                console.error('关键元素缺失，无法初始化应用');
                alert('页面元素加载失败，请刷新页面重试');
                return;
            }

            window.app = new OpenManusApp();
            console.log('OpenManus 应用初始化成功');
            console.log('应用实例:', window.app);

            // 测试：直接测试按钮点击
            console.log('测试按钮点击功能...');
            const testClick = () => {
                console.log('手动测试点击');
                if (window.app && window.app.sendMessage) {
                    window.app.sendMessage();
                }
            };

            // 添加全局测试函数
            window.testClick = testClick;
            console.log('可以在控制台输入 testClick() 来测试点击功能');
        }, 100);
    } catch (error) {
        console.error('初始化应用时出错:', error);
        console.error('错误堆栈:', error.stack);
        alert('应用初始化失败: ' + error.message + '\n请查看控制台获取详细信息');
    }
}

// 确保 DOM 加载完成后再初始化
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
} else {
    // DOM 已经加载完成
    initApp();
}

