"""离线分配两版正文，按版本汇总匿名试读记录。"""
import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path
from statistics import mean

GROUPS = ("general", "grade3")
STATUS = ("NOT_RUN", "OBSERVED", "MISSING", "BLOCKED")
RATINGS = ("voice", "natural", "quality")
QUESTIONS = ("core", "after_prompt", "scope", "action", "uncertainty", "numbers", "payment", "gift", "transfer")
FIELDS = (*RATINGS, *QUESTIONS, "misunderstanding")
HEADER = ["reader", "status", *FIELDS]


def design(readers, seed):
    if type(readers) is not int or readers < 1 or type(seed) is not int:
        raise ValueError("人数须为正整数，种子须为整数")
    rng = random.Random(seed)
    arms = list("AB" * (readers // 2))
    if readers % 2:
        arms.append(rng.choice("AB"))
    rng.shuffle(arms)
    return {f"R{i:04}": arm for i, arm in enumerate(arms, 1)}


def initialise(folder, readers, seed, group="general"):
    if group not in GROUPS:
        raise ValueError("未知读者组")
    key = design(readers, seed)
    plan = dict(group=group, readers=readers, seed=seed, assignments=key)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "allocation.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    with (folder / "reader.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, HEADER)
        writer.writeheader()
        for reader in key:
            writer.writerow(dict(reader=reader, status="NOT_RUN"))


def parse(row):
    status = row["status"]
    if status not in STATUS:
        raise ValueError("未知状态")
    values = {}
    for field in FIELDS:
        value = row[field].strip()
        if not value:
            continue
        if status != "OBSERVED":
            raise ValueError("只有 OBSERVED 行可填写结果")
        if value == "NA" and field != "misunderstanding":
            values[field] = value
            continue
        if value == "P" and field in QUESTIONS:
            values[field] = value
            continue
        allowed = "12345" if field in RATINGS else "01"
        if field == "misunderstanding":
            allowed = "012"
        if len(value) != 1 or value not in allowed:
            raise ValueError(f"请核对 {field}")
        values[field] = int(value)
    if status == "OBSERVED" and "misunderstanding" not in values:
        raise ValueError("请记录是否出现误解")
    return values


def describe(rows):
    counts = Counter(status for status, _ in rows)
    observed = [values for status, values in rows if status == "OBSERVED"]
    metrics = {}
    for field in FIELDS:
        entries = [values.get(field) for values in observed]
        data = [v for v in entries if v not in (None, "NA")]
        metric = dict(n=len(data), missing=entries.count(None), na=entries.count("NA"))
        if field == "misunderstanding":
            for code, label in enumerate(("none", "minor", "serious")):
                metric[label] = data.count(code) if data else None
        elif field in QUESTIONS:
            metric["partial"] = data.count("P")
            metric["full"] = data.count(1)
            metric["mean"] = data.count(1) / len(data) if data else None
        else:
            metric["mean"] = mean(data) if data else None
        metrics[field] = metric
    return dict(rows={s: counts[s] for s in STATUS}, metrics=metrics)


def summary(folder):
    plan = json.loads((folder / "allocation.json").read_text(encoding="utf-8"))
    key = design(plan["readers"], plan["seed"])
    if plan["group"] not in GROUPS or key != plan["assignments"]:
        raise ValueError("请核对分配文件")
    rows = {"A": [], "B": []}
    with (folder / "reader.csv").open(newline="", encoding="utf-8-sig") as f:
        table = csv.DictReader(f, strict=True)
        if table.fieldnames != HEADER:
            raise ValueError("请保留 reader.csv 原表头")
        for row in table:
            if None in row or None in row.values() or row["reader"] not in key:
                raise ValueError(f"第 {table.line_num} 行列数或代号有误，代号不可重复")
            arm = key.pop(row["reader"])
            try:
                rows[arm].append((row["status"], parse(row)))
            except ValueError as exc:
                raise ValueError(f"第 {table.line_num} 行 {exc}") from exc
    if key:
        raise ValueError("缺少读者行，未取得记录请标 MISSING")

    groups = {arm: describe(data) for arm, data in rows.items()}
    status = "NOT_RUN"
    if any(g["rows"]["OBSERVED"] for g in groups.values()):
        status = "DESCRIPTIVE_ONLY"
    if any(g["rows"]["BLOCKED"] or g["metrics"]["misunderstanding"]["serious"]
           for g in groups.values()):
        status = "PAUSE"
    return dict(group=plan["group"], status=status, groups=groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("init", help="新建试读目录")
    start.add_argument("folder", type=Path)
    start.add_argument("--readers", type=int, required=True)
    start.add_argument("--seed", type=int, required=True)
    start.add_argument("--group", choices=GROUPS, default="general")
    commands.add_parser("report", help="输出 JSON 汇总").add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "init":
            initialise(args.folder, args.readers, args.seed, args.group)
        else:
            print(json.dumps(summary(args.folder), indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
