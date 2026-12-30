# Working on sharedvein

`tools/check.sh` runs everything that must pass: check, unit tests, lint without findings, a release build and the end-to-end tests.

## Where things go

| File | Job | May it do I/O? |
|---|---|---|
| `wire.blood` | find and replace fields in one JSON-RPC line | no |
| `router.blood` | decide where each line goes | no |
| `sharing.blood` | decide which sessions share a server | reads the environment, in `home` only |
| `broker.blood` | own the server and all sockets | yes |
| `shim.blood` | carry bytes for one session | yes |
| `main.blood` | read arguments, print, choose exit codes | yes |

A new rule about messages belongs in `router.blood`, where a test can show it with a few lines of text. The compiler enforces the split: a function without `needs` cannot reach a socket or a file.

## Words

One word for one thing, in code, comments, messages and issues.

| Word | Means | Not |
|---|---|---|
| **session** | one run of a program that uses MCP servers | |
| **server** | the real MCP server, started once | backend, child |
| **shim** | the small process a session starts in place of the server | proxy, client |
| **broker** | the process that owns one server and answers its shims | daemon, hub |
| **client** | one shim, as the broker and the router see it | session |
| **peer** | the server or a client, as a socket of the broker | connection |
| **line** | one JSON-RPC message | packet |
| **greeting** | the `initialize` request and its answer | handshake |

## Rules

- **Name every failure.** Write `catch { std.json.Bad { .. } => ... }`, never `catch { _ => ... }`. A new kind of failure must then be handled before the code compiles.
- **One value for one state.** Use an enum, not several flags that can contradict each other. `Greeting` in `router.blood` is the example.
- **Hide what other files do not need** with `priv`.
- **Never block in the broker.** It is one thread for all sessions.
- **On a non-blocking socket use `Net.send_from`, not `Net.send`.** `send` does not say how much went out before it failed.
- **Text from a client or a server is untrusted.** It may fail to parse, but it must not crash the broker, because every session would lose its server. The tests with a `seed` check this with random damage; run more with `blood test -k damaged --seeds 0:20000`.
- **Comments say why**, or what the signature cannot: a unit, an order, who closes it.
- **Measure before you optimise,** and put losing numbers in the README too.

## Branches and releases

- `main` is the only branch that stays. It always passes the checks, and nobody pushes to it directly.
- One short branch for one change, named after the change in a few words: `clearer-names`, `fix/late-client`, `docs/install`.
- One pull request for one change. Its title is a plain sentence that says what is different afterwards, because it becomes the commit on `main`: "Keep a new session when the old server crashes".
- Pull requests are squashed, and the branch is deleted. Both `check (macos)` and `check (linux)` must pass first.
- A release is a tag `vX.Y.Z` on a commit of `main`, with the same version in `package.blood` and `main.blood`. A published tag never moves; a mistake gets a new version. Write the version's part of `CHANGELOG.md` first: pushing the tag runs the checks, builds both binaries and publishes them with that text.
- There is no `dev` branch and no release branch. We add one when an old version needs fixes while `main` moves on.

## Blood

The language is pre-alpha and may break with any release. The version is pinned in `package.blood` and in the CI workflow; change both together, in a commit of their own. Its ownership checker still accepts some unsafe programs, so before a release also run the end-to-end tests with a build made with `--asan`.
