#!/usr/bin/env python3
"""Bookkeeping for the backlog skill: IDs, status, clear with monthly rotation, format check, migration.

Run from the repo root (or pass --dir). Every command prints a short result; nothing is committed.
Standard library only, Python 3.7+ (macOS /usr/bin/python3 is enough). Under pyenv it runs on the repo's pinned python3;
if that pin is older than 3.7, run it as: PYENV_VERSION=$(pyenv global) backlog.py <command>.

  backlog.py next                      next free fragment and task IDs: "I-811 T-716"
  backlog.py pending                   fragment IDs in the inbox that no backlog file accounts for
  backlog.py status [--open]           the status table rows (only todo/in-progress/blocked with --open)
  backlog.py set T-12 done [sha]       set a task's status (and commit) in the status table
  backlog.py log "line"                append one line to LOG.md
  backlog.py clear [--all] [--dry-run] archive done tasks (and with --all every other one to ABANDONED.md), rotate LOG and inbox
  backlog.py check                     header length, order, duplicates, size; exit 1 on a problem
  backlog.py sort                      status rows and task specs in ascending ID order
  backlog.py migrate [--dry-run]       one-time: short header, one traceability table, sorted (old line kept in LOG)
  backlog.py upgrade [--dry-run]       old layout -> new in one go: CONFIG (tracked from git), migrate, clear, list stray files
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

HEADER_MAX = 200
SIZE_WARN = 30_000
CLEAR_AFTER_DEFAULT = 20
OPEN = {"todo", "in-progress", "blocked"}
TASK_ROW = re.compile(r"^\|\s*(T-\d+)\s*\|")
FRAG_ROW = re.compile(r"^\|\s*(I-\d+)\b[^|]*\|")
SPEC_HEAD = re.compile(r"^###\s+(T-\d+)\b")
T_ID = re.compile(r"\bT-(\d+)\b")
I_ID = re.compile(r"\bI-(\d+)\b")


def num(tid: str) -> int:
    return int(tid.split("-")[1])


class Backlog:
    def __init__(self, root: Path):
        self.dir = root
        self.backlog = root / "BACKLOG.md"
        self.inbox = root / "inbox.md"
        self.log = root / "LOG.md"
        self.abandoned = root / "ABANDONED.md"
        self.config = root / "CONFIG"

    # ---------- files ----------
    def read(self, p: Path) -> str:
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def write(self, p: Path, text: str) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def append(self, p: Path, text: str, blank: bool = True) -> None:
        """Append text; with blank, as a new paragraph (one blank line before it), else as the next line."""
        old = self.read(p)
        if not blank:
            sep = "" if not old or old.endswith("\n") else "\n"
        else:
            sep = "" if not old or old.endswith("\n\n") else ("\n" if old.endswith("\n") else "\n\n")
        self.write(p, old + sep + text)

    def archives(self) -> list[Path]:
        """Every file that holds finished or abandoned work (the legacy single ARCHIVE.md too)."""
        files = sorted((self.dir / "archive").glob("*.md")) + [self.dir / "ARCHIVE.md", self.abandoned]
        return [f for f in files if f.exists()]

    def inboxes(self) -> list[Path]:
        return [f for f in [self.inbox, *sorted((self.dir / "inbox-archive").glob("*.md"))] if f.exists()]

    def setting(self, key: str, default: str) -> str:
        for line in self.read(self.config).splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                if k.strip() == key:
                    return v.strip()
        return default

    # ---------- parsing ----------
    @staticmethod
    def rows(text: str, pattern: re.Pattern[str]) -> list[tuple[int, str]]:
        return [(i, line) for i, line in enumerate(text.splitlines()) if pattern.match(line)]

    @staticmethod
    def cells(line: str) -> list[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    def status_rows(self) -> list[tuple[str, str, str]]:
        """(task id, status, line) for the status table of BACKLOG.md."""
        out = []
        for _, line in self.rows(self.read(self.backlog), TASK_ROW):
            c = self.cells(line)
            if len(c) >= 6:
                out.append((c[0], c[4], line))
        return out

    @staticmethod
    def spec_blocks(lines: list[str]) -> dict[str, tuple[int, int]]:
        """Task id -> (start, end) line range of its `### T-xx` spec (end exclusive)."""
        blocks: dict[str, tuple[int, int]] = {}
        i = 0
        while i < len(lines):
            m = SPEC_HEAD.match(lines[i])
            if not m:
                i += 1
                continue
            j = i + 1
            while j < len(lines) and not lines[j].startswith("### ") and not lines[j].startswith("## "):
                j += 1
            blocks.setdefault(m.group(1), (i, j))
            i = j
        return blocks

    def open_tasks(self) -> set[str]:
        return {t for t, s, _ in self.status_rows() if s in OPEN}

    # ---------- commands ----------
    def next_ids(self) -> tuple[int, int]:
        texts = [self.read(p) for p in [self.backlog, self.log, *self.inboxes(), *self.archives()]]
        everything = "\n".join(texts)
        i = max((int(x) for x in I_ID.findall(everything)), default=0)
        t = max((int(x) for x in T_ID.findall(everything)), default=0)
        return i + 1, t + 1

    def pending(self) -> list[str]:
        inbox_ids = {f"I-{x}" for p in self.inboxes() for x in I_ID.findall(self.read(p))}
        known = {f"I-{x}" for p in [self.backlog, *self.archives()] for x in I_ID.findall(self.read(p))}
        return sorted(inbox_ids - known, key=num)

    def set_status(self, tid: str, status: str, sha: str | None) -> None:
        text = self.read(self.backlog)
        lines = text.splitlines()
        for i, line in enumerate(lines):
            m = TASK_ROW.match(line)
            if m and m.group(1) == tid:
                c = self.cells(line)
                if len(c) < 6:
                    sys.exit(f"{tid}: status row has {len(c)} cells, expected 6")
                c[4] = status
                if sha is not None:
                    c[5] = sha
                lines[i] = "| " + " | ".join(c) + " |"
                self.write(self.backlog, "\n".join(lines) + "\n")
                print(lines[i])
                return
        sys.exit(f"{tid}: no status row")

    def check(self) -> int:
        problems: list[str] = []
        text = self.read(self.backlog)
        if not text:
            print("no BACKLOG.md")
            return 1
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith("## "):
                break
            if len(line) > HEADER_MAX:
                problems.append(f"BACKLOG.md:{n} header line is {len(line)} chars (max {HEADER_MAX})")
        ids = [t for t, _, _ in self.status_rows()]
        if len(ids) != len(set(ids)):
            dup = sorted({t for t in ids if ids.count(t) > 1}, key=num)
            problems.append(f"duplicate status rows: {', '.join(dup)}")
        if ids != sorted(ids, key=num):
            problems.append("status rows are not in ascending ID order (run: backlog.py sort)")
        appended = [l for l in text.splitlines() if re.match(r"^## .*traceability.*\(appended\)", l, re.I)]
        if appended:
            problems.append(f"{len(appended)} appended traceability sections (run: backlog.py migrate)")
        done = sum(1 for _, s, _ in self.status_rows() if s in {"done", "dropped"})
        limit = int(self.setting("clear_after", str(CLEAR_AFTER_DEFAULT)))
        if done > limit:
            problems.append(f"{done} done/dropped tasks still in BACKLOG.md (more than {limit}: run clear)")
        for p in [self.backlog, self.log, self.inbox]:
            size = len(self.read(p).encode())
            if size > SIZE_WARN:
                problems.append(f"{p.name} is {size // 1000} KB (over {SIZE_WARN // 1000} KB: clear rotates it)")
        if (self.dir / "ARCHIVE.md").exists():
            print("note: legacy ARCHIVE.md is still read; new clears go to archive/YYYY-MM.md")
        for p in problems:
            print(p)
        if not problems:
            print("ok")
        return 1 if problems else 0

    @staticmethod
    def tidy(lines: list[str]) -> list[str]:
        """No blank line inside a table, at most one blank line in a row."""
        out: list[str] = []
        for i, line in enumerate(lines):
            if not line.strip():
                nxt = next((l for l in lines[i + 1 :] if l.strip()), "")
                if out and out[-1].startswith("|") and nxt.startswith("|"):
                    continue
                if out and not out[-1].strip():
                    continue
            out.append(line)
        return out

    def sort(self, write: bool = True) -> str:
        lines = self.tidy(self.read(self.backlog).splitlines())
        # status rows: the block of consecutive task rows
        idx = [i for i, l in enumerate(lines) if TASK_ROW.match(l) and len(self.cells(l)) >= 6]
        if idx:
            first, last = idx[0], idx[-1]
            block = lines[first : last + 1]
            rows = [l for l in block if TASK_ROW.match(l)]
            other = [l for l in block if not TASK_ROW.match(l)]
            rows.sort(key=lambda l: num(TASK_ROW.match(l).group(1)))
            lines[first : last + 1] = rows + other
        # specs under "## Tasks": every spec block in ascending order, anything before the first spec kept in place
        try:
            start = next(i for i, l in enumerate(lines) if l.strip() == "## Tasks") + 1
        except StopIteration:
            start = None
        if start is not None:
            end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
            section = lines[start:end]
            blocks = self.spec_blocks(section)
            if blocks:
                lead = section[: min(s for s, _ in blocks.values())]
                specs = [section[s:e] for _, (s, e) in sorted(blocks.items(), key=lambda kv: num(kv[0]))]
                body = [l for b in specs for l in b]
                lines[start:end] = lead + body
        out = "\n".join(lines) + "\n"
        if write:
            self.write(self.backlog, out)
        return out

    def migrate(self, dry: bool) -> None:
        text = self.read(self.backlog)
        lines = text.splitlines()
        notes: list[str] = []
        # 1. header: Branch = the current branch only, Verify moved to its own short section when long
        for i, line in enumerate(lines[:6]):
            if line.startswith("Branch:") and len(line) > HEADER_MAX:
                m = re.match(r"Branch:\s*(\S+)", line)
                created = re.search(r"Created:\s*([0-9-]+)", line)
                verify = re.search(r"Verify:\s*(.*)$", line)
                notes.append(f"- branch history (moved from the BACKLOG.md header by migrate): {line[len('Branch:'):].strip()}")
                new = f"Branch: {m.group(1) if m else '?'}"
                if created:
                    new += f"   Created: {created.group(1)}"
                lines[i] = new
                if verify:
                    lines.insert(i + 1, f"Verify: {verify.group(1).strip()}")
            if line.startswith("Verify:") and len(line) > HEADER_MAX:
                lines[i] = "Verify: see `## Verify` below"
                tasks_at = next((k for k, l in enumerate(lines) if l.startswith("## Status")), len(lines))
                lines[tasks_at:tasks_at] = ["## Verify", line[len("Verify:"):].strip(), ""]
        # 2. fold appended traceability sections into the main table
        out: list[str] = []
        moved: list[str] = []
        skip = False
        for line in lines:
            if re.match(r"^## .*traceability.*\(appended\)", line, re.I):
                skip = True
                continue
            if skip and line.startswith("## "):
                skip = False
            if skip:
                if FRAG_ROW.match(line):
                    moved.append(line)
                continue
            out.append(line)
        if moved:
            at = next((k for k, l in enumerate(out) if l.startswith("## Traceability")), None)
            if at is None:
                out += ["", "## Traceability", "| Fragment | Excerpt | Outcome | Task / reason |", "|----------|---------|---------|---------------|"]
                at = len(out) - 1
            end = at + 1
            while end < len(out) and (out[end].startswith("|") or not out[end].strip()) and not out[end].startswith("## "):
                end += 1
            # last table line of the section
            while end > at and not out[end - 1].startswith("|"):
                end -= 1
            existing = {FRAG_ROW.match(l).group(1) for l in out if FRAG_ROW.match(l)}
            new_rows = [l for l in moved if FRAG_ROW.match(l).group(1) not in existing]
            out[end:end] = new_rows
            notes.append(f"- migrate folded {len(moved)} appended traceability rows ({len(new_rows)} new) into the main table")
        self_text = "\n".join(out) + "\n"
        if dry:
            print("\n".join(notes) or "nothing to migrate")
            return
        self.write(self.backlog, self_text)
        self.sort()
        if notes:
            self.append(self.log, f"## Migrate ({dt.date.today()})\n" + "\n".join(notes) + "\n")
        print("\n".join(notes) or "nothing to migrate")

    def clear(self, everything: bool, dry: bool) -> None:
        today = dt.date.today()
        month = today.strftime("%Y-%m")
        lines = self.read(self.backlog).splitlines()
        status = {t: s for t, s, _ in self.status_rows()}
        archive_ids = {t for t, s in status.items() if s == "done"}
        abandon_ids = {t for t, s in status.items() if s == "dropped" or (everything and s in OPEN)}
        moving = archive_ids | abandon_ids
        remaining_open = {t for t, s in status.items() if s in OPEN} - moving
        if not moving:
            print("nothing done or dropped: nothing changed")
            return

        specs = self.spec_blocks(lines)
        take: set[int] = set()
        arch_rows, ab_rows, arch_specs, ab_specs, trace_rows, ab_trace = [], [], [], [], [], []
        for i, line in enumerate(lines):
            m = TASK_ROW.match(line)
            if m and len(self.cells(line)) >= 6 and m.group(1) in moving:
                (arch_rows if m.group(1) in archive_ids else ab_rows).append(line)
                take.add(i)
        for tid in moving:
            if tid in specs:
                s, e = specs[tid]
                block = lines[s:e]
                (arch_specs if tid in archive_ids else ab_specs).append((num(tid), block))
                take.update(range(s, e))
        # traceability rows whose tasks are all gone from the open work (and that are not open questions)
        for i, line in enumerate(lines):
            if not FRAG_ROW.match(line) or i in take:
                continue
            c = self.cells(line)
            outcome = c[2].upper() if len(c) > 2 else ""
            tasks = {f"T-{x}" for x in T_ID.findall(c[3] if len(c) > 3 else "")}
            if outcome in {"UNCLEAR", "CONFLICT"} or "OPEN" in outcome:
                continue
            if tasks & remaining_open:
                continue
            # rows of only abandoned tasks, and REJECTED rows, belong with the abandoned ideas
            abandoned = (tasks and tasks <= abandon_ids) or outcome == "REJECTED"
            (ab_trace if abandoned else trace_rows).append(line)
            take.add(i)

        kept = [l for i, l in enumerate(lines) if i not in take]
        report = [
            f"{len(arch_rows)} archived, {len(ab_rows)} abandoned, {len(remaining_open)} remain open, "
            f"traceability rows: {len(trace_rows)} archived, {len(ab_trace)} to ABANDONED.md"
        ]

        if arch_rows or trace_rows:
            chunk = [f"## Cleared {today}", "", "| ID | Title | Size | Depends | Status | Commit |", "|----|-------|------|---------|--------|--------|"]
            chunk += sorted(arch_rows, key=lambda l: num(TASK_ROW.match(l).group(1)))
            if trace_rows:
                chunk += ["", "| Fragment | Excerpt | Outcome | Task / reason |", "|----------|---------|---------|---------------|", *sorted(trace_rows, key=lambda l: num(FRAG_ROW.match(l).group(1)))]
            for _, block in sorted(arch_specs):
                chunk += [""] + block
            arch_text = "\n".join(chunk) + "\n"
        else:
            arch_text = ""
        ab_text = ""
        if ab_rows or ab_trace:
            chunk = []
            for line in sorted(ab_rows, key=lambda l: num(TASK_ROW.match(l).group(1))):
                c = self.cells(line)
                chunk.append(f"{c[0]}  {c[1]}  ({today})  abandoned from: {c[4]}  reason: see LOG.md")
            if ab_trace:
                if chunk:
                    chunk.append("")
                chunk += ["| Fragment | Excerpt | Outcome | Task / reason |", "|----------|---------|---------|---------------|", *sorted(ab_trace, key=lambda l: num(FRAG_ROW.match(l).group(1)))]
            for _, block in sorted(ab_specs):
                chunk += ["", "(spec kept)"] + block
            ab_text = "\n".join(chunk) + "\n"

        # LOG rotation: everything to log/<month>.md, lines about still-open tasks carried over
        log_text = self.read(self.log)
        carried = [l for l in log_text.splitlines() if {f"T-{x}" for x in T_ID.findall(l)} & remaining_open]
        # inbox rotation: dump blocks with no fragment that is pending or tied to open work
        pending = set(self.pending())
        open_frags: set[str] = set()
        for i, l in enumerate(kept):
            if FRAG_ROW.match(l):
                open_frags.add(FRAG_ROW.match(l).group(1))
        for tid in remaining_open:
            if tid in specs:
                s, e = specs[tid]
                open_frags |= {f"I-{x}" for l in lines[s:e] for x in I_ID.findall(l)}
        blocks: list[list[str]] = [[]]
        for l in self.read(self.inbox).splitlines():
            if l.startswith("## ") and blocks[-1]:
                blocks.append([])
            blocks[-1].append(l)
        stay, go = [], []
        for b in blocks:
            ids = {f"I-{x}" for l in b for x in I_ID.findall(l)}
            (go if ids and not (ids & (pending | open_frags)) else stay).append(b)
        report.append(f"LOG.md rotated to log/{month}.md ({len(carried)} lines about open tasks carried over); {len(go)} of {len(blocks)} inbox blocks to inbox-archive/{month}.md")

        if dry:
            print("\n".join(report) + "\n(dry run: nothing written)")
            return
        self.write(self.backlog, "\n".join(kept) + "\n")
        if arch_text:
            self.append(self.dir / "archive" / f"{month}.md", arch_text)
        if ab_text:
            self.append(self.abandoned, ab_text)
        if log_text.strip():
            self.append(self.dir / "log" / f"{month}.md", log_text.rstrip("\n") + "\n")
        new_log = f"# Log (older entries in log/)\n\n## Carried over at clear {today}\n" + ("\n".join(carried) + "\n" if carried else "(nothing open)\n")
        self.write(self.log, new_log)
        if go:
            self.append(self.dir / "inbox-archive" / f"{month}.md", "\n".join(l for b in go for l in b) + "\n")
            body = [l for b in stay for l in b]
            if not body or not body[0].startswith("# "):
                body = ["# Inbox (verbatim dumps; accounted-for dumps move to inbox-archive/ on clear)", ""] + body
            self.write(self.inbox, "\n".join(body) + "\n")
        self.sort()
        print("\n".join(report))


KNOWN = {"BACKLOG.md", "inbox.md", "LOG.md", "ABANDONED.md", "ARCHIVE.md", "CONFIG", "archive", "log", "inbox-archive"}


def upgrade(b: Backlog, dry: bool, tracked: bool | None) -> None:
    """One step from the old layout: CONFIG, migrate, clear, then list what does not belong in the folder."""
    import subprocess

    out: list[str] = []
    if not b.config.exists():
        if tracked is None:
            try:
                listed = subprocess.run(["git", "ls-files", str(b.dir)], capture_output=True, text=True, check=False).stdout.strip()
            except OSError:
                listed = ""
            tracked = bool(listed)
        line = f"tracked={'true' if tracked else 'false'}\nclear_after={CLEAR_AFTER_DEFAULT}\n"
        out.append(f"CONFIG: tracked={'true' if tracked else 'false'} ({'files already in git' if tracked else 'not in git'})")
        if not dry:
            b.write(b.config, "# backlog skill settings for this repo\n" + line)
    else:
        out.append("CONFIG: kept as it is")
    print("\n".join(out))
    b.migrate(dry)
    b.clear(False, dry)
    stray = sorted(p.name for p in b.dir.iterdir() if p.name not in KNOWN and not p.name.startswith("."))
    if stray:
        print("not backlog state, move out of the folder: " + ", ".join(stray))
    if not dry:
        b.check()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="docs/backlog")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("next")
    sub.add_parser("pending")
    st = sub.add_parser("status")
    st.add_argument("--open", action="store_true")
    se = sub.add_parser("set")
    se.add_argument("task")
    se.add_argument("status", choices=["todo", "in-progress", "blocked", "done", "dropped"])
    se.add_argument("sha", nargs="?")
    lg = sub.add_parser("log")
    lg.add_argument("line")
    cl = sub.add_parser("clear")
    cl.add_argument("--all", action="store_true")
    cl.add_argument("--dry-run", action="store_true")
    sub.add_parser("check")
    sub.add_parser("sort")
    up = sub.add_parser("upgrade")
    up.add_argument("--dry-run", action="store_true")
    up.add_argument("--tracked", choices=["true", "false"])
    mg = sub.add_parser("migrate")
    mg.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    b = Backlog(Path(a.dir))
    if a.cmd == "next":
        i, t = b.next_ids()
        print(f"I-{i} T-{t}")
    elif a.cmd == "pending":
        p = b.pending()
        print(f"{len(p)} pending" + (": " + " ".join(p) if p else ""))
    elif a.cmd == "status":
        for t, s, line in b.status_rows():
            if not a.open or s in OPEN:
                print(line)
    elif a.cmd == "set":
        b.set_status(a.task, a.status, a.sha)
    elif a.cmd == "log":
        b.append(b.log, a.line + "\n", blank=False)
    elif a.cmd == "clear":
        b.clear(a.all, a.dry_run)
    elif a.cmd == "check":
        sys.exit(b.check())
    elif a.cmd == "sort":
        b.sort()
        print("sorted")
    elif a.cmd == "upgrade":
        upgrade(b, a.dry_run, None if a.tracked is None else a.tracked == "true")
    elif a.cmd == "migrate":
        b.migrate(a.dry_run)


if __name__ == "__main__":
    main()
