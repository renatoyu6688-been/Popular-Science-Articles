# 医疗科普与透明商业内容写作

这是一个用于中文医疗科普、医生随笔，以及商业关系透明的医疗机构、产品或服务内容的 Codex Skill。它支持文章与短视频口播，并包含可选的「年轮桥 MeaningBridge」对象驱动叙事模块。

Skill 标识：`medical-science-commercial-writing`

## 能做什么

- 撰写、改写、适配和审校中文医疗科普内容；
- 为儿科、口腔科和门诊运营生成文章或口播结构；
- 建立主张—证据表、医生复核清单、来源索引及画面建议；
- 在存在品牌、机构、赠送、佣金或其他利益关系时保持清楚披露；
- 使用「年轮桥 MeaningBridge」将日常对象、反常细节、机制、反例和行动组织成逻辑连续的文章。

本 Skill 不提供个体诊断或处方，不伪造病例、评价、数据或文献，也不帮助隐藏广告与合作关系。核心医学内容仍需由相应专业医生逐项复核；发布前还应核对适用地区的现行广告、隐私与平台规则。

## 安装

在 Codex 中可以直接提出：

```text
使用 $skill-installer 从
https://github.com/renatoyu6688-been/Popular-Science-Articles/tree/main/medical-science-commercial-writing
安装这个 Skill。
```

也可以直接下载 [`medical-science-commercial-writing-v1.0.0.zip`](https://raw.githubusercontent.com/renatoyu6688-been/Popular-Science-Articles/main/dist/medical-science-commercial-writing-v1.0.0.zip)，解压后把 `medical-science-commercial-writing` 文件夹放入 Codex 的 skills 目录。

安装后调用：

```text
使用 $medical-science-commercial-writing 撰写一篇……
```

## 仓库结构

```text
medical-science-commercial-writing/
├── SKILL.md
├── agents/openai.yaml
├── references/
└── scripts/audit_draft.py
```

## 公开版边界

本仓库只发布运行所需的抽象规则，不包含原 EPUB、病例、私有平台语料、内部研究工作区或个人文件路径。公开版也不附带任何已验证的完读、完播、信任或转化效果结论。

`scripts/audit_draft.py` 只做机械预检，不能判断医学真实性、病例授权、法律合规、文风自然度或可发布性。

## 许可证

本仓库当前未附开源许可证。公开可查看和下载不等于自动授予修改、再分发或商业使用许可。
