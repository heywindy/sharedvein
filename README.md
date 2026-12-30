# sharedvein

One MCP server for all your sessions, written in Blood.

A client starts its own copy of every stdio MCP server in every session. Open eight sessions and you hold eight copies of each. sharedvein starts the server once and lets the sessions share it. Nothing changes for the client or for the server.

## Results

Two official MCP servers on an M2 Pro with 32 GB, median of 3 rounds. Memory is the physical footprint of every process involved, sharedvein's own included.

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

What it costs: about 1.4 MB for each session, a few MB more than native when there is only one session, and about 20-40 µs on each call. A server that computes for a long time on one thread makes the other sessions wait; these two servers do not, so the table does not show it.

These are small servers. The more memory a server needs, the more sharing saves.

## Use

Put `sharedvein --` in front of the command in your MCP configuration:

```json
{ "mcpServers": { "docs": { "command": "/path/to/sharedvein", "args": ["--", "node", "/path/to/server.js"] } } }
```

To go back, remove it again. `sharedvein status` lists the servers that run now.

| Option | |
|---|---|
| `--any-folder` | also share between sessions in different folders |
| `--ignore-env NAME` | also share between sessions where this variable differs |
| `--linger SECONDS` | keep the server this long after its last session (60) |

## What may be shared

Sessions share a server only when command, folder and environment are the same, so two sessions with different API keys get two servers. Variables that differ in every session are left out: those of the terminal, and any that end in `_SESSION_ID`, `_SSE_PORT` or `_ENTRYPOINT`.

**Do not share a server that keeps state for one session**, such as a browser, a debugger, or a "current project" that a tool selects. sharedvein cannot detect this.

The server cannot ask a session for anything: sampling, elicitation and roots are turned off, because a shared server would not know whom to ask.

When a server crashes, the sessions that share it all lose it. The next session starts a new one.

## How it works

Each session runs a small process that passes bytes to a Unix socket (mode 0600, in a folder with mode 0700). Behind it one single-threaded broker owns the server. It gives each request a new id and puts the old one back in the answer, without decoding the rest of the message. Progress goes to the session that asked, other notifications go to all, and the requests of a session that leaves are cancelled. `initialize` reaches the server once; later sessions get the saved answer.

## Build

Needs Blood 0.0.27. CI tests it on macOS (Apple silicon) and Linux (x86-64); the numbers above are from macOS.

```sh
tools/check.sh
(cd bench && npm ci --ignore-scripts) && python3 bench/bench.py build/sharedvein
```

To change the code, read [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.
