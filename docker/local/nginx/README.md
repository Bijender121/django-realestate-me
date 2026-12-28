# Learn NGINX with this Django and Next.js project

Start with one question. **When you open `/redoc/`, which program builds the page?**

Your browser sends a **request** asking for a page. NGINX (say “engine X”) reads
the path, sends the request to Django, and returns Django's **response** to the
browser. A server that does this on behalf of other servers is a **reverse proxy**.
This gives the browser one address for both the frontend and the API.
NGINX can also read a file and answer the browser directly.

```text
Browser → localhost:8080
                ↓
          NGINX on port 80
            ├── /redoc/                    → Django at api:8000
            ├── /api/v1/homes/?page=2      → Django at api:8000
            ├── /supersecret/              → Django at api:8000
            ├── /static/admin/css/base.css → /app/staticfiles/admin/css/base.css
            └── / or /homes/42             → Next.js at client:3000
```

**Which address do I open?** With the project running, visit
`http://localhost:8080/redoc/`. In [local.yml](../../../local.yml),
`8080:80` publishes port `8080` on your computer and forwards it to port
`80` inside NGINX. The `api` and `client` services use `expose` for their
internal ports. Compose does not publish those two ports on your computer.
The [practice section](#practice) shows how to test this.

[Django's URL list](../../../config/urls.py) registers `redoc/` and the configured
admin path. `/api/v1/homes/` is an example for learning how routing works.
Django can return `404 Not Found` even when NGINX forwarded the request correctly.

## How the two files work together

| File | When it matters | What it does |
| --- | --- | --- |
| [Dockerfile](Dockerfile) | When you run `docker build` | Creates an **image**, a package containing NGINX and your settings. |
| [nginx.conf](nginx.conf) | When NGINX starts or reloads | Tells NGINX how to handle requests in a **container**, a running instance of the image. |

### Dockerfile, line by line

**1 · `FROM nginx:1.31.11-alpine`**

- `FROM` picks the starting image. It already contains NGINX and the command to start it.
- `nginx` is the [official image](https://hub.docker.com/_/nginx). The `:` separates the image name from its **tag**, the label selecting a version and variant.
- `1.31.11` is the NGINX version. `-alpine` selects Alpine Linux, a small Linux distribution.
- This replaces `1.25.3-alpine`. The version number keeps later builds on this NGINX release. The shorter tag `nginx:alpine` follows new mainline releases automatically when pulled.

**3 · `RUN rm /etc/nginx/conf.d/default.conf`**

- `RUN` executes a command during the build. `rm` means remove a file.
- The first `/` starts at the root of the image's filesystem. `etc/nginx` holds settings, `conf.d` is a folder for extra configuration files, and `default.conf` is the sample site shipped with the image.
- This removes the sample site **inside the image**. Your local files stay in place. This step is optional here because line 5 writes to the same filename.

**5 · `COPY ./nginx.conf /etc/nginx/conf.d/default.conf`**

- `COPY` takes a source and a destination. `./nginx.conf` is the source in the **build context**, the folder you give Docker at the end of `docker build`.
- The second path is inside the image. Your local `nginx.conf` becomes `default.conf` there. Only the filename changes.
- Lines 2 and 4 are blank for readability. After editing the local configuration, rebuild the image and start a new container to use your changes.

**Why does your file start with `upstream`?** The image already has a main
file at `/etc/nginx/nginx.conf`. Here is the relevant part.

```nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
```

`http` groups web settings. `include` reads matching files here. The pattern `*.conf`
matches any filename ending in `.conf`, including the file from line 5.
That puts your settings inside `http` already. Copying your file over the
main file would lose that surrounding block.

Read more in the [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
and [NGINX beginner's guide](https://nginx.org/en/docs/beginners_guide.html).

## nginx.conf, line by line

### How to read the symbols

```nginx
listen 80;
```

`listen` is a **directive**, an instruction to NGINX. `80` is its argument,
the value the instruction needs. A space separates them. `;` ends a simple
instruction. A block uses `{` to open and `}` to close. Indentation helps
you see which instructions belong together. Blank lines have no effect.

| Symbol | Meaning in this file |
| --- | --- |
| `#` | Ignore the rest of this line as a comment. |
| `$` | Read a variable, a named value that can change with each request. |
| `''` | An empty string, meaning no characters. |
| `"..."` | Keep text containing spaces together as one value. |
| `:` in `api:8000` | Separate a computer or service name from its port number. |
| `/` | Starts a URL path in `location` and a filesystem path in `alias`. |

### Lines 1–12 · Where can NGINX send a request?

| Line | Code | What it does and why |
| --- | --- | --- |
| 1 | `upstream api {` | `upstream` defines a group of servers. `api` is the name you give the group so line 36 can refer to it. |
| 2 | `server api:8000;` | Inside an upstream, `server` adds a destination. Here `api` is the Docker Compose service name and `8000` is the port where Django listens. |
| 3 | `}` | Finish the `api` group. A group can have several servers. Yours has one. |
| 5 | `map $http_upgrade $connection_upgrade {` | `map` looks at the incoming `Upgrade` header (`$http_upgrade`) and decides the value of a new variable (`$connection_upgrade`) used on line 33. |
| 6 | `default upgrade;` | `default` is the fallback when no other entry matches. Any nonempty value here selects the word `upgrade`. |
| 7 | `'' close;` | If the header is missing or empty, choose `close`. This tells the app to close its connection to NGINX after the response. |
| 8 | `}` | Finish the lookup table. |
| 10 | `upstream client {` | Make a second group called `client` for the frontend. |
| 11 | `server client:3000;` | Connect to the `client` service on port `3000`, where Next.js listens. |
| 12 | `}` | Finish the `client` group. |

**Why write `api` twice?** The first name is your NGINX label. The second
name is how Docker finds the container. If you renamed the group to `backend`,
you would use `proxy_pass http://backend;` and keep `server api:8000;`.
Inside the NGINX container, `localhost` means that same container. Docker can
find `api` and `client` by name when all three share the `estate_prod_nw` network.

See [upstream groups](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#upstream),
[map](https://nginx.org/en/docs/http/ngx_http_map_module.html#map) and
[Compose networking](https://docs.docker.com/compose/how-tos/networking/).

### Lines 14–19 · How does NGINX accept requests?

| Line | Code | What it does and why |
| --- | --- | --- |
| 14 | `server {` | At this level, `server` starts a block for **incoming** requests. Compare line 2, which lists an **outgoing** destination. |
| 15 | `listen 80;` | Accept ordinary HTTP on port `80` inside the container. A port is a numbered place where a program accepts connections. Docker can publish it on another port on your computer. |
| 17 | `client_max_body_size 20M;` | Limit the whole request body, such as an uploaded photo plus form fields. `20M` means 20 mebibytes (MiB), or 20 × 1,024 × 1,024 bytes. A 21 MiB body gets HTTP error `413`. A 5 MiB body passes this check. |
| 19 | `error_log /var/log/nginx/error.log error;` | `error_log` sets a log destination. `/var/log/nginx/error.log` is the path. The final `error` is the minimum severity, so warnings are skipped and more serious errors are included. |

See [request size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size)
and [error log levels](https://nginx.org/en/docs/ngx_core_module.html#error_log).

### Lines 21–33 · What does NGINX tell the app?

A **header** is a name and a value that travel with a request or response.
In `proxy_set_header Host $host;`, read the words as “set the outgoing
request header named `Host` to the current value of `$host`.”
These settings apply to both proxied apps in this file.

| Line | Code | What it does and why |
| --- | --- | --- |
| 21 | `proxy_set_header Host $host;` | `Host` tells the app which site the browser requested. With `localhost:8080`, `$host` normally gives `localhost` without the port. Django can check that name against `ALLOWED_HOSTS`. |
| 23 | `proxy_set_header X-Real-IP $remote_addr;` | `X-Real-IP` carries `$remote_addr`, the IP address directly connected to NGINX. This could be another proxy or a Docker gateway. |
| 25 | `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` | `X-Forwarded-For` records a list of addresses. `$proxy_add_x_forwarded_for` appends the direct peer to the incoming list. If no list exists, it starts with that peer. |
| 27 | `proxy_set_header X-Forwarded-Proto $scheme;` | `X-Forwarded-Proto` reports the protocol NGINX received. `$scheme` is `http` here. It would be `https` if NGINX handled HTTPS. |
| 29 | `proxy_http_version 1.1;` | `proxy_http_version` selects the HTTP version used from NGINX to the app. `1.1` supports the WebSocket handshake shown below. It became the default in NGINX 1.29.7, so this line is now optional. |
| 31 | `proxy_set_header Upgrade $http_upgrade;` | `Upgrade` asks to switch protocols. Forward the browser's value, such as `websocket`. If the value is empty, NGINX omits the header. |
| 33 | `proxy_set_header Connection $connection_upgrade;` | `Connection` tells the app how to treat this connection. Use the value chosen on lines 5–8. |

For example, if `X-Forwarded-For` arrives as `192.0.2.10` and NGINX sees
`192.0.2.20` connecting, the app receives `192.0.2.10, 192.0.2.20`.
Clients can supply header values, so the first address alone is unreliable
for deciding who gets access.

**Try reading the map.** A WebSocket lets a browser and server keep exchanging
messages after the initial request. A development server can use this to tell
a browser that you edited a file. NGINX must explicitly pass the upgrade
headers, and the app must agree to the switch.

| Request from the browser | `Upgrade` sent to the app | `Connection` sent to the app |
| --- | --- | --- |
| Ordinary page load, no `Upgrade` header | Omitted | `close` |
| WebSocket handshake with `Upgrade: websocket` | `websocket` | `upgrade` |

See [proxy headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header),
[proxy HTTP version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version)
and [WebSocket proxying](https://nginx.org/en/docs/http/websocket.html).

### Lines 35–56 · Which app gets each URL?

A `location` groups instructions for matching paths. Your active locations
all use **prefixes**, meaning the starting characters of a path. The longest
matching prefix wins. For `/redoc/`, both `/` and `/redoc` match. The longer
`/redoc` wins. The query string, such as `?page=2`, does not decide the match.

| Line | Code | What it does and why |
| --- | --- | --- |
| 35 | `location /api/v1/ {` | Match paths starting with `/api/v1/`. Here `api` stands for application programming interface and `v1` means version 1. These are names chosen by the project. |
| 36 | `proxy_pass http://api;` | `proxy_pass` forwards the request. `http://` tells NGINX to use HTTP, and `api` selects the group on line 1. The whole path and query go to Django. |
| 37 | `access_log /var/log/nginx/api_access.log;` | `access_log` records requests, including their status codes, in a separate API log. Even a successful `200 OK` gets an entry. |
| 38 | `error_log /var/log/nginx/api_error.log error;` | Write API errors at severity `error` or higher to this file, overriding line 19 for this location. |
| 39 | `}` | End the API rules. |
| 41 | `location /supersecret {` | Match paths starting with `/supersecret`, intended for Django admin. This also matches `/supersecretary` because there is no trailing slash or exact-match rule. |
| 42 | `proxy_pass http://api;` | Send the original path to Django. Django still handles the login and permissions. |
| 43 | `access_log /var/log/nginx/admin_access.log;` | Keep an access log for this location. Errors still use line 19. |
| 44 | `}` | End the admin rules. |
| 46 | `location /redoc {` | Match the prefix `/redoc`, including `/redoc/`. ReDoc displays your API documentation. |
| 47 | `proxy_pass http://api;` | Forward the request to Django, where `redoc/` is registered. |
| 48 | `}` | End the ReDoc rules. |
| 50 | `#   location /api/v1/auth/google {` | The `#` disables this more specific Google sign-in path. |
| 51 | `#     proxy_pass http://client/google;` | Also disabled. If all three lines were enabled, the matching prefix would be replaced with `/google` and sent to Next.js. |
| 52 | `#   }` | The closing brace is commented out too. Today `/api/v1/auth/google` goes to Django through line 35. |
| 54 | `location / {` | Match `/`, the fallback for paths with no longer match. |
| 55 | `proxy_pass http://client;` | Send the request to the `client` group on line 10. For example, Next.js receives `/homes/42` and decides whether that page exists. |
| 56 | `}` | End the fallback rules. |

Your Compose service mounts the `logs_store` volume at `/var/log/nginx`.
That is where the custom API and admin log files live. These files can
survive replacing the container. They are separate from the messages you
normally see in `docker compose logs`.

**Watch the slash on line 36.** Suppose the browser asks for
`/api/v1/homes/?page=2` inside the `/api/v1/` location.

| Setting | Path and query received by Django | Why |
| --- | --- | --- |
| `proxy_pass http://api;` (yours) | `/api/v1/homes/?page=2` | No path follows the group name, so NGINX keeps the request path. |
| `proxy_pass http://api/;` | `/homes/?page=2` | The final `/` replaces the matching `/api/v1/` prefix. |

A request for just `/api/v1` gets a `301` redirect to add the final slash
because line 35 ends in `/` and uses `proxy_pass`.

**Check the admin path.** [Local Django settings](../../../config/settings/local.py)
read `DJANGO_ADMIN_URL` with a default of `admin/`. For `/supersecret/` to work,
the Django path must be `supersecret/`. If Django uses its default, `/admin/`
through this NGINX file goes to Next.js. A custom path alone provides no
authentication.

See [location matching](https://nginx.org/en/docs/http/ngx_http_core_module.html#location),
[proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
and [access logs](https://nginx.org/en/docs/http/ngx_http_log_module.html#access_log).

### Lines 58–64 · How does a CSS file reach the browser?

**Static files** are files such as stylesheets, scripts and images that can
be served directly from disk. A **cache** saves a copy for reuse.

| Line | Code | What it does and why |
| --- | --- | --- |
| 58 | `location /static/ {` | Handle paths starting with `/static/`. This wins over `/` even though it appears later. |
| 59 | `alias /app/staticfiles/;` | `alias` replaces the matched URL prefix with the directory `/app/staticfiles/` inside NGINX. The trailing slashes keep the directory and filename separated. |
| 60 | `expires 30d;` | `expires` sets freshness information on successful file responses. `30d` means 30 days. NGINX sends an `Expires` date and `Cache-Control: max-age=2592000`. |
| 61 | `add_header Cache-Control "public, max-age=2592000";` | `add_header` adds a response header for the browser. `Cache-Control` is the header name. Inside the quotes, `public` allows shared caches to store the response and `max-age` sets freshness in seconds. |
| 63 | `}` | End the static file rules. Line 62 is blank. |
| 64 | `}` | End the `server` block opened on line 14. |

Follow the replacement on line 59 one step at a time.

```text
Requested URL path       /static/admin/css/base.css
Remove /static/                  admin/css/base.css
Add /app/staticfiles/    /app/staticfiles/admin/css/base.css
```

[Django's startup script](../django/start.sh) runs `collectstatic`, which
gathers files into [STATIC_ROOT](../../../config/settings/base.py).
In `local.yml`, both `api` and `nginx` mount `./staticfiles:/app/staticfiles`.
That makes the same `api/staticfiles` directory on your computer visible
inside both containers. Django writes the files and NGINX reads them.

**Why do you see two cache headers?** A successful CSS request with this
configuration produces both lines below. The calculation is
`30 × 24 × 60 × 60 = 2,592,000` seconds.

```http
Cache-Control: max-age=2592000
Cache-Control: public, max-age=2592000
```

The repeated `max-age` can make a cache treat the response as stale.
If the goal is to keep `public` and the 30-day duration, one possible
cleanup is to keep line 60 and change line 61 to `add_header Cache-Control public;`.
The current file still shows the original behavior.

See [alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias),
[expires and add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
and the [HTTP caching rules](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.2.1).

## Practice

Open a terminal in the `api` directory that contains `local.yml`. Start
Docker Desktop if needed. Steps 1–3 work with Django and Next.js stopped.
A backslash at the end of a command line continues it on the next line.
Paste each command as a whole.

### 1. Build your image

```sh
docker build --pull -t estate-nginx:1.31.11-local ./docker/local/nginx
```

`--pull` checks for a fresh copy of the base image specified in `FROM`.
`-t` names your result `estate-nginx:1.31.11-local`. The last folder contains
both the Dockerfile and the `nginx.conf` that `COPY` looks for.

### 2. Check the configuration

```sh
docker run --rm --network none \
  --add-host api:127.0.0.1 --add-host client:127.0.0.1 \
  estate-nginx:1.31.11-local nginx -t
```

- `docker run` starts a container. `--rm` removes it when the command finishes.
- `--network none` keeps the test isolated. Each `--add-host` gives NGINX a temporary name pointing back to that container (`127.0.0.1`). This lets NGINX look up both names during the check.
- `nginx -t` checks the syntax and tries to open required files. Look for `syntax is ok` and `test is successful`. It cannot tell you whether Django is serving pages.
- Try `-T` instead of `-t` to print the loaded configuration. Search for `/etc/nginx/conf.d/default.conf` to find your file.

### 3. Ask for a real stylesheet

This uses the file `staticfiles/admin/css/base.css` collected by Django.
Predict which `location` wins, then run the command.

```sh
docker run --rm --network none \
  --add-host api:127.0.0.1 --add-host client:127.0.0.1 \
  -v "$PWD/staticfiles:/app/staticfiles:ro" \
  estate-nginx:1.31.11-local \
  sh -c 'nginx && curl -fsSI http://127.0.0.1/static/admin/css/base.css'
```

`-v` shares a directory. `$PWD/staticfiles` is on your computer,
`/app/staticfiles` is the path inside NGINX, and `ro` means read-only.
`sh -c` runs the quoted commands inside the container. `&&` runs `curl`
only if NGINX starts successfully. `curl` makes a web request. `-I` asks for
headers only, `-f` fails on HTTP errors, and `-sS` hides progress while keeping
error messages.

Look for `200 OK`, `Content-Type: text/css` and the two `Cache-Control` lines.
Line 58 wins because `/static/` is longer than `/`. If the file is missing,
check whether Django has run `collectstatic`.

### 4. Optional · Open the real apps through Docker Compose

First check which services are running.

```sh
docker compose -f local.yml ps --services --status running
```

This step needs `nginx`, `api` and `client` on the external network
`estate_prod_nw`. If they are already running with the updated image,
skip to the browser example below.

If the apps are stopped and you want to start them, check the network with
`docker network inspect estate_prod_nw`. Compose expects this network to exist.
Only if Docker reports that the network is missing, create it with
`docker network create estate_prod_nw`.

The following commands build and start the apps, their database dependency
and NGINX. The Django startup script also applies database migrations and
collects static files. Use this with your local development database.

```sh
docker compose -f local.yml up -d --build api client
docker compose -f local.yml up -d --build nginx
docker compose -f local.yml exec nginx nginx -v
docker compose -f local.yml exec nginx nginx -t
```

`-f` selects your Compose file. `up` starts the services, `-d` runs them
in the background and `--build` builds their images first. Compose uses
`./docker/local/nginx` as the NGINX build context, just like step 1.
Start both apps first because NGINX looks up both names at startup.
The current `depends_on` for NGINX lists only `api`. An app may still be
getting ready when its container starts.

`exec nginx` runs a command inside the service named `nginx`. The second
`nginx` is the program. `-v` prints its version and `-t` checks its settings.

Open `http://127.0.0.1:8080/redoc/` in your browser. Trace it in the file.

1. `http://` tells the browser to use HTTP, the protocol for web requests.
2. `127.0.0.1:8080` reaches Docker, which sends the request to NGINX on port `80` (line 15).
3. `/redoc/` selects `location /redoc` (line 46).
4. `proxy_pass http://api;` (line 47) selects the group on lines 1–3. Django receives `/redoc/` on port `8000`.
5. Django sends back the documentation page through NGINX. Try `http://127.0.0.1:8080/` next and trace lines 54–56.

To see recent startup messages, run `docker compose -f local.yml logs --tail=20 nginx`.
To check a request in the separate API access log after visiting
`http://127.0.0.1:8080/api/v1/homes/`, run the following command.

```sh
docker compose -f local.yml exec nginx tail -n 5 /var/log/nginx/api_access.log
```

`tail -n 5` prints the last five lines. Even a `404` here shows which location handled the request.

| What you see | First thing to check |
| --- | --- |
| `host not found in upstream` | Can Docker find both service names on the same network? |
| `502 Bad Gateway` | Is the selected app ready and listening on port `8000` or `3000`? |
| `404` on an API path | Does Django register that exact path, including the final slash? |
| `404` on a static file | Does the file exist under `staticfiles/` and is that folder mounted? |

More detail on [NGINX command options](https://nginx.org/en/docs/switches.html),
[sharing folders](https://docs.docker.com/engine/storage/bind-mounts/),
[publishing ports](https://docs.docker.com/engine/network/port-publishing/)
and [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/).
