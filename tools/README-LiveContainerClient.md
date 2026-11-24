# LiveContainer Client（Windows）

双击 `启动 LiveContainer Client.bat` 启动。需要已安装带 Tkinter 的 Python 3；客户端仅依赖 Python 标准库。

在窗口上方填入设备 IP、端口和 LiveContainer 的 API Token，点击「连接」。之后可在「应用」页查看、安装与卸载应用，在「文件」页管理 `/private` 和 `/shared` 文件。

- 大文件上传、下载分块传输，不会整体载入内存。
- 设备地址、端口和日夜模式保存在用户目录的 `.lcapi-gui.json`；Token 不保存。
- 已启用 Windows 高 DPI 感知，字体尺寸由系统缩放处理。
- 若连接无响应，请确认 LiveContainer 正在前台且 HTTP API 已启用。

也可直接运行：

```powershell
py -3 .\LiveContainerClient.py
```
