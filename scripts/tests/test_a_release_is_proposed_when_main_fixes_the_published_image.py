"""The weekly scan proposes a release exactly when a release would help.

Two weekly scans were red while main already had every fix, merged as
`chore(deps)`, which release-please does not release (#444). The reports in
`testdata/image_scans/` are the Trivy 0.70.0 output for that period, cut down
to the fields the plan reads:

    published-0.17.42  the published image, six findings
    main-b53c9b9       main with x/net bumped and Go not yet: five are left
    main-82b2d9b       main with both bumped: none is left
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCANS = Path(__file__).parent / "testdata" / "image_scans"
_PUBLISHED = _SCANS / "published-0.17.42.json"
_CLEAN = _SCANS / "main-82b2d9b.json"
_PARTIAL = _SCANS / "main-b53c9b9.json"
_BRANCH = "fix/deps-release-image"
_SHA = "82b2d9b" + "0" * 33
_RELEASE_URL = "https://github.com/mcp-hangar/mcp-hangar-operator/pull/900"
_PR_URL = "https://github.com/mcp-hangar/mcp-hangar-operator/pull/901"


def _plan(published: Path, main: Path, *extra: str, branch_exists: str = "false") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable, str(_ROOT / "scripts" / "plan_image_release.py"),
            "--published", str(published), "--main", str(main),
            "--branch", _BRANCH, "--branch-exists", branch_exists,
            "--sha", _SHA, "--run-url", "https://github.com/run/1", *extra,
        ],
        capture_output=True, text=True, check=False,
    )  # fmt: skip


def _decided(*args: Path | str, branch_exists: str = "false") -> dict[str, str]:
    result = _plan(*args, branch_exists=branch_exists)  # type: ignore[arg-type]
    assert result.returncode == 0, result.stderr
    assert "\n" not in result.stdout.strip(), "the plan goes into GITHUB_OUTPUT as one line"
    return json.loads(result.stdout)


def test_main_has_every_fix_so_a_pull_request_is_asked_for() -> None:
    plan = _decided(_PUBLISHED, _CLEAN)
    assert plan["decision"] == "open"
    for cve in ("CVE-2026-97044", "CVE-2026-97048", "CVE-2026-97049", "CVE-2026-97050", "CVE-2026-97053"):
        assert cve in plan["summary"] and cve in plan["fragment"] and cve in plan["body"]
    assert "v0.17.42 image" in plan["fragment"]


def test_main_still_has_all_of_them() -> None:
    plan = _decided(_PUBLISHED, _PUBLISHED)
    assert plan["decision"] == "not-on-main"
    assert "fragment" not in plan
    assert "Already fixed on `main`" not in plan["summary"]


def test_main_fixes_only_some_so_no_pull_request_and_the_summary_separates_them() -> None:
    plan = _decided(_PUBLISHED, _PARTIAL)
    assert plan["decision"] == "not-on-main"
    left, fixed = plan["summary"].split("Already fixed on `main`")
    # The same CVE is in both halves: fixed in x/net, still in the standard library.
    assert left.count("| CVE-") == 5 and "`stdlib`" in left and "golang.org/x/net" not in left
    assert fixed.count("| CVE-") == 1 and "| CVE-2026-97044 | HIGH | `golang.org/x/net`" in fixed


def test_an_open_release_pr_with_the_fixes_is_pointed_at() -> None:
    plan = _decided(_PUBLISHED, _CLEAN, "--release", str(_CLEAN), "--release-url", _RELEASE_URL)
    assert plan["decision"] == "release-pr"
    assert _RELEASE_URL in plan["summary"]


def test_an_open_release_pr_without_the_fixes_does_not_stop_the_pull_request() -> None:
    plan = _decided(_PUBLISHED, _CLEAN, "--release", str(_PARTIAL), "--release-url", _RELEASE_URL)
    assert plan["decision"] == "open"


def test_a_rerun_points_at_the_pull_request_already_open() -> None:
    plan = _decided(_PUBLISHED, _CLEAN, "--pr-url", _PR_URL, branch_exists="true")
    assert plan["decision"] == "pr-open"
    assert _PR_URL in plan["summary"]


def test_a_branch_without_a_pull_request_is_left_alone() -> None:
    plan = _decided(_PUBLISHED, _CLEAN, branch_exists="true")
    assert plan["decision"] == "branch-left"
    assert _BRANCH in plan["summary"]


def test_a_clean_published_image_asks_for_nothing() -> None:
    assert _decided(_CLEAN, _CLEAN)["decision"] == "none"


def test_findings_only_main_has_are_named(tmp_path: Path) -> None:
    published = json.loads(_PUBLISHED.read_text())
    findings = published["Results"][1]["Vulnerabilities"]
    published["Results"][1]["Vulnerabilities"] = [f for f in findings if f["PkgName"] != "stdlib"]
    older = tmp_path / "published.json"
    older.write_text(json.dumps(published))
    plan = _decided(older, _PARTIAL)
    assert plan["decision"] == "open"
    assert "would also ship" in plan["body"] and "CVE-2026-97050 in `stdlib`" in plan["summary"]


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{}",
        "[]",
        '{"SchemaVersion": 2}',
        '{"SchemaVersion": 2, "Results": null}',
        '{"SchemaVersion": 2, "Results": []}',
        '{"SchemaVersion": 2, "Results": [{"Type": "debian"}]}',
        '{"SchemaVersion": 3, "Results": []}',
    ],
)
def test_an_unusable_scan_of_main_is_an_error_not_a_clean_image(tmp_path: Path, content: str) -> None:
    broken = tmp_path / "main.json"
    broken.write_text(content)
    for main in (broken, tmp_path / "absent.json"):
        result = _plan(_PUBLISHED, main)
        assert result.returncode == 1
        assert result.stdout == ""
        assert "::error::" in result.stderr


def test_the_pull_request_passes_this_repositorys_gates(tmp_path: Path) -> None:
    plan = _decided(_PUBLISHED, _CLEAN)
    assert re.match(r"^fix\(deps\): [a-z]", plan["title"])
    assert re.match(r"^fix/[a-z0-9][a-z0-9._-]*$", _BRANCH)
    for section in ("## Why", "## How tested"):
        assert re.search(rf"^{section}\n\n[A-Z]", plan["body"], re.MULTILINE)
    entry = tmp_path / "image-security-fixes-1.security.md"
    entry.write_text(plan["fragment"])
    check = [sys.executable, str(_ROOT / "scripts" / "build_changelog.py"), "check", str(entry)]
    result = subprocess.run(check, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def _open_pr(tmp_path: Path, *, fail_on: str = "") -> tuple[subprocess.CompletedProcess[str], list[str], Path]:
    """Run the opener against a `gh` that records calls and request bodies."""
    calls = tmp_path / "calls.log"
    stub = tmp_path / "gh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        f'echo "$*" >> {calls}\n'
        f'case "$*" in *--input*) cat > {tmp_path}/"$(basename "$4")".json ;; esac\n'
        f'if [ -n "{fail_on}" ] && [[ "$4" == */{fail_on} ]]; then exit 1; fi\n'
        'case "$2 $3 $4" in\n'
        "  */git/commits/*) echo base-tree ;;\n"
        "  *POST*/git/trees) echo new-tree ;;\n"
        "  *POST*/git/commits) echo new-commit ;;\n"
        f"  *POST*/pulls) echo {_PR_URL} ;;\n"
        "esac\n"
    )
    stub.chmod(0o755)
    env = dict(
        os.environ,
        PATH=f"{tmp_path}:{os.environ['PATH']}",
        GH_TOKEN="t",
        PLAN=json.dumps(_decided(_PUBLISHED, _CLEAN)),
        BRANCH=_BRANCH,
        BASE_SHA=_SHA,
        GITHUB_REPOSITORY="mcp-hangar/mcp-hangar-operator",
        GITHUB_RUN_ID="42",
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary.md"),
    )
    script = ["bash", str(_ROOT / "scripts" / "open_image_release_pr.sh")]
    result = subprocess.run(script, capture_output=True, text=True, env=env, check=False)
    return result, calls.read_text().splitlines(), tmp_path


needs_jq = pytest.mark.skipif(shutil.which("jq") is None, reason="needs jq")


@needs_jq
def test_the_pull_request_is_one_commit_on_the_scanned_main(tmp_path: Path) -> None:
    result, _, sent = _open_pr(tmp_path)
    assert result.returncode == 0, result.stderr
    tree = json.loads((sent / "trees.json").read_text())
    commit = json.loads((sent / "commits.json").read_text())
    pull = json.loads((sent / "pulls.json").read_text())
    assert tree["base_tree"] == "base-tree"
    assert [item["path"] for item in tree["tree"]] == ["changelog.d/image-security-fixes-42.security.md"]
    assert commit["parents"] == [_SHA] and commit["tree"] == "new-tree"
    assert commit["message"] == pull["title"], "a one-commit PR squashes with the commit subject"
    assert json.loads((sent / "refs.json").read_text()) == {"ref": f"refs/heads/{_BRANCH}", "sha": "new-commit"}
    assert (pull["head"], pull["base"]) == (_BRANCH, "main")
    assert _PR_URL in (sent / "summary.md").read_text()


@needs_jq
def test_a_branch_that_appeared_meanwhile_is_not_touched(tmp_path: Path) -> None:
    result, calls, _ = _open_pr(tmp_path, fail_on="refs")
    assert result.returncode == 1
    assert "it was not touched" in result.stdout
    assert "/git/refs" in calls[-1], "nothing may follow a refused branch"
    assert not any("PATCH" in call or "force" in call for call in calls)


@needs_jq
def test_a_pull_request_that_cannot_be_opened_fails_the_run(tmp_path: Path) -> None:
    result, _, _ = _open_pr(tmp_path, fail_on="pulls")
    assert result.returncode == 1
    assert "could not be opened" in result.stdout


def test_only_the_job_that_opens_the_pull_request_can_write() -> None:
    workflow = yaml.safe_load((_ROOT / ".github" / "workflows" / "vulnerability-scan.yml").read_text())
    assert workflow["permissions"] == {"contents": "read"}
    for name, job in workflow["jobs"].items():
        assert "write" not in job.get("permissions", {}).values(), name
        assert ("secrets.RELEASE_BOT" in json.dumps(job)) == (name == "open-release-fix"), name
    assert workflow["jobs"]["release-gap"]["env"]["BRANCH"] == _BRANCH
