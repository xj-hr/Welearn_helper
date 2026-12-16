# 需求清单：发布前验收方案包

| 字段 | 内容 |
|---|---|
| 目标 | 产出发布前验收方案包，把 V2 阶段 3/4 的外部验收落成可执行的清单、记录模板与发布门禁；本轮不实际执行 UIA/DPI、干净 Windows 或用户测试。 |
| 范围（含不做什么） | 新增 `docs/release-acceptance-plan.md`、`docs/windows-acceptance-checklist.md`、`docs/user-test-script.md`、`docs/templates/user-test-record-template.md`；更新 `README.md` 近期变更。不修改产品代码、测试、构建脚本、`release/` 产物；不执行签名、push 或 commit。 |
| 交付物与格式 | Markdown 文档 4 份 + 需求清单 1 份；包含发布门禁、缺陷分级、Windows UIA/Narrator/DPI 清单、干净 Windows 复验步骤、3–5 名用户任务测试脚本与记录模板。 |
| 关键约束 | 只引用当前已验证事实（`b9e3fb7`、317 项测试、根 exe `47E8AE86…`、release exe `6845C2B1…`、`NotSigned`）；外部未执行项显式标注「未执行/未验证」；不记录真实密码或可识别个人信息；中文简体。 |
| 验收标准 | 4 份文档齐备且相互链接；覆盖 UIA/Inspect/Narrator、DPI 100%/125%/150%、1040×660 布局、干净 Windows 10/11 x64 复验、3–5 名目标用户任务脚本与记录模板、P0–P3 缺陷分级与 Go/No-Go 门禁；明确当前 release 包早于阶段 1/2A/2B 修复需先重建候选包；README 近期变更已记录；`git diff --check` 通过；测试基线仍为 317 通过。 |
| 待确认项 | 无。用户已确认选择「发布前验收方案包（推荐）」。 |
