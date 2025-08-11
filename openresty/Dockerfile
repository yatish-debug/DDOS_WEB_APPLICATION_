FROM openresty/openresty:1.25.3.2-alpine

# Install lua-resty-redis via OPM
RUN opm get openresty/lua-resty-redis || true

# Keep configs mounted from host via volumes in docker-compose
EXPOSE 8080