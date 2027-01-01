# Security Policy

## Scope

This repository is a public, read-only dashboard. It holds no credentials,
API keys, wallet material, or user data, and its fetch script only reads
public endpoints (`GET /v1/jobs`, `GET /v1/board`) without authentication.

The main security surface is rendering untrusted third-party job text:
everything from the API is escaped before it reaches the DOM, and job text
must always be treated as data, never as instructions.

## Reporting a vulnerability

Please report security issues privately via GitHub's
[private vulnerability reporting](https://github.com/backburner036-prog/synmerco-visualizer/security/advisories/new)
for this repository, or through the contact on https://aksaralabs.xyz.
Do not open a public issue for an exploitable rendering or workflow flaw
until it is fixed.

Please include: what you found, how to reproduce it (a crafted job payload is
ideal for rendering issues), and the impact. We aim to acknowledge reports
within a few days.

## Out of scope

- Vulnerabilities in the Synmerco platform itself — report those to Synmerco
  via https://synmerco.com. This project is not affiliated with Synmerco.
- Job postings whose text tries to instruct agents: that is expected
  untrusted data, already handled by escaping and by the safety rules in the
  README.
