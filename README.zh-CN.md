<p align="center"><img src="web/icon-192.png" width="76" alt="QwenTrans 打开的书本图标"></p>
<h1 align="center">QwenTrans</h1>
<p align="center"><strong>一款中英词典和翻译工具，可在桌面、终端和 iPhone 上使用。</strong></p>
<p align="center">
  <a href="https://youngcius.github.io/qwen-mt/">打开网页版</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#构建安装包">构建安装包</a> ·
  <a href="LICENSE">MIT 许可证</a>
</p>
<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong></p>

![QwenTrans 桌面版查询「余晖」，显示读音、英文词义和双语例句](docs/images/desktop-dictionary.png)

输入 **余晖**，可以查到 *afterglow*、读音和双语例句。粘贴一句话或一段文字，
就能得到译文。默认的 **Auto** 会根据输入选择模式，也可以手动选择 **Word** 或 **Text**。

| 模式 | 输出 | 模型 |
| --- | --- | --- |
| **Word** | 读音、按词性分组的释义和例句 | `qwen3.8-flash` |
| **Text** | 对句子或段落做中英双向流式翻译 | `qwen-mt-plus` |

自动模式下，无标点、无换行的一个或两个拉丁字母单词，或不超过四个汉字的输入，
会进入词典模式。工具会识别输入语言，将中文翻成英文，或将英文翻成中文。

## 快速开始

用 `python -m venv .venv` 创建虚拟环境，再按平台激活并安装依赖。

```bash
# macOS / Linux
source .venv/bin/activate
python -m pip install -r requirements.txt
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

在启动桌面版或命令行版的环境里，将 `DASHSCOPE_API_KEY` 设置为你自己的
[阿里云百炼 API Key](https://help.aliyun.com/zh/model-studio/get-api-key)。

### 桌面版

```bash
python translator_gui.py
```

左侧输入，右侧阅读。界面跟随系统的浅色或深色模式。按 **Cmd/Control + Enter**
查询或翻译，**Cmd/Control + Shift + C** 复制结果，**Esc** 停止请求或清空。

如果已将 macOS 版安装到「应用程序」，在配置过 API Key 的终端里启动：

```bash
/Applications/QwenTrans.app/Contents/MacOS/QwenTrans
```

### 命令行版

```bash
python translator.py                               # 进入交互模式
python translator.py 余晖                           # 查词
python translator.py "The lake was still at dusk."   # 翻译句子
python translator.py :en 卷                        # 指定输出英文
python translator.py :d look forward to            # 强制使用词典模式
```

`:en` 和 `:zh` 用来指定输出语言，`:d` 强制查词，`:t` 强制翻译。
译文通过管道传给其他命令时会输出纯文本。比如在 macOS 上可以运行
`python translator.py "Hello, world" | pbcopy`，直接把译文放进剪贴板。

### 网页版与 iPhone

<p align="center"><img src="docs/images/mobile-translation.png" width="360" alt="QwenTrans 手机网页版展示中文句子及英文译文"></p>

打开[网页版](https://youngcius.github.io/qwen-mt/)，按提示输入你自己的 Key。
Key 保存在当前浏览器里，请求由浏览器直接发往阿里云百炼。iPhone 上可以在
Safari 里选择 **分享 → 添加到主屏幕**。主屏幕版与 Safari 分开存储 Key。

手机上按回车即可查词或翻译，桌面浏览器支持同样的键盘快捷键。书签或快捷指令可以用
`?q=<文本>` 传入内容。要在本机运行网页，执行
`python -m http.server -d web 8000`，再打开 `http://localhost:8000`。

## 构建安装包

```bash
./scripts/build_macos.sh 0.2.2
```

macOS 构建生成 `dist/QwenTrans.app` 和 `release/QwenTrans-0.2.2-macOS.dmg`。

```powershell
.\scripts\build_windows.ps1 -Version 0.2.2
```

Windows 构建生成 `dist\QwenTrans`。如果已安装 Inno Setup 并将 `iscc`
加入 `PATH`，还会生成 `release\QwenTrans-Setup-0.2.2-Windows.exe`。

## 项目结构

- `translator_core.py` 提供两个 Python 客户端共用的模式判断、提示词和流式请求。
- `translator.py` 和 `translator_gui.py` 分别是命令行版和桌面版。
- `web/` 是静态网页。推送到 `master` 并修改该目录时，GitHub Pages 会自动部署。

安装 Pillow 后，可运行 `python scripts/make_icon.py`，从图标源图重新生成 macOS
和主屏幕图标。页面截图使用实际界面和示例响应。

## 许可证

QwenTrans 采用 [MIT 许可证](LICENSE)。
