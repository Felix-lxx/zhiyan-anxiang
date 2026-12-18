# 本地千问语音与决策模型

Windows 开发环境使用独立进程运行 Qwen3-ASR-0.6B、Qwen3-TTS-12Hz-0.6B-CustomVoice 和 Qwen3-4B-Instruct-2507。普通和深度聊天继续使用原有网关。

在仓库根目录运行以下命令。首次准备需要 Python、Hugging Face CLI 和网络。准备脚本锁定模型修订与运行版本，并核对权重 SHA-256。缓存和运行日志存入 Git 忽略的 `tmp/`，启动和自检可以离线运行。

```powershell
./scripts/qwen-local.ps1 Prepare
./scripts/qwen-local.ps1 Start
./scripts/qwen-local.ps1 Check
```

本机测试使用 CPU，语音环境各用四线程，决策模型用 llama.cpp 五线程。停止由脚本启动的进程可执行 `./scripts/qwen-local.ps1 Stop`。

```dotenv
SPEECH_PROVIDER=qwen_local
SPEECH_ASR_URL=http://127.0.0.1:18091
TTS_PROVIDER=qwen_local
SPEECH_TTS_URL=http://127.0.0.1:18092
SPEECH_TTS_SPEAKER=Vivian
DECISION_SOLVER=ortools_cp_sat
DECISION_INTENT_URL=http://127.0.0.1:18093
DECISION_INTENT_MODEL=Qwen/Qwen3-4B-Instruct-2507
DECISION_INTENT_REVISION=ae44f08e1392f39c0e474af10c3ff8355c8b6688
```

应用从根目录 `.env` 读取这些回环地址。配置后重启后端。容器内的回环地址指向容器自身，本机启动的推理进程适用于直接在 Windows 运行的后端。

目标计划可启用本地千问。先确认识别出的楼栋、楼层和禁用出口，再根据当前场次由约束求解和仿真生成候选。千问只归纳已通过校验的候选，审批仍走原流程。本地服务不可用时，目标计划可继续使用规则解析和约束求解。

## 录音与播报

在助手的场景对话或目标计划中点击语音输入。浏览器采集音频，结束识别后把文字填入草稿，用户编辑后再发送或生成方案；不自动执行命令。取消录音不上传音频，关闭或切换视图释放麦克风。

听写结束后会高亮门名、楼层、人数和否定词，请在草稿中核对。千问语音播报通过鉴权的 `POST /api/v1/speech/synthesize` 返回单声道 WAV 与实际采样率。聊天朗读、执行摘要和演练告警共用播报队列。启用演练声音后，新的巡检确认、超时起火和注入告警优先播报。开始录音时暂停，结束后可以继续播放。千问合成不可用时，工作台会标注并尝试使用设备语音。

## 讯飞兼容配置

如需沿用已有讯飞账号，在本地、被 Git 忽略的 `.env` 设置并重启后端：

```dotenv
SPEECH_PROVIDER=xfyun_iat_v1
SPEECH_APP_ID=<app-id>
SPEECH_API_KEY=<local-key>
SPEECH_API_SECRET=<local-secret>
```

停用使用 `SPEECH_PROVIDER=disabled`。Compose 显式传入这些字段；修改后需重新创建后端容器。供应商账号须具备相应能力；已配置不代表可用额度或识别效果已经验收。

## 采集与接口

麦克风要求可信 HTTPS 或本机地址，以及 AudioWorklet。普通局域网 HTTP 页面不能据此承诺手机可录音。采集后重采样为 16kHz、16 位小端单声道 PCM，最长 30 秒。

接口为 `GET /api/v1/speech/status` 与 `POST /api/v1/speech/transcribe`。后端要求登录、限制账号并发与请求频率、接受有限大小的 PCM；签名和供应商连接 URL 不返回前端。音频在内存处理，不写入项目数据库或文件。

转写处理动态替换、取消、超时、无内容及上游失败；识别字数超限需用户缩短。已经上传的音频可能已被供应商处理，取消等待不撤销此前服务调用。

本地三套模型与运行时的来源如下。千问权重与 GGUF 衍生权重使用 Apache 2.0，llama.cpp 使用 MIT 许可证。
[ASR 官方实现](https://github.com/QwenLM/Qwen3-ASR) · [TTS 官方实现](https://github.com/QwenLM/Qwen3-TTS) · [官方指令权重](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) · [GGUF Q4_K_M](https://huggingface.co/bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF) · [llama.cpp](https://github.com/ggml-org/llama.cpp)

讯飞协议细节可查阅 [讯飞文档](https://www.xfyun.cn/doc/spark/spark_zh_iat.html)。
