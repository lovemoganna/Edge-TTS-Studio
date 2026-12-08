# Edge TTS Studio

中文旁白合成与音色试听工具。无需本地 GPU 或 API Key；使用 [edge-tts](https://github.com/rany2/edge-tts) 调用 Microsoft Edge 在线语音服务（非官方接口，可能限流或停止工作，须遵守服务条款）。

## 网页使用

1. 打开 [合成工作流](https://github.com/lovemoganna/Edge-TTS-Studio/actions/workflows/synthesize.yml)。
2. 点击 Run workflow，填写文稿、音色、语速、音调、音量。默认 `all-female` 自动枚举当前 zh-CN 女声音色。
3. 打开本次运行，下载 `edge-tts-audio` Artifact ZIP。解压后打开 index.html 即可试听、下载各 MP3；report.json 记录逐项检测结果。

**这是公开仓库。不要输入个人信息、公司内部文稿或其他敏感内容。** 手动输入及产物可能公开。自动测试只使用固定公开示例。产物保留 3 天；不提交音频到 Git 历史。

## 本地使用（可选）

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python scripts/synthesize.py
```

需要 PATH 中的 ffmpeg、ffprobe。可用环境变量 TTS_TEXT、TTS_VOICE、TTS_RATE、TTS_PITCH、TTS_VOLUME 配置。音色由服务实时枚举。每个音色使用同一文本和参数；不强行修改响度，报告实际测量值。未通过解码或静音检测的音频不标记为成功。任何失败均保留报告和其他有效样本。自然度、准确发音和韵律须人工试听或另行 ASR 验证，信号检测不能代替。

当前版本不是独立实时网站。ChatGPT 可经受权 GitHub 连接器提交任务并取得音频。

## 质量验收 v2

原始 MP3 不修改。每个样本增加 -20 LUFS 匹配 WAV（真峰值上限 -1 dBTP），audition.json 记录实际响度。ASR 使用 CPU faster-whisper/base，不调用付费 API，按忽略标点的字错误率 CER ≤ 5% 初筛，asr.json 留存转录。未达标会使工作流失败并保留音频和报告，不自动覆盖或重试。ASR 可能误识别，不能代替人工试听。

## ChatGPT 自动提交入口（公开文稿）

仓库所有者可通过 GitHub Issue 创建语音任务：标题 `TTS: all-female` 或 `TTS: zh-CN-XiaoxiaoNeural`，正文仅放公开旁白。仅处理所有者本人新建的 Issue；禁止输入敏感内容。到 Actions 查看对应 issues 事件的运行和 Artifact。无须向浏览器暴露 GitHub Token。此入口依赖 GitHub 的实际事件投递。

### 中文 ASR 评分口径

保留原始转录和 raw_cer；使用 OpenCC t2s 对参考文稿及转录统一简体，再计算忽略标点、空白的 CER。不忽略真实词语差异。CER ≤ 5% 仅代表初筛通过，任何非零 CER 都需人工复核；自然度、发音、情绪仍须人工试听。Issue 入口只处理公开文稿。

复用入口见 [SKILL.md](SKILL.md)。

## 网页执行器任务入口

新增 `requests/<稳定任务ID>.json` 的仅创建入口。一次提交仅允许新增一份任务 JSON，由所有者 push 触发独立工作流。固定任务 ID 不可覆盖；结果未知时只回读原路径，不另起 ID。使用任务提交 commit SHA 查找唯一 push run，request.json 绑定任务 ID、提交、原始请求及文稿哈希。**文稿会永久留在公开 Git 历史中，只允许明确授权公开的文稿。** 旧 Issue/手动入口保持兼容。单个 GitHub Actions run 被人工重跑仍可能重新合成，不保证服务端 exactly-once。
