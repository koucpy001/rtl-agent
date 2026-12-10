# Patches：TASK_ID

本目录只存放 debug patch，不直接改 RTL/TB。

## 约定

- 每个 patch 一个文件或目录，命名 `<FAIL-ID>-<short>.patch`。
- 每个 patch 必须附带：失败 ID、根因、影响文件、回归命令、owner。
- patch 由对应 owner 应用；debug-engineer 不直接写 RTL/TB。
- 应用后必须重跑失败 seed 和 smoke，再更新 `failures.yaml`。
