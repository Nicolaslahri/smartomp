---
name: windows-desktop
description: Control any desktop app on Nicolas's Windows laptop - list, launch, focus and close windows, click buttons by name, type, shortcuts, clipboard, and read what an app shows through UI Automation (AX). Use for any task in a desktop app that is not a website.
---

# Windows desktop recipes

Two routes. Use A first, B as the fallback:
- **A. omp `computer` helpers (eval, JavaScript).** On Windows they read UI Automation, and press, type into and set values on elements, all in the background, without stealing the mouse.
- **B. PowerShell** (`powershell -NoProfile -Command "..."`). Use it when an element is not exposed, or for launching and keyboard shortcuts.

The first time you use route A in a session, run `await computer.capabilities()` once and remember what it supports.

## 1. Which windows are open
```js
const ws = await computer.windows(); console.log(ws.map(w => `${w.id} | ${w.app} | ${w.title}`).join("\n"));
```
```powershell
Get-Process | Where-Object MainWindowTitle | Select-Object Id, ProcessName, MainWindowTitle | Format-Table -AutoSize
```

## 2. Launch an app and wait for its window
```js
const apps = await computer.apps.list({ query: "notepad" }); console.log(JSON.stringify(apps.slice(0, 5)));
await computer.apps.open("notepad");
const win = await computer.window({ app: "Notepad", wait: 5000 });     // waits up to 5 s for the window
```
PowerShell: `Start-Process notepad`. Other launch forms: `Start-Process "ms-settings:"`, or `Invoke-Item <file or folder>` to open with the default app.

## 3. Read what an app shows, then act on elements (route A)
```js
const win = await computer.window({ app: "Notepad" });
const tree = await win.ax({ maxDepth: 10 });            // ONE string, one node per line: - role "label" [ref=eN]: "value"
console.log(tree.split("\n").slice(0, 80).join("\n"));
const [btn] = await win.find({ role: "button", title: "Save" }); await btn.press();
const [box] = await win.find({ role: "edit" });  await box.type("hello");      // or await box.setValue("hello")
await win.ref("e12").press();                           // press by ref from the tree
await win.menu.select(["File", "Save As"]);             // native menu path, no guessed shortcuts
```
- Re-read `ax()` after the UI changes, because refs can go stale.
- Element routes need no screenshot. You cannot see images, so never rely on screenshots.

## 4. Keys and typing into a whole window
```js
await win.press("ctrl+s"); await win.type("text to the focused control");
```
PowerShell fallback (it activates the window, so it takes focus):
```powershell
$ws = New-Object -ComObject WScript.Shell; $ws.AppActivate("Notepad") | Out-Null; Start-Sleep -Milliseconds 200; $ws.SendKeys("hello{ENTER}")
```
SendKeys codes: `{ENTER}` `{TAB}` `{ESC}` `{BACKSPACE}` `{DEL}` `{UP}` `{F5}`, Ctrl `^`, Shift `+`, Alt `%`. For example `^s`, `^+t`, `%{F4}`. Literal `+^%~(){}[]` must be wrapped in braces.
Long text: `Set-Clipboard -Value "..."` then `^v`.
Never press Enter in a chat app unless the user asked you to send.

## 5. Clipboard
```js
await computer.clipboard.write("text"); console.log(await computer.clipboard.read());
```

## 6. Close: ONLY the window the user named
```powershell
(Get-Process notepad | Where-Object MainWindowTitle | Select-Object -First 1).CloseMainWindow() | Out-Null   # graceful; the app may ask to save
```
Never `Stop-Process` or `taskkill` unless the user asked for it and named the app. Never close the active window "to test".

## Speed rules
- Route A: do find, act and verify in ONE `computer.run`:
```js
await computer.run(async ({ desktop, wait }) => {
  const w = await desktop.window({ app: "Notepad", wait: 5000 });
  const [box] = await w.find({ role: "edit" }); await box.type("hello");
  return (await box.value());
}, { timeout: 30 });
```
- One PowerShell call per phase. Verify once, then report in 1-3 lines.
