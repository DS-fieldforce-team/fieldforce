#!/usr/bin/env bash
# Checks a running FieldForce from the outside. Use it after every deploy, against the private
# tailnet address first and the public address later.
#
#   SMOKE_PASSWORD='<password of the account>' ./deploy/smoke-test.sh https://fieldforce.<tailnet>.ts.net
#
# Optional: SMOKE_EMAIL (default planner@fieldforce.test). The script never prints the password and
# never logs out or changes anything. It only reads, and signs in once.
set -uo pipefail

BASE="${1:-}"
EMAIL="${SMOKE_EMAIL:-planner@fieldforce.test}"
[[ "$BASE" =~ ^https?://[^/]+$ ]] || { echo "usage: SMOKE_PASSWORD=... $0 https://host[:port]"; exit 2; }
[[ -n "${SMOKE_PASSWORD:-}" ]] || { echo "set SMOKE_PASSWORD (the password of $EMAIL)"; exit 2; }

fail=0
check() { # name, expected, actual
  if [[ "$2" == "$3" ]]; then echo "ok    $1"; else echo "FAIL  $1 (expected $2, got $3)"; fail=1; fi
}
code() { curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$@"; }
login() { # origin, password
  curl -s -i --max-time 20 -X POST "$BASE/api/auth/login" -H 'Content-Type: application/json' \
    -H "Origin: $1" -d "{\"email\":\"$EMAIL\",\"password\":\"$2\"}"
}

check "health is ready"                          200 "$(code "$BASE/api/health/ready")"
check "login page is served"                     200 "$(code "$BASE/login")"
check "dev token route is not there (production)" 404 "$(code -X POST "$BASE/api/auth/token" -d 'username=a&password=b')"
check "no login means 401"                       401 "$(code "$BASE/api/auth/me")"

reply="$(login "$BASE" "$SMOKE_PASSWORD")"
status="$(head -1 <<<"$reply" | cut -d' ' -f2)"
check "login from our own address" 200 "$status"
if [[ "$status" == "400" ]]; then
  echo "      A 400 here usually means a proxy changed the Host header, so it no longer matches"
  echo "      the browser address. See docs/deployment-runbook.md section 8."
fi
cookie_line="$(grep -i '^set-cookie: ff_access=' <<<"$reply" | tr -d '\r')"
for flag in HttpOnly Secure "SameSite=strict" "Path=/api"; do
  grep -qi "$flag" <<<"$cookie_line" && echo "ok    cookie has $flag" || { echo "FAIL  cookie lacks $flag"; fail=1; }
done
if ! grep -qi 'secure' <<<"$cookie_line" && [[ "$BASE" == http://* ]]; then
  echo "      (a Secure cookie is only kept by browsers on https or localhost)"
fi
token="$(sed -n 's/^[Ss]et-[Cc]ookie: ff_access=\([^;]*\).*/\1/p' <<<"$reply" | head -1)"
if [[ -n "$token" ]]; then
  check "the cookie works" 200 "$(code "$BASE/api/auth/me" -H "Cookie: ff_access=$token")"
else
  echo "FAIL  no ff_access cookie in the login reply"; fail=1
fi

check "wrong password is 401"        401 "$(login "$BASE" 'definitely-not-the-password' | head -1 | cut -d' ' -f2)"
check "login from another site is 400" 400 "$(login 'https://evil.example' "$SMOKE_PASSWORD" | head -1 | cut -d' ' -f2)"

[[ $fail -eq 0 ]] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $fail
