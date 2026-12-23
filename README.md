<p align="center"><img src="assets/black-cat.png" width="96" alt="Black cat"></p>
<h1 align="center">niko</h1>
<p align="center">A voice and vision assistant for your Windows desktop</p>
<p align="center">English · <a href="README.zh-CN.md">简体中文</a></p>

![niko on Windows with the input bar expanded](assets/niko-windows.png)

Ask niko a question about your screen, give it a spoken instruction or type a task. The floating bar stays compact until you click the arrow. You can mute the microphone while niko finishes a task.

## Run on Windows

Use Windows 10 or 11 x64, Git and Python 3.11 or newer with Tk. Python 3.12 is recommended. In PowerShell, run

```powershell
git clone https://github.com/Randolph7/niko.git
cd niko
.\windows\install_windows.bat
.venv\Scripts\python.exe -m pip install --no-deps silero-vad
```

The source launcher enables live desktop control and starts listening. Hide sensitive information before starting it.

```powershell
.\windows\start_windows.bat
```

Click **›** and open **Settings → Model**. For an OpenAI-compatible vision endpoint, choose **HTTP VLM**, enter your server URL, model ID and API key, then select **Save and Apply**. The model must accept images. OpenAI Realtime and Gemini Live are also available. **Speech** lets you choose local or remote recognition. The local SenseVoice model downloads on first use.

## Controls

| Control | Action |
| --- | --- |
| Listening / Paused | Pause or resume the live session. Pausing releases the microphone and preserves the switch setting. |
| Microphone switch | Mute or unmute audio independently. Muting leaves the task and screen processing running. Unmuting does not resume a paused session. |
| › / ‹ | Expand or collapse manually. Draft text survives the switch. |
| Enter / Send | Submit a typed task. |
| Stop / Esc | Interrupt the current task. Press Esc twice to pause live monitoring. |
| Settings → Controls | Choose Windows or Android over ADB, adjust capture quality and toggle the virtual cursor. |

Long replies wrap and scroll inside the desktop work area. The [local web console](http://127.0.0.1:8790/console) is available while the backend runs.

## Privacy and development

The agent can send screenshots and instructions to your provider and operate the mouse and keyboard. Remote speech recognition and live audio services can also receive audio. The glass effect samples the area behind the bar locally. Keep keys in local settings or a Git-ignored `.env.local` file, and keep the backend on loopback.

Run the UI tests in an interactive Windows session.

```powershell
.venv\Scripts\python.exe -m pip install pytest pytest-asyncio
.venv\Scripts\python.exe -m pytest tests/test_windows_island.py
```

## Credits

niko is a Windows-focused fork of [MiniSkydive](https://github.com/MiG-NJU/MiniSkydive). The Python imports, protocol identifiers and existing settings paths retain their historical names for compatibility. See the [upstream documentation and benchmarks](https://github.com/MiG-NJU/MiniSkydive#readme) and [technical report](MiniSkydive_Technical_Report.pdf) for the original research and other platforms. The Windows UI shown above is specific to this fork.

[Apache License 2.0](LICENSE) · [Contributing](CONTRIBUTING.md)
