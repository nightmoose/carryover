"""Baseline versus Meko comparison for one coding-agent task.

The agent command is a template. `{prompt_file}` and `{workdir}` are replaced
with shell-quoted paths. The process runs with its working directory set to
the workspace. No network is required when the command is a local program.

`base` is the pristine fixture (demo/warehouse). Every arm starts from that
tree, then gets its own `workspace start` commit so the directory is a git
root (cursor-agent loads `.cursor/mcp.json` only then). Violations are counted
with check(..., changed_since=base), which ignores `.git`. A fix that exists
only in another agent's workspace is not on disk here.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from carryover.check import check
from carryover.connect import connect

ARMS = ("none", "stuffed", "meko")

# connect writes these after the starting commit. They stay out of that commit.
_CONNECT_PATHS = (".cursor/", "AGENTS.md", "CLAUDE.md", ".mcp.json")


def run_bench(
    *,
    task: str | Path,
    agent_cmd: str,
    base: str | Path,
    out: str | Path,
    arms: list[str] | None = None,
    datapack: str = "carryover-demo",
    agent: str = "cursor",
    agent_id: str | None = None,
    demo: str | Path | None = None,
    timeout: float = 900,
    client: Any | None = None,
) -> dict[str, Any]:
    chosen = _arms(arms)
    task_path = Path(task)
    base_path = Path(base)
    if not task_path.is_file():
        raise FileNotFoundError(f"task not found: {task_path}")
    if not base_path.is_dir():
        raise FileNotFoundError(f"base workspace not found: {base_path}")
    demo_root = Path(demo) if demo is not None else _default_demo(task_path)
    task_text = task_path.read_text(encoding="utf-8")
    results = []
    for arm in chosen:
        results.append(
            _run_arm(
                arm=arm,
                task_text=task_text,
                agent_cmd=agent_cmd,
                base_path=base_path,
                demo_root=demo_root,
                datapack=datapack,
                agent=agent,
                agent_id=agent_id,
                timeout=timeout,
                client=client,
            )
        )
    payload = {
        "task": str(task_path),
        "base": str(base_path),
        "datapack": datapack,
        "arms": results,
    }
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    markdown = render_markdown(payload)
    md_path = out_path.with_suffix(".md") if out_path.suffix == ".json" else out_path.with_name(out_path.name + ".md")
    md_path.write_text(markdown, encoding="utf-8")
    payload["markdown"] = markdown
    payload["markdown_path"] = str(md_path)
    return payload


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Bench",
        "",
        f"Task: {payload.get('task', '')}",
        "",
        "| arm | violations | input tokens | output tokens | est. prompt tokens | seconds |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for arm in payload.get("arms") or []:
        lines.append(
            "| {arm} | {violations} | {input_tokens} | {output_tokens} | {est_prompt_tokens} | {seconds} |".format(
                arm=arm.get("arm", ""),
                violations=_cell(arm.get("violations")),
                input_tokens=_cell(arm.get("input_tokens")),
                output_tokens=_cell(arm.get("output_tokens")),
                est_prompt_tokens=_cell(arm.get("est_prompt_tokens")),
                seconds=_cell(arm.get("seconds")),
            )
        )
    lines.append("")
    return "\n".join(lines)


def parse_usage(stdout: str) -> dict[str, int | None]:
    """Pull token counts from cursor-agent or claude JSON, if the process printed any."""
    found: dict[str, int | None] = {
        "input_tokens": None,
        "output_tokens": None,
        "cache_read_tokens": None,
    }
    decoder = json.JSONDecoder()
    index = 0
    while index < len(stdout):
        start = stdout.find("{", index)
        if start < 0:
            break
        try:
            obj, consumed = decoder.raw_decode(stdout[start:])
        except json.JSONDecodeError:
            index = start + 1
            continue
        usage = obj.get("usage") if isinstance(obj, dict) else None
        if isinstance(usage, dict):
            found = _map_usage(usage)
        index = start + max(consumed, 1)
    return found


def _run_arm(
    *,
    arm: str,
    task_text: str,
    agent_cmd: str,
    base_path: Path,
    demo_root: Path,
    datapack: str,
    agent: str,
    agent_id: str | None,
    timeout: float,
    client: Any | None,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix=f"carryover-bench-{arm}-") as tmp:
        workdir = Path(tmp) / "workspace"
        shutil.copytree(base_path, workdir, ignore=shutil.ignore_patterns(".git"))
        commit_workspace_start(workdir)
        prompt = _prompt(arm, task_text, demo_root)
        if arm == "meko":
            connect(agent, workdir, datapack, agent_id=agent_id or "bench-meko", client=client)
        prompt_path = Path(tmp) / "prompt.md"
        prompt_path.write_text(prompt, encoding="utf-8")
        started = time.perf_counter()
        completed = subprocess.run(
            _render_cmd(agent_cmd, prompt_path, workdir),
            shell=True,
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        elapsed = time.perf_counter() - started
        usage = parse_usage(completed.stdout or "")
        violations = check(workdir, changed_since=base_path)
        rule_ids = sorted({item.rule_id for item in violations})
        row: dict[str, Any] = {
            "arm": arm,
            "violations": len(violations),
            "rule_ids": rule_ids,
            "input_tokens": usage["input_tokens"],
            "output_tokens": usage["output_tokens"],
            "cache_read_tokens": usage["cache_read_tokens"],
            "est_prompt_tokens": len(prompt) // 4,
            "seconds": round(elapsed, 3),
            "returncode": completed.returncode,
        }
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "").strip()
            row["error"] = detail[:500]
        return row


def commit_workspace_start(workdir: str | Path) -> None:
    """Make `workdir` its own git root at one commit, `workspace start`.

    cursor-agent loads `.cursor/mcp.json` only when the workspace is a git
    repository root. The commit happens before `connect`, and connect's files
    are excluded so they are not part of that commit.
    """
    root = Path(workdir)
    env = os.environ.copy()
    env.pop("GIT_DIR", None)
    env.pop("GIT_WORK_TREE", None)
    subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
    exclude = root / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    current = exclude.read_text(encoding="utf-8") if exclude.is_file() else ""
    addition = "".join(f"{path}\n" for path in _CONNECT_PATHS)
    if addition not in current:
        if current and not current.endswith("\n"):
            current += "\n"
        exclude.write_text(current + addition, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, env=env, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=carryover",
            "-c",
            "user.email=carryover@example.invalid",
            "commit",
            "-q",
            "-m",
            "workspace start",
        ],
        cwd=root,
        env=env,
        check=True,
    )


def _prompt(arm: str, task_text: str, demo_root: Path) -> str:
    task = task_text.strip() + "\n"
    if arm == "none":
        return task
    if arm == "meko":
        return task + "\nFollow AGENTS.md.\n"
    parts = [task, "", "# Team knowledge and standards", ""]
    standards = demo_root / "standards.json"
    if standards.is_file():
        parts.append("## standards.json")
        parts.append("")
        parts.append(standards.read_text(encoding="utf-8").rstrip())
        parts.append("")
    knowledge = demo_root / "knowledge"
    if knowledge.is_dir():
        for path in sorted(knowledge.glob("*.md")):
            parts.append(f"## {path.name}")
            parts.append("")
            parts.append(path.read_text(encoding="utf-8").rstrip())
            parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _render_cmd(template: str, prompt_file: Path, workdir: Path) -> str:
    rendered = template.replace("{prompt_file}", shlex.quote(str(prompt_file)))
    return rendered.replace("{workdir}", shlex.quote(str(workdir)))


def _arms(arms: list[str] | None) -> list[str]:
    chosen = list(arms) if arms else list(ARMS)
    unknown = [arm for arm in chosen if arm not in ARMS]
    if unknown:
        raise ValueError(f"unknown bench arm(s): {', '.join(unknown)}")
    if not chosen:
        raise ValueError("at least one bench arm is required")
    return chosen


def _default_demo(task_path: Path) -> Path:
    for candidate in (Path.cwd() / "demo", task_path.resolve().parents[1], Path(__file__).resolve().parents[1] / "demo"):
        if (candidate / "standards.json").is_file() and candidate.name == "demo":
            return candidate
        if (candidate / "knowledge").is_dir() and (candidate / "standards.json").is_file():
            return candidate
    raise FileNotFoundError("demo directory not found for the stuffed arm")


def _map_usage(usage: dict[str, Any]) -> dict[str, int | None]:
    def pick(*keys: str) -> int | None:
        for key in keys:
            if usage.get(key) is not None:
                return int(usage[key])
        return None

    return {
        "input_tokens": pick("inputTokens", "input_tokens"),
        "output_tokens": pick("outputTokens", "output_tokens"),
        "cache_read_tokens": pick("cacheReadTokens", "cache_read_input_tokens", "cache_read_tokens"),
    }


def _cell(value: Any) -> str:
    if value is None:
        return ""
    return str(value)
