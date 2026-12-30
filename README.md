# sharedvein

**One MCP server for all your sessions.** Eight open sessions hold eight copies of every MCP server. With sharedvein they share one.

[![check](https://github.com/windyboy03/sharedvein/actions/workflows/check.yml/badge.svg)](https://github.com/windyboy03/sharedvein/actions/workflows/check.yml)
[![release](https://img.shields.io/github/v/release/windyboy03/sharedvein?color=ec4647)](https://github.com/windyboy03/sharedvein/releases/latest)
[![written in Blood](https://img.shields.io/badge/written_in-Blood-ec4647)](https://blood-lang.org)
[![license](https://img.shields.io/github/license/windyboy03/sharedvein?color=666666)](LICENSE)

[Install](#install) · [Use](#use) · [What may be shared](#what-may-be-shared) · [Results](#results) · [How it works](#how-it-works)

<img src="docs/film.gif" width="800" alt="Sessions open one after another. With one server for each session, 16 sessions take 831 MB. With sharedvein they share one server and take 80 MB.">

It is one binary of about 750 KB. The client and the server need no change, and nothing leaves your computer.

> [!NOTE]
> sharedvein is new, and Blood is a language in early development. Read [what may be shared](#what-may-be-shared) before you use it. Going back is one edit.

## Install

For a Mac with Apple silicon and macOS 15 or later. On Linux (x86-64, Ubuntu 24.04 or as recent), use `sharedvein-linux-x86_64` in the address.

```sh
mkdir -p ~/.local/bin && cd ~/.local/bin
curl -fL -o sharedvein.new https://github.com/windyboy03/sharedvein/releases/latest/download/sharedvein-macos-arm64
chmod +x sharedvein.new && mv -f sharedvein.new sharedvein
```

The same lines update it, also while sessions are open. Do not write over the file in place: macOS then kills every new start of it.

Each [release](https://github.com/windyboy03/sharedvein/releases) has a `SHA256SUMS.txt`, or [build it yourself](#build).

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

The server cannot ask a session for anything: sampling, elicitation and roots are turned off, because a shared server would not know whom to ask.

Some requests change the server for everyone: when one session sets the log level or subscribes to a resource, the others see the effect.

When a server crashes, the sessions that share it all lose it. Each gets the last lines the server wrote on stderr, and the next session starts a new server.

## Results

Two official MCP servers on an M2 Pro with 32 GB, median of 3 rounds. Memory is the physical footprint of every process involved, sharedvein's own included.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/memory-dark.svg">
  <img src="docs/memory-light.svg" width="700" alt="Memory of one MCP server. One session: 47 MB alone, 52 MB shared. Four: 202 and 60 MB. Eight: 417 and 68 MB. Sixteen: 831 and 80 MB.">
</picture>

| Sessions | everything: native | shared | filesystem: native | shared |
|---:|---:|---:|---:|---:|
| 1 | 47.5 MB | 52.3 MB | 55.3 MB | 55.7 MB |
| 4 | 201.8 MB | 59.8 MB | 226.3 MB | 64.9 MB |
| 8 | 417.0 MB | 68.0 MB | 449.9 MB | 71.7 MB |
| 16 | 830.5 MB | 79.9 MB | 899.4 MB | 84.2 MB |

| server-everything | native | shared |
|---|---:|---:|
| One more session is ready after | 119-126 ms | 4-5 ms |
| 16 sessions started together are ready after | 364 ms | 137 ms |
| A call, one session busy, median | 62-67 µs | 88-102 µs |
| A call, 16 sessions busy at once, median | 539 µs | 331 µs |
| A call, 16 sessions busy at once, p99 | 10.5 ms | 1.4 ms |

**What it costs:** about 1.4 MB for each session, a few MB more than native when there is only one session, and about 20-40 µs on each call. A server that computes for a long time on one thread makes the other sessions wait; these two servers do not, so the table does not show it.

These are small servers. The more memory a server needs, the more sharing saves.

## How it works

Each session runs a small process that passes bytes to a Unix socket (mode 0600, in a folder with mode 0700). Behind it one single-threaded broker owns the server. It gives each request a new id and puts the old one back in the answer, without decoding the rest of the message. Progress goes to the session that asked, other notifications go to all, and the requests of a session that leaves are cancelled. `initialize` reaches the server once; later sessions get the saved answer.

## Build

Needs Blood 0.0.27, Python 3 for the tests, and Node.js for the benchmark. CI tests it on macOS (Apple silicon) and Linux (x86-64); the numbers above are from macOS.

```sh
tools/check.sh
(cd bench && npm ci --ignore-scripts) && python3 bench/bench.py build/sharedvein
```

To change the code, read [CONTRIBUTING.md](CONTRIBUTING.md). What changed between versions is in [CHANGELOG.md](CHANGELOG.md). MIT licensed.
