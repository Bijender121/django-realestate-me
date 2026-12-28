# Run the Next.js client in Docker

**Goal** · Open the apartment website on your Mac, change a heading in VS Code, and see the change in your browser. This lesson uses the [local Dockerfile](./Dockerfile), Next.js 16.5.3 and npm.

## 1. What happens when I use Docker?

Imagine another developer joins your project. You both need Node.js and the same Next.js packages. You can each build the same environment from these files.

| Word | Meaning in this project |
| --- | --- |
| Dockerfile | A text file with instructions for preparing and starting the client. |
| Image | The saved result of the build. It contains Linux, Node.js, packages and a copy of your code. |
| Container | A running copy of the image. You can stop it and start a fresh one. |
| Port | A number that tells your browser where to connect. Next.js listens on port 3000 by default. |

```text
Dockerfile + client files
          │ docker build
          ▼
    alpha-client:local          image
          │ docker run
          ▼
   Next.js on port 3000        container
          ▲
          │
   http://127.0.0.1:3000       browser on your Mac
```

## 2. Try it first

Start Docker Desktop. From the folder that contains `api`, run these commands once.

```sh
cd api/client
docker build -f docker/local/Dockerfile -t alpha-client:local .
```

- `-f` selects the Dockerfile.
- `-t` gives your image a name and tag. You choose the name `alpha-client` and the tag `local`.
- The final `.` gives Docker access to the current folder. Docker calls this the **build context**. This is why you run the command from `api/client`, where `package.json` lives.

In that same terminal, start the server.

```sh
docker run --rm --name alpha-client-dev -p 127.0.0.1:3000:3000 alpha-client:local
```

Open [the home page](http://127.0.0.1:3000) when Next.js is ready. Leave the terminal open.

| Part | What it does |
| --- | --- |
| `--rm` | Removes this container when it stops. The image stays on your Mac. |
| `--name alpha-client-dev` | Gives this running container a name for commands such as `docker logs`. |
| `-p 127.0.0.1:3000:3000` | Connects port 3000 on your Mac to port 3000 inside the container. `127.0.0.1` keeps the [published port](https://docs.docker.com/engine/network/port-publishing/) local to your Mac. |

**Port busy?** Change the first port to `3001` using `-p 127.0.0.1:3001:3000`. Open [port 3001](http://127.0.0.1:3001). Next.js still listens on 3000 inside Docker.

Press **Ctrl+C** to stop the server. You can also run `docker stop alpha-client-dev` in a second terminal.

## 3. Which Node version am I using?

Run these from `api/client` after building the image.

```sh
node --version
docker run --rm alpha-client:local node --version
```

The first command checks your Mac. The second starts a short-lived container and runs `node --version` in place of the usual server command.

| Checked on 23 December 2026 | Version |
| --- | --- |
| Mac | `v26.7.0` |
| Local Docker image | `v26.15.1` |
| Previous Dockerfile | Node `20.11` on Alpine `3.18` |

Both current versions belong to the Node 26 long-term support (LTS) release. They can differ because Docker supplies its own Node executable. Editing the Dockerfile leaves your Mac's installation alone.

**Why update?** [Node 20 reached end of life](https://nodejs.org/en/about/previous-releases) and [Alpine 3.18 passed its normal support period](https://www.alpinelinux.org/releases/). Next.js itself accepts Node 20.9 or later, but this project's [lockfile](../../package-lock.json) includes stricter requirements. For example, `hashery` needs Node 22.18 or later.

**Why does [package.json](../../package.json) say `@types/node: ^20`?** That package supplies TypeScript definitions. Use `node --version` to check the actual runtime.

### What changed from the original file?

| Earlier | Now | Reason |
| --- | --- | --- |
| `20.11-alpine3.18 as base` | `26.15.1-alpine3.25 AS base` | Use a supported Node 26 image. Uppercase `AS` matches `FROM`. Leave the trailing backslash off this line. |
| `libc6-compat` in the install stage | `gcompat` in the shared stage | Use the [Node image maintainers' Alpine recommendation](https://github.com/nodejs/docker-node#nodealpine) for both installing and running packages. |
| Packages installed at `/node_modules` | Packages installed at `/deps/node_modules` | Give npm a dedicated working folder and copy packages from that same path. |
| Calls to `yarn` or `corepack` | `npx --yes corepack@0.37.0` for those branches | The Node 26 image no longer bundles [Yarn Classic](https://github.com/nodejs/docker-node#yarn-v1-classic-bundling) or [Corepack](https://github.com/nodejs/corepack). The npm branch still uses `npm ci`. |

## 4. Read the Dockerfile line by line

Open the [Dockerfile](./Dockerfile) beside this guide. Each `FROM` starts a stage. The two later stages both start from `base`. Docker copies the installed packages from one to the other. This is a [multi-stage build](https://docs.docker.com/build/building/multi-stage/).

```text
base  ──────►  node-build-stage    installs packages in /deps
  │                  │
  │                  │  COPY --from
  ▼                  ▼
node-run-stage     /app/node_modules + your source files
```

### Lines 1 and 3 · Prepare Linux and Node

```dockerfile
FROM docker.io/node:26.15.1-alpine3.25 AS base

RUN apk add --no-cache gcompat
```

| Part | Meaning |
| --- | --- |
| `FROM` | Start a stage using an existing image. |
| `docker.io/node` | Get the official Node image from Docker Hub. |
| `26.15.1` | Select the Node version. The three numbers mean major, minor and patch. |
| `alpine3.25` | Use Alpine Linux 3.25 inside the container. Your Mac stays on macOS. |
| `AS base` | Give this stage the name `base` so later stages can reuse it. The line ends here. |
| `RUN` | Execute a command while building the image. |
| `apk add --no-cache gcompat` | Use Alpine's package installer to add [a compatibility library](https://github.com/nodejs/docker-node#nodealpine) for some Linux packages. Both stages inherit it. `--no-cache` here applies to Alpine's package cache. |

### Lines 5–15 · Install the packages

| Line | Instruction | What happens |
| --- | --- | --- |
| 5 | `FROM base AS node-build-stage` | Start a stage for installing dependencies. Despite its name, this stage only installs packages. |
| 6 | `WORKDIR /deps` | Create the folder if needed and work there. Think of running `cd /deps`. |
| 8 | `COPY package.json yarn.lock* package-lock.json* pnpm-lock.yaml* ./` | Copy package information from your Mac to `/deps/`. The stars match available lockfiles. Your project has `package-lock.json`. |
| 10 | `RUN` followed by a backslash | Start one build command. The backslash continues that command on the next line. |
| 11 | `if [ -f yarn.lock ]` | If a Yarn lockfile exists, install using Yarn. |
| **12** | **`elif [ -f package-lock.json ]; then npm ci`** | **Your project takes this branch.** npm installs the locked packages into `/deps/node_modules`. |
| 13 | `elif [ -f pnpm-lock.yaml ]` | Otherwise check for a pnpm lockfile and install using pnpm if found. |
| 14 | `else ... exit 1` | If no lockfile exists, print an explanation and stop the build with an error. |
| 15 | `fi` | End the shell's `if` block. |

**What is a lockfile?** Your `package.json` asks for TypeScript `^5`. Your lockfile records the exact version `5.9.3`. [`npm ci`](https://docs.npmjs.com/cli/v11/commands/npm-ci/) uses that saved choice and fails if the files disagree.

Only the first matching branch runs. The optional Yarn and pnpm branches use `npx` to run [Corepack](https://github.com/nodejs/corepack) at the specified version. `--frozen-lockfile` asks the installer to keep the lockfile unchanged. For this project, stick with npm and keep one lockfile.

**Why copy packages first?** Try changing only an apartment heading. Docker can reuse the saved install step because the files copied on line 8 stayed the same. The source code enters later on line 24.

### Lines 17–24 · Put the app in its final folder

| Line | Instruction | What happens |
| --- | --- | --- |
| 17 | `FROM base AS node-run-stage` | Start the final stage with Node and the compatibility library. The files in `/deps` stay in the previous stage. |
| 19 | `ARG APP_HOME=/app` | Define a build setting named `APP_HOME`. Its default value is `/app`. |
| 20 | `WORKDIR ${APP_HOME}` | Replace the variable with its value. Future commands now run in `/app`. |
| 22 | `COPY --from=node-build-stage /deps/node_modules ./node_modules` | Bring the Linux packages from the previous stage into `/app/node_modules`. |
| 24 | `COPY . ${APP_HOME}` | Copy the client files from your Mac into `/app`. For example, `src/app/page.tsx` becomes `/app/src/app/page.tsx`. |

**Why is line 24 safe for the packages we just installed?** Your [`.dockerignore`](../../.dockerignore) leaves your Mac's `node_modules` and `.next` out of the [build context](https://docs.docker.com/build/concepts/context/#dockerignore-files). Otherwise, a macOS package could replace a Linux package and cause a startup error.

### Lines 26–33 · Choose the user and start Next.js

| Line | Instruction | What happens |
| --- | --- | --- |
| 26 | `RUN addgroup -g 1001 -S nodejs &&` | Create the Linux system group `nodejs` with ID 1001. The `&&` runs the next command only if this one succeeds. |
| 27 | `adduser -S nextjs -u 1001 -G nodejs` | Create a system user named `nextjs` with user ID 1001 and put it in that group. This user exists inside the image. |
| 29 | `RUN chown -R nextjs:nodejs ${APP_HOME}` | Give the user and group ownership of the app folder and everything inside it. Next.js can now write its development files under `/app/.next`. |
| 31 | `USER nextjs` | Run the server with this regular user account instead of the all-powerful Linux root account. |
| 33 | `CMD ["npm", "run", "dev"]` | Set the default command for every new container. The `dev` script in [package.json](../../package.json) runs [`next dev`](https://nextjs.org/docs/app/api-reference/cli/next#next-dev-options). |

**The important difference** · `RUN npm ci` installs packages when you **build**. `CMD ["npm", "run", "dev"]` starts Next.js when you **run**. You can start ten containers from the same image without installing the packages ten times.

## 5. Practice with your apartment website

### See a code change without rebuilding

The first example copied your code when you built the image. For live edits, stop that container, stay in `api/client`, and run this version.

```sh
docker run --rm --name alpha-client-dev \
  -p 127.0.0.1:3000:3000 \
  --mount type=bind,source="$PWD/src",target=/app/src,readonly \
  alpha-client:local
```

This [bind mount](https://docs.docker.com/engine/storage/bind-mounts/) lets the container see the `src` folder on your Mac. `readonly` lets you edit in VS Code while preventing the container from writing to that folder.

1. Open [`src/app/page.tsx`](../../src/app/page.tsx) in VS Code.
2. Temporarily replace the contents of the `<h1>` element with `Apartments in Delhi`.
3. Save and look at the page. Next.js should refresh it. Undo the edit when you finish.

**What if I add a package?** Only `src` is shared here. When `package.json`, `package-lock.json`, or the Dockerfile changes, stop the container, rebuild the image and run it again.

### Look inside the running container

Open a second terminal. These commands work while `alpha-client-dev` is running.

| Command | What you should see |
| --- | --- |
| `docker ps` | Your container name and port mapping. |
| `docker exec alpha-client-dev pwd` | `/app`, from line 20. |
| `docker exec alpha-client-dev whoami` | `nextjs`, from line 31. |
| `docker exec alpha-client-dev node -v` | The Node version selected on line 1. |
| `docker logs --tail 20 alpha-client-dev` | Startup messages and recent requests. |

### Update Node next time

1. Check `node -v`, the [Node release schedule](https://nodejs.org/en/about/previous-releases) and the [official image tags](https://hub.docker.com/_/node/tags). Pick a supported version that your dependencies accept.
2. Update line 1. An exact Node version such as `26.15.1` stays fixed until you change it. A tag like `26-alpine` can move to a newer Node 26 release.
3. Rebuild and verify. The `--pull` option checks for an updated image with the selected tag.

```sh
docker build --pull -f docker/local/Dockerfile -t alpha-client:local .
docker run --rm alpha-client:local node --version
```

This Dockerfile starts a development server. The project's [local Compose file](../../../local.yml) currently starts the Django API, PostgreSQL and Mailpit. Use the commands above to start this client separately.

## 6. Quick quiz

1. You run `docker build`. Is the website already available in your browser?
2. You publish `127.0.0.1:4000:3000`. Which port do you open on your Mac?
3. You edit a heading in `src` with the bind mount active. Do you need to reinstall npm packages?
4. Your Mac runs Node 26.7.0. Which line decides the Node version inside Docker?

<details>
<summary>Check your answers</summary>

1. No. Start a container with `docker run`.
2. Open port **4000**. The container still uses port 3000.
3. No. Next.js can see the updated file through the bind mount.
4. Line 1, the first `FROM` instruction.

</details>
