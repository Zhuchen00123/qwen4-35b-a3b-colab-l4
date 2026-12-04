# MTP depth 扫描

同一台 Colab L4、`UD-Q5_K_M`、128K 上下文、12 GiB 专家缓存、`CPU_SHARE=0.0`、视觉开启。每个档位 4 类 prompt × 3 次，`max_tokens=256`、`temperature=0`、`reasoning_effort=off`、`cache_prompt=false`。

| depth | client median tok/s | server median tok/s | acceptance | VRAM MiB | RSS GiB |
|---:|---:|---:|---:|---:|---:|
| 0 | 37.927 | 44.738 | — | 18,192 | 39.69 |
| 1 | 41.528 | 50.494 | 0.91966 | 19,008 | 41.15 |
| 2 | 40.602 | 48.390 | 0.67123 | 19,010 | 41.18 |
| 3 | 38.062 | 44.850 | 0.49781 | 18,988 | 41.19 |
| 4 | 34.370 | 39.269 | 0.40845 | 18,990 | 41.21 |

结论：depth 1 最快；depth 2 开始接受率下降，depth 3/4 净收益为负。MTP 与关闭 MTP 的逐 token 输出不一致，但四类语义 smoke test 均通过。
