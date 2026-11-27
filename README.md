<div align="center">

# 🎙️ RayVoice4-Open

### 有时候，一句话已经想好了，手却还停在键盘上。

**让声音先走一步，把文字留给你决定。**

一个可以回听、编辑、接入语音识别服务的本机中文听写工作台，<br>
也是一场把声音判断过程摊开给你看的开源实验。

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![标准库](https://img.shields.io/badge/依赖-Python_标准库-20A786?style=for-the-badge)](#quickstart)
[![MIT License](https://img.shields.io/badge/License-MIT-E3A64B?style=for-the-badge)](LICENSE)
[![在线体验](https://img.shields.io/badge/GitHub_Pages-在线体验-2D8F83?style=for-the-badge&logo=github&logoColor=white)](https://raymortwinkle.github.io/RayVoice4-Open/)
[![中文宣传片](https://img.shields.io/badge/▶-中文宣传片-DB795E?style=for-the-badge)](https://raymortwinkle.github.io/RayVoice4-Open/media/promo.mp4)
[![Star](https://img.shields.io/badge/⭐-给项目一个_Star-7057A3?style=for-the-badge)](https://github.com/RayMorTwinkle/RayVoice4-Open)

[✨ 在线交互体验站](https://raymortwinkle.github.io/RayVoice4-Open/) · [🎬 观看中文宣传片](https://raymortwinkle.github.io/RayVoice4-Open/media/promo.mp4) · [🚀 3 分钟上手](#quickstart) · [📊 实测对比](#evaluation) · [🏗️ 核心架构](#architecture)

</div>

<div align="center">

[![点击观看 RayVoice4 中文宣传片：让声音成为文字](docs/media/showcase-1.png)](https://raymortwinkle.github.io/RayVoice4-Open/media/promo.mp4)

**▶ 点击封面，观看中文宣传片** · [打开在线声音实验室 ↗](https://raymortwinkle.github.io/RayVoice4-Open/)

<video controls playsinline preload="none" poster="docs/media/promo-cover.jpg" width="800">
  <source src="https://raymortwinkle.github.io/RayVoice4-Open/media/promo.mp4" type="video/mp4">
  你的浏览器暂不支持内嵌视频，请使用上方链接观看。
</video>

<sub>GitHub 的 README 可能不会显示内嵌播放器；点击封面或链接即可观看。</sub>

</div>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/media/showcase-2.png" alt="宣传片画面：放大时间轴，观察声音的能量分布" width="100%"><br><strong>🔍 放大时间轴</strong><br>看看声音的能量如何分布</td>
    <td align="center" width="50%"><img src="docs/media/showcase-3.png" alt="宣传片画面：RayVoice4-Open，让实验可以重做" width="100%"><br><strong>🧪 让实验可以重做</strong><br>打开源码，也打开判断过程</td>
  </tr>
</table>

## 💡 为什么做它？

💭 说话比打字快，但你或许不想让一段没听清的录音直接变成文字，更不想让键盘声也被当成一句话。

🎧 RayVoice4-Open 给你一张本机听写台：先录音、回听，再决定是否交给自己的语音服务转写；结果可以继续修改、复制。声音实验室还把真实样本和前后判断摆出来，让你亲耳听、亲自验证。

## ✨ 核心亮点

- 🎙️ **先听再发**：浏览器录音或导入 WAV，回听、下载，准备好了再手动发送转录。
- ✍️ **文字由你掌控**：识别结果追加到可编辑草稿；想试手感？离线示例会回放预置文本，方便体验编辑和复制。
- 🔌 **接入自己的语音服务**：通过兼容的 `/audio/transcriptions` 接口转写；本机工作台只监听回环地址。
- 🔎 **看见声音的判断**：本机能量分析给出提示，轻声或短词即使未被检测为持续能量，也可以手动发送。
- 🧪 **从样本到结果都能复查**：在线实验室可试听录音、查看新旧判断；评测脚本和逐条结果也在仓库里。
- 🪶 **启动轻巧**：Python 3.9+，工作台后端只用标准库。

<a name="architecture"></a>
## 🏗️ 工作原理

```mermaid
flowchart LR
    A[🎙️ 浏览器录音<br/>或导入 WAV] --> B[🎧 回听 / 下载]
    B --> C[🔎 本机能量分析<br/>signal_gate.py]
    C --> D[👆 用户决定发送]
    D --> E[🔌 自备兼容语音服务<br/>audio/transcriptions]
    E --> F[✍️ 结果追加到草稿<br/>编辑 / 复制]
    G[📝 离线预置示例] --> F
```

能量分析是提示，不会替你挡住发送。只有点击「发送转录」后，配置的服务才会收到录音；离线示例使用预置文本，并不进行语音识别。

<a name="evaluation"></a>
## 📊 实测改善：让键盘声少一点「抢话」

同一组输入，比较重构前后的能量门控判断：

| 测试项目 | Before | After | 结果怎么看 |
|:--|--:|--:|:--|
| 合成稀疏敲击误放行 | 30 / 30 | **0 / 30** | 这组短促敲击不再被放行 |
| 开发录音符合预期 | 1 / 2 | **2 / 2** | 键盘录音被拦截，普通话问候继续放行 |
| 独立录音符合预期 | 7 / 11 | **7 / 11** | 前后相同，四个英语短词仍被漏检 |
| 合成行为对照符合预期 | 40 / 40 | **40 / 40** | 这组对照结果保持不变 |

<details>
<summary><strong>📐 展开查看评测口径与限制</strong></summary>

- 合成敲击是工程测试向量，包含不同对齐和采样率，并非 30 段真实录音。开发录音曾用于选择规则；独立录音包括一段快速打字和一位说话人的十个英语数字。
- 两版均漏检 **one、three、seven、nine**。样本量与构成都不足以估算总体召回率；持续的非语音声音仍可能过门，轻声和短词也可能被漏掉。
- 这里比较的是能量门控，不是语音识别准确率。实验未测识别字错率、模型幻听率、线上延迟或改稿次数。
- 同机函数计时的中位数：IBM M2 打字由 **3.770 ms** 到 **2.051 ms**；计时不包含磁盘读取、模型、网络或前端渲染。
- [完整评测报告](docs/evals/refactor-1126-report.md) · [旧版逐条结果](docs/evals/artifacts/before.json) · [新版逐条结果](docs/evals/artifacts/after.json) · [计时原始数据](docs/evals/artifacts/timing.json)

</details>

<a name="quickstart"></a>
## 🚀 3 分钟本地跑起来

准备好 **Python 3.9 或更高版本**，在仓库根目录执行：

```sh
python3 app.py
```

在现代桌面浏览器打开终端显示的地址，然后：

1. 点击 **播放示例**，先体验预置文稿的编辑和复制，无需语音服务。
2. 点击 **开始录音**并允许麦克风权限，结束后回听或下载；也可导入单声道或双声道的 16 位 PCM WAV，最长 5 分钟、最大 24 MiB。
3. 想把录音转成文字？启动时通过 `--asr-base-url` 和 `--model` 配置自己运行的兼容服务，再点击 **发送转录**。运行 `python3 app.py --help` 可查看参数。

<details>
<summary><strong>🔐 关于服务、数据和功能边界</strong></summary>

- 兼容服务需提供 API 根地址下的 `/audio/transcriptions` 接口，并返回包含 `text` 的结果。远程服务使用 HTTPS；如需密钥，通过启动进程的 `RAYVOICE_ASR_KEY` 环境变量提供。点击发送后，配置的服务会收到录音。
- 本仓库不自带通用离线语音识别模型；要离线转写，需要另备本地模型和兼容服务。离线示例只是预置文本。
- 录音和草稿保存在当前会话中；需要留存时请下载 WAV 或复制文字。本版使用浏览器内草稿与复制，桌面版的全局热键和系统光标上屏不属于本开源工作台。
- 本机模型实测曾将「语音」识别成「魚因」；转写结果需要自己检查。[查看原始记录](docs/evals/artifacts/local-asr.txt)

</details>

## 📚 延伸阅读 & 许可

- ✨ [在线交互体验站](https://raymortwinkle.github.io/RayVoice4-Open/)：试听样本，看看声音如何被判断。
- 🎬 [中文宣传片](https://raymortwinkle.github.io/RayVoice4-Open/media/promo.mp4) · 📊 [完整评测报告](docs/evals/refactor-1126-report.md) · 🧾 [录音署名及许可](docs/evals/artifacts/fixtures/CREDITS.md)
- 👋 [Ray 的个人主页](https://raymor.top) · 📄 [MIT 代码许可](LICENSE)

项目代码采用 MIT 许可。第三方测试录音及衍生波形遵循各自条款；短片、封面、配音与品牌作为展示素材分发，代码许可证不授予参考声线的使用权。

<div align="center">

**如果你喜欢这场声音实验，欢迎点个 ⭐ Star，让更多人听见它。**

Made with curiosity · RayVoice4-Open

</div>
