# Putting SPP Navigator online

SPP Navigator has two parts: the website (Next.js, in `web/`) and the API that does the scoring (Python, in `api/` and `src/`). GitHub Pages can only serve fixed files, so it cannot run the API. The code stays on GitHub; a free container host runs the site.

## How it is packaged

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

## Render (free plan): first-time setup

You do this once, in your browser. It takes about 10 minutes, and the first build takes another 5 to 10 minutes.

1. Go to render.com and choose **Get Started**. Sign up with **GitHub**, so Render can see your repositories. The free plan needs no payment card.
2. When Render asks which repositories it may see, choose **Only select repositories** and pick `spp-navigator`.
3. In the Render dashboard choose **New** → **Blueprint**. Select `spp-navigator`. Render reads `render.yaml` and shows one web service, `spp-navigator`, on the Free plan in Frankfurt. Choose **Apply** (or **Deploy Blueprint**).
4. Wait for the deploy log to say the service is live. The address is shown at the top, for example `https://spp-navigator.onrender.com`. If the name is taken, Render adds a few letters to it.
5. Open the address. You should see the sign-in window. Try **I'm here to test**, then a page or two.
6. Send the address to me (Claude) and I will add it to the README.

From then on, every push to `main` on GitHub redeploys the site by itself.

### What the free plan means

- **It sleeps.** After 15 minutes without visitors, the site sleeps. The next visit wakes it, which takes about a minute. Before a demo, open the site a minute early.
- **Memory is 512 MB.** Both servers use about 260 MB when idle and about 370 MB while building a PDF. That fits, with some room to spare.
- **Changes don't last.** Visitors' changes disappear when the site sleeps or redeploys. For a demo with fictional data, that is a feature.

## Other free hosts

The same `Dockerfile` runs on other hosts that run one container on one public port.

**Hugging Face Spaces (Docker)** gives more memory (16 GB) and sleeps only after 48 hours without visitors. Setup is more work:

- The code has to be copied to the Space's own git repository, for example by a GitHub Action with a Hugging Face access token.
- That repository needs `sdk: docker` and `app_port: 3000` at the top of its README.
- Hugging Face refuses plain binary files, such as the Union list spreadsheet, unless they are stored with Git LFS.

## What a real company would do instead

Host it on the company's own cloud behind single sign-on, with a managed database (PostgreSQL through `SPP_DB_URL`) and backups. Validate it as a computerised system before regulatory use. See "How this would run in a real company" in the README.
