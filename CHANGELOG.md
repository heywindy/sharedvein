# Changelog

## Unreleased

- The README has numbers from 4 real sessions with 5 servers in daily use.

## 0.1.3 (2026-12-30)

- **Fixed: with a server that speaks the MCP version of 2026-07-28, a client could wait 27 seconds before it was connected.** The confirmation of a subscription came back with the wrong id, and went to every session. Now what belongs to a subscription goes only to the session that opened it, under the id it chose.
- A session with an open subscription, or with a cancelled request, can leave at once.
- A server that is in use with one MCP version is not switched to another by a second program. That program gets the reason.
- When the broker cannot start, for example because the path of its socket is too long, the session gets the reason.

## 0.1.2 (2026-12-30)

- `--ignore-env 'NAME*'` leaves out every variable that starts so. Some programs give each session many variables of its own, and then nothing was shared.
- More variables that differ in every session are left out without being named.
- `sharedvein status` shows the arguments, the number of sessions, and which variables keep two servers apart. It hides what looks like a secret.
- When a server cannot start or ends early, the session gets the reason on stderr.
- A server that ignores both the end of its stdin and SIGTERM is killed after four seconds.
- Different versions of sharedvein no longer share a broker, and fewer files stay in the cache folder.
- The install lines are safe to run while sessions are open. The old ones broke the program until it was installed again.
- There is a binary for Linux (x86-64) too.

## 0.1.1 (2026-12-30)

- A session that started just as a crashed server was being cleaned up got no server. Now it gets a new one.

## 0.1.0 (2026-12-30)

- The first version. Replaced by 0.1.1.
