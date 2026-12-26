# Windows 真实桌面验收

本机运行环境为 Linux。远程 Windows Server 2025 CI 的 onedir 构建和隔离启动检查已通过；下表其余 Windows 10/11 真实桌面项目均为 **未执行**。

先用公开样例测试，避免包含真实密码、Token、私钥或个人数据。使用独立数据目录；测试脚本会改变真实剪贴板并尝试恢复原格式，复制未保存的内容前请先保留副本。测试过程中暂停其他 ClipVault 实例，避免样例进入日常历史。

## 原生集成测试

PowerShell，在真实 Windows 登录桌面中执行：

```powershell
$env:CLIPVAULT_DESKTOP_TESTS = "1"
$env:QT_QPA_PLATFORM = "windows"
.\.venv\Scripts\python.exe -m pytest tests/test_windows_native.py -v
Remove-Item Env:CLIPVAULT_DESKTOP_TESTS
Remove-Item Env:QT_QPA_PLATFORM
```

包含另一个进程修改系统剪贴板并触发应用监听、原生快捷键注册/冲突/释放、`WM_HOTKEY` 到 Qt 的消息传递。最后一项注入原生线程消息，**不是物理按键验证**。这些测试不在默认 CI 中执行。

## 手动验收表

填写系统版本、Python/Qt 版本、显示器数量、缩放比例，以及每一项的实际结果。失败时保留不含剪贴板原文的复现说明。

| 项目 | 操作和预期 | 当前结果 |
| --- | --- | --- |
| 源码启动 | `python -m clipvault --data-dir "$env:TEMP\clipvault-manual"` 能打开 900×620 窗口 | 未执行 |
| 真实监听 | 在记事本连续 Ctrl+C 复制 10 条不同文本；历史显示能捕获的顺序，重复不会新增 | 未执行 |
| Unicode | 复制中文、emoji、多行 CRLF，搜索中文子串并恢复复制；换行按 LF 统一 | 未执行 |
| 超长与非文本 | 复制超过 100,000 字符、空白、图片、资源管理器文件；不保存这些条目 | 未执行 |
| 暂停 | 点击 Pause 后复制样例，恢复后不补录；重启后暂停设置保留 | 未执行 |
| 敏感规则 | 复制 `password=public_test_only`、公开假密钥头；提示过滤，不保存 | 未执行 |
| 收藏/置顶 | 收藏、置顶、重启；状态和排列保留 | 未执行 |
| 搜索/分页 | 导入测试样例超 50 条，使用类型、收藏、中文、多关键词、加载更多和时间排序 | 未执行 |
| JSON/代码 | JSON 格式化复制有效；Python/JS/SQL 预览高亮；Details 显示完整文本 | 未执行 |
| 普通删除/清空 | 删除单条立即消失；清空必须确认且收藏/置顶保留 | 未执行 |
| 自动清理 | 使用隔离 DB 的过期样例；30 天规则删除普通记录，保留收藏与置顶 | 未执行 |
| 默认快捷键 | 另一应用处于前台，物理按 Ctrl+Shift+V 打开；再次按隐藏 | 未执行 |
| 冲突与改绑 | 使用被其他应用占用的组合，提示错误并保留原组合；有效新组合立即生效 | 未执行 |
| 键盘 | ↑↓切换，Enter 复制后可 Ctrl+V 到另一应用；Esc 隐藏，不拦截普通输入 | 未执行 |
| 多显示器/DPI | 鼠标移到另一屏呼出，窗口处于该屏工作区；测试 100%/150% 和负坐标显示器 | 未执行 |
| 自动隐藏 | 开启选项，由快捷键呼出后切换应用隐藏；详情对话框不误隐藏 | 未执行 |
| 托盘 | 单击/双击恢复；菜单打开、暂停、设置、退出；最小化后托盘可恢复 | 未执行 |
| 无托盘回退 | 在不可用托盘环境不产生无法恢复的隐藏窗口，Esc 最小化、关闭退出 | 未执行 |
| 主题和字号 | 深浅主题、11–20 px 字号、65–100% 透明度；交互和布局正常 | 未执行 |
| 开机启动 | 开启后查看 HKCU Run 项，重新登录应后台启动；关闭后删除本应用值 | 未执行 |
| 用户数据位置 | 默认数据只在 `%LOCALAPPDATA%\ClipVault`，程序目录没有真实历史 | 未执行 |
| 占用恢复 | 其他进程暂时锁定剪贴板或 SQLite；界面可用、有限重试或明确错误 | 未执行 |
| 快速显隐 | 快速重复呼出/隐藏 30 次，无重复窗口、崩溃或资源泄漏 | 未执行 |
| 干净退出 | 托盘退出后进程消失，快捷键可被重新注册，SQLite 可以再次打开 | 未执行 |
| CPU | 空闲 5 分钟查看任务管理器，没有持续高 CPU；记录实际观测值 | 未执行 |
| 打包构建 | `scripts/build.py` 生成完整 onedir，`scripts/smoke_bundle.py` 通过 | Windows Server 2025 CI 通过；Windows 10/11 本机待验 |
| 打包运行 | 普通用户运行 EXE，无控制台、图标显示、无 Python 环境可运行且主要功能正常 | 未执行 |
| 非联网 | 核心使用期间检查没有网络请求；主动浏览器打开动作单独记录 | 未执行 |

建议至少在一台 Windows 10 和一台 Windows 11 电脑上完成表格。GitHub Windows Runner 的构建/离屏启动不能替代以上物理键盘、系统托盘和多显示器验证。

## 0.2.0 新增实机检查（均未执行）

- 简体中文 / English / 跟随系统切换，重启保持，所有弹窗/托盘/统计/复制选项语言一致。
- 图片：使用公开测试图片在其他应用 Ctrl+C，缩略图、缩放预览、恢复复制、去重、暂停、关闭图片记录和重启读取；删除后图片数据同步移除。
- 文件：资源管理器复制公开样例文件，保存路径与图标；复制回的是路径文本，原文件不被读取、移动或删除。
- Markdown：标题、列表、表格、代码块；原文 / 渲染切换；Markdown / 纯文本复制，远程/本地图片不加载。
- 小窗：单击复制并隐藏、Enter/Esc、Alt+F、Alt 拖动、滚动增量加载；快捷键选小窗，多屏定位与焦点丢失行为。
- 日期：今天与自定义跨月区间，开始/结束日边界及本地时区正确。
- 统计：复制去重但次数增加、内部复用不算新复制，隐私过滤/暂停不计入，行数/常见表情、图片和文件计数可重启保留；粘贴次数保持明确不可观测。
- Windows“动画效果”关闭后无自定义过渡；设置减少动态效果立即取消进行中的过渡；长列表空闲无动画定时刷新。
- Emoji：Windows Segoe UI Emoji 呈现，鼠标/Tab/Space 复制；不同字体大小与 DPI 无布局溢出。

## 0.3.0 新增检查（均待实机验证）

- 小窗无需 Alt：标题/内容拖动不复制，四边/角缩放；反复关闭打开、重启与显示器断开后位置可恢复。
- 图钉置顶后切换应用仍在上层，复制后保持显示；Esc、关闭及取消置顶正常。
- 小窗透明度与主窗独立，40–100% 实时调节及重启保存；齿轮菜单与设置页一致。
- Windows 11 系统圆角、深色标题栏、Mica/Acrylic 实际呈现；Windows 10 回退外观与关闭玻璃正确。
- 页面滑动/渐显和玻璃高光无卡顿，系统/应用减少动效关闭动画，空闲无持续刷新。
- HTML 静态/源码切换、C#/C++/TypeScript 等自动识别和手动选择；网络资源不加载，脚本不执行。

## Titled clips and email accounts

Use an isolated profile and synthetic test values. Keep personal passwords out of tests and screenshots.

- [ ] Try light and dark themes on Windows 10 and 11 at 100%, 125% and 150% scaling. Open the editor from both windows. Check for a single caption with no white strip, working drag, resize, maximize, restore, Esc and close. Repeat with Details.
- [ ] Open a copy of a v5 profile and verify legacy email detection, flags, titles, body-only copies and multi-term search after editing.
- [ ] Create an email with a test password, restart and try Copy email and Copy password. Test replacement, removal, cancellation of deletion, and ordinary cleanup.
- [ ] Check that Win+V and ClipVault do not retain the password. Check timed clearing, normal exit, and replacing the clipboard within 30 seconds. Keep the replacement.
- [ ] Start with the real Windows Qt platform for opt-in desktop tests. Check the native caption bits and the registered clipboard exclusion format.
