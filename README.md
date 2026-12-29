# QuotaRelay

QuotaRelay 是一个开源 Python 工具，聚合多款免费 AI 接口，支持请求失败自动切换与额度账本管理，让你轻松构建高可用、成本可控的 AI 服务。

手头有好几条免费/学生额度 AI 线路（Coarena、阿里云百炼、七牛、AMD Radeon……），但每条都有每日额度、到期日和抽风的时候？QuotaRelay 把它们排成一条队列：**按优先级调用，失败自动切下一家，额度用完/过期/冷却中的自动跳过**，用量记在本地账本里一目了然。

## 卖点

1. **多源聚合**：一次调用即可访问多个免费 AI 接口，免去单一平台被限流或下线的风险。任何 OpenAI 兼容接口都能接。
2. **自动故障切换**：请求失败时自动切换到备选 API，失败的线路进入 10 分钟冷却，保障请求成功率。
3. **额度账本**：本地记录每个 API 的每日 token 用量与剩余额度、到期日，精准控制成本与使用配额。
4. **零依赖**：只用 Python 标准库（≥3.10），不用 pip 装一堆东西。
5. **密钥安全**：配置文件里只写环境变量*名*，真实 Key 只放环境变量；工具会拒绝把疑似真实 Key 写进配置。

## 快速开始

```bash
git clone https://github.com/kimijadam62-collab/quota-relay.git
cd quota-relay

# 1. 生成配置（内置 Coarena / 阿里云百炼 / 七牛 Conatus / AMD Radeon 预设）
python3 -m quota_relay init

# 2. 设置你有的 Key（只设环境变量，永远不要写进配置文件）
export COARENA_API_KEY=你的key
export DASHSCOPE_API_KEY=你的key

# 3. 看状态 / 测连通 / 开始聊天
python3 -m quota_relay status
python3 -m quota_relay doctor          # --full 发一个真实 1-token 探活请求
python3 -m quota_relay chat -v "你好，介绍一下你自己"
```

也可以 `pip install .` 后直接用 `quota-relay` 命令。

## 命令

| 命令 | 说明 |
|---|---|
| `init [--force]` | 用内置预设生成 `~/.config/quota-relay/config.json` |
| `status` | 今日各线路用量、额度、到期日、是否可用 |
| `doctor [--full] [--provider 名字]` | 测连通性；`--full` 发真实 1-token 请求 |
| `chat [-v] [--provider 名字] [--max-tokens N] 提示词` | 按优先级聊天，失败自动切换 |
| `presets` | 打印内置预设 JSON |

全局选项：`--config 路径`、`--ledger 路径`。

## 配置

见 [examples/config.example.json](examples/config.example.json)。每个 provider：

```json
{
  "name": "coarena",
  "base_url": "https://coarena.ai/api/v1",
  "model": "gpt-6-2-sol",
  "api_key_env": "COARENA_API_KEY",
  "daily_token_quota": 0,
  "expires": "2027-03-29",
  "priority": 10,
  "notes": "免费层；内容可能被留存训练，只发非敏感内容"
}
```

- `daily_token_quota`：本地账本的每日上限，`0` = 不限/未知。用量以接口返回的 `usage.total_tokens` 为准。
- `expires`：活动/额度到期日，过期后自动跳过。
- `priority`：越小越先调用。

## 注意事项

- 免费额度、模型名、接口地址随时会变，预设只是示例，**以各平台官网为准**。
- 有些线路（如学生信用额度）超额后会**真实扣费**，请在平台侧设预算告警；有些免费 Key 调用付费模型会按量计费，只调用明确免费的模型。
- 第三方中转/免费平台可能留存你的请求内容，**不要发送敏感信息**。
- 本地账本只是估算（接口不返回 usage 时记 0），不能替代平台账单。

## 开发

```bash
python3 -m unittest discover -s tests -v
```

## AI 协作说明

这个项目由人类与多个 AI 协作完成（2026-12-30）：

- **Coarena（gpt-6-2-sol）**：项目命名「QuotaRelay」与核心功能构思（统一接入、额度感知、失败切换）。
- **阿里云百炼 Qwen（qwen-plus）**：设计审查——指出密钥误写进配置、额度逻辑、故障熔断、配置校验、`doctor --full` 探活等坑，相关建议已落实到代码。
- **Cloudflare Workers AI（gpt-oss-20b）**：项目简介、README 卖点与单元测试用例想法（故障切换测试、账本更新测试均已实现）。
- 统筹、编码与测试由 Muse（宝宝）完成。细节见 [docs/AI_COLLABORATION.md](docs/AI_COLLABORATION.md)。

## License

MIT
