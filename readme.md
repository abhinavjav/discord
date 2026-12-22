# Discord Token Checker

Multithreaded Python utility that validates Discord tokens and writes working ones to `valid.txt`.

## Features

- Reads tokens one per line from `tokens.txt` (blank lines and `#` comments skipped)
- Checks each token against `https://discord.com/api/v10/users/@me`
- Writes valid tokens to `valid.txt` (append mode)
- Threaded (`ThreadPoolExecutor`, 10 workers by default) with jitter to avoid 429 bursts
- Respects Discord's `retry_after` on 429 and retries once
- Retries once on network timeouts/connection errors
- Masks tokens in stdout — only first 10 + last 4 chars are printed
- Progress + final summary counters

## Requirements

- Python 3.9+
- `requests`

## Install

```bash
git clone https://github.com/<you>/discord-token-checker.git
cd discord-token-checker
pip install requests
