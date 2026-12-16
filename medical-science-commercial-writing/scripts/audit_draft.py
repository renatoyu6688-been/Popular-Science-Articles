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
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable


PLACEHOLDER_RE = re.compile(
    r"[\[【][^\]】\n]{0,48}(?:待提供|待核验|需医学复核|待医学复核|待合规复核|"
    r"待(?:[^\]】\n]{0,16}来源[与和])?医生确认)[^\]】\n]{0,48}[\]】]|TODO|TBD|待补充"
)
SOURCE_MARK_RE = re.compile(r"\[(S\d{1,3})\]", re.IGNORECASE)
SOURCE_HEADING_RE = re.compile(
    r"^\s{0,3}#{1,6}\s*(?:完整)?(?:来源索引|文献索引|来源尾卡|参考文献)\s*[:：]?\s*$"
)
SOURCE_ENTRY_RE = re.compile(
    r"^\s*(?:(?:[-+*|]|\d+[.)、])\s*)?(?:\*\*)?\[(S\d{1,3})\](.*)$", re.IGNORECASE
)
REVIEW_BLOCK_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\*\*|【)?(?:发布前(?:人工)?(?:审核|复核)|内部审核|"
    r"内部复核|审核记录|复核记录|内部交接|编辑交接|交接包|医生逐项事实复核表)"
)
NUMERIC_CLAIM_RE = re.compile(
    r"(?:[<>≤≥]\s*\d+(?:\.\d+)?|(?:至少|超过|不低于|不高于)\s*\d+(?:\.\d+)?)"
    r"|\d+(?:\.\d+)?\s*(?:%|％|mg|g|kg|mL|ml|L|μg|µg|微克|毫克|克|"
    r"mmol/L|mmHg|元|万元|倍|例|岁|月龄)"
)
EVIDENCE_CUE_RE = re.compile(
    r"\[S\d{1,3}\]|https?://[\w.-]+|doi\s*[:：]\s*10\.\d+/|pmid\s*[:：]\s*\d+|"
    r"《[^《》\n]{2,128}》|(?:来源|依据|出处)\s*[:：]\s*(?!待|暂无|未提供|不明|指南|说明书)\w{2,}|"
    r"(?:(?-i:[A-Z]{2,8})|[\u4e00-\u9fff]{2,20}(?:学会|协会|组织|卫健委|卫生健康委(?:员会)?))"
    r"\s*(?:发布的?|的)?(?:指南|报告|公告|数据|建议|指出|显示|推荐)",
    re.IGNORECASE,
)
SOURCE_NUMERIC_CONTEXT_RE = re.compile(r"内部数据|用户提供|估算|预计")
UNMAPPED_CLAIM_RE = re.compile(
    r"(?:研究|文献|指南|临床|数据)(?:明确)?(?:显示|表明|证明|证实)"
    r"|(?:行业|本市|全国)(?:领先|第一|最专业)"
)
COMMERCIAL_SIGNAL_RE = re.compile(
    r"品牌|产品|套餐|预约|购买|下单|二维码|优惠|价格|机构|试用|推广|合作|赠送|佣金|"
    r"(?:推荐|欢迎来|欢迎到)[^。，；\n]{0,12}门诊"
)
DISCLOSURE_RE = re.compile(
    r"^\s*[*#> -]*(?:[【\[](?:广告|营销信息|商业推广)[】\]]|广告(?:[|｜:：。]|\s|$))|"
    r"(?:^|[。！\s])本(?:文|期|内容|视频|次)(?:系|是|为|涉及|含有?)(?:商业|付费)?(?:广告|推广|合作|营销信息)|"
    r"(?:商业关系|利益关系|合作说明|关系披露)\s*[:：]\s*(?:无(?:[。，\s]|$)|自营|广告|付费|受赠|赞助)|"
    r"自费购买|(?:无|没有)(?:商业关系|利益关系|商业合作)|(?:本店|本院|本机构|本账号|我们|我院)自营|"
    r"(?:收到|收取|获得|支付|由)[^。，；\n]{0,24}(?:赠送|赠样|免费提供|稿费|稿酬|佣金|赞助|报酬)|获赠"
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


@dataclass(frozen=True)
class AuditWarning:
    path: str
    code: str
    message: str
    line: int | None = None


def warning(path: str, code: str, message: str, line: int | None = None) -> AuditWarning:
    return AuditWarning(path=path, code=code, message=message, line=line)


# Accept complete field values only. A substring such as “通过” in “未通过”
# or a status on a different record is never evidence for this claim.
FIELD_RE = re.compile(
    r"(?:^|[\s|,，;；])(?:(?P<id>claim_id)|"
    r"(?P<status>医生逐项事实复核(?:状态)?|医生复核状态|医生审核状态|复核状态|doctor_review_status)|"
    r"(?P<who>医生复核人|复核人(?:或角色)?|复核医生|reviewer)|"
    r"(?P<date>复核日期|审核日期|review_date))(?=\s|[:：=|,，;；]|$)",
    re.IGNORECASE,
)
TABLE_KEYS = {
    "claim_id与位置": "location", "claim_id及位置": "location",
    "状态与日期": "both", "状态及日期": "both", "医生复核状态/复核人/日期": "combined",
    "状态": "status", "日期": "date", "医生": "who",
}
VALID_STATUS = {"pass", "通过", "已通过"}
EMPTY_RE = re.compile(r"(?:[-—–./?？…]+|待.*|(?:尚)?未(?:填.*|签.*|署名|定|确认|确定|指定|提供|知|通过)|暂无.*|无|"
                      r"空白?|未知|暂缺|不详|不明|占位.*|tbd|todo|pending|null|none|n/?a|unknown)", re.I)
DATE_RE = re.compile(r"(?P<y>20\d{2})(?P<sep>[-./])(?P<m>\d{1,2})(?P=sep)(?P<d>\d{1,2})"
                     r"|(?P<year>20\d{2})年(?P<month>\d{1,2})月(?P<day>\d{1,2})日?")
RECORD_ERROR = "CORE_MEDICAL_REVIEW_FORMAT_INVALID"
NOT_PASS = "CORE_MEDICAL_DOCTOR_REVIEW_NOT_PASS"
ID_MISSING = "CORE_MEDICAL_CLAIM_ID_MISSING"


@dataclass
class Claim:
    line: int
    key: str
    values: dict[str, list[tuple[int, str]]] = field(default_factory=dict)

    def add(self, name: str, number: int, value: str) -> None:
        self.values.setdefault(name, []).append((number, value.strip()))


def calendar_date(value: str) -> bool:
    match = DATE_RE.fullmatch(value)
    if not match:
        return False
    fields = ("y", "m", "d") if match["y"] else ("year", "month", "day")
    try:
        date(*(int(match[key]) for key in fields))
        return True
    except ValueError:
        return False


def table_cells(line: str) -> list[str]:
    # Remove only the outer delimiters, keeping blank cells in their columns.
    row = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", row)]


def column_name(cell: str) -> str:
    name = re.sub(r"\s+", "", cell).casefold()
    match = FIELD_RE.fullmatch(name)
    return match.lastgroup if match else TABLE_KEYS.get(name, "")


def table_claim(number: int, columns: list[str], cells: list[str]) -> Claim:
    claim = Claim(number, "")
    for label, cell in zip(columns, cells):
        if label in ("id", "location"):
            claim.key = re.split(r"[\s，,、（(：:·/]|<br\s*/?>", cell, 1)[0] if label == "location" else cell
        elif label in ("both", "combined"):
            # Older handoffs used one cell. Extract the date at the end, then
            # validate the entire remaining status, including any negation.
            cell = re.sub(r"<br\s*/?>", " ", cell, flags=re.I)
            end = re.search(r"(?<=[\s，,；;/、（(])("+DATE_RE.pattern+r")[)）]?$", cell)
            if end:
                claim.add("date", number, end[1])
                cell = cell[:end.start()].rstrip(" \t，,；;/、（(")
            if label == "combined":
                parts = re.split(r"\s*[/，,；;、]\s*", cell)
                cell = parts[0]
                if len(parts) == 2:
                    claim.add("who", number, parts[1])
            claim.add("status", number, cell)
        elif label:
            claim.add(label, number, cell)
    return claim


def apply_signature(records: list[Claim], shared: Claim) -> None:
    """Share only complete signatures. Never borrow one field from another row."""
    if not records:
        return
    last = records[-1]
    signature = ("who", "date")
    # Old compact layout has adjacent one-line claims and one two-line footer.
    if (len(records) > 1 and not shared.values
            and all(c.line == records[0].line + i for i, c in enumerate(records))
            and all(set(c.values) == {"status"} for c in records[:-1])
            and all(c.values.get("status") and c.values["status"][0][0] == c.line for c in records)
            and all(len(last.values.get(k, [])) == 1 for k in signature)
            and sorted(last.values[k][0][0] for k in signature) == [last.line + 1, last.line + 2]):
        for k in signature:
            shared.values[k] = last.values.pop(k)
    if all(k in shared.values for k in signature):
        for record in records:
            if not any(k in record.values for k in signature):
                record.values.update(shared.values)


def claim_records(path: str, lines: list[str], findings: list[AuditWarning]) -> list[Claim]:
    """Parse the formal table and compact labelled records, preserving field locations."""
    claims: list[Claim] = []
    plain: list[Claim] = []
    shared = Claim(0, "")
    columns: list[str] = []
    header = 0
    row_start = 0
    for number, raw in enumerate([*lines, ""], 1):
        line = raw.replace("`", "").replace("**", "").strip()
        if columns:
            # Copying can insert blank lines or comments before another claim.
            if number <= len(lines) and (not line or re.fullmatch(r"<!--.*?-->", line)):
                continue
            next_table = ("|" in line and number < len(lines) and "|" in lines[number]
                          and all(re.fullmatch(r":?-+:?", c) for c in table_cells(lines[number])))
            if "|" in line and not next_table:
                cells = table_cells(line)
                if number == header + 1 and all(re.fullmatch(r":?-+:?", c) for c in cells):
                    continue
                if len(cells) != len(columns):
                    findings.append(warning(path, RECORD_ERROR, "复核表列数与表头不一致，请核对空列和分隔符。", number))
                claims.append(table_claim(number, columns, cells))
                continue
            if len(claims) == row_start:
                findings.append(warning(path, RECORD_ERROR, "复核表只有表头，没有逐项记录。", header))
            elif not any(k in columns for k in ("who", "date", "both", "combined")):
                apply_signature(claims[row_start:], shared)
            columns = []
            shared = Claim(0, "")
        if (line.startswith("#") or line == "---" or REVIEW_BLOCK_RE.match(line)
                or re.match(r"^(编辑|合规|运营)(校对|复核|审核|签收|签字)", line)):
            apply_signature(plain, shared)
            plain = []
            shared = Claim(0, "")
            if line.startswith("#"):
                line = line.lstrip("# ").strip()
                if not re.match(r"claim_id\b", line, flags=re.I) and not re.search(r"[:：=]", line):
                    continue
        if "|" in line:
            labels = [column_name(c) for c in table_cells(line)]
            if "id" in labels or "location" in labels:
                if labels.count("id") + labels.count("location") != 1:
                    findings.append(warning(path, RECORD_ERROR, "复核表应只有一列主张编号。", number))
                if plain:
                    apply_signature(plain, shared)
                    plain = []
                    shared = Claim(0, "")
                columns, header, row_start = labels, number, len(claims)
                continue
            if re.search(r"医生复核状态|医生逐项事实复核|doctor_review_status", line, re.I) and "status" in labels:
                findings.append(warning(path, ID_MISSING, "复核表缺少 claim_id 栏，请核对主张编号。", number))
                continue

        line = re.sub(r"^(?:[-+*>]|\d+[.)、])\s*", "", line)
        fields = list(FIELD_RE.finditer(line))
        if not fields or line[:fields[0].start()].strip(" |"):
            if (any(m.lastgroup in ("id", "status") for m in fields)
                    or re.search(r"(?:\bclaim_id|医生逐项事实复核|医生复核状态|医生审核状态|doctor_review_status)(?:\s*[:：=]|\s+\S)", line, re.I)):
                findings.append(warning(path, RECORD_ERROR, "复核字段未能归入明确记录，请单独列出。", number))
            continue
        for i, match in enumerate(fields):
            stop = fields[i+1].start() if i+1 < len(fields) else len(line)
            value = line[match.end():stop].lstrip(" \t:=：").rstrip(" \t|,，;；。")
            name = match.lastgroup
            if name == "id":
                current = Claim(number, value)
                claims.append(current)
                plain.append(current)
            elif plain:
                plain[-1].add(name, number, value)
            elif name == "status":
                findings.append(warning(path, NOT_PASS, "医生复核状态缺少对应的主张编号。", number))
            else:
                shared.add(name, number, value)

    apply_signature(plain, shared)
    return claims


def check_claims(path: str, lines: list[str]) -> list[AuditWarning]:
    findings: list[AuditWarning] = []
    claims = claim_records(path, lines, findings)
    if not claims:
        findings.append(warning(path, ID_MISSING, "未找到已填写的 claim_id，请列出每一项医学主张。"))
        findings.append(warning(path, NOT_PASS, "缺少对应主张的医生逐项复核记录。"))
        return findings

    seen: dict[str, int] = {}
    for claim in claims:
        number, key = claim.line, claim.key
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", key)
                or EMPTY_RE.fullmatch(key) or key.casefold() in {"claim_id", "pass", "fail"}):
            findings.append(warning(path, ID_MISSING, "claim_id 为空或格式有误，请填写独立编号。", number))
            key = "本项"
        elif key in seen:
            findings.append(warning(path, "CORE_MEDICAL_CLAIM_ID_DUPLICATE",
                                    f"{key} 与第 {seen[key]} 行的编号重复，请核清后保留唯一记录。", number))
        else:
            seen[key] = number

        states = claim.values.get("status", [])
        if len(states) != 1 or states[0][1].casefold() not in VALID_STATUS:
            where = states[-1][0] if states else number
            findings.append(warning(path, NOT_PASS,
                                    f"{key} 缺少唯一、明确通过的医生复核状态，请核对原始记录。", where))
            continue

        people = claim.values.get("who", [])
        if (len(people) != 1 or not re.search(r"[^\W\d_]", people[0][1])
                or EMPTY_RE.fullmatch(people[0][1].strip(" \t()（）[]【】"))
                or re.search(r"通过|退回|待核|待签|暂未|未签|\b(?:fail|pass|pending)\b", people[0][1], re.I)):
            findings.append(warning(path, "DOCTOR_REVIEWER_MISSING",
                                    f"{key} 请核对复核人或明确角色，不能留空、占位或重复。",
                                    people[-1][0] if people else number))
        dates = claim.values.get("date", [])
        if not dates or not dates[0][1]:
            findings.append(warning(path, "DOCTOR_REVIEW_DATE_MISSING",
                                    f"{key} 缺少复核日期。", dates[0][0] if dates else number))
        elif len(dates) != 1 or not calendar_date(dates[0][1]):
            findings.append(warning(path, "DOCTOR_REVIEW_DATE_INVALID",
                                    f"{key} 请填写唯一且存在的复核日期，如 2026-12-17。", dates[-1][0]))
    return findings


def first_source_heading(lines: list[str]) -> int | None:
    for index, line in enumerate(lines):
        if SOURCE_HEADING_RE.match(line):
            return index
    return None


def source_mapping(path: str, lines: list[str], findings: list[AuditWarning]) -> tuple[set[str], set[str]]:
    """Separate source entries from citations, including later review records."""
    defined: set[str] = set()
    used: set[str] = set()
    in_index = False
    for number, line in enumerate(lines, 1):
        if SOURCE_HEADING_RE.match(line):
            in_index = True
        elif line.lstrip().startswith("#") or line.strip() == "---" or REVIEW_BLOCK_RE.match(line):
            in_index = False
        if in_index:
            entry = SOURCE_ENTRY_RE.match(line)
            if entry:
                details = SOURCE_MARK_RE.sub("", entry.group(2)).strip(" \t*:：-—。")
                if details.startswith("|"):
                    details = details[1:].split("|", 1)[0].strip()
                key = entry.group(1).upper()
                if key in defined:
                    findings.append(warning(path, "SOURCE_ID_DUPLICATE",
                                            f"来源编号 [{key}] 重复，请核对原始出处。", number))
                if (
                    any(char.isalnum() for char in details)
                    and not PLACEHOLDER_RE.search(details)
                    and not EMPTY_RE.fullmatch(details)
                ):
                    defined.add(key)
        else:
            used.update(item.upper() for item in SOURCE_MARK_RE.findall(line))
    return used, defined


def missing_disclosure(lines: list[str]) -> bool:
    """Inspect reader-facing lines, ignoring editorial notes and checklists."""
    commercial = False
    internal = False
    start = 0
    while start < len(lines) and (not lines[start].strip() or REVIEW_ROUTE_RE.fullmatch(lines[start].strip())):
        start += 1
    if start < len(lines) and lines[start].strip() == "---":
        # Skip a leading YAML header, not the reader-facing text that follows it.
        start += 1
        if start < len(lines) and re.match(r"^[\w.-]+\s*:", lines[start]):
            start = next((i+1 for i in range(start+1, len(lines)) if lines[i].strip() == "---"), start)
    for line in lines[start:]:
        if re.match(r"^\s*(?:#{1,6}\s*)?(?:文章正文|公众号正文|可发布正文|完整口播|口播稿|正文)\s*[:：]?\s*$", line):
            internal = False
            continue
        if SOURCE_HEADING_RE.match(line) or REVIEW_BLOCK_RE.match(line) or line.strip() == "---":
            internal = True
        if internal or re.match(r"^\s*[*#> -]*(?:【)?(?:内部备注|编辑备注|内部说明|审核备注|注[:：])", line):
            continue
        if DISCLOSURE_RE.search(line):
            return False
        if COMMERCIAL_SIGNAL_RE.search(line):
            commercial = True
    return commercial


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
        if NUMERIC_CLAIM_RE.search(line) and not (
            EVIDENCE_CUE_RE.search(line) or SOURCE_NUMERIC_CONTEXT_RE.search(line)
        ):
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
        used, defined = source_mapping(path, lines, findings)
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

    if missing_disclosure(lines):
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
        findings.extend(check_claims(path, lines))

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
