# 测试录音与许可

本目录的第三方录音按各自条款分发。两个评测版本读取完全相同的 WAV。每条解码后 PCM 的 SHA-256 见相邻目录的 before.json 和 after.json。

| 文件 | 作者与原始录音 | 许可 | 本次处理 |
|---|---|---|---|
| keyboard.wav | Anonimski · [IBM M2 sound](https://commons.wikimedia.org/wiki/File:IBM_M2_sound.ogg) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 完整录音下混单声道，重采样为 16 kHz、16 位 PCM |
| greeting.wav | Wyang · [Zh-cmn-你好嗎](https://commons.wikimedia.org/wiki/File:Zh-cmn-%E4%BD%A0%E5%A5%BD%E5%97%8E.opus) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | 同上，转换后的录音和由此绘制的波形沿用同一许可 |
| typing.wav | Yuyudevil · [Keyboard noise](https://commons.wikimedia.org/wiki/File:Keyboard_noise.ogg) | 作者声明为公有领域 | 同上 |
| digits/*_jackson_0.wav | Free Spoken Digit Dataset，Jackson 的数字 0 至 9 各取第零条 · [v1.0.10 源文件](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10/recordings) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | 原 WAV 原样分发，波形预览沿用同一许可 |

三个 Commons 来源均用 FFmpeg 转换。可将输入下载至本机，在空目录运行以下命令。项目已附转换结果，正常复测无需联网或安装 FFmpeg。

```sh
ffmpeg -i input.ogg -map_metadata -1 -ac 1 -ar 16000 -c:a pcm_s16le output.wav
```
