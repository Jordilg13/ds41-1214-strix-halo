# Security

## Supported versions

Only the latest release gets fixes.

## What to keep in mind

- **The API has no authentication.** `./ds41` binds it to `127.0.0.1` by default. If you set
  `DS41_HOST=0.0.0.0`, anyone who can reach the port can use the model and its compute; put a firewall or an
  authenticating proxy in front of it.
- **Downloads are pinned.** Every weight file and the prebuilt binary is checked against a sha256 in
  `lib/manifest.tsv` and `lib/defaults.sh` before use; the runtime image is pinned by digest.
- The server runs in a container as your user (not root), with access to `/dev/kfd` and `/dev/dri`.

## Reporting a vulnerability

Please report privately through GitHub: **Security → Report a vulnerability** on this repository. Don't open a
public issue for it. Vulnerabilities in gufo itself should go to [gufo](https://github.com/gufo-org/gufo).
