# Agent status light for an old iPad

Turns a spare iPad into a desk light that shows what your Claude Code agent is doing:

| Light | Meaning |
|---|---|
| 🔴 Red (pulsing) | The agent is working: thinking or running tools |
| 🟡 Yellow (blinking) | The agent needs you: a permission prompt or a question |
| 🟢 Green | The agent is free and waiting for your next task |

It also shows how long the agent has been in that state, the project folder and the current tool.
Tap the screen to switch between the **traffic light** and the **full-screen glow** style.
If several agents are running, red or yellow wins and the screen shows the count.

![Working](screenshots/working.png)

## How it works

```
Claude Code ──hooks──▶ server.py (your computer, port 8787) ◀──polls every 1s── iPad Safari
```

No app to install on the iPad and nothing to jailbreak: Safari opens a page on your computer.
The page also runs on old iPads stuck on iOS 9 to 12.

## Setup (about 5 minutes)

On the computer where you run Claude Code (it needs `python3` and `curl`; macOS has both):

```bash
cd agent-status-display
python3 server.py          # prints the address to open on the iPad
python3 install-hooks.py   # in a second terminal: adds the hooks to ~/.claude/settings.json
```

Restart your Claude Code sessions so they load the new hooks.

On the iPad:

1. Join the same Wi-Fi network as the computer.
2. Open Safari and go to the address `server.py` printed, for example `http://192.168.1.20:8787`.
3. Tap Share, then **Add to Home Screen**. Opening it from the home screen shows it full screen with no browser bar.
4. **Settings → Display & Brightness → Auto-Lock → Never**, and keep it plugged in.
5. Optional: turn on **Settings → Accessibility → Guided Access** and triple-click the Home button inside the app. This locks the iPad to the light so nobody can leave it.

If macOS asks whether Python may accept incoming connections, choose **Allow**.

## Test it without Claude

```bash
curl -X POST "http://127.0.0.1:8787/set?state=working&label=demo"
curl -X POST "http://127.0.0.1:8787/set?state=attention&label=demo"
curl -X POST "http://127.0.0.1:8787/set?state=idle&label=demo"
```

The same `/set` endpoint works for any other agent or script: call it with `working` when a job starts and `idle` when it finishes.

## Quick start each day

Add an alias to your shell profile (`~/.zshrc` on a Mac), then type `statuslight` to start it:

```bash
alias statuslight='python3 ~/path/to/agent-status-display/server.py'
```

## Remove it

```bash
python3 install-hooks.py --uninstall
```

Your other hooks are left as they were, and the installer saves a backup of `settings.json` every time it runs.

## Notes

- If the server is off, the hooks fail quietly within a second and Claude keeps working normally.
- A "working" session that sends no events for 30 minutes (a crashed terminal, for example) goes back to green. Change it with `STALE_SECONDS=...`.
- Change the port with `PORT=9000 python3 server.py` and `PORT=9000 python3 install-hooks.py`.
- The server listens on your local network with no password. It only shows the status, but don't run it on public Wi-Fi.
