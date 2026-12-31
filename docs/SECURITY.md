# Security

## What could go wrong, and what stops it

| Risk | Answer |
|---|---|
| Someone runs up the bill of the language model | Search needs a login. 10 searches a minute and 50 a day per user, 1000 a day for everyone together. If Redis is down, the counters continue in Postgres. |
| Password guessing | 60 tries a minute per address; per account 20 in 15 minutes from one address and 100 from all. Argon2 hashes. |
| Reading other people's data | Every query for searches, collections, votes and usage is filtered by the signed-in user. Someone else's search or collection answers 404, like one that doesn't exist. `tests/integration/test_access.py` tries it for searches, sharing, collections and usage. In the browser, a reply that comes after signing out is thrown away. |
| Hidden instructions in a memory or a catalog text | Both are passed to the model as marked data. The model has no tools, its reply must fit a fixed shape, and ids it wasn't given are dropped. `tests/test_prompt_injection.py` |
| SQL injection | Only bound parameters. |
| Script injection | React escapes all text. Links from outside catalogs must be http or https. The content policy allows no inline scripts or styles. |
| Forged addresses to dodge limits | Only the header named in `CLIENT_IP_HEADER` is trusted, and the proxy in front of the API must overwrite it. The website on Vercel adds the visitor's address together with `ORIGIN_SECRET`; without the right secret that address is ignored. `tests/test_rate_limit.py` and `frontend/tests/middleware.test.ts` try to forge both. The limits per account don't depend on it. |
| Oversized requests | Bodies over 64 KB are refused, also when they don't announce their size. |
| Keys in logs | Request URLs of outside catalogs carry keys, so they are not logged. |
| Private addresses in the visitor statistics | Vercel Web Analytics gets page views only. Share tokens, search ids and everything after `?` are cut off in the browser first. `frontend/tests/visits.test.ts` |
| Errors that say too much | Unexpected errors answer with one fixed sentence. Validation errors don't repeat what was sent, because it can be a password. |
| A deployment with default settings | Anything but `ENV=development` counts as production: the API refuses to start with the default `JWT_SECRET`, hides `/docs`, and closes `/metrics` and `/admin` unless they have a token. |

Shared links have 128 random bits. There are no file uploads.

## Known limits

- Tokens are in `localStorage`. The content policy makes stealing them hard, HttpOnly cookies
  would make it harder.
- Signing out forgets the tokens in the browser. The server doesn't revoke them, and each
  refresh gives a new token for 7 days. Whoever steals one can stay until `JWT_SECRET` changes.
- If the API can be reached without the proxy that overwrites `CLIENT_IP_HEADER`, a caller can
  send any address in it. On Vercel that can't happen, because Vercel itself sets `x-real-ip`.
- On Vercel, `/metrics` shows only the numbers of the copy that answers.
- Registering with a taken email says so.
- The daily cap for everyone together also means that many accounts could use it up.

## Before going public

1. Set `ENV=production`, a random `JWT_SECRET` (`openssl rand -hex 32`), and strong passwords
   for Postgres and Redis.
2. Set `CLIENT_IP_HEADER` to `x-real-ip`, behind `frontend/nginx.conf` and on Vercel. On Vercel
   also set the same `ORIGIN_SECRET` in both projects. Otherwise all visitors share 60 logins a
   minute and 20 sign-ups an hour. To check it, open `/api/v1/health` through the website:
   `your_address` must be your own.
3. Put TLS in front. `frontend/nginx.conf` then sees only your TLS proxy, so add
   `set_real_ip_from` and `real_ip_header` there, or the same limits are shared again.
4. Set a monthly limit at OpenAI as well.
