#!/usr/bin/env python3
"""Add the status-light hooks to ~/.claude/settings.json (a backup is saved first).

    python3 install-hooks.py              # install
    python3 install-hooks.py --uninstall  # remove them again

Each hook pipes Claude Code's event JSON to the local server. If the server is
not running, curl fails quietly in under a second and Claude carries on.
"""
import json
import os
import shutil
import sys
import time

PORT = os.environ.get("PORT", "8787")
MARK = "agent-status-light"
COMMAND = (
    "curl -s -m 1 -X POST --data-binary @- http://127.0.0.1:%s/hook "
    ">/dev/null 2>&1 || true  # %s" % (PORT, MARK)
)
EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
          "Notification", "Stop", "SubagentStop", "SessionEnd"]
TOOL_EVENTS = {"PreToolUse", "PostToolUse"}

path = os.path.expanduser("~/.claude/settings.json")
settings = {}
if os.path.exists(path):
    with open(path) as f:
        settings = json.load(f)
    backup = path + ".bak-%d" % int(time.time())
    shutil.copy(path, backup)
    print("Backed up your settings to", backup)

hooks = settings.setdefault("hooks", {})

# Remove any earlier copy of our hooks, leaving everything else untouched.
for event in list(hooks):
    groups = []
    for group in hooks[event]:
        kept = [h for h in group.get("hooks", []) if MARK not in h.get("command", "")]
        if kept:
            groups.append(dict(group, hooks=kept))
    if groups:
        hooks[event] = groups
    else:
        del hooks[event]

if "--uninstall" not in sys.argv:
    for event in EVENTS:
        group = {"hooks": [{"type": "command", "command": COMMAND, "timeout": 5}]}
        if event in TOOL_EVENTS:
            group = dict({"matcher": "*"}, **group)
        hooks.setdefault(event, []).append(group)
if not hooks:
    del settings["hooks"]

os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w") as f:
    json.dump(settings, f, indent=2)
    f.write("\n")
print("Removed" if "--uninstall" in sys.argv else "Installed",
      "the status-light hooks in", path)
print("Restart any running Claude Code sessions to pick up the change.")
