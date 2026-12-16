# 文学性医疗科普与透明商业写作

**v2.1.1** · 中文创作与审校工具。可以只帮作者找一个值得追问的细节，也可以按已有材料起草科普、随笔、透明商业内容或口播。没有医学资料时不补造结论。不能替代专业人员签审。

[下载使用包](dist/medical-science-commercial-writing-v2.1.1.zip) · [阅读技能入口](medical-science-commercial-writing/SKILL.md) · [开发与回归测试](tests/README.md) · [读者试读记录](tests/study/README.md)

## 正文要经得起两种读法

先看文章本身。读者能看见一件事是怎样发生的，能听出是谁在说话。再看能否用自己的话说清。公众正文以小学三年级、约 10 岁、没有专业背景的读者也能读懂为目标。成人读物仍保留成人语气。涉及商业内容，这个目标不改变原有受众。医学事实、必要限制、风险行动与利益披露照常保留。

“请于启用时标注年月”可以写成“从哪年哪月开始用，就把年和月写在封面上”。读到“娘把老花镜推到头顶，腾出两只手去包里找老花镜”，让读者自己发现好笑的地方。前一种要把动作写清，后一种可以让人多停一拍。

普通任务自动应用这套标准。需要编辑对照时可看[通俗中文示例](medical-science-commercial-writing/references/plain-chinese.md)、[正文评阅办法](medical-science-commercial-writing/references/evaluation-and-ab.md)与[正文练习](tests/reading-cases.md)。模型自查不能证实实际三年级读者已理解。

## 先试这几句话

- “我想让家里没学过医学的人也能看懂。把这段检查说明改成日常中文，保留报告上的术语和还不能确定的地方。”
- “看看这段话会不会让人把人数和次数混在一起。先指出最容易读错的一句，只改这一句。”

- “我想自己写门诊里的一天。帮我从这三条笔记里选一个细节，只问一个能让我想起现场的问题。”
- “只纠正错字。保留‘唉’和两次停顿，不换段，不附分析。”
- “帮我改一篇付费牙刷稿。先让人看清合作关系，指出哪一句超出了包装上的信息。只附一张精简交接表。”
- “把这段有依据的家长科普压成一条口播。先说必须立即采取的行动，不省略人群和条件。”
- “按原文帮我区分来源直接支持的结论、我的推论和委托方提供的说法，准备完整发布交接。”

## 版本变化

v2.1.1 修复[交接预检](medical-science-commercial-writing/references/publication-packet.md)。按编号分别检查状态、复核人和日期，报告行号。单条“未通过”或混合状态不再被其他项的 PASS 掩盖。脚本也检查空编号、重复编号、不存在的日期、来源空条目和内部备注混入披露等问题。普通写作流程不变。

v2.1.0 将表达与理解分开评阅。先盲读正文，再做自由复述和换情境追问。随笔可试两种语序再选定一版。通知和广播按条件分开给出行动。试读表区分完整、部分及未测，也区分自发说清和追问后说清。

日常任务先交用户所需的结果。短通知和单纯纠错直接完成。改稿按最小必要幅度处理，从纠错到完整重写分六档。原声优先于默认结构。保留“林间叙事”和“年轮桥”作为可选手法，增加人物、留白、短句、记忆与克制的幽默。短视频默认一版，指定数量时按需交付。多版本的事实、行动和披露须一致。

主文件统一交付顺序。精简交接只列具体事项，完整交接另列来源、主张、审核状态与责任。含医学判断的内容仍须由相应专业医生逐项复核后才能正式发布。付费、赠品、佣金和自营关系必须如实披露。真实案例须核对使用范围、授权及可识别风险。

## 使用同一份技能

遵循 [Agent Skills 文件规范](https://agentskills.io/specification)。解压后保留整个 `medical-science-commercial-writing/` 目录，入口为其顶层的 `SKILL.md`。只装这个目录。不要把测试材料当作技能。现有同名版本请先备份，不要在同一个工作区放多个版本。开发工具和研究工具都不参与日常写作。

| 目标环境 | 项目级目录或导入入口 |
|---|---|
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` |
| [Cursor](https://cursor.com/docs/context/skills) | `.cursor/skills/` |
| [OpenAI Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/`，可显式调用 `$medical-science-commercial-writing` |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) | `.github/skills/` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `.gemini/skills/` |
| [WorkBuddy](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market) | 技能页的“添加技能 → 上传技能”，使用本地技能包，按客户端实际格式要求导入 |

这些是依据各端文档整理的入口，安装和自动匹配效果需分开验证。仅 Codex 在本轮完成了隔离项目的本地技能发现检查。其他客户端未完成原生实机验收。若客户端不能读取相对路径，需明确指出缺少的参考资料，不能声称完整加载或已完成核验。仅支持手工粘贴的环境不记作原生安装。

## 发布边界

普通写作只依赖 Markdown。需要核查新资料时读取原始来源。不能访问时说明缺口。可选脚本 `scripts/audit_draft.py` 用于交接材料的机械预检，支持 UTF-8 文本和 Markdown。脚本可能误报或漏报，零警告不能代替医生逐项签认或发布审核。

仓库不含原书、个人材料、私有语料或真实患者信息。模型试写和程序校验只能用来查找文字问题。保留 [v2.1.0 使用包](dist/medical-science-commercial-writing-v2.1.0.zip)和 [v2.0.0 使用包](dist/medical-science-commercial-writing-v2.0.0.zip)供对照，旧版预检有上述漏报风险。

## 许可证

本仓库当前未附开源许可证。公开可查看和下载不等于自动授予修改、再分发或商业使用许可。
