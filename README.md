# multidl-status

Uptime monitor for Multi Downloader. Every 5 minutes GitHub Actions checks:

- the main server (https://multidl.ir/healthz)
- the file server (ParsPack bucket in Tehran: a tiny upload and delete)

On a down or up change it sends one Telegram message through @MultiDlProMonitorBot.
`state.json` keeps the current state between runs.
