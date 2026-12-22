# FPrime-TLR

FPrime-TLR 是面向 NASA F Prime 星载飞行软件组件的多粒度需求追踪数据集。数据集将需求链接到 FPP 设计元素、生产 C++ 函数和实现文件，并为确认链接提供源码级证据。

[English README](README.md) | [数据 Schema](docs/DATA_SCHEMA.md) | [评测协议](docs/EVALUATION.md) | [构建协议](docs/CONSTRUCTION.md)

## 数据集内容

- 来自 F Prime v4.4.2、commit f22ce8f2f2943e641d454e9daa7f129e6c878d32 的 20 个组件。
- 138 条需求、547 个 FPP 设计元素、344 个非平凡 C++ 函数和 6,286 个 C++ NCLOC。
- 858 条需求—函数链接、163 条需求—文件链接和 156 条直接需求—设计链接。
- 每条确认链接均包含英文源码摘录、行号、函数理由、局部失效后果、设计角色、关系、单元测试观察和分层缺口说明。

源码快照来源于 NASA F Prime。FPrime-TLR 是独立研究数据集，不代表 NASA、JPL 或 Caltech 的认证或背书。

## 下载与验证

Git 仓库保存文档、确定性构建工具、验证工具、规则和 Prompt 模板。完整数据集请从以下 Releases 页面下载：

https://github.com/liangyuchen0014/FPrime-TLR/releases

下载后运行：

    python3 scripts/verify_dataset.py --dataset-dir FPrime-TLR-1.0.0

## 评测范围

| 层级 | 可评测需求 | 正例链接 |
|---|---:|---:|
| 需求到函数 | 130 | 858 |
| 需求到文件 | 130 | 163 |
| 需求到直接设计 | 90 | 156 |
| 函数和直接设计联合评测 | 89 | — |

138 条需求全部保留在发布包中。另有 7 条需求在两个主层均没有正例，其原因保存在 evidence/evidence.jsonl。

## 许可证与引用

FPrime-TLR 使用 Apache License 2.0。发布包中的 F Prime 源码保留原始版权和 NOTICE。详见 docs/LICENSING.md 和 CITATION.cff。
