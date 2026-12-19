Check one saved DNS name for a trailing dot, legal backslash escapes, and the DNS wire-length limit.

[![Checks](https://github.com/bde-labs/dns-name-text-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/dns-name-text-check/actions/workflows/checks.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-blue)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/dns-name-text-check dns-name-text-check samples/clean.txt
pipx install git+https://github.com/bde-labs/dns-name-text-check
python3 -B -m dns_name_text_check samples/clean.txt
```

```text
name box\032a.sample.test.
```

## What it checks

Errors are reported in order: `bad-line`, `no-origin`, `relative-name`, `bad-quote`, `bad-escape`, `empty-label`, `long-label`, and `long-name`. A valid name is printed in canonical escaped form, preserving case.

## Scope and non-goals

There is no DNS query, no zone file, no `$ORIGIN`, and no quoted character-string. The checker does not compare names or fold case.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
