# YouTube Downloader

桌面版 YouTube 下载工具，基于 `customtkinter` + `yt-dlp`，支持下载视频或提取 MP3 音频。

## 功能说明
- 支持单条或多条 YouTube 链接批量下载
- 支持视频模式与音频模式切换
- 自动检测 `yt-dlp` 和 `ffmpeg`
- 支持 HTTP / HTTPS / SOCKS5 代理
- 提供实时日志、状态提示和进度反馈
- 程序启动后会弹出软件说明提示

## 启动提示
程序每次打开后会弹窗显示以下内容：

> 本软件由 ocean_liu 开发，供免费使用。  
> 如有代码开发需求，可以联系本人微信：oushen_liu。  
> 恭祝大家身体健康，万事如意。

## 本地运行
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

也可以直接运行 [run.bat](/D:/code/mini-program/youtube-download/run.bat)。

## 打包 EXE
项目已包含 PyInstaller 配置文件 [YouTubeDownloader.spec](/D:/code/mini-program/youtube-download/YouTubeDownloader.spec)，可直接执行：

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm YouTubeDownloader.spec
```

打包完成后，可执行文件位于：

- `dist\YouTubeDownloader.exe`

这是单文件 EXE，用户可直接双击运行。

## 代理示例
- `http://127.0.0.1:7890`
- `socks5://127.0.0.1:1080`

## ffmpeg 说明
- 优先尝试使用 `imageio-ffmpeg` 自带的 ffmpeg
- 若系统 PATH 中存在 `ffmpeg`，程序会自动识别
- 也可以在界面内手动指定 `ffmpeg` 可执行文件路径
- 支持使用环境变量 `FFMPEG_PATH`

## 注意事项
- 请遵守当地法律法规与目标网站服务条款
- 仅下载你有权下载、保存或分发的内容
- 默认启用断点续传、重试和分片重试等基础容错参数
