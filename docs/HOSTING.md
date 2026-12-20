# Putting SPP Navigator online

SPP Navigator has two parts: the website (Next.js, in `web/`) and the API that does the scoring (Python, in `api/` and `src/`). There are two ways to host it:

| | GitHub Pages (chosen) | Container host, for example Render |
| --- | --- | --- |
| Where the Python runs | In each visitor's browser | On the host's server |
| Accounts needed | GitHub only | GitHub and the host |
| Repository | Must be public on GitHub's free plan | May stay private |
| Visitors' changes | Stay in their own browser | Shared by all, wiped at each restart |
| First visit | Downloads about 20 MB, then starts in a few seconds | Quick, or about a minute if the site was asleep |
| Not available | Shared data, supplier links sent to other people, timed reminders | E-mail sending (switched off) |

## GitHub Pages

### First-time setup

1. Make the repository public: **Settings** → **General** → **Danger Zone** → **Change visibility**. Everyone can then see the code, the documents and all past commits.
2. Turn on Pages: **Settings** → **Pages** → **Build and deployment** → **Source**: **GitHub Actions**.
3. Start the first publication: **Actions** → **GitHub Pages** → **Run workflow**. Every later push to `main` publishes by itself.
4. After about 10 minutes the site is at `https://viperaaspis.github.io/spp-navigator/`.

### How it works

GitHub Pages only serves files, so the site brings Python with it. [Pyodide](https://pyodide.org) is Python built to run in a browser. It runs the same API and the same scoring rules as everywhere else; nothing is rewritten.

- `scripts/build_browser_engine.py` packs Pyodide, the Python packages, the API, the rules and the fictional company into `web/public/engine`. The site serves all of it, so a visitor's browser contacts no other service.
- `web/browser-engine/worker.mjs` runs the API in the background of the page. `api/browser.py` hands it the calls that would otherwise go over the network.
- The database is a file kept in the visitor's browser. Tabs of the same browser share it. **Start over** in the sidebar deletes it. It also starts afresh when a new release changes the demo data or the tables.
- `.github/workflows/pages.yml` builds the site, uses it in a real browser as a visitor would, and publishes it only if that works. It does nothing while the repository is private.

### Good to know

- Anyone can read everything on the site, data included. Never build it with real company data.
- Roles and four eyes work as in the demo, but they cannot protect anything here: each visitor has their own copy.
- The "ask a supplier" e-mails stay in the outbox. Their links open only in the same browser.

### Try it on your Mac

```bash
cd web && npm run build:pages
```

```bash
cd web && npm run serve:pages
```

Then open http://localhost:3300. To test it in a browser automatically: `npm run e2e:pages`.

## Alternative: one container on a host

### How it is packaged

`Dockerfile` at the project root builds **one container that holds both parts**:

- The website listens on the public port.
- The API runs inside the container only. The browser calls `/api/...` on the site's own address, and the website passes the call on to the API.
- `deploy/start.sh` starts both. If either one stops, the container stops, and the host restarts it.

Settings baked into the container:

| Setting | Value | Why |
| --- | --- | --- |
| `SPP_REQUIRE_SIGN_IN` | `true` | Anyone can look around, but any change needs the demo sign-in, so roles and four eyes apply. |
| `SPP_DB_URL` | a file inside the container | The database starts fresh from `data/alpenrose` at every start, so visitors' changes are wiped. |
| `SPP_PUBLIC_URL` | the site's address | Used in supplier confirmation links. Render fills it in by itself. Set it by hand on other hosts. |

E-mail stays switched off: no `SPP_SMTP_*` settings are set.

GitHub checks the container on every push: the `container` job in `.github/workflows/ci.yml` builds it, starts it, and checks three things. The pages load, the API answers behind `/api`, and a change without sign-in is refused.

To try the container on your Mac (Docker Desktop must be running):

```bash
docker build -t spp-navigator .
docker run --rm -p 3000:3000 spp-navigator
```

Then open http://localhost:3000.

### Render (free plan): first-time setup

You do this once, in your browser. It takes about 10 minutes, and the first build takes another 5 to 10 minutes.

1. Go to render.com and choose **Get Started**. Sign up with **GitHub**, so Render can see your repositories. The free plan needs no payment card.
2. When Render asks which repositories it may see, choose **Only select repositories** and pick `spp-navigator`.
3. In the Render dashboard choose **New** → **Blueprint**. Select `spp-navigator`. Render reads `render.yaml` and shows one web service, `spp-navigator`, on the Free plan in Frankfurt. Choose **Apply** (or **Deploy Blueprint**).
4. Wait for the deploy log to say the service is live. The address is shown at the top, for example `https://spp-navigator.onrender.com`. If the name is taken, Render adds a few letters to it.
5. Open the address. You should see the sign-in window. Try **I'm here to test**, then a page or two.
6. Send the address to me (Claude) and I will add it to the README.

From then on, every push to `main` on GitHub redeploys the site by itself.

#### What the free plan means

- **It sleeps.** After 15 minutes without visitors, the site sleeps. The next visit wakes it, which takes about a minute. Before a demo, open the site a minute early.
- **Memory is 512 MB.** Both servers use about 260 MB when idle and about 370 MB while building a PDF. That fits, with some room to spare.
- **Changes don't last.** Visitors' changes disappear when the site sleeps or redeploys. For a demo with fictional data, that is a feature.

### Other free hosts

The same `Dockerfile` runs on other hosts that run one container on one public port.

**Hugging Face Spaces (Docker)** gives more memory (16 GB) and sleeps only after 48 hours without visitors. Setup is more work:

- The code has to be copied to the Space's own git repository, for example by a GitHub Action with a Hugging Face access token.
- That repository needs `sdk: docker` and `app_port: 3000` at the top of its README.
- Hugging Face refuses plain binary files, such as the Union list spreadsheet, unless they are stored with Git LFS.

## What a real company would do instead

Host it on the company's own cloud behind single sign-on, with a managed database (PostgreSQL through `SPP_DB_URL`) and backups. Validate it as a computerised system before regulatory use. See "How this would run in a real company" in the README.
