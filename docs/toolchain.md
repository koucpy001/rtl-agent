# 工具链安装与验证

## 固定版本

| 组件 | 版本/来源 |
|---|---|
| OSS CAD Suite | release `2026-12-08`，asset `oss-cad-suite-linux-x64-20261208.tgz` |
| SHA-256 | `bc7a32cd11a494863282267031187fea70ea00b1e5beb8b5554d18d5edec99c3` |
| Python | 3.12.3 |
| cocotb | 2.1.0 |
| pytest | 9.2.0 |
| PyYAML | 6.0.4 |

版本记录在 `toolchain.lock`；Python 精确版本在 `requirements.lock`。

## 安装

```bash
scripts/fetch_oss_cad_suite.sh
scripts/setup_python.sh
source scripts/env.sh
python -m rtlctl toolcheck
```

## 下载通道记录

- OSS CAD Suite：GitHub release 直连；`aria2c -x 16 -s 16` 多连接。单连接实测约 70–77 KB/s，多连接首段可达约 29 MB/s，但尾段会降速。
- Python 包：腾讯 PyPI 镜像**没有 cocotb**（`from versions: none`），本次改用官方 `https://pypi.org/simple`；其余包可继续走镜像。
- 不使用未经验证的第三方镜像 URL。

## 校验

```bash
sha256sum tools/downloads/oss-cad-suite-linux-x64-20261208.tgz
```

必须与 `toolchain.lock` 中的 digest 一致。GitHub release API 的 asset `digest` 字段是官方来源。

## 已知问题

### 断点续传导致 gzip 损坏

第一次下载先用 `curl` 取了部分文件，再用 `aria2 -c` 续传，最终大小正确但 sha256 不匹配，`tar` 报 `invalid compressed data--format violated`。

处理：删除目标文件和 `.aria2` 控制文件，用 aria2 从零下载，先校验 digest 再解压。不要在不同下载器之间混用部分文件。

### iverilog 版本探测

`iverilog --version` 返回 `invalid option`；`tool_version` 会跳过错误行，改用 `-V` 的有效输出。

### 解压目录

`fetch_oss_cad_suite.sh` 默认解压到项目上一级的 `tools/oss-cad-suite`。`rtlctl` 会自动探测：

```text
<project_root>/../tools/oss-cad-suite/bin
```

也可以显式设置 `OSS_CAD_SUITE_BIN`。

## 最小验证

```bash
source scripts/env.sh
python -m rtlctl toolcheck
verilator --version
yosys -V
sby --help >/dev/null && echo sby-ok
iverilog -V | head -1
```

`toolcheck` 中 `verilator`、`iverilog`、`yosys`、`sby` 不应为 `missing`。
