#!/bin/sh
# Start MCVT inside Docker: WebSocket hub, web dashboard and AI engine in one container.
set -e
cd /app

mkdir -p storage/logs storage/thumbs storage/sessions storage/journey_clips storage/journeys

# Link host-mounted weights (e.g. mcvt_reid_e2e.pth, veri_sbs_R50-ibn.pth) without hiding baked-in models.
if [ -d /app/engine/models-host ]; then
    for f in /app/engine/models-host/*; do
        [ -e "$f" ] || continue
        base=$(basename "$f")
        ln -sf "$f" "/app/engine/models/$base"
    done
fi

python docker/make_config.py

# One shared secret between the engine and the hub for this container's lifetime.
if [ -z "$ENGINE_TOKEN" ]; then
    ENGINE_TOKEN=$(python -c "import secrets; print(secrets.token_hex(24))")
fi
export ENGINE_TOKEN

# Optional first dashboard account (MCVT_ADMIN_USER + MCVT_ADMIN_PASSWORD, 8+ characters).
if [ -n "$MCVT_ADMIN_USER" ] && [ -n "$MCVT_ADMIN_PASSWORD" ]; then
    MCVT_PASSWORD="$MCVT_ADMIN_PASSWORD" php web/bin/create-user.php "$MCVT_ADMIN_USER" admin || true
fi

php web/bin/ws-server.php &
php web/bin/serve.php &

# The engine runs in the foreground: if it stops, the container stops and Docker restarts it.
exec python engine/run_engine.py --config /app/config.container.yaml
