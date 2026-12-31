# sharedvein

**One MCP server for all your sessions.** Eight open sessions hold eight copies of every MCP server. With sharedvein they share one.

[![check](https://github.com/heywindy/sharedvein/actions/workflows/check.yml/badge.svg)](https://github.com/heywindy/sharedvein/actions/workflows/check.yml)
[![release](https://img.shields.io/github/v/release/heywindy/sharedvein?color=ec4647)](https://github.com/heywindy/sharedvein/releases/latest)
[![written in Blood](https://img.shields.io/badge/written_in-Blood-ec4647)](https://blood-lang.org)
[![license](https://img.shields.io/github/license/heywindy/sharedvein?color=666666)](LICENSE)
[![BloodPkg](https://bloodpkg.org/badge/windyboy03/sharedvein.svg)](https://bloodpkg.org/pkg/windyboy03/sharedvein/)

[Install](#install) · [Use](#use) · [What may be shared](#what-may-be-shared) · [Results](#results) · [How it works](#how-it-works)

<img src="docs/film.gif" width="800" alt="Sessions open one after another. With one server for each session, 16 sessions take 882 MB. With sharedvein they share one server and take 80 MB.">

It is one binary of about 750 KB. The client and the server need no change, and nothing leaves your computer.

> [!NOTE]
> sharedvein is new, and Blood is a language in early development. Read [what may be shared](#what-may-be-shared) before you use it. Going back is one edit.

## Install

For a Mac with Apple silicon and macOS 15 or later. On Linux (x86-64, Ubuntu 24.04 or as recent), use `sharedvein-linux-x86_64` in the address.

```sh
mkdir -p ~/.local/bin && cd ~/.local/bin
curl -fL -o sharedvein.new https://github.com/heywindy/sharedvein/releases/latest/download/sharedvein-macos-arm64
chmod +x sharedvein.new && mv -f sharedvein.new sharedvein
```

The same lines update it, also while sessions are open. Do not write over the file in place: macOS then kills every new start of it.

Each [release](https://github.com/heywindy/sharedvein/releases) has a `SHA256SUMS.txt`, or [build it yourself](#build).

## Use

Put `sharedvein --` in front of the command in your MCP configuration:

```json
{ "mcpServers": { "docs": { "command": "/path/to/sharedvein", "args": ["--", "node", "/path/to/server.js"] } } }
```

To go back, remove it again.

```console
$ sharedvein status
node /path/to/server.js
  sessions 2, server 40125, broker 40112, in /work/shop
node /path/to/server.js
  sessions 1, server 40140, broker 40131, in /work/shop
  not shared with server 1 of this list, because these differ: EDITOR_THEME
```

| Option | |
|---|---|
| `--any-folder` | also share between sessions in different folders |
| `--ignore-env NAME` | also share between sessions where this variable differs; `'NAME*'` means every variable that starts so |
| `--linger SECONDS` | keep the server this long after its last session (60) |

## What may be shared

Sessions share a server only when command, folder and environment are the same, so two sessions with different API keys get two servers. Variables that are known to differ in every session are left out, such as those of the terminal and any that end in `_SESSION_ID`.

If sessions still do not share, `sharedvein status` names the variables that differ. Leave them out with `--ignore-env NAME`, or `--ignore-env 'EDITOR_*'` for all that start so. The server gets the values of the session that started it, so do this only for variables it does not use.

**Do not share a server that keeps state for one session**, such as a browser, a debugger, or a "current project" that a tool selects. sharedvein cannot detect this.

With MCP versions before 2026-07-28, the server cannot ask a session for anything: sampling, elicitation and roots are turned off, because a shared server would not know whom to ask. Since that version a question is part of an answer, so it reaches the right session.

A server speaks either the older or the newer protocol, not both at once. If two programs in the same folder need different ones, the second is told so; give it a variable of its own in its MCP configuration.

Some requests change the server for everyone: when one session sets the log level or subscribes to a resource, the others see the effect.

When a server crashes, the sessions that share it all lose it. Each gets the last lines the server wrote on stderr, and the next session starts a new server.

## When something is wrong

- **macOS says that sharedvein "quit unexpectedly",** or it ends with code 137 and "Code Signature Invalid": the file was written over in place while it ran. Run the [install lines](#install) again; they put a new file there.
- **The server does not start:** the session gets the last lines the server wrote on stderr, and the path of the log. Most programs show this in their MCP log.
- **Nothing is shared:** `sharedvein status` names what differs.

## Results

Two official MCP servers on an M5 with 16 GB and macOS 27, median of 5 rounds, with version 0.1.2 and the MCP protocol of 2025-06-18. Memory is the physical footprint of every process involved, sharedvein's own included.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/memory-dark.svg">
  <img src="docs/memory-light.svg" width="700" alt="Memory of one MCP server. One session: 54 MB alone, 57 MB shared. Four: 217 and 63 MB. Eight: 439 and 69 MB. Sixteen: 882 and 80 MB.">
</picture>

| Sessions | everything: native | shared | filesystem: native | shared |
|---:|---:|---:|---:|---:|
| 1 | 54.4 MB | 57.4 MB | 57.5 MB | 60.4 MB |
| 4 | 217.3 MB | 63.0 MB | 230.7 MB | 66.0 MB |
| 8 | 439.2 MB | 69.0 MB | 465.8 MB | 71.9 MB |
| 16 | 881.6 MB | 80.0 MB | 932.6 MB | 90.3 MB |

| server-everything | native | shared |
|---|---:|---:|
| One more session is ready after | 83-91 ms | 4 ms |
| 16 sessions started together are ready after | 322 ms | 97 ms |
| A call, one session busy, median | 41-44 µs | 66-68 µs |
| A call, 4 sessions busy at once, median | 77 µs | 87 µs |
| A call, 16 sessions busy at once, median | 307 µs | 238 µs |
| A call, 16 sessions busy at once, p99 | 1.8 ms | 0.9 ms |

**What it costs:** 3 MB when there is only one session, about 1.4 MB for each session after that, and about 25 µs on each call. With up to 4 busy sessions a call is slower than native, with 16 it is faster.

**A slow tool can hold up the others.** While one session ran a tool that computes for 1 second, another session made a call. With a server that uses one thread, that call took 900 ms shared and 0.1 ms native. With a server that uses several threads it took 0.2 ms both ways. Do not share a server that has slow tools and one thread.

The computer was in normal use: other programs were open and the load was 1.5 to 3.5. [Every round](bench/results/m5.json) is in the repository, and so is [an older run on an M2 Pro](bench/results/m2pro.json) with version 0.1.0: 831 MB became 80 MB.

### In daily use

The two servers above are small, and a script plays the client. This is version 0.1.3 with a real client: 4 sessions of a coding agent, each with the same 5 MCP servers from a working setup, on the same computer.

| | native | shared |
|---|---:|---:|
| Memory of all MCP processes | 1,732 MB | 489 MB |
| MCP processes | 40 | 35 |
| Servers among them, one per session or shared | 20 | 5 |

All 5 servers connected in every session, one of them with the MCP version of 2026-07-28, and no process was left afterwards. It is one run on a busy computer, so read it as a rough size.

## How it works

Each session runs a small process that passes bytes to a Unix socket (mode 0600, in a folder with mode 0700). Behind it one single-threaded broker owns the server. It gives each request a new id and puts the old one back in the answer, without decoding the rest of the message. Progress goes to the session that asked, other notifications go to all, and the requests of a session that leaves are cancelled. `initialize` reaches the server once; later sessions get the saved answer. In the protocol of 2026-07-28 there is no `initialize`, and what a server sends for a subscription goes to the session that opened it.

## Build

Needs Blood 0.0.27, Python 3 for the tests, and Node.js for the benchmark. CI tests it on macOS (Apple silicon) and Linux (x86-64); the numbers above are from macOS.

```sh
tools/check.sh
(cd bench && npm ci --ignore-scripts) && python3 bench/bench.py build/sharedvein
```

To change the code, read [CONTRIBUTING.md](CONTRIBUTING.md). What changed between versions is in [CHANGELOG.md](CHANGELOG.md). MIT licensed.
