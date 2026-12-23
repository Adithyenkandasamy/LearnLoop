# Azure Backend + Vercel Frontend Deployment Flow

Deployment checklist for running **LearnLoop Frontend on Vercel** and **LearnLoop Backend (`FastAPI` + `Nginx`) on a single Azure Ubuntu 24.04 VM** (connected to your external PostgreSQL & Redis) via Azure Container Registry (ACR) and GitHub Actions.

---

## Step 1: Create Azure Container Registry (ACR)

1. Open [Azure Portal](https://portal.azure.com) → **Container registries** → **+ Create**.
2. Choose a Resource Group, unique Registry Name (e.g., `learnloopacr`), Region, and **Basic** plan.
3. Under **Settings → Access keys**, enable **Admin user** and save:
   - `ACR_LOGIN_SERVER` (e.g., `learnloopacr.azurecr.io`)
   - `ACR_USERNAME`
   - `ACR_PASSWORD`

---

## Step 2: Create the Ubuntu 24.04 VM (Azure Single Server)

1. Go to **Virtual machines → + Create → Azure virtual machine**.
2. **Image**: `Ubuntu Server 24.04 LTS - x64 Gen2`, **Size**: at least **4 GB RAM** (e.g., `Standard_B2als_v2` or `Standard_B2s`).
3. **Inbound ports**: Allow **SSH (22)**, **HTTP (80)**, and **HTTPS (443)**.
4. Download the `.pem` private key (`AZURE_VM_SSH_KEY`) and note the Public IP (`AZURE_VM_HOST`).

---

## Step 3: Set Up HTTPS on the Azure VM

LearnLoop enforces `COOKIE_SECURE=true` when `ENVIRONMENT=production`.
1. Point a domain (e.g., `api.yourdomain.com`) to your VM's Public IP.
2. Provision TLS certificates with Certbot on the VM (`/etc/letsencrypt/live/api.yourdomain.com/...`).
3. Uncomment the `443` server block in `nginx/nginx.conf` and the `/etc/letsencrypt` volume mount in `docker-compose.yml`.

---

## Step 4: Add GitHub Repository Secrets

In **GitHub → LearnLoop → Settings → Secrets and variables → Actions**, add:

| Secret Name | Example / Notes |
| --- | --- |
| `ACR_LOGIN_SERVER` | `learnloopacr.azurecr.io` |
| `ACR_USERNAME` | ACR admin username |
| `ACR_PASSWORD` | ACR admin password |
| `AZURE_VM_HOST` | VM Public IP or domain |
| `AZURE_VM_USERNAME` | `azureuser` |
| `AZURE_VM_SSH_KEY` | Full `.pem` private key contents |
| `DATABASE_URL` | `postgresql+psycopg://user:pass@host:5432/learnloop` |
| `REDIS_URL` | `redis://:pass@host:6379/0` (or `rediss://...` for TLS) |
| `JWT_SECRET` | `openssl rand -hex 32` (min 32 chars) |
| `FRONTEND_ORIGIN` | `https://your-app.vercel.app` |
| `BACKEND_ORIGIN` | `https://api.yourdomain.com` |
| `LLM_PROVIDER` | `gemini` or `claude` |
| `GEMINI_API_KEY` | Your Gemini API key (if using `gemini`) |
| `ANTHROPIC_API_KEY` | Your Anthropic API key (if using `claude`) |
| `YOUTUBE_API_KEY` | Your YouTube Data API v3 key |

---

## Step 5: Connect Frontend on Vercel

1. In `frontend/vercel.json`, update the `/api/(.*)` rewrite destination to your Azure backend:
   ```json
   "destination": "https://api.yourdomain.com/api/$1"
   ```
2. Deploy `frontend/` on Vercel (Root Directory: `frontend`).
3. Push to `main` to trigger `.github/workflows/deploy.yml` (runs backend `pytest`/`ruff`/`mypy` + frontend `typecheck`/`lint`/`vitest`/`build`, pushes backend image to ACR, runs `alembic upgrade head`, and starts `backend` and `nginx` on the Azure VM).
