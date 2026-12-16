"""Optional local check. No model request, user installation or editing of user settings."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Timer
from zipfile import ZipFile

from verify import PACKAGE, SKILL, bundle, check_package, require


def discover(project, profile):
    env = dict(os.environ, CODEX_HOME=str(profile), HOME=str(profile.parent))
    with subprocess.Popen(["codex", "app-server", "--listen", "stdio://"],
                          cwd=project, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8", stderr=subprocess.DEVNULL) as proc:
        def exchange(method, params, request_id=None):
            message = {"method": method, "params": params}
            if request_id is not None:
                message["id"] = request_id
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()
            if request_id is None:
                return
            for line in proc.stdout:
                row = json.loads(line)
                if row.get("id") == request_id and "method" not in row:
                    require("result" in row, f"{method} failed: {row.get('error')}")
                    return row["result"]
            raise RuntimeError("Codex app-server 提前退出或检查超时")

        timer = Timer(30, proc.kill)
        timer.start()
        try:
            exchange("initialize", {"clientInfo": {"name": "local_skill_check", "version": "1"}}, 1)
            exchange("initialized", {})
            result = exchange("skills/list", {"cwds": [str(project)], "forceReload": True}, 2)
            entry = result["data"][0]
            expected = project / ".agents" / "skills" / SKILL.name / "SKILL.md"
            matches = [s for s in entry["skills"] if s["name"] == SKILL.name and
                       Path(s["path"]).resolve() == expected]
            print("matched", len(matches), "errors", len(entry["errors"]))
            require(not entry["errors"] and len(matches) == 1, "加载失败或缺少目标技能")
            skill = matches[0]
            require(skill["enabled"] and skill["scope"] == "repo", "项目技能未启用")
            print(skill["name"], skill["scope"], "enabled")
        finally:
            timer.cancel()
            proc.stdin.close()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.kill()


def main():
    check_package(bundle(), False)
    subprocess.run(["codex", "--version"], check=True)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        project, profile = root / "demo", root / "profile"
        profile.mkdir()
        target = project / ".agents" / "skills"
        target.mkdir(parents=True)
        with ZipFile(PACKAGE) as archive:
            archive.extractall(target)
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        discover(project, profile)


if __name__ == "__main__":
    main()
