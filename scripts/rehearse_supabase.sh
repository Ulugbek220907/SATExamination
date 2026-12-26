#!/usr/bin/env bash
# Runs the server against a real, throwaway Postgres and PostgREST (what Supabase's REST API is), with the owner's setup file.
# Needs Postgres 16, a postgrest binary (POSTGREST=path) and tests in content/. Everything lives in a temporary folder.
set -euo pipefail
cd "$(dirname "$0")/.."
BIN=${PG_BIN:-/usr/lib/postgresql/16/bin}; POSTGREST=${POSTGREST:-postgrest}
DIR=$(mktemp -d); PIDS=()
PG() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
stop() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done; PG "$BIN/pg_ctl" -D "$DIR/db" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$DIR"; }
trap stop EXIT
[ "$(id -u)" = 0 ] && chown postgres "$DIR"; chmod 755 "$DIR"
PG "$BIN/initdb" -D "$DIR/db" -U postgres -A trust >/dev/null
PG "$BIN/pg_ctl" -D "$DIR/db" -o "-p 54329 -k $DIR -c listen_addresses=127.0.0.1" -l "$DIR/pg.log" -w start >/dev/null
SQL() { psql -q -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 54329 -U postgres "$@"; }
SQL -c "create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls; grant usage on schema public to anon, authenticated, service_role;"
python scripts/make_setup_sql.py >/dev/null
SQL -f preview/supabase-setup.sql; SQL -f preview/supabase-setup.sql >/dev/null # twice: it must be safe to run again
SECRET=rehearsal-only-secret-of-32-characters-or-more
cat > "$DIR/rest.conf" <<CONF
db-uri = "postgres://postgres@127.0.0.1:54329/postgres"
db-schemas = "public"
db-anon-role = "anon"
jwt-secret = "$SECRET"
server-port = 54330
CONF
"$POSTGREST" "$DIR/rest.conf" >"$DIR/rest.log" 2>&1 & PIDS+=($!)
KEY=$(python - "$SECRET" <<'PY'
import base64, hashlib, hmac, sys
e = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
head = e(b'{"alg":"HS256","typ":"JWT"}') + "." + e(b'{"role":"service_role"}')
print(head + "." + e(hmac.new(sys.argv[1].encode(), head.encode(), hashlib.sha256).digest()))
PY
)
# Supabase puts the REST API under /rest/v1/; a few lines stand in for its gateway.
python - "$DIR" <<'PY' & PIDS+=($!)
import http.server, sys, urllib.error, urllib.request
class Gate(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def pass_on(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) or None
        q = urllib.request.Request("http://127.0.0.1:54330" + self.path.removeprefix("/rest/v1"), body, dict(self.headers), method=self.command)
        try: r = urllib.request.urlopen(q)
        except urllib.error.HTTPError as e: r = e
        data = r.read(); self.send_response(r.status); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    do_GET = do_POST = do_PATCH = pass_on
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", 54331), Gate).serve_forever()
PY
sleep 2
SUPABASE_URL=http://127.0.0.1:54331 SUPABASE_SECRET_KEY=$KEY PORT=${PORT:-8093} python server.py >"$DIR/server.log" 2>&1 & PIDS+=($!)
sleep 2
echo "anon sees: $(curl -s http://127.0.0.1:54330/tests | head -c 160)"
if [ $# -gt 0 ]; then "$@" || { tail -20 "$DIR/server.log" "$DIR/rest.log"; exit 1; }; fi
SQL -c "select test_id, module, correct, total, visitor is not null as visitor, finished is not null as finished, count(*) from attempts group by 1,2,3,4,5,6 order by 1"
grep -E "ERROR|WARNING|Traceback" "$DIR/server.log" || echo "no errors in the server log"
