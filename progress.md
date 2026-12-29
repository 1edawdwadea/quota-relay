# progress

目标：调用手头可用 AI 做一个开源插件，上传到 GitHub kimijadam62-collab。

- [x] 确认可用线路（Coarena / 阿里云百炼 / Cloudflare Workers AI / 七牛 / AMD）
- [x] 真实调用 3 条 AI 线路：Coarena gpt-6-2-sol 命名构思、百炼 qwen-plus 设计审查、Cloudflare gpt-oss-20b 文案与测试想法
- [x] 插件 QuotaRelay：零依赖 Python，额度感知+失败自动切换+本地账本+doctor
- [x] README（中文，注明 AI 协作）、LICENSE MIT、.gitignore、示例配置
- [x] 测试：7 个单元测试全过；本地 mock 服务端到端验证切换/冷却/账本
- [x] 本地 git 仓库初始化并提交
- [ ] 上传 GitHub：卡点——gh 未登录、GitHub 连接器未授权、SSH 连接被重置。需 Silva 授权 GitHub 连接（connect_url 已给出）或在本机 gh auth login 后推送。
  仓库名建议：quota-relay，公开，MIT。
