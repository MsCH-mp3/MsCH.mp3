# Security

## Reporting a problem

Please do not open a public issue for a security hole. Use **Security > Report a vulnerability** on this
repository's page, and say what you did and what happened. This is a hobby project: there is no reward,
but reports are read and holes get fixed.

## What is protected

- Private routes answer only to the PC the app runs on (with checks against DNS rebinding and cross-site requests).
- Friends in a Jam reach only the Jam pages; paired phones reach a short list.
- The page may only talk to its own server (Content-Security-Policy), so a script that slipped in could not send anything away.
- An update is only started when its SHA-256 checksum matches; without a checksum it is refused.
- Wrong Jam codes and phone PINs are rate limited, and the size of outside requests is limited.

## Known limits

- Add-ons run code inside the app. Only install ones you trust.
- Jam and phone connections on a local network use plain HTTP.
- The public Jam link uses `cloudflared`, downloaded from its official GitHub release; it is only started when it matches the checksum of that release.
- Builds are not code-signed.
- The server is Flask's built-in one, meant for personal use. Do not expose the port to the internet yourself.
