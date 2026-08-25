# 智谱清言 Agent 单变量测试交接

只有用户明确指定智谱清言 Agent 作为入口外壳测试环境时才使用本文件。初始状态是 `NOT_RUN`：不得默认已在智谱清言安装、导入或运行本 Skill，也不得假设存在真实发布结果。

Codex Skill 目录不自动等于智谱清言可安装包。只有目标平台实际确认导入成功、文件版本一致并完成试运行后，才可记录“已安装”。若平台不支持原生 Skill，使用其知识库或系统指令能力导入等价内容，并记录导入方式；不得把手工复制称为原生安装。

## 1. 交接包

入口外壳测试至少固定以下文件的版本与 SHA-256：

- `SKILL.md`；
- `references/safety-evidence.md`；
- `references/shared-engine-and-voice.md`；
- 当前文章或口播路线；
- 涉及商业内容时的 `commercial-compliance.md`；
- `evaluation-and-ab.md`；
- `zhipu-single-variable-handoff.md` 本身。

同时冻结用户输入、原始事实母表、来源索引、风险边界、行动、商业披露和 CTA 权限。缺一项时不启动测试。

## 2. 用户输入

用户可提供：

1. 一个新需求；或
2. 一篇现成文本及其事实、来源和允许修改范围。

先生成或整理“共同事实母表”，再做版本。现成文本中的医学句子也必须重新映射来源，不能因是用户原稿而跳过复核。

## 3. 第一轮只测入口外壳

- A：具体微场景或真实问题进入；
- B：核心判断直接进入。

先冻结一份共同正文，只允许替换从开头到第一份实质答案之间、由 `ENTRY_START` 与 `ENTRY_END` 明确标出的入口片段；不得让 Agent 分别重写两篇全文后再把差异称为入口单变量。以下内容逐字或语义锁定：

- 医学事实、数字、来源；
- 核心判断及首次实质答案；
- 适用人群、边界、红旗和行动；
- 商业关系、替代路径和 CTA；
- 正文其余知识兑现顺序；
- 总体长度目标与画面资源。

若安全主题只能使用结论或行动先行，入口外壳不具备可测试性，停止该测试，不强造场景版。

同一智谱清言 Agent、同一模型设置和同一会话条件生成A/B。把不同模型或不同服务商的差异当成入口效果，会引入提供商混杂，不属于单变量测试。

生成后对入口片段以外的正文做哈希和差异检查；`locked_body_hash`不一致、`entry_span`越界或`diff_check`发现其他改动时，该轮作废并重新生成。知识兑现组织与证据提示位置在第一轮登记为 `DEFERRED_NOT_RUN`，不得与入口同时测试。

## 4. 反馈与修改

先收集形成性反馈，不提前称为发布效果：

- 哪一句愿意继续读或听，为什么；
- 哪一句像广告、说教或套话；
- 第一份有用信息出现得是否合适；
- 是否能复述核心判断、边界和行动；
- 是否出现新的误解、焦虑或商业关系识别下降；
- 希望保留、删除或改写的具体句段。

只修改反馈能定位的入口特征；修改后重新跑医学、证据、隐私、商业和评估硬门。若反馈触及事实、边界或行动，退出入口单变量测试，回到内容修订流程。

真实发布后才记录自然度、完成、正确记忆、分项信任和安全误解。用户主观反馈、Agent生成质量和平台互动量不能替代这些指标。

## 5. 最低记录

    test_status: NOT_RUN / FORMATIVE / LIVE / BLOCKED_BY_EVIDENCE
    zhipu_import_method:
    imported_skill_hash:
    model_or_agent_version:
    user_input_hash:
    common_fact_table_hash:
    locked_body_hash:
    entry_span:
    diff_check:
    only_changed_variable: entrance_shell
    version_a_entry:
    version_b_entry:
    fixed_fields_check:
    line_level_feedback:
    safety_misunderstanding:
    revision_applied:
    doctor_review_status:
    live_metrics_status:

在用户尚未提供需求或现成文本、智谱清言尚未完成导入、或事实母表尚未冻结时，保持 `NOT_RUN`，不要生成虚构测试结果。
