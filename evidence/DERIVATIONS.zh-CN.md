# 定理实际使用了哪份证据？

[English](DERIVATIONS.md) · [逐项审阅前提](PREMISES.zh-CN.md) · [163 条记录](derivations.json) · [从证书读回输入](READBACK.zh-CN.md) · [改变输入](VARIANTS.zh-CN.md)

[这组小例子](../tests/derivations/FactoryReplay.lean)里，`pairSelect` 先构造了一对证明，第一份应用了库定理，最后却返回第二份。`pairLive` 返回第一份。两者证明了同一个真等式，都通过内核检查。只有后者通过登记的见证得到了结果。

## 追踪一份缓存记录

在可信的总仓中运行。需要 Git、开启断言的 Python 3.11 或更新版本，以及[锁定版本的 Lean](../lean-toolchain)、Lake 和 `leanchecker`。克隆命令只复用版本匹配且工作区干净的目录。

```sh
python3 factory.py --root .. clone lean-seq-packing --https
python3 -S -m factory.derivations --root .. --check lean-seq-packing
```

查看输出中的 `kv-decode/R1`。原文件为 `examples/kv/swap.json`，原始字节和新签发的 Lean 源码各有自己的摘要。编译后的 `KVReplay.result` 把记录和 `KVReplay.checked` 传给 `Packing.KV.decode_equivalence`。

- `rulePath` 为 `/@2`，表示根部是一次带两个参数的定理应用。
- `witnessPaths` 含 `/Packing.KV.decode_equivalence[2:2]`，表示第二个实参提供了证明。下标从 1 开始，计入隐式参数。`/λ` 表示进入函数体。
- `kv-decode/R15` 用了同一定理，输入已经改变，`location` 写的是生成器标签 `masked-twin`。R16 未通过路由检查，仍可单独核对[读回值和原结论](RECOMPUTE.zh-CN.md)。

## 核对全部项目

```sh
python3 factory.py --root .. --jobs 4 clone --https
out=$(mktemp -d)
python3 -S -m factory.derivations --root .. --jobs 4 --check --out "$out/routes.json"
cmp evidence/derivations.json "$out/routes.json"
```

[复验程序](../factory/derivations/runner.py)构建所选项目，[从锁定输入重新生成证书](../factory/derivations/sources.py)，并调用相应的验证器。它用 `--trust=0` 编译签发的源码，核对公理依赖，检查编译后的证明项，再运行 `leanchecker`。程序还会把结论、见证和库定理的类型与已有报告逐一比对。开启 `--check` 后，[发布记录](derivations.json)必须包含完整的键集合，每个选中条目也必须匹配。可以指定一个或多个项目，默认运行全部 37 项。省略 `--out` 时向标准输出写入 JSON，指定文件时请使用新路径。退出 0 表示所选检查通过，1 表示检查或数据操作失败，2 表示用法错误。

共 163 个结果，按参数顺序记录了 178 次输入引用。[37 个主案例](certificates.json)和[16 个单项补充案例](profiles.json)贡献 53 份。其余 110 份来自 37 条配对命令的 [206 份输入](readback.json)，保留原来的 R 编号。另 96 份触发拒绝，不具备相同的通过证明结构，仍参加读回实验。163 份中有 162 份签发时退出 0。钱包的 `viem-blocked` 在策略拒绝时退出 1，并为这次拒绝签发证据。163 次复验均退出 0。

| 编译后的形式 | 数量 | 具体核对内容 |
| --- | ---: | --- |
| `application` | 150 | 库定理在指定类型的参数位置使用见证，代入后得到公开结论。 |
| `conjunct` | 4 | 钱包结论的第一项包含上述应用，同时记录其他见证引用的位置。 |
| `rewrite` | 3 | 用观测输出替换计算值，核对等式、方向、谓词、代入后的库定理以及公开目标。 |
| `decomposition` | 2 | 两份 Qwen 证明都拆出三个等式，逐一核对改写位置，再交给内核核对剩余的闭合算术。 |
| `equivalence` | 1 | 见证建立等价式的左侧，再沿正向蕴含推出右侧。 |
| `projection` | 1 | 取正向蕴含结果的右分量，再代入四个参数。 |
| `membership` | 1 | 由记录中整张列表的检查推出指定成员满足条件，再应用库定理。 |
| `existential` | 1 | 把解码值及其等式传给库定理，并返回同一个值和等式。 |

## 适用范围

[结构检查](../factory/derivations/route.lean.in)补充了[前提和依赖检查](../factory/certificate.lean.in)。即使内核认可，未登记的证明写法仍可能需要人工复核。路径记录局部化简后各个名字出现的位置。例如钱包只追踪第一项应用，列出的其他引用是否都不可缺少仍需单独分析。[对辅助定义的检查有深度限制](../factory/clean.lean.in)。这套程序无法判定任意逻辑蕴含、所有前提是否相容，或每个输入字段是否都在语义上不可缺少。

[回归测试](../tests/test_derivations.py)包含未选中的条件分支、被丢弃的有序对成员、被高阶函数忽略的实参，以及只在未选分支提及观测值的声明。摘要和声明类型另有独立检查。复验采用可信项目代码，假设记录、提取过程和解释满足各项目写明的约束。其他框架运行仍需独立取证。
