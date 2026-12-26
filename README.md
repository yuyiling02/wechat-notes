# 微信摘记 v1.4

Windows 桌面聊天整理工具。使用 RapidOCR 在本地识别微信窗口文字，按日期筛选，支持 Codex、DeepSeek Flash 和 DeepSeek Pro。

## 使用

1. 从 [发布页](https://github.com/yuyiling02/wechat-notes/releases) 下载 Windows ZIP，解压后运行微信摘记.exe。
2. 只展开一个微信主窗口，最大化并选中会话。选择日期和翻页速度，点击「只读日期范围」。扫描时不要切换聊天。
3. 核对原文并删除敏感内容。日期根据屏幕时间标签推算，结果可能有错漏。
4. 在「AI 设置」选择服务。Codex 需要本机通过 npm 全局安装并登录的 Codex CLI 和 Node.js。DeepSeek 使用个人 API Key。
5. 打开「总结设置」，选择通用纪要、待办清单、客户跟进、群聊日报、项目复盘或自定义模板。保存后点「总结原文」。

## 数据与使用范围

在线总结会把原文和总结要求发送给所选服务商，可能消耗额度。请只处理有权使用的记录。自动翻页涉及微信界面自动化，可能受到平台限制。密钥通过 Windows DPAPI 加密保存，模板保存在本机，请勿在模板中填写密钥。

## 从源码运行

使用 Windows x64、Python 3.10 和 PowerShell，在项目根目录执行以下命令。

~~~powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\app.pyw
~~~

## 本地打包和自检

~~~powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m PyInstaller --windowed --onefile --noupx --name 微信摘记 --collect-submodules pkg_resources._vendor --collect-data rapidocr_onnxruntime --collect-binaries onnxruntime --hidden-import babel.numbers --hidden-import PIL._tkinter_finder src\app.pyw
(Start-Process .\dist\微信摘记.exe -ArgumentList '--self-test' -PassThru -Wait).ExitCode
~~~

自检使用模拟图片，检查 OCR、日期、速度切换和设置窗口。退出码 0 表示通过。分发时请保留第三方组件所需的许可说明。
