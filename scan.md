# scan 报告

- 扫描根：`mcfix-new`，文件 430 个（不含本报告 scan.md 自身，故比文件清单少 1）；规则 11 条；.gz 解压后逐行扫，pdf/图片/zip 只扫文件名（PDF 文本另经 pdftotext 复扫，见评审记录）
- **未处理命中：0**；已说明例外：21


## 例外（白名单逐条说明）

- `CITATION.cff` [作者署名/ORCID] 例外理由：引用文件，作者与 ORCID 本应在此（示例行 8：orcid: "https://orcid.org/0009-0004-3602-3770"）
- `CITATION.cff` [域名(zhaojiada.com)] 例外理由：同上，邮箱的域名部分（示例行 9：email: "paper@zhaojiada.com"）
- `CITATION.cff` [邮箱] 例外理由：论文公开联系邮箱（同论文正文）（示例行 9：email: "paper@zhaojiada.com"）
- `LICENSE` [作者署名/ORCID] 例外理由：Apache 版权行（示例行 1：Copyright 2026 Jiada Zhao）
- `README.md` [域名(zhaojiada.com)] 例外理由：同上，邮箱的域名部分（示例行 6：> Jiada Zhao (Independent Researcher; ORCID [0009-0004-3602-3770](https://orcid.）
- `README.md` [邮箱] 例外理由：论文公开联系邮箱（maintainer 已定，同论文正文）（示例行 6：> Jiada Zhao (Independent Researcher; ORCID [0009-0004-3602-3770](https://orcid.）
- `README.md` [作者署名/ORCID] 例外理由：作者行 / 版权行 / BibTeX（maintainer 12-08 定署名 Jiada Zhao 与 ORCID，公开作者信息）（示例行 6：> Jiada Zhao (Independent Researcher; ORCID [0009-0004-3602-3770](https://orcid.）
- `README.md` [用户名/账号] 例外理由：HF 公开仓名 jiusi00/tom-shortcut-audit-lora（jiusi 12-08 定，公开账号名）（示例行 20：| `hf/` | model card and adapter hashes for the LoRA probe (the weights are dist）
- `README.md` [作者署名/ORCID] 例外理由：作者行 / 版权行 / BibTeX（maintainer 12-08 定署名 Jiada Zhao 与 ORCID，公开作者信息）（示例行 105：Copyright (c) 2026 Jiada Zhao.）
- `README.md` [作者署名/ORCID] 例外理由：作者行 / 版权行 / BibTeX（maintainer 12-08 定署名 Jiada Zhao 与 ORCID，公开作者信息）（示例行 113：author = {Jiada Zhao},）
- `README.md` [作者署名/ORCID] 例外理由：作者行 / 版权行 / BibTeX（maintainer 12-08 定署名 Jiada Zhao 与 ORCID，公开作者信息）（示例行 116：note   = {Code and records. ORCID 0009-0004-3602-3770},）
- `THIRD_PARTY.md` [用户名/账号] 例外理由：HF 公开仓名 jiusi00/tom-shortcut-audit-lora（jiusi 12-08 定，公开账号名）（示例行 12：| Qwen3.5-4B (instruct), Qwen3.5-9B, Qwen3-8B, Qwen3.5-4B-Base, Qwen3.5-9B-Base ）
- `data/LICENSE` [作者署名/ORCID] 例外理由：CC BY 版权行（示例行 1：Copyright (c) 2026 Jiada Zhao）
- `docs/LICENSE` [作者署名/ORCID] 例外理由：CC BY 版权行（示例行 1：Copyright (c) 2026 Jiada Zhao）
- `engine/tests/test_know_eval.py` [中文私人备注] 例外理由：测试夹具：模拟一个模型的口语化回答，用来测答案解析器，不是作者的备注（示例行 30："这道题需要仔细分析。首先，小明离开了房间，然后小红进来……所以我觉得是蓝色吧",）
- `hf/MODEL_CARD.md` [域名(zhaojiada.com)] 例外理由：同上（示例行 18：Code and data: [https://github.com/jiada00/tom-shortcut-audit](https://github.co）
- `hf/MODEL_CARD.md` [邮箱] 例外理由：同上（示例行 18：Code and data: [https://github.com/jiada00/tom-shortcut-audit](https://github.co）
- `hf/MODEL_CARD.md` [作者署名/ORCID] 例外理由：模型卡作者行（示例行 18：Code and data: [https://github.com/jiada00/tom-shortcut-audit](https://github.co）
- `hf/MODEL_CARD.md` [用户名/账号] 例外理由：HF 公开仓名 jiusi00/tom-shortcut-audit-lora（jiusi 12-08 定，公开账号名）（示例行 33：hf download jiusi00/tom-shortcut-audit-lora --include "M_s11/*" --local-dir lora）
- `hf/MODEL_CARD.md` [作者署名/ORCID] 例外理由：模型卡作者行（示例行 121：author       = {Zhao, Jiada},）
- `records/LICENSE` [作者署名/ORCID] 例外理由：CC BY 版权行（示例行 1：Copyright (c) 2026 Jiada Zhao）
