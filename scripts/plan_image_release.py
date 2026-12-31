#!/usr/bin/env python3
"""Decide whether a release would fix what the scan found in the published image.

`vulnerability-scan.yml` runs this after a red scheduled scan of the published
image, with Trivy JSON reports of that image, of an image built from `main`
and, when a release PR is open, of an image built from its head. Fixes that land as
`chore(deps)` reach `main` without a release; this is what notices.

Decisions:

    none         the published image has no findings (its scan failed otherwise)
    not-on-main  main still has at least one of them; a release would not fix it
    release-pr   an open release PR already has every fix
    pr-open      the pull request this would open is already open
    branch-left  its branch exists without a pull request; it is not touched
    open         main has every fix and nothing is under way

A report that cannot be trusted is an error, never "no findings".
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

TITLE = "fix(deps): release the security fixes already on main"
VERSION_LABEL = "org.opencontainers.image.version"


class ReportError(Exception):
    """A scan report that does not show what was scanned."""


@dataclass(frozen=True)
class Finding:
    cve: str
    package: str
    installed: str
    fixed: str
    severity: str

    @property
    def key(self) -> tuple[str, str]:
        # Not the CVE alone: CVE-2026-97044 was in both x/net and the Go
        # standard library, and main fixed the two in separate commits.
        return (self.cve, self.package)


@dataclass(frozen=True)
class Report:
    version: str
    targets: frozenset[str]
    findings: tuple[Finding, ...]


def load_report(path: Path) -> Report:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["SchemaVersion"] != 2:
            raise ReportError(f"{path}: unknown Trivy schema {data['SchemaVersion']}")
        findings = {}
        for result in data["Results"]:
            for item in result.get("Vulnerabilities") or []:
                fields = ("VulnerabilityID", "PkgName", "InstalledVersion", "FixedVersion", "Severity")
                finding = Finding(*(item[field] for field in fields))
                findings[finding.key] = finding
        config = data.get("Metadata", {}).get("ImageConfig", {}).get("config", {})
        return Report(
            version=(config.get("Labels") or {}).get(VERSION_LABEL, ""),
            # A clean target is still listed, without a `Vulnerabilities` key.
            targets=frozenset(result["Type"] for result in data["Results"]),
            findings=tuple(findings[key] for key in sorted(findings)),
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise ReportError(f"{path}: not a usable Trivy report: {err!r}") from err


def still_present(published: Report, candidate: Report, name: str) -> list[Finding]:
    """The published findings the candidate image still has."""
    missing = published.targets - candidate.targets
    if missing:
        raise ReportError(f"the {name} report does not cover {', '.join(sorted(missing))}; it proves nothing fixed")
    present = {finding.key for finding in candidate.findings}
    return [finding for finding in published.findings if finding.key in present]


def also_on_main(published: Report, main: Report) -> str:
    """A warning when the release would also ship findings of its own."""
    known = {finding.key for finding in published.findings}
    new = [f"{f.cve} in `{f.package}`" for f in main.findings if f.key not in known]
    return f"The release would also ship findings the published image does not have: {', '.join(new)}.\n\n" if new else ""


def table(findings: list[Finding] | tuple[Finding, ...]) -> str:
    rows = [f"| {f.cve} | {f.severity} | `{f.package}` | {f.installed} | {f.fixed} |" for f in findings]
    return "\n".join(["| CVE | Severity | Package | Published | Fixed in |", "|---|---|---|---|---|", *rows])


def fragment(published: Report) -> str:
    grouped: dict[str, list[str]] = {}
    for f in published.findings:
        grouped.setdefault(f"`{f.package}` {f.installed}", []).append(f"{f.cve} ({f.severity})")
    fixes = "; ".join(f"{', '.join(cves)} in {package}" for package, cves in grouped.items())
    image = f"v{published.version} image" if published.version else "previously published image"
    return f"**deps:** the operator image no longer carries these known vulnerabilities, present in the {image}: {fixes}.\n"


def pr_body(published: Report, main: Report, sha: str, run_url: str) -> str:
    return f"""## Why

The scan of the published operator image finds the vulnerabilities below. `main` already fixes all of them, but the fixes have not been released: release-please cuts no release from `chore(deps)` commits. This pull request adds only the changelog entry; its `fix(deps)` title is what causes the patch release.

{table(published.findings)}

{also_on_main(published, main)}Merging this makes release-please open or update the release PR. Nothing is published until that one is merged too.

## How tested

An image built from {sha} was scanned with the same Trivy settings as the published image, and none of these findings is left. Both scans are in {run_url}.

Opened by `vulnerability-scan`. The workflow never updates this branch, so changes pushed to it are safe.
"""


def decide(
    published: Report,
    main: Report,
    release: Report | None,
    release_url: str,
    pr_url: str,
    branch: str,
    branch_exists: bool,
) -> tuple[str, str]:
    """The decision and the text of the job summary."""
    if not published.findings:
        return "none", "The published image has no fixable HIGH or CRITICAL findings; its scan failed for another reason."

    left = still_present(published, main, "main")
    if left:
        text = f"**A release would not fix these.** `main` still has them, so no pull request was opened.\n\n{table(left)}"
        fixed = [finding for finding in published.findings if finding not in left]
        if fixed:
            text += f"\n\nAlready fixed on `main`, not released:\n\n{table(fixed)}"
        return "not-on-main", text

    found = f"`main` fixes every finding in the published image:\n\n{table(published.findings)}\n\n{also_on_main(published, main)}"
    if release and not still_present(published, release, "release PR"):
        return "release-pr", f"{found}**The open release PR already has the fixes: {release_url}.** Merge it to publish them."
    if pr_url:
        return "pr-open", f"{found}**The pull request that releases them is already open: {pr_url}.**"
    if branch_exists:
        return "branch-left", (
            f"{found}**No pull request was opened:** the branch `{branch}` exists without one, and it may hold "
            "someone's changes. Open a pull request from it, or delete it and run this workflow again."
        )
    return "open", f"{found}A pull request that releases them is opened by the next job."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--published", type=Path, required=True)
    parser.add_argument("--main", type=Path, required=True)
    parser.add_argument("--release", type=Path, help="report of the release PR's image, when one is open")
    parser.add_argument("--release-url", default="")
    parser.add_argument("--pr-url", default="", help="the open pull request from --branch, if any")
    parser.add_argument("--branch", required=True)
    parser.add_argument("--branch-exists", choices=("true", "false"), required=True)
    parser.add_argument("--sha", required=True, help="the commit of main that was scanned")
    parser.add_argument("--run-url", required=True)
    args = parser.parse_args()

    try:
        published, on_main = load_report(args.published), load_report(args.main)
        decision, summary = decide(
            published,
            on_main,
            load_report(args.release) if args.release else None,
            args.release_url,
            args.pr_url,
            args.branch,
            args.branch_exists == "true",
        )
    except ReportError as err:
        print(f"::error::{err}", file=sys.stderr)
        return 1

    plan = {"decision": decision, "summary": f"## Would a release fix the published image?\n\n{summary}\n"}
    if decision == "open":
        body = pr_body(published, on_main, args.sha, args.run_url)
        plan |= {"title": TITLE, "fragment": fragment(published), "body": body}
    print(json.dumps(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
