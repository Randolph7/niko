<p align="center"><img src="assets/black-cat.png" width="96" alt="小黑猫"></p>
<h1 align="center">niko</h1>
<p align="center">能听懂语音、看懂屏幕的 Windows 桌面助手</p>
<p align="center"><a href="README.md">English</a> · 简体中文</p>

![niko 的 Windows 悬浮栏展开效果](assets/niko-windows.png)

你可以就屏幕上的内容提问，也可以用语音或文字交代任务。悬浮栏默认收起，鼠标经过不会展开。执行任务时可以单独关麦。

## 在 Windows 上运行

准备 Windows 10 或 11 x64、Git 和带有 Tk 的 Python 3.11 或更高版本。推荐使用 Python 3.12。在 PowerShell 中执行以下命令。

```powershell
git clone https://github.com/Randolph7/niko.git
cd niko
.\windows\install_windows.bat
.venv\Scripts\python.exe -m pip install --no-deps silero-vad
```

源码启动脚本会启用桌面控制和监听。请先隐藏敏感信息，再启动应用。

```powershell
.\windows\start_windows.bat
```

点击 **›** 展开，进入 **Settings → Model**。使用兼容 OpenAI 的视觉接口时，选择 **HTTP VLM**，填写服务地址、模型名和 API 密钥，点击 **Save and Apply**。模型需要支持图片输入。也可选择 OpenAI Realtime 或 Gemini Live。在 **Speech** 中选择本地或远程语音识别。本地 SenseVoice 模型会在首次使用时下载。

## 悬浮栏操作

| 控件 | 功能 |
| --- | --- |
| Listening / Paused | 暂停或恢复实时会话。暂停时释放麦克风，保留开关选择。 |
| 麦克风开关 | 只控制收音。关麦后任务和屏幕处理继续，打开麦克风也不会自动恢复已暂停的会话。 |
| › / ‹ | 手动展开或收起，保留输入草稿。 |
| Enter / Send | 发送文字指令。 |
| Stop / Esc | 中断当前任务。连按两次 Esc 暂停实时监听。 |
| Settings → Controls | 选择 Windows 桌面或通过 ADB 连接的 Android 设备，调整截图质量和虚拟光标。 |

回复卡片会在桌面可用区域内自动换行，超长内容可滚动查看。后端启动后可打开[本地网页控制台](http://127.0.0.1:8790/console)。

## 隐私与开发

应用可向模型服务商发送截图与指令，也能操作鼠标和键盘。远程语音识别和实时音频服务还可能接收音频。玻璃效果只在本机采样悬浮栏背后的区域。请将密钥保存在本地设置或 Git 忽略的 `.env.local` 中，后端仅监听本机地址。

在有桌面环境的 Windows 会话中运行界面测试。

```powershell
.venv\Scripts\python.exe -m pip install pytest pytest-asyncio
.venv\Scripts\python.exe -m pytest tests/test_windows_island.py
```

## 项目来源

niko 基于 [MiniSkydive](https://github.com/MiG-NJU/MiniSkydive) 开发，主要改进 Windows 客户端。为了兼容已有配置，Python 模块、通信协议标识和设置路径保留原名。原始研究、评测和其他平台说明见[上游文档](https://github.com/MiG-NJU/MiniSkydive/blob/main/README.zh-CN.md)与[技术报告](MiniSkydive_Technical_Report.pdf)。上图展示的是本分支的 Windows 界面。

[Apache 2.0 许可证](LICENSE) · [贡献指南](CONTRIBUTING.md)
