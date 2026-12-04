# 实测结果索引

| 文件 | 内容 |
|---|---|
| `bench-cache4.json` | 4 GiB 专家缓存基线，128K |
| `bench-cache8.json` | 8 GiB 专家缓存，128K |
| `bench-cache12.json` | 12 GiB 专家缓存，128K，CPU share 0.25 |
| `bench-cache12-share0.json` | 12 GiB 专家缓存，128K，CPU share 0.0 |
| `bench-cache12-nomtp.json` | 12 GiB 专家缓存，128K，关闭 MTP |
| `bench-cache14.json` | 14 GiB 专家缓存，128K |
| `bench-cache15.json` | 15 GiB 专家缓存，128K |
| `bench-ctx256.json` | 12 GiB 专家缓存，256K |
| `bench-final.json` | 最终配置验收，文本 12 次 |
| `bench-image.json` | 最终配置视觉验收，纯红图片 |
| `needle-96k.json` | 96,061 token 盲检索测试 |
| `mtp/summary.json` | MTP depth 0/1/2/3/4 速度、接受率、显存与一致性汇总 |
| `mtp/mtp-depth0.json` … `mtp/mtp-depth4.json` | 各 MTP 档位原始基准 |

所有请求均使用 `reasoning_effort=off`、`temperature=0`、`cache_prompt=false`。速度是客户端墙钟时间与 `usage.completion_tokens` 的比值；JSON 中同时保留服务端 `timings`。
