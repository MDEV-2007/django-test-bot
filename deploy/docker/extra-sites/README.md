# extra-sites

Server-only nginx `server { }` blocks for other projects hosted on the same VPS
(for example UNCO School). Put each site in its own `<name>.conf` file here.

- `*.conf` files in this folder are gitignored: they live only on the server and
  `git pull` never touches them.
- nginx includes them from the end of `deploy/docker/nginx.conf`
  (`include /etc/nginx/extra-sites/*.conf;`).
- The folder is bind-mounted as a directory, so edits are visible after
  `docker compose exec nginx nginx -t && docker compose exec nginx nginx -s reload`.
- These files are NOT run through envsubst; write real domain names and paths.
