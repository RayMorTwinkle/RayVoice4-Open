# RayVoice4-Open · 本机中文听写台

打开浏览器，录一句话，回听后再决定是否转写。你可以使用离线样例体验改稿和复制，也可以接入自己运行的语音识别服务。工作台的 Python 后端只监听本机回环地址。

[![RayVoice4 中文短片封面](docs/media/promo-cover.jpg)](docs/media/promo.mp4)

[播放中文短片](docs/media/promo.mp4) · [声音实验室](docs/index.html) · [完整评测](docs/evals/refactor-1126-report.md)

## 第一次听写

在本仓库根目录，用 Python 3.9 或更高版本运行。工作台只依赖标准库。

```sh
python3 app.py
```

Windows 也可运行 `py -3 app.py`。在现代桌面浏览器打开终端显示的地址，默认是 `http://127.0.0.1:8765`。端口被占用时使用 `--port 8766`。

1. **播放示例**会逐字写入预置文稿，适合先试编辑与复制。此步骤可以离线完成。
2. **开始录音**会请求麦克风权限。结束时，采集线程交付尾部样本，页面提供 WAV 回听和下载。也可以导入已有的单声道或双声道、16 位 PCM WAV。每段最多五分钟、24 MiB。
3. **发送转录**把当前 WAV 交给启动时指定的服务，结果追加到已有文稿。页面显示本机能量分析，轻声或短词也可手动送转录。录音和草稿放在当前会话中，需要留存时使用下载或复制。

## 接自己的语音服务

下例假设兼容服务已在本机 8000 端口运行，并部署了名为 `whisper-1` 的模型。按实际服务填写 API 根地址与模型名。

```sh
python3 app.py --asr-base-url http://127.0.0.1:8000/v1 --model whisper-1
```

工作台通过 multipart 请求调用该根地址下的 `/audio/transcriptions`，读取返回的 `text`。远程服务使用 HTTPS。需要密钥时，从自己的终端或密钥管理器向启动进程注入 `RAYVOICE_ASR_KEY`。浏览器只看到服务地址与模型名；点击发送后，配置的服务会收到录音。离线示例仅回放预置文本，通用离线语音识别需要另备本地模型。

本机 whisper.cpp 实测中，合成普通话末尾的“下午三点”被写成了“下午3點”，“语音”被写成了“魚因”。日志保留了原始结果。[模型、输入指纹与浏览器结果](docs/evals/artifacts/local-asr.txt) · [可选模型复测脚本](docs/evals/artifacts/local_asr_probe.py)

## 为什么附带两段键盘录音？

一次短促的敲击能把整帧的平均能量拉高。旧版对越线帧全额计时，多个按键于是可能凑够语音时长。本次将背景估计与活动计时分开，按实际样本数累计，并检查是否出现至少一段持续声。

| 在相同的输入上运行 | 旧版 | 新版 |
|---|---:|---:|
| 30 条合成稀疏敲击中的误放行 | 30 | 0 |
| 开发录音符合预期 | 1 / 2 | 2 / 2 |
| 独立录音符合预期 | 7 / 11 | 7 / 11 |
| 合成行为对照符合预期 | 40 / 40 | 40 / 40 |

第一段机械键盘录音从放行变为拦截，第二段快速打字前后都被拦截。十个单人英语短词中，两版漏掉了相同的四条。完整报告给出逐条结果、门控耗时及限制。[评测报告](docs/evals/refactor-1126-report.md)

## 验证与开发

```sh
python3 -m unittest discover -s tests
node --test tests/capture.test.mjs
python3 docs/evals/artifacts/verify.py signal_gate.py
```

浏览器界面位于 `client/`，采集与 WAV 编码位于 `client/capture.mjs` 与 `client/pcm-worklet.js`。本机路由、音频校验与 ASR 适配在 `app.py`，能量判断在 `signal_gate.py`。桌面产品的全局热键和系统光标上屏属于独立的私有桌面版；本版使用浏览器内草稿与复制。

`docs/` 是零构建静态站。可直接查看其中的 `index.html`，也可用以下命令预览声音实验室，打开 `http://127.0.0.1:8080`。发布 GitHub Pages 时选择 `main` 分支的 `/docs` 目录。

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory docs
```

## 许可与素材

项目代码采用 MIT。第三方测试录音及由它们衍生的波形按各自条款提供。短片、封面、配音与品牌作为项目展示素材分发，代码许可证不授予对参考声线的使用权。[代码许可](LICENSE) · [录音署名及许可](docs/evals/artifacts/fixtures/CREDITS.md)
