# Security

Please report a vulnerability privately, with [Report a vulnerability](https://github.com/windyboy03/sharedvein/security/advisories/new), not in a public issue. Say which version you use, what an attacker needs, and how to reproduce it. Fixes go into the latest version only.

What sharedvein protects, and what it does not:

- The socket has mode 0600 in a folder with mode 0700, so other users of the computer cannot reach your servers. Programs that run as you can, as they can start the servers themselves.
- Sessions with a different command, folder or environment get different servers. `--any-folder` and `--ignore-env` relax this: a shared server then works with the folder and the values of the session that started it.
- Sessions that share a server trust each other. A server that keeps state may show one session what another did.
- Nobody has audited the code. Blood is a language in early development.
