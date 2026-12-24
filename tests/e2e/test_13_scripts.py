"""Checks that need no running workflow: the date text of the pre-due SMS, and the setup scripts.
(They still need the stack for its database and for node.)"""
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

import lib

SCRIPTS = os.path.join(lib.REPO, "scripts")


def load_script(name):
    spec = importlib.util.spec_from_file_location("script_" + name, os.path.join(SCRIPTS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def workflow(name_start):
    path = glob.glob(os.path.join(lib.REPO, "n8n", "workflows", name_start + "*.json"))[0]
    with open(path) as f:
        return json.load(f)


def node(wf, name):
    return [n for n in wf["nodes"] if n["name"] == name][0]


# ---------------------------------------------------------------- workflow 01: the date reaches the customer as text

RUN_CODE_NODE = """
const items = JSON.parse(process.argv[1]).map(j => ({ json: j }));
const $ = () => ({ all: () => items });
const fn = new Function('$', process.argv[2]);
console.log(JSON.stringify(fn($).map(i => i.json)));
"""


def test_pre_due_sms_prints_the_date_the_database_holds():
    wf = workflow("01")
    query = node(wf, "Get Due Loans")["parameters"]["query"]
    code = node(wf, "Build SMS Text")["parameters"]["jsCode"]
    d1 = lib.query("SELECT (CURRENT_DATE + 1)::text AS d")[0]["d"]
    d10 = lib.query("SELECT (CURRENT_DATE + 10)::text AS d")[0]["d"]
    tomorrow, in_ten = lib.make_cases([{"status": "PRE_DUE", "emi_due_date": d1}, {"status": "PRE_DUE", "emi_due_date": d10}])
    rows = {r["loan_id"]: r for r in lib.query(query)}
    assert set(rows) == {tomorrow.loan_id, in_ten.loan_id}, rows
    assert [rows[tomorrow.loan_id]["days_until_due"], rows[in_ten.loan_id]["days_until_due"]] == [1, 10]
    for r in rows.values():
        assert re.fullmatch(r"\d{2} [A-Z][a-z]{2} \d{4}", r["due_text"]), r["due_text"]

    # run the Code node the way n8n does, in a timezone west of UTC and in one east of it
    for tz in ("Asia/Kolkata", "America/New_York"):
        out = subprocess.run(["docker", "exec", "-e", "TZ=" + tz, lib.N8N_CONTAINER, "node", "-e", RUN_CODE_NODE,
                              json.dumps(list(rows.values())), code], capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        bodies = {m["loan_id"]: m["body"] for m in json.loads(out.stdout)}
        for loan, r in rows.items():
            assert r["due_text"] in bodies[loan], (tz, bodies[loan])
            assert not re.search(r"\d{4}-\d{2}-\d{2}T", bodies[loan]) and "000Z" not in bodies[loan], bodies[loan]
        assert "will be auto-debited tomorrow" in bodies[tomorrow.loan_id]
        assert "is due on" in bodies[in_ten.loan_id]


CALLING_HOURS_NODE = """
const [now, hours, code] = process.argv.slice(1);
Date.now = () => Date.parse(now);
const $input = { all: () => [{ json: { case_id: 'c1' } }] };
const out = new Function('$input', '$env', code)($input, { CALLING_HOURS: hours });
console.log(JSON.stringify(out[0].json));
"""


@pytest.mark.parametrize("now, hours, wait", [
    ("2026-12-24T02:29:59Z", "", 1),               # 07:59:59 in India
    ("2026-12-24T02:30:00Z", "", 0),               # 08:00
    ("2026-12-24T13:29:59Z", "", 0),               # 18:59:59
    ("2026-12-24T13:30:00Z", "", 13 * 3600),       # 19:00, so 08:00 the next day
    ("2026-12-24T18:30:00Z", "", 8 * 3600),        # midnight
    ("2026-12-24T20:00:00Z", "0-24", 0),
    ("2026-12-24T13:30:00Z", "nonsense", 13 * 3600),
    ("2026-12-24T13:30:00Z", "19-8", 13 * 3600),
])
def test_customers_are_only_called_in_calling_hours(now, hours, wait):
    code = node(workflow("04"), "Check Calling Hours")["parameters"]["jsCode"]
    out = subprocess.run(["docker", "exec", lib.N8N_CONTAINER, "node", "-e", CALLING_HOURS_NODE, now, hours, code],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == {"case_id": "c1", "call_wait_seconds": wait}


def test_every_automatic_call_passes_the_calling_hours_check():
    into = [src for src, c in workflow("04")["connections"].items()
            for branch in c["main"] for link in branch or [] if link["node"] == "Reserve Call Attempt"]
    assert sorted(into) == ["IF Allowed to Call Now?", "Wait for Calling Hours"]


def test_mandate_answer_gives_the_next_date_as_plain_text():
    q = node(workflow("09"), "Write New NACH Details")["parameters"]["query"]
    assert "next_cycle_due_date::text AS next_cycle_due_date" in q


# ---------------------------------------------------------------- scripts


def test_fix_workflow_ids_sets_each_file_id_and_the_links(tmp_path):
    mod = load_script("fix_workflow_ids")
    names = {}
    for f in sorted(glob.glob(os.path.join(lib.REPO, "n8n", "workflows", "*.json"))):
        shutil.copy(f, tmp_path / os.path.basename(f))
        names[json.load(open(f))["name"]] = "NEW" + "x" * 5 + str(len(names)).zfill(2)
    unresolved = []
    changed = [mod.fix_file(str(p), names, unresolved) for p in sorted(tmp_path.glob("*.json"))]
    assert unresolved == [] and all(changed)
    ids = set(names.values())
    for p in sorted(tmp_path.glob("*.json")):
        wf = json.load(open(p))
        assert wf["id"] == names[wf["name"]], p.name
        for n in wf["nodes"]:
            if n["type"] == "n8n-nodes-base.executeWorkflow":
                assert n["parameters"]["workflowId"]["value"] in ids, (p.name, n["name"])
    assert not any(mod.fix_file(str(p), names, []) for p in tmp_path.glob("*.json")), "a second run changed files again"


def test_activate_workflows_fails_when_a_workflow_is_missing_or_not_activated(monkeypatch, capsys):
    mod = load_script("activate_workflows")
    monkeypatch.setattr(mod, "load_api_key", lambda: "k")

    def run(workflows, failing=()):
        calls = []

        def fake_api(method, path, body=None, api_key=""):
            if method == "GET":
                return [{"name": n, "id": "id-" + n} for n in workflows], None
            calls.append(path)
            return ({}, None) if path.split("/")[-2] not in ["id-" + f for f in failing] else (None, "HTTP 400: boom")
        monkeypatch.setattr(mod, "api_request", fake_api)
        try:
            mod.main()
        except SystemExit as e:
            return e.code
        return 0

    assert run(mod.ACTIVATION_ORDER) == 0
    assert run(mod.ACTIVATION_ORDER[1:]) == 1, "a missing workflow went unnoticed"
    assert "not active" in capsys.readouterr().out
    assert run(mod.ACTIVATION_ORDER, failing=[mod.ACTIVATION_ORDER[0]]) == 1, "a failed activation went unnoticed"


def test_setup_n8n_refuses_an_empty_or_example_webhook_key():
    mod = load_script("setup_n8n")
    for bad in ("", "replace_with_random_secret"):
        with pytest.raises(SystemExit):
            mod.check_internal_key({"INTERNAL_WEBHOOK_KEY": bad})
    with pytest.raises(SystemExit):
        mod.check_internal_key({})
    mod.check_internal_key({"INTERNAL_WEBHOOK_KEY": "a-real-secret"})
    assert "Collections Razorpay" not in [c["name"] for c in mod.CREDENTIALS]
    assert "Voice Bot API (Sarvam AI)" not in [c["name"] for c in mod.CREDENTIALS]


def test_env_example_ships_the_webhook_key_empty():
    with open(os.path.join(lib.REPO, ".env.example"), newline="") as f:
        lines = [l.rstrip("\r\n") for l in f if l.startswith("INTERNAL_WEBHOOK_KEY=")]
    assert lines == ["INTERNAL_WEBHOOK_KEY="], lines
