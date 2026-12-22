# FPrime-TLR

[![数据集版本](https://img.shields.io/github/v/release/liangyuchen0014/FPrime-TLR?label=dataset)](https://github.com/liangyuchen0014/FPrime-TLR/releases/tag/1.0.0)
[![许可证](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![验证状态](https://img.shields.io/badge/validation-passed-brightgreen.svg)](scripts/verify_dataset.py)

FPrime-TLR 是面向开源航空航天飞行软件的多粒度需求追踪数据集。它将需求链接到 FPP 设计元素、生产 C++ 函数和实现文件，并为每条确认链接提供绑定源码的证据。

[English README](README.md) · [Release v1.0.0](https://github.com/liangyuchen0014/FPrime-TLR/releases/tag/1.0.0) · [引用信息](CITATION.cff)

## 概览

FPrime-TLR 基于 NASA F Prime v4.4.2 中选定的 20 个组件构建，源码锁定到 commit f22ce8f2f2943e641d454e9daa7f129e6c878d32。这是独立研究数据集，不代表 NASA、JPL 或 Caltech 的认证与背书。

据我们所知，FPrime-TLR 是首个公开发布、专门面向开源航空航天飞行软件多粒度需求追踪的数据集。这里的描述指 20 个组件、航空航天飞行软件需求、FPP 设计声明、生产 C++ 实现以及可审计跨层证据的组合。

数据集使用 reference traceability links 表示经过审计的参考追踪链接。它提供可复现的基准参考，不声称每条需求只有唯一解释。

## 数据集统计

| 指标 | 数值 |
|---|---:|
| 飞行软件组件 | 20 |
| 需求 | 138 |
| FPP 设计元素 | 547 |
| 可进入设计链接评测的元素 | 413 |
| 评测 C++ 文件 | 32 |
| 选定快照文件总数 | 105 |
| 非平凡 C++ 函数 | 344 |
| C++ NCLOC | 6,286 |
| 需求—函数链接 | 858 |
| 需求—文件链接 | 163 |
| 直接需求—设计链接 | 156 |
| 多函数需求 | 113 |
| 跨文件需求 | 22 |
| 同组件候选对 | 5,506 |

## 支持的任务

- 需求到函数的追踪链接恢复。
- 通过函数链接精确投影得到需求到文件的检索。
- 直接需求到 FPP 设计链接恢复。
- 在两个层级都有覆盖的需求上进行函数和设计联合分析。
- 词法、语义、图、检索增强和 Agent 型 TLR 方法评测。
- 基于证据的解释、多函数实现和覆盖边界研究。

函数真值区分 primary_entry 与 core_helper。设计真值只包含 direct 链接；support 设计证据保留在证据记录中，不投影到直接设计真值表。

## 下载

Git 仓库保存文档、确定性抽取工具、公开验证器、标注规则和协议模板。数据集文件及选定源码快照通过 Release 压缩包发布。

下载 [FPrime-TLR-1.0.0.zip](https://github.com/liangyuchen0014/FPrime-TLR/releases/download/1.0.0/FPrime-TLR-1.0.0.zip) 与 [SHA-256 文件](https://github.com/liangyuchen0014/FPrime-TLR/releases/download/1.0.0/FPrime-TLR-1.0.0.zip.sha256)。

压缩包的顶层结构如下：

    FPrime-TLR-1.0.0/
    ├── data/
    ├── code_files/
    ├── ground_truth/
    ├── evidence/
    ├── third_party/fprime/
    ├── metadata.json
    ├── manifest.json
    └── SHA256SUMS

## 验证下载包

公开验证器只依赖 Python 标准库，接受通过 --dataset-dir 指定的任意数据集目录：

    python3 scripts/verify_dataset.py --dataset-dir /path/to/FPrime-TLR-1.0.0

它检查数据集身份、实体数量和 ID、CSV 表结构、证据覆盖与唯一性、组件边界、源码路径与行号、源码摘录与哈希、图边端点、评测范围、直接链接投影、英文解释字段以及发布清单。

成功运行会输出包含 status 为 passed 的 JSON。该命令已在 staging 目录和 v1.0.0 ZIP 的全新解压目录上运行通过。

## 快速开始

使用 Python 标准库加载需求、函数链接和评测范围：

    import csv
    import json
    from pathlib import Path

    root = Path("FPrime-TLR-1.0.0")
    with (root / "data/requirements.jsonl").open(encoding="utf-8") as stream:
        requirements = [json.loads(line) for line in stream if line.strip()]
    with (root / "ground_truth/gt_req2func.csv").open(newline="", encoding="utf-8") as stream:
        function_links = list(csv.DictReader(stream))
    with (root / "ground_truth/evaluation_scope.csv").open(newline="", encoding="utf-8") as stream:
        scope = list(csv.DictReader(stream))
    function_queries = {row["req_id"] for row in scope if row["function_evaluable"] == "True"}
    selected_links = [row for row in function_links if row["req_id"] in function_queries]
    print(len(requirements), len(function_links), len(selected_links))

训练、调参或评测前先使用 evaluation_scope.csv。为防止标签泄漏，检索或预测系统的输入不应包含 ground_truth 和 evidence。

## 仓库与 Release 结构

- data/requirements.jsonl：规范化需求、来源文档路径、原文和 masked 文本、验证方式、条件标记。
- data/design_fpp.jsonl：FPP 设计元素、组件、源码文件、声明行、类型、名称、签名、文档和继承信息。
- data/code_functions.jsonl：生产 C++ 函数、源码边界、调用关系、成员访问和 FPP 绑定。
- code_files/：固定生产源码快照，包括 C++、头文件、FPP/FPPI 声明以及两个继承接口声明。
- ground_truth/gt_req2func.csv：确认的需求—函数链接及函数角色。
- ground_truth/gt_req2file.csv：需求—文件链接，是函数真值的精确投影，不是独立标注层。
- ground_truth/gt_req2design.csv：直接需求—设计链接。
- ground_truth/evaluation_scope.csv：每条需求的分层可评测性、正例数量、空层和排除状态。
- evidence/evidence.jsonl：每条需求一个完整证据对象。
- metadata.json：源码溯源、组件选择、统计、评测范围和许可证信息。
- manifest.json 与 SHA256SUMS：发布文件哈希清单。

详细字段、投影规则、证据语义和泄漏控制见 docs/DATA_SCHEMA.md。

## 标注方法

数据集结合确定性静态抽取与多 Agent 语义审阅：

1. 确定性审计确定 20 个组件范围和源码锁定版本。
2. 静态工具抽取需求、FPP 声明、生产函数、源码边界、结构关系和 UT 线索。
3. 两个独立审阅 Agent 按组件候选池审阅每条需求。
4. 仲裁 Agent 根据冻结需求、源码证据和规则 ID 处理分歧。
5. 独立审计检查已验收批次中的每个候选对。
6. 终审 Agent 对每批作出最终语义裁决，封存后不再进行语义申诉。
7. 人类监督规则集并验收完成批次。
8. 仅对确证缺陷创建 amendment，原始验收快照保持不可变。

公开仓库包含完整合并规则、规则历史、协议模板和输出 Schema。Prompt 文件是内部流程模板，不能直接作为独立标注程序运行。原始模型输入包、路由日志和中间交换记录不公开。

初始同组件 Agent 一致性为：函数投票 2,474 个候选对的 Cohen κ=0.8913，二元直接设计投票 3,020 个候选对的 κ=0.9132。这些数值衡量初审 Agent 之间的一致性，不是标注准确率，也不是人工复标信度。

每条确认函数链接都有英文 reason 和具体局部失效后果。直接设计与 support 证据分开记录。最终规则采用举证责任原则：证据不足的候选不进入确认链接集。

## 跨文件示例

需求 SVC-FRAME-ACCUMULATOR-002 为：“Svc::FrameAccumulator shall detect once the accumulated buffers form a full frame and emit said frame”。它的最终追踪记录跨越 3 个实现文件：

    Requirement: SVC-FRAME-ACCUMULATOR-002
        ├── FPP design (direct)
        │   └── dataOut
        └── implementation functions
            ├── FrameAccumulator.cpp
            │   ├── configure
            │   ├── dataIn_handler
            │   ├── processBuffer
            │   └── processRing
            ├── FrameDetector/CcsdsTcFrameDetector.cpp
            │   └── CcsdsTcFrameDetector::detect
            └── FrameDetector/FprimeFrameDetector.cpp
                └── FprimeFrameDetector::detect

这个例子展示数据集的三个核心特征：需求、设计和代码被联结；一条需求可以需要多个函数；实现可以跨越多个文件。dataIn 和 bufferAllocate 是 support 证据，dataOut 是 direct 设计链接。

## 评测协议

分层评测集合由 ground_truth/evaluation_scope.csv 定义：

| 层级 | 可评测需求 | 正例链接 |
|---|---:|---:|
| 需求到函数 | 130 | 858 |
| 需求到文件 | 130 | 163 |
| 需求到直接设计 | 90 | 156 |
| 函数和直接设计联合 | 89 | — |

138 条需求全部保留在发布包中。7 条需求在两个主层都没有正例，另有 1 个函数层和 4 个设计层存在明确排除；这些记录是覆盖边界，不是普通全负例。

发布候选池包含 2,486 个同组件函数候选对和 3,020 个可评测设计候选对。跨组件实现没有被当作确认负例；全仓库实验必须说明如何处理这些未判定候选。

建议报告 micro/macro Precision、Recall、F1、F2、AP/MAP、MRR 和 Recall@K，并分别报告函数、文件和直接设计层，说明使用 raw_text 还是 masked_text。

## 可复现性

使用者可以从 Release 包复现完整性检查，也可以针对锁定的 F Prime commit 重新运行确定性抽取和质量检查。语义标注编排和原始模型运行不是消费或验证 Release 的必要条件，因此不包含在公开仓库中。

Release 包已经自包含数据集使用所需的选定源码快照、规范化输入、真值表、证据、元数据、上游许可证和哈希清单。构建脚本用于检查确定性抽取过程。

## 局限

- 数据集覆盖 20 个选定 F Prime 组件，不是完整 F Prime 仓库。
- 候选池按组件划分；跨组件实现保持未判定，除非明确记录为 cross_scope。
- 参考链接是经过审计的标注，不保证每条需求都有唯一分解。
- 一致性指标描述初审 Agent 一致性，不应作为人工标注信度或模型准确率。
- 7 条需求在两个主层都没有正例，层级排除记录在 evidence 和 evaluation_scope.csv 中。
- 选定源码快照不包含完整上游构建环境。
- Release 是基准参考，不代表 NASA、JPL 或 Caltech 背书。

## 引用

请引用你实验使用的具体数据集版本：

    Liang, Yuchen. FPrime-TLR: A Multi-Granularity Traceability Link Recovery Dataset for Flight Software. Version 1.0.0, 2026.

详见 CITATION.cff。归档 DOI 分配后再补充 DOI。NASA F Prime 源框架请按 CITATION.cff 中的上游引用信息引用。

## 许可证与署名

FPrime-TLR 的标注、元数据、文档和工具采用 Apache License 2.0。选定 F Prime 源码保留上游版权头、LICENSE 和 NOTICE。详见 docs/LICENSING.md、LICENSE 和 NOTICE。

## 贡献

欢迎提交文档修正、验证器改进、复现说明和有明确来源的标注讨论。请勿上传涉密、专有或出口管制飞行软件材料；再发布源码快照时请保留上游署名和 NOTICE。

报告数据或验证问题时，请附 Release 版本、验证器输出和最小复现步骤。

