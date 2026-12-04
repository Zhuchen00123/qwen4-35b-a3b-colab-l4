# Qwen4-35B-A3B · Colab L4 部署与调优

本仓库保存 `Qwen/Qwen4-35B-A3B` 的 `unsloth/Qwen4-35B-A3B-GGUF:UD-Q5_K_M` 在 Google Colab L4 上的部署脚本、最终配置和实测结果。

## 最终配置

| 项目 | 值 |
|---|---|
| GPU | NVIDIA L4，23,034 MiB |
| 系统内存 | 52 GiB |
| 量化 | `UD-Q5_K_M` |
| 主体 / PLE / mmproj | 27.018 GB / 15.360 GB / 0.903 GB |
| 上下文 | 262,144 |
| KV cache | Q8_0 |
| MoE | `--cpu-moe --moe-cache-mib 12288 --moe-cache-cpu-share 0.0` |
| MTP | `draft-mtp`，depth 1 |
| Flash Attention | 开 |
| Batch / micro-batch | 2048 / 256 |
| CPU threads | 8 |
| PLE | CPU 常驻 RAM：`--lazy-mode off -ot per_layer_token_embd=CPU` |
| 视觉 | `mmproj-BF16.gguf` |
| 服务端口 | 8000（Colab 的 8080 被占用） |
| llama.cpp | `1.1.1-dev`，commit `9cc2807`，CUDA 13.0，sm_89 |

最终启动参数见 [config/final.env](config/final.env) 和 [scripts/start_server.sh](scripts/start_server.sh)。

## 实测结果

### 调优对比

所有数据均为同一台 Colab L4、`UD-Q5_K_M`、视觉开启、Q8_0 KV 的实测。速度列是 8 次短请求的中位数；最终验收为 12 次。

| 配置 | 上下文 | 专家缓存 | MTP | CPU share | 中位 tok/s | 峰值显存 |
|---|---:|---:|---:|---:|---:|---:|
| 基线 | 128K | 4 GiB | 1 | 0.25 | 17.42 | 10,660 MiB |
| 8 GiB 缓存 | 128K | 8 GiB | 1 | 0.25 | 26.54 | 14,756 MiB |
| 12 GiB 缓存 | 128K | 12 GiB | 1 | 0.25 | 36.16 | 18,852 MiB |
| 12 GiB，无 MTP | 128K | 12 GiB | 0 | 0.0 | 34.60 | 18,192 MiB |
| 12 GiB，share=0 | 128K | 12 GiB | 1 | 0.0 | 36.58 | 18,852 MiB |
| 14 GiB 缓存 | 128K | 14 GiB | 1 | 0.0 | 40.13 | 20,566 MiB |
| 15 GiB 缓存 | 128K | 15 GiB | 1 | 0.0 | 42.39 | 21,924 MiB |
| **最终：12 GiB + 256K** | **256K** | **12 GiB** | **1** | **0.0** | **40.64** | **21,318 MiB** |

15 GiB 缓存更快，但只剩约 1.1 GiB 显存余量；最终选择 12 GiB + 256K，给长上下文、视觉和突发请求留下更稳的余量。

### MTP 档位扫描

使用同一台 L4、`UD-Q5_K_M`、128K 上下文、12 GiB 专家缓存、`CPU_SHARE=0.0`、视觉开启，扫描 `--spec-draft-n-max 0/1/2/3/4`。每个档位 12 次短请求，llama.cpp commit `a274a39`。

| MTP depth | 客户端中位 tok/s | 服务端中位 tok/s | Draft 接受率 | 显存 | 结论 |
|---:|---:|---:|---:|---:|---|
| 0（关闭） | 37.93 | 44.74 | — | 18,192 MiB | 基线 |
| **1** | **41.53** | **50.49** | **91.97%** | **19,008 MiB** | **最快，保持默认** |
| 2 | 40.60 | 48.39 | 67.12% | 19,010 MiB | 略慢于 depth 1 |
| 3 | 38.06 | 44.85 | 49.78% | 18,988 MiB | 收益消失 |
| 4 | 34.37 | 39.27 | 40.85% | 18,990 MiB | 明显变慢 |

MTP 会改变实际生成路径：本轮 `temperature=0` 下，各 MTP 档位与关闭 MTP 的逐 token 输出均不一致；但中文、数学、代码、推理四类语义 smoke test 全部通过。原始结果与汇总见 [results/mtp](results/mtp)。

### 功能与质量验收

- 中文解释、数学验算、Python 代码、鸡兔同笼：输出正常，数学结果正确。
- 视觉：纯红图片被正确识别为“红色”。
- 长上下文：96,061 token 的盲检索测试通过，准确返回 `QWEN4-BLUE-9417`。
- 96K prompt 预填充：约 **337 tok/s**。
- 最终短请求解码：中位 **40.64 tok/s**，范围 **28.90–48.19 tok/s**。
- 最终资源：显存 **21,318 / 23,034 MiB**，服务进程 RSS 约 **41.76 GB**。

原始结果在 [results](results)：

- [最终短请求基准](results/bench-final.json)
- [256K 基准](results/bench-ctx256.json)
- [96K needle 测试](results/needle-96k.json)
- [视觉测试](results/bench-image.json)
- [4/8/12/14/15 GiB 缓存对比](results/bench-cache4.json)

## 一键部署

```bash
bash scripts/deploy_colab.sh
```

可选临时公网隧道：

```bash
START_TUNNEL=1 bash scripts/deploy_colab.sh
```

脚本会：

1. 在 `config/final.env` 指定的账号上申请 L4。
2. 上传脚本。
3. 编译 llama.cpp CUDA 并下载模型。
4. 生成 API key 到 `/content/qwen4-api.key`。
5. 按最终参数启动 `llama-server`。
6. 轮询 `/health`，可选启动带鉴权的 Cloudflare quick tunnel。

## 手动部署

```bash
# 1. 申请 L4
colab -a gpu1 new -s colab-qwen4 --gpu L4

# 2. 上传脚本后执行
colab exec -s colab-qwen4 -f scripts/remote_setup.py --timeout 0

# 3. 生成 API key
colab exec -s colab-qwen4 -f scripts/remote_tunnel.py --env ACTION=key --timeout 60

# 4. 启动最终服务
colab exec -s colab-qwen4 -f scripts/remote_server.py \
  --env ACTION=start --env WAIT=0 \
  --env CTX=262144 --env CACHE_MIB=12288 --env CPU_SHARE=0.0 \
  --env MTP_DEPTH=1 --env THREADS=8 --env BATCH_SIZE=2048 --env UBATCH_SIZE=256 \
  --env API_KEY_FILE=/content/qwen4-api.key --timeout 60

# 5. 查看状态 / 停止
colab exec -s colab-qwen4 -f scripts/remote_server.py --env ACTION=status --timeout 60
colab stop -s colab-qwen4
```

## 仓库结构

```text
config/final.env          最终非敏感配置
scripts/deploy_colab.sh   一键部署入口
scripts/remote_setup.py    编译 + 下载
scripts/start_server.sh    最终 llama-server 启动参数
scripts/remote_server.py   启动 / 停止 / 状态
scripts/remote_tunnel.py    API key + 临时 Cloudflare 隧道
scripts/bench_server.py     文本 / 视觉基准
scripts/needle_test.py      长上下文盲检索
scripts/run_tuning.sh       调优配置扫描
scripts/run_mtp_sweep.sh    MTP depth 0–4 扫描入口
scripts/remote_mtp_one.py   单档位远端基准
scripts/analyze_mtp.py      MTP 结果汇总
results/                   原始 JSON 实测结果
```

模型权重、API key、OAuth token 和任何凭据都不在本仓库中。Colab 会话与 `/content` 均为临时资源；使用结束后请执行 `colab stop -s colab-qwen4`。
