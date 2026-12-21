## ClipVault 0.6.1 Preview 1

![ClipVault](https://raw.githubusercontent.com/fqxxzyw/ClipVault/v0.6.1-preview.1/screenshots/fluent-light.png)

### 更新内容

- 移除顶部重复的 Windows 标题栏。窗口按钮并入工具栏，可拖动顶部空白区域移动窗口，双击最大化或还原。

- 统一 Windows 11 风格的深浅主题、SVG 图标、导航和预览工具栏。动效遵循减少动画偏好。
- 支持右键复制、收藏、置顶和一键清除筛选。按 Ctrl+F 搜索、Ctrl+N 新建、F5 刷新历史。
- 登录时等待系统托盘就绪。保存设置时检查并修复旧启动路径，Windows 禁用时显示提示。
- 更新浏览器扩展弹窗，改善过大草稿请求的错误反馈，修复部分 Windows 构建环境下的 Qt 启动问题。

### 下载与升级

- **Windows x64** 可直接运行单文件 EXE，或将 windows-x64.zip 完整解压后运行 ClipVault.exe。保留 _internal 文件夹。
- **已开启自启动的用户** 请退出旧版，把新版放在固定目录，打开“设置 → 快捷键与启动”并重新保存。如果系统已禁用，请在 Windows 启动应用中开启 ClipVault。下次登录后查看托盘。
- **Chrome / Edge 扩展** 请解压 browser-extension.zip，在扩展管理页开启开发者模式并加载解压后的文件夹。[安装与隐私说明](https://github.com/fqxxzyw/ClipVault/blob/v0.6.1-preview.1/docs/BROWSER_DRAFTS.md)
- SHA256SUMS.txt 包含附件校验值。应用及扩展均使用本地未加密存储，请避免保存敏感内容。

已在 Windows 隔离配置中验证后台启动和重复启动处理，尚未验证完整重启登录流程。
