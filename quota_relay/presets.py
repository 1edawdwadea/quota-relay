"""Known free / student-quota OpenAI-compatible providers.

Endpoints and quotas change often — always re-check the provider's
official page before relying on a preset. Quotas here are examples
for the local ledger, not guarantees.
"""

PRESETS = [
    {
        "name": "coarena",
        "base_url": "https://coarena.ai/api/v1",
        "model": "gpt-6-2-sol",
        "api_key_env": "COARENA_API_KEY",
        "daily_token_quota": 0,
        "priority": 10,
        "notes": "Free tier $1/day at time of writing; content may be retained for training — non-sensitive only.",
    },
    {
        "name": "aliyun-bailian",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "api_key_env": "DASHSCOPE_API_KEY",
        "daily_token_quota": 0,
        "priority": 20,
        "notes": "Student credit / free trial quota; overspend bills your account — set a budget alert.",
    },
    {
        "name": "qiniu-conatus",
        "base_url": "https://api.qnaigc.com/v1",
        "model": "qiniu/conatus-free",
        "api_key_env": "QINIU_API_KEY",
        "daily_token_quota": 100_000_000,
        "priority": 30,
        "notes": "Free model only — other models on the same key may be pay-as-you-go.",
    },
    {
        "name": "amd-radeon",
        "base_url": "https://developer.amd.com.cn/radeon/api/v1",
        "model": "DeepSeek-V4.1-Flash-1214",
        "api_key_env": "AMD_RADEON_API_KEY",
        "daily_token_quota": 0,
        "priority": 40,
        "notes": "Daily free points during the new-user activity; check current terms.",
    },
    {
        "name": "custom-example",
        "base_url": "https://example.com/v1",
        "model": "your-model",
        "api_key_env": "EXAMPLE_API_KEY",
        "daily_token_quota": 0,
        "priority": 100,
        "notes": "Any OpenAI-compatible endpoint works.",
    },
]
