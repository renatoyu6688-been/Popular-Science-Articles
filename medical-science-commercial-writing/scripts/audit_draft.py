#!/usr/bin/env python3
"""Mechanical preflight for medical content drafts.

This script deliberately does not decide medical truth, patient authorization,
legal compliance, naturalness, or publication readiness. It only reports
review prompts that can be located in the text.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


PLACEHOLDER_RE = re.compile(
    r"\[[^\]\n]{0,48}(?:待提供|待核验|需医学复核|待医学复核|待合规复核)"
    r"[^\]\n]{0,48}\]|(?:TODO|TBD|待补充)"
)
SOURCE_MARK_RE = re.compile(r"\[(S\d{1,3})\]", re.IGNORECASE)
SOURCE_HEADING_RE = re.compile(
    r"^\s{0,3}#{1,6}\s*(?:完整)?(?:来源索引|文献索引|来源尾卡|参考文献)\s*$"
)
NUMERIC_CLAIM_RE = re.compile(
    r"(?:[<>≤≥]\s*\d+(?:\.\d+)?|(?:至少|超过|不低于|不高于)\s*\d+(?:\.\d+)?)"
    r"|\d+(?:\.\d+)?\s*(?:%|％|mg|g|kg|mL|ml|L|μg|µg|微克|毫克|克|"
    r"mmol/L|mmHg|元|万元|倍|例|岁|月龄)"
)
EVIDENCE_CUE_RE = re.compile(
    r"\[S\d{1,3}\]|https?://|doi\s*:|pmid\s*:|来源|依据|指南|说明书|"
    r"内部数据|用户提供|估算|预计",
    re.IGNORECASE,
)
UNMAPPED_CLAIM_RE = re.compile(
    r"(?:研究|文献|指南|临床|数据)(?:明确)?(?:显示|表明|证明|证实)"
    r"|(?:行业|本市|全国)(?:领先|第一|最专业)"
)
COMMERCIAL_SIGNAL_RE = re.compile(
    r"品牌|产品|套餐|预约|购买|下单|二维码|优惠|价格|门诊|机构|试用|推广|合作|赠送|佣金"
)
DISCLOSURE_RE = re.compile(
    r"商业关系|利益关系|合作说明|关系披露|广告|营销信息|自营|赠送|佣金|"
    r"自费购买|未收取|无利益关系|本内容涉及"
)
VIDEO_CUE_RE = re.compile(r"\[表情[:：]|完整口播|口播稿|segment_id|字幕与画面")
ARTICLE_CUE_RE = re.compile(r"可发布正文|公众号正文|配图(?:/图卡)?建议|文章正文")
AD_HYPE_RE = re.compile(r"恭喜|祝贺|特大好消息|[!！]{2,}")
PSEUDO_TESTIMONIAL_RE = re.compile(
    r"我家孩子终于好了|少走弯路|亲测有效|私藏|不踩坑攻略"
)
PREACHY_RE = re.compile(
    r"正确做法(?:就是|是)|你必须(?:记住)?|一定要记住|"
    r"作为父母(?:就)?应该|聪明家长(?:都|才)|别再犯错"
)
REVIEW_ROUTE_RE = re.compile(
    r"\b(CORE_MEDICAL_DOCTOR_REVIEW_REQUIRED|MEDICAL_PERIPHERAL_SOURCE_REVIEW)\b"
)
CORE_REVIEW_ROUTE = "CORE_MEDICAL_DOCTOR_REVIEW_REQUIRED"
PERIPHERAL_REVIEW_ROUTE = "MEDICAL_PERIPHERAL_SOURCE_REVIEW"
CURRENT_CLINICAL_JUDGMENT_RE = re.compile(
    r"(?:应当|应该|建议|需要|必须|可以|不应|不能|避免|立即|尽快)"
    r"[^。；\n]{0,36}(?:就医|急诊|检查|治疗|用药|服药|手术|处方)"
    r"|(?:就医|急诊|检查|治疗|用药|服药|手术|处方)"
    r"[^。；\n]{0,36}(?:建议|需要|适合|不适合|应该|可以|不能|避免)"
)
DOCTOR_REVIEW_PASS_RE = re.compile(
    r"(?:医生逐项事实复核|医生复核状态|doctor_review_status)"
    r"[^\n]{0,100}(?:PASS|通过)",
    re.IGNORECASE,
)
REVIEWER_RE = re.compile(
    r"(?:复核人|复核医生|医生复核人|reviewer)\s*[:：][^\n]{1,80}",
    re.IGNORECASE,
)
REVIEW_DATE_RE = re.compile(
    r"(?:复核日期|审核日期|review_date)\s*[:：]\s*"
    r"(?:20\d{2}[-/.年]\d{1,2}[-/.月]\d{1,2}日?)",
    re.IGNORECASE,
)
CLAIM_ID_RE = re.compile(r"\bclaim_id\b", re.IGNORECASE)


@dataclass(frozen=True)
class AuditWarning:
    path: str
    code: str
    message: str
    line: int | None = None


def warning(path: str, code: str, message: str, line: int | None = None) -> AuditWarning:
    return AuditWarning(path=path, code=code, message=message, line=line)


def first_source_heading(lines: list[str]) -> int | None:
    for index, line in enumerate(lines):
        if SOURCE_HEADING_RE.match(line):
            return index
    return None


def infer_mode(text: str, requested: str) -> str:
    if requested != "auto":
        return requested
    video_score = len(VIDEO_CUE_RE.findall(text))
    article_score = len(ARTICLE_CUE_RE.findall(text))
    if video_score > article_score and video_score:
        return "video"
    if article_score:
        return "article"
    return "unknown"


def audit_text(path: str, text: str, requested_mode: str) -> list[AuditWarning]:
    findings: list[AuditWarning] = []
    lines = text.splitlines()
    mode = infer_mode(text, requested_mode)

    for number, line in enumerate(lines, start=1):
        if PLACEHOLDER_RE.search(line):
            findings.append(
                warning(path, "UNRESOLVED_PLACEHOLDER", "存在未解决占位符，不能视为可发布稿。", number)
            )
        if NUMERIC_CLAIM_RE.search(line) and not EVIDENCE_CUE_RE.search(line):
            findings.append(
                warning(
                    path,
                    "NUMERIC_CLAIM_WITHOUT_LOCAL_SOURCE_CUE",
                    "数字、阈值、剂量或价格附近未见来源标记；请人工核对。",
                    number,
                )
            )
        if UNMAPPED_CLAIM_RE.search(line) and not EVIDENCE_CUE_RE.search(line):
            findings.append(
                warning(
                    path,
                    "STRONG_CLAIM_WITHOUT_LOCAL_SOURCE_CUE",
                    "强主张附近未见来源标记；请检查是否可追溯且未超出来源。",
                    number,
                )
            )
        if AD_HYPE_RE.search(line):
            findings.append(
                warning(
                    path,
                    "AD_HYPE_OR_CELEBRATION_PHRASE",
                    "检测到庆功式广告词或连续感叹号；请删除或确认仅为内部反例。",
                    number,
                )
            )
        if PSEUDO_TESTIMONIAL_RE.search(line):
            findings.append(
                warning(
                    path,
                    "PSEUDO_TESTIMONIAL_OR_ROUTINE_PHRASE",
                    "检测到伪亲测、疗效结果或攻略式套路语；不得用其替代完整判断路径。",
                    number,
                )
            )
        if PREACHY_RE.search(line):
            findings.append(
                warning(
                    path,
                    "PREACHY_OR_SHAMING_PHRASE",
                    "检测到说教、训诫或优越感句式；请改为平和的条件与判断语言。",
                    number,
                )
            )

    source_start = first_source_heading(lines)
    if source_start is None:
        used = set(SOURCE_MARK_RE.findall(text))
        if used:
            findings.append(
                warning(path, "SOURCE_INDEX_MISSING", "正文使用了来源标记，但未找到来源索引标题。")
            )
    else:
        body_text = "\n".join(lines[:source_start])
        source_text = "\n".join(lines[source_start + 1 :])
        used = {item.upper() for item in SOURCE_MARK_RE.findall(body_text)}
        defined = {item.upper() for item in SOURCE_MARK_RE.findall(source_text)}
        for source_id in sorted(used - defined):
            findings.append(
                warning(
                    path,
                    "SOURCE_ID_UNDEFINED",
                    f"正文引用 [{source_id}]，来源索引中未定义。",
                )
            )
        for source_id in sorted(defined - used):
            findings.append(
                warning(
                    path,
                    "SOURCE_ID_ORPHAN",
                    f"来源索引定义 [{source_id}]，正文未引用；请检查映射。",
                )
            )

    if COMMERCIAL_SIGNAL_RE.search(text) and not DISCLOSURE_RE.search(text):
        findings.append(
            warning(
                path,
                "COMMERCIAL_SIGNAL_WITHOUT_DISCLOSURE_BLOCK",
                "检测到产品、机构或交易信号，但未见商业关系/内容性质披露；需人工确认。",
            )
        )

    routes = set(REVIEW_ROUTE_RE.findall(text))
    if not routes:
        findings.append(
            warning(
                path,
                "REVIEW_ROUTE_MISSING",
                "未见明确审核分流；请标注核心医学医生逐项复核或纯医学周边来源复核路线。",
            )
        )
    elif len(routes) > 1:
        findings.append(
            warning(
                path,
                "MULTIPLE_REVIEW_ROUTES",
                "同时出现两条审核路线；请明确整稿唯一最终分流，混合稿走核心医学路线。",
            )
        )

    if PERIPHERAL_REVIEW_ROUTE in routes and CURRENT_CLINICAL_JUDGMENT_RE.search(text):
        findings.append(
            warning(
                path,
                "POSSIBLE_CORE_MEDICAL_ROUTE_CONFLICT",
                "周边来源复核稿出现临床判断信号；请人工确认是否应整稿转为医生逐项复核。",
            )
        )

    if CORE_REVIEW_ROUTE in routes:
        if not CLAIM_ID_RE.search(text):
            findings.append(
                warning(
                    path,
                    "CORE_MEDICAL_CLAIM_ID_MISSING",
                    "核心医学稿未见 claim_id；所有面向受众的核心医学事实句都应进入逐项复核表。",
                )
            )
        if not DOCTOR_REVIEW_PASS_RE.search(text):
            findings.append(
                warning(
                    path,
                    "CORE_MEDICAL_DOCTOR_REVIEW_NOT_PASS",
                    "核心医学稿未见相应专业医生逐项事实复核 PASS；不能视为可直接发布。",
                )
            )
        else:
            if not REVIEWER_RE.search(text):
                findings.append(
                    warning(
                        path,
                        "DOCTOR_REVIEWER_MISSING",
                        "医生逐项复核虽标 PASS，但未见复核人或明确角色。",
                    )
                )
            if not REVIEW_DATE_RE.search(text):
                findings.append(
                    warning(
                        path,
                        "DOCTOR_REVIEW_DATE_MISSING",
                        "医生逐项复核虽标 PASS，但未见可定位复核日期。",
                    )
                )

    if mode == "video":
        if not re.search(r"来源尾卡|完整来源索引", text):
            findings.append(
                warning(path, "VIDEO_SOURCE_TAILCARD_MISSING", "口播稿未见来源尾卡或完整来源索引。")
            )
        if not re.search(r"发布前人工复核|发布前审核", text):
            findings.append(
                warning(path, "VIDEO_REVIEW_BLOCK_MISSING", "口播稿未见发布前人工复核块。")
            )
    elif mode == "article":
        if not re.search(r"来源索引|参考文献", text):
            findings.append(
                warning(path, "ARTICLE_SOURCE_INDEX_MISSING", "文章稿未见来源索引。")
            )
        if not re.search(r"发布前审核|内部审核", text):
            findings.append(
                warning(path, "ARTICLE_REVIEW_BLOCK_MISSING", "文章稿未见发布前审核块。")
            )

    return findings


def read_input(raw_path: str) -> tuple[str, str]:
    if raw_path == "-":
        return "<stdin>", sys.stdin.read()
    path = Path(raw_path).expanduser()
    return str(path), path.read_text(encoding="utf-8")


def render_text(findings: Iterable[AuditWarning]) -> None:
    items = list(findings)
    if not items:
        print("PASS: 未发现机械预检警告。仍需医学、授权、合规和真人文风复核。")
        return
    for item in items:
        location = f":{item.line}" if item.line is not None else ""
        print(f"{item.path}{location} [{item.code}] {item.message}")
    print(
        f"WARN: 共 {len(items)} 条机械警告。警告不等于医学错误；无警告也不代表可发布。",
        file=sys.stderr,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "机械检查医疗内容草稿中的占位符、来源映射、数字来源提示、"
            "商业披露、禁用套路语、审核分流和交付块；不判断医学真实性或法律合规。"
        )
    )
    parser.add_argument("paths", nargs="+", help="UTF-8 Markdown/文本文件；使用 - 从标准输入读取。")
    parser.add_argument(
        "--mode",
        choices=("auto", "article", "video"),
        default="auto",
        help="交付类型；默认按文本特征推定。",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出警告。")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.paths.count("-") > 1:
        print("ERROR: 标准输入 - 只能出现一次。", file=sys.stderr)
        return 2

    all_findings: list[AuditWarning] = []
    try:
        for raw_path in args.paths:
            display_path, text = read_input(raw_path)
            all_findings.extend(audit_text(display_path, text, args.mode))
    except (OSError, UnicodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "warning_count": len(all_findings),
                    "warnings": [asdict(item) for item in all_findings],
                    "scope": (
                        "mechanical_only; does_not_determine_medical_truth_authorization_"
                        "legal_compliance_naturalness_or_publishability"
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        render_text(all_findings)
    return 1 if all_findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
