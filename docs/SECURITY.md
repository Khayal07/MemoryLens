# Security

## What could go wrong, and what stops it

| Risk | Answer |
|---|---|
| Someone runs up the bill of the language model | Search needs a login. 10 searches a minute and 50 a day per user, 1000 a day for everyone together. If Redis is down, the counters continue in process memory. |
| Password guessing | 60 tries a minute per address; per account 20 in 15 minutes from one address and 100 from all. Argon2 hashes. |
| Reading other people's data | Every query for searches, collections, votes and usage is filtered by the signed-in user. Someone else's id answers 404, like one that doesn't exist. `tests/integration/test_access.py` tries it for each route. |
| Hidden instructions in a memory or a catalog text | Both are passed to the model as marked data. The model has no tools, its reply must fit a fixed shape, and ids it wasn't given are dropped. `tests/test_prompt_injection.py` |
| SQL injection | Only bound parameters. |
| Script injection | React escapes all text. Links from outside catalogs must be http or https. The content policy allows no inline scripts or styles. |
| Forged addresses to dodge limits | Only the header named in `CLIENT_IP_HEADER` is trusted, and only our own proxy sets it. |
| Oversized requests | Bodies over 64 KB are refused, also when they don't announce their size. |
| Keys in logs | Request URLs of outside catalogs carry keys, so they are not logged. |
| Errors that say too much | Unexpected errors answer with one fixed sentence. Validation errors don't repeat what was sent, because it can be a password. |
| A deployment with default settings | Anything but `ENV=development` counts as production: the API refuses to start with the default `JWT_SECRET`, hides `/docs`, and closes `/metrics` and `/admin` unless they have a token. |

Shared links have 128 random bits. There are no file uploads.

## Known limits

- Tokens are in `localStorage`. The content policy makes stealing them hard, HttpOnly cookies
  would make it harder.
- Signing out forgets the tokens in the browser. The server doesn't revoke them, so a stolen
  refresh token works until it expires (7 days).
- Registering with a taken email says so.
- The daily cap for everyone together also means that many accounts could use it up.

## Before going public

1. Set `ENV=production`, a random `JWT_SECRET` (`openssl rand -hex 32`), and strong passwords
   for Postgres and Redis.
2. Set `CLIENT_IP_HEADER` to the header your proxy sets: `x-real-ip` behind
   `frontend/nginx.conf`, `x-vercel-forwarded-for` behind Vercel. Otherwise all visitors share
   one login limit.
3. Put TLS in front.
4. Set a monthly limit at OpenAI as well.
