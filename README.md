# ClipVault

Your Clipboard. Your Data. Your Control.

一款轻量、离线、注重隐私的 Windows 剪贴板管理器。

[English](README_EN.md) · [验证记录](docs/VALIDATION_0.3.1.md) · [Windows 实机清单](docs/WINDOWS_CHECKLIST.md)

- **完全离线，隐私优先**：本地 SQLite，无账号、遥测、云同步或 API Key。
- **快捷搜索，快速复用**：中文子串搜索、Code / TXT / MD 分类、日期筛选、收藏与置顶。
- **轻量简洁，开箱即用**：中英文界面、深浅主题、内容小窗、代码高亮和本地 Markdown 预览。
- **浏览器草稿保护**：可选扩展为 ChatGPT 等已允许网站保存本地草稿，断网后可按日期找回；支持连接桌面端。

已发布版本 [**0.6.1 Preview 1**](https://github.com/fqxxzyw/ClipVault/releases/tag/v0.6.1-preview.1)。真实 Windows 10/11 实机验收尚未完成。

[浏览器扩展安装、使用与隐私说明](docs/BROWSER_DRAFTS.md)

## 带标题的记录与邮箱（0.7.0 开发版）

- **新建内容**。先填写可选标题，按 Enter 进入正文。Ctrl+S 保存，Ctrl+Enter 保存并复制正文。选中已有文字记录，点击铅笔或按 Ctrl+E 可再次编辑。搜索支持标题和正文混合匹配。相同正文仍会去重，重新复制不会清空标题。
- **邮箱**。复制单个邮箱，或在普通正文中放入一个明确的地址，侧栏“邮箱”会集中展示这些记录。也可以直接点“新建邮箱”。多地址文本不会自动匹配密码。小窗右键可以打开邮箱。
- **密码**。在独立的密码框中输入，或选中已有邮箱后点“添加密码”。使用“复制邮箱”和“复制密码”分别取用。修改时留空保留原密码，勾选“保存时移除密码”可单独删除。带密码的记录不参与自动清理和清空普通历史，单独删除需确认。

![邮箱和密码的独立操作](screenshots/email-actions.png)

[深色新建窗口](screenshots/notes-editor.png) · 图片来自 Linux Qt 离屏渲染，使用示例地址和模拟的 Windows 密码可用状态。Windows 实机外观仍需验证。

**升级提示**。首次启动会将本地数据库从 v5 升级到 v6，保留原记录、收藏和置顶，重新识别已有纯文本中的邮箱并重建搜索索引。旧版不能直接打开升级后的库。如需回退，请先退出 ClipVault 并备份整个数据目录，或使用 `--data-dir` 试用独立目录。

## Windows 11 界面更新

窗口按钮已并入工具栏。拖动顶部空白区域移动窗口，双击最大化或还原。

![新版剪贴板与预览](screenshots/fluent-light.png)

[深色主题](screenshots/fluent-dark.png) · [多选宫格](screenshots/fluent-grid.png) · [启动设置](screenshots/fluent-settings.png)

以上图片使用 Windows 上的 Qt 离屏渲染、临时数据库和示例内容，隐藏了未注册的全局快捷键提示。右键单条记录可以复制、收藏或置顶。搜索文字、类型和日期可以一次清除。表情页支持中英文名称搜索。

### 登录时自动启动

1. 将整个程序目录放到固定位置。保留 EXE 旁的 \`_internal\` 文件夹。
2. 打开“设置 → 快捷键与启动”，开启“Windows 启动时在托盘中运行”，然后点“保存设置”。换目录或升级后，即使开关已开启，重新保存也会更新当前用户的启动路径。
3. 如果提示 Windows 已禁用，点“打开 Windows 启动应用”，在系统中开启 ClipVault。应用只读取系统禁用状态。
4. 下次登录后在托盘中查找 ClipVault，或按已配置的全局快捷键。登录时托盘尚未就绪，程序会等待最多 10 秒，之后显示主窗口。

[小窗](screenshots/fluent-mini.png) · [浏览器草稿](screenshots/fluent-drafts.png) · [统计](screenshots/fluent-stats.png) · [表情](screenshots/fluent-emoji.png)

## 功能与使用方式

在任意应用复制内容，ClipVault 通过系统剪贴板变化事件自动保存。单击主窗口记录查看内容；双击、Enter 或复制按钮将它重新放到剪贴板，再到目标应用按 Ctrl+V。程序不执行内容、不自动注入粘贴。

| 功能 | 使用方式 |
| --- | --- |
| 手动新建 | 主窗口点“新建内容”，或点小窗顶部的加号；输入后可保存或保存并复制。默认加入收藏以防自动清理，可取消；保存与剪贴板监听的暂停状态无关 |
| 列表 / 宫格与批量复制 | 主窗口或小窗切换视图并进入多选；“全选已加载”只选择当前已加载的记录。文本按显示顺序以空行连接；图片和图文粘贴方式及兼容性见下方说明 |
| 延迟排序 | 复制后当前面板内不立即置顶，所有主窗口和小窗收起后再更新排序；复用统计仍立即计入 |
| 分类与搜索 | 顶部类型筛选选 Code（24 种代码/配置语言）、TXT、Markdown、URL、图片或文件；搜索多个关键词按 AND 匹配 |
| 日期筛选 | 所有日期、今天、最近 7/30 天或自定义区间；按最近复制时间，使用本地日期，结束日期包含当天 |
| Markdown | 显示渲染预览或原始文本；复制格式选 **复制 Markdown**（原文）或 **复制纯文本**（去 Markdown 格式）。普通文本可点“按 Markdown 预览”并持久化类型 |
| HTML / 更多语言 | HTML 静态渲染与源码切换；支持 Python、JS、TypeScript、HTML、CSS、C、C++、C#、Java、Go、Rust、Ruby、PHP、Swift、Kotlin、Dart、PowerShell、Shell、SQL、JSON、YAML、TOML、XML、INI。预览右上可手动选择，或点“自动识别”重新识别已有记录 |
| 内容小窗 | 点击“小窗”或托盘菜单打开；普通拖动移动、四边/四角缩放，大小位置自动保存。标题栏图钉可置顶，置顶时复制后保持显示，其他情况下复制后隐藏；齿轮菜单有独立 40–100% 透明度与玻璃开关；MD 右键复制格式与增量加载保留 |
| Emoji | 表情页提供离线常用表情；点击或键盘 Space 复制。监听开启时保存到历史，暂停时只复制 |
| 图片 | 本地 PNG 保存、缩略图、比例预览、原图重新复制；SHA-256 去重，删除/清理同步删除图片数据 |
| 文件 | 只保存本地文件路径，显示统一文件图标；复制按钮复制路径文本。不会读取、上传或移动文件，也不恢复文件复制/剪切操作 |
| 收藏/置顶 | 独立导航、重启保留；清空与自动清理保护收藏和置顶 |
| 统计 | 新复制次数、ClipVault 复用次数、复制字符、行数、常见 Emoji、图片和文件选择次数；日期范围和确认重置 |
| 语言/主题 | 设置中选择跟随系统、简体中文或 English，保存后立即生效；深浅主题、字号、透明度均可保存 |
| 动效 | 页面提供 220ms 上移+渐显过渡，列表变化提供淡入反馈；玻璃高光随指针平滑移动，无空闲刷新、按钮 Hover / Pressed / Focus 状态；设置“减少动态效果”，同时读取 Windows 客户区动画偏好 |

统计从本版本启用后开始，不推算旧历史。重复复制计入次数但历史去重；暂停和被隐私过滤的内容不计数。字符数使用 Python Unicode 长度，行数使用 `splitlines()`，Emoji 计数合并常见 ZWJ、肤色和旗帜序列，但不覆盖全部 Unicode 字素。**粘贴次数不可观测**：系统剪贴板没有粘贴事件，本版不记录键盘输入，因此不把复用次数伪装成粘贴统计。统计仅存本地数字，不存事件原文。

## 快捷键

| 操作 | 效果 |
| --- | --- |
| Ctrl+F | 聚焦历史、网页草稿或表情搜索框 |
| Ctrl+N | 从主窗口或小窗新建记录 |
| Ctrl+E | 编辑选中的文字记录 |
| Ctrl+S / Ctrl+Enter | 在编辑窗口保存 / 保存并复制正文 |
| F5 | 刷新当前历史列表 |
| Ctrl+Shift+V | Windows 全局显示/隐藏；设置可改绑，并选择打开完整窗口或小窗 |
| ↑ / ↓、Enter | 切换记录、复制选中内容（默认保留原始 Markdown） |
| Esc | 隐藏快捷面板；无托盘时主窗口最小化，小窗始终隐藏 |
| Alt+F（小窗） | 回到完整窗口 |
| 普通拖动 / 拖动边缘（小窗） | 移动 / 缩放，无需 Alt；按钮操作不会触发拖动复制 |
| Tab / Shift+Tab、Space | 键盘访问控件与操作按钮 |

设置中的“失去焦点后隐藏”用于快捷面板与非置顶小窗；置顶小窗不会因失焦或复制自动隐藏，Esc / 关闭仍可隐藏。正常最小化驻留托盘；关闭窗口默认隐藏到托盘，可设置关闭时退出。无托盘环境关闭主窗口会退出，避免程序无法恢复。剪贴板启动时不会读取已有内容。

## 安装与源码运行

目标：Windows 10/11 x64、Python 3.11+。安装依赖与构建可需要网络，安装后的核心功能离线运行。

```powershell
git clone https://github.com/fqxxzyw/ClipVault.git
cd ClipVault
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m clipvault
# 后台运行
.\.venv\Scripts\pythonw.exe -m clipvault --background
```

只运行软件可安装 `-e .`，无需开发依赖。默认数据位于 `%LOCALAPPDATA%\ClipVault\history.sqlite3` 与 `settings.json`，不在项目目录。图片也在 SQLite 中。设置里可打开数据目录；开发测试可用 `--data-dir` 指定隔离目录。Linux 数据目录为 `$XDG_DATA_HOME/ClipVault` 或 `~/.local/share/ClipVault`；全局快捷键和开机启动仅 Windows 提供。

从 [0.6.1 Preview 1 Release](https://github.com/fqxxzyw/ClipVault/releases/tag/v0.6.1-preview.1) 下载单文件 EXE，或下载完整 ZIP 并完整解压后运行 `ClipVault.exe`。Release 同时提供许可证和 `SHA256SUMS.txt`。不需要安装 Python。

## 限制与隐私

只有**独立密码框**使用 [Windows DPAPI](https://learn.microsoft.com/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) 按当前用户加密，密文与历史内容分表保存。系统不可用时不会退回明文存储。通常需要原 Windows 账户和设备才能解密，数据库副本不能代替密码备份。同一已登录账户下的程序仍可能读取密码，请勿把它当作有独立主密码的保险库。

标题、正文、邮箱地址均为明文。请勿在这些区域写入秘密。手动输入会拦截部分显式密码字段，不能识别所有敏感内容。从其他程序复制密码前请先暂停监听，已经被其他程序复制的内容可能早已进入剪贴板历史。

“复制密码”只在明确点击时解密，跳过文字清理、普通历史、搜索、批量复制和统计。程序设置 [Windows 历史与同步排除标记](https://learn.microsoft.com/windows/win32/dataxchg/clipboard-formats#cloud-clipboard-and-clipboard-history-formats)，30 秒后或正常退出时尝试清除本次密码。之后复制的新内容会保留。剪贴板在此期间包含明文，其他应用可能读取，程序异常退出也可能导致内容未清除。

批量复制最多 100 条、图片总计 40 MiB。多图单独复制时提供独立 PNG 文件和富文本；图文混合时提供富文本和纯文本回退。目标软件必须支持相应格式，普通文本框不能显示图片。多图文件粘贴会在数据目录 `clipboard-cache` 保存临时 PNG 至少 7 天，并在下一次多图文件复制时清理过期批次；这些文件不会随历史记录删除而同步清除。

文字最多 **100,000 字符**，预览前 **20,000 字符**，详情保留全文。空白、NUL 和无效代理字符跳过；Windows CRLF 转为 LF。图片最多 **16,000,000 像素**、单边 **8192 像素**、PNG **8 MiB**；文件一次最多 **100 个路径**、总路径长度 100,000 字符。不保存动画图片序列，不做 OCR 或文件内容索引。

默认过滤常见私钥、明确密码字段和 API Token，但会漏判、误判。**图片没有敏感内容识别**，路径也可能泄露私人信息；可在设置关闭图片/文件记录，复制保密资料前暂停。普通历史与图片未加密；SQLite `secure_delete` 和清空后的 WAL checkpoint 不保证 SSD、备份或快照安全擦除。

自动清理可选永不、7/30/90 天及普通记录数量上限，收藏、置顶和已保存密码的邮箱受保护；删除单条或确认清空普通历史会同步移除关联图片。大量图片可明显增加磁盘占用，按需调整保留策略。统计单独确认重置。

HTML 使用 Qt 富文本进行本地静态预览，不是完整浏览器：不执行 JavaScript，拒绝外部资源和跳转，支持常用文字/颜色/表格，Flex/Grid、网页动画和交互不支持。新语言仍采用保守特征识别，歧义片段可手动指定；不会宣称自动识别全部语言。

Windows 11 框架通过文档化 DWM API 请求深色标题栏、系统圆角、Mica/Acrylic；玻璃小窗还绘制半透明层、柔和光晕和反射边框。**Windows 11 原生模糊视觉尚待实机验证**，其他系统使用半透明外观回退；此效果不是 Apple 液态玻璃的光学折射实现。窗口绘制及滑动动效真实运行，减少动效时禁用页面滑动和指针高光动画。

核心无外部网络请求、账户、遥测或云同步。可选浏览器草稿功能使用经配对授权的本机回环连接。Markdown 不加载网络、本地、相对或 data 图片，不打开链接，内嵌 HTML 禁用；“在浏览器中打开”只对用户主动选择的 HTTP(S) URL 调用默认浏览器。不会执行剪贴板代码或把原文写入日志/异常。

中文短关键词和特殊字符采用参数化 LIKE 回退，会扫描历史；默认普通记录上限 5,000，几十万条记录的中文子串查询不承诺即时。英文较长关键词可走 FTS5 trigram 候选查询，再按字面验证。数据库、分类、PNG 编码和统计在独立 Qt 工作线程，主线程通过信号接收结果；搜索防抖 180ms、分页 50 条。

真实 Windows 10/11 监听、系统图片/文件 MIME、物理快捷键、托盘、多显示器/DPI、开机启动与系统减少动效偏好仍需实机验证。Linux offscreen 集成测试不能替代它们。表情的呈现依赖系统字体；Windows 使用 Segoe UI Emoji。缺少字形时显示可识别的名称，复制的仍是原始表情。Linux 图形桌面并非正式支持目标。

## EXE 打包

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1
# 或使用已安装环境
.\.venv\Scripts\python.exe scripts/build.py
.\.venv\Scripts\python.exe scripts/smoke_bundle.py
```

输出 `dist/ClipVault/ClipVault.exe` 及完整依赖，默认 onedir、无额外控制台窗口，包含 Qt 插件、SVG/ICO、Pygments 和许可证。Linux 不可交叉生成 Windows EXE；`--allow-linux` 仅产生 Linux 构建检查产物。CI 也构建 `--onefile` 并运行隔离启动/退出检查。启动检查使用临时数据、不读取真实剪贴板，验证窗口、数据库、高亮、Markdown、图片存储/读取与退出。

## 技术架构与测试

`core/` 负责监听、原生快捷键、分类与隐私；`database/` 负责 SQLite、版本迁移、FTS 与参数化查询；`services/` 负责串行后台工作、清理和安全 Markdown 转换；`ui/` 负责主窗、预览、小窗、统计、表情、翻译与可中断动效；`utils/` 负责配置、用户目录和 HKCU 启动项。运行依赖只有 PySide6、Pygments。

```powershell
ruff check .
ruff format --check .
$env:QT_QPA_PLATFORM="offscreen"
python -m pytest -q
python -m clipvault --smoke-test
python scripts/capture_screenshots.py --offscreen
```

自动测试结果以本次 GitHub Actions 为准；真实 Windows 桌面测试按需单独执行。原生验证请阅读 [清单](docs/WINDOWS_CHECKLIST.md)，设置 `QT_QPA_PLATFORM=windows`、`CLIPVAULT_DESKTOP_TESTS=1` 后运行对应测试。CI 在 Ubuntu Python 3.11 / 3.12 执行检查，在 Windows 构建并验证 onedir 与 onefile、上传完整产物；不假定 Runner 具备真实交互桌面。结果以 [验证记录](docs/VALIDATION_0.3.1.md) 和实际 Actions 为准。

## 贡献与许可

欢迎小范围、可复现的 Issue / PR。用临时数据库和公开示例写测试，附验证命令；UI 变化提供真实截图，不提交真实历史、图片、个人路径或密钥。发布步骤见 [RELEASE.md](docs/RELEASE.md)。

项目采用 [MIT License](LICENSE)。Qt、Pygments 等保留各自许可，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)，打包目录包含 LGPL/GPL 文本和对应第三方声明。

### 自动清理复制文本（0.3.1）

在 **设置 → 隐私与历史记录** 勾选“自动清理复制文本”，保存后立即生效，默认关闭。
清理新入库文本及从历史重新复制的文本：去除 U+200B、BOM、U+2060、U+180E 和无效控制字符，将 Unicode 特殊空格逐个替换为普通空格；清理后按内容去重，并重新检查敏感信息。
保留缩进、Tab、换行、空格数量、中文、Emoji 的 ZWJ/ZWNJ 和变体选择符。图片及文件路径不变。已有记录不批量改写，外部应用刚复制的系统剪贴板不被自动替换；请从 ClipVault 复制清理后的条目。
不解码 HTML 实体、不删 Markdown 围栏/星号/行号、不自动格式化或猜测缩进，因为这些可能属于有效内容。编辑器显示的 `ZWSP` 标签代表真实零宽字符，普通文本字母 `ZWSP` 不会被误删。
