# Recreate the captures · 重新采集

[Guide](README.md) · [中文说明](README.zh-CN.md)

Run these optional steps from the hub after cloning the `replay` route into `../work`. The checked setup uses Linux x86-64, Python 3.13.2, CPU wheels and Node 24.15.0. Use three separate environments because the upstream projects pin different PyTorch versions. Package installation needs network access. The experiments use local models and local processes only.

在总仓库执行以下可选步骤。先将 `replay` 路线克隆到 `../work`。实测环境为 Linux x86-64、Python 3.13.2、CPU 版 PyTorch 和 Node 24.15.0。三个项目锁定不同的 PyTorch 版本，需要隔离环境。安装依赖时需要网络，采集只使用本地模型与进程。

```sh
set -e
root=$(cd ../work && pwd)
tmp=$(mktemp -d)
echo "$tmp"
for env in peft dcp trl; do python3 -m venv "$tmp/$env"; done
cpu=https://download.pytorch.org/whl/cpu
"$tmp/peft/bin/python" -m pip install --only-binary=:all: --extra-index-url "$cpu" 'torch==2.16.0+cpu'
"$tmp/peft/bin/python" -m pip install --only-binary=:all: -r "$root/lean-lora/requirements-peft.txt"
"$tmp/dcp/bin/python" -m pip install --only-binary=:all: --extra-index-url "$cpu" \
  'torch==2.10.0+cpu' 'numpy==2.3.5' -r "$root/lean-resharding/requirements-hf.txt"
"$tmp/trl/bin/python" -m pip install --only-binary=:all: --index-url "$cpu" 'torch==2.8.0+cpu'
"$tmp/trl/bin/python" -m pip install --only-binary=:all: \
  -r "$root/lean-seq-packing/requirements-sft.txt" 'safetensors==0.7.0' 'numpy==2.3.5'
for env in peft dcp trl; do "$tmp/$env/bin/python" -m pip check; done

./integrations/training/capture.sh "$root" "$tmp/peft/bin/python" "$tmp/dcp/bin/python" \
  "$tmp/trl/bin/python" "$tmp/training"
evm="$root/lean-wallet-calls/integration/evm"
npm ci --prefix "$evm" --include=dev --include=optional --ignore-scripts --no-audit --no-fund
# Only on older Linux x86-64 hosts with glibc < 2.35
# python3 "$evm/prepare-libc.py"
node integrations/wallet/capture.mjs "$root" "$tmp/wallet"

python3 -m factory.implementation --root "$root" --training "$tmp/training" \
  --wallet "$tmp/wallet" --out "$tmp/results.json"
cmp "$tmp/results.json" evidence/implementation.json
diff -qr integrations/training/fixtures "$tmp/training"
diff -qr integrations/wallet/fixtures "$tmp/wallet"
```

The two recaptures matched byte for byte here. Different hardware or dependency versions may change floating-point results or serialization. Inspect any difference before replacing a fixture. The optional libc helper verifies a pinned Debian package and extracts a private loader for Anvil under `node_modules`.

本环境连续采集两次，文件逐字节相同。硬件或依赖版本变化可能影响浮点结果与序列化。出现差异时应先核对内容。旧版 glibc 的可选脚本会核验固定的 Debian 包，在 `node_modules` 中为 Anvil 提取独立加载器。

For a local rerun of the larger project suites, keep the same shell variables. Each project can also run its default test suite without these Python and Node dependencies.

保留同一终端里的变量即可继续运行单仓的真实集成测试。单仓默认的离线套件无需这些 Python 和 Node 依赖。

```sh
(cd "$root/lean-resharding" && PYTHON="$tmp/dcp/bin/python" ./scripts/check.sh --hf)
(cd "$root/lean-resharding" && PYTHON="$tmp/dcp/bin/python" ./scripts/check_optimizer.sh --torch)
(cd "$root/lean-seq-packing" && PYTHON="$tmp/trl/bin/python" ./scripts/check.sh --sft)
(cd "$root/lean-wallet-calls" && node integration/evm/replay.mjs)
```
