# Deploying CourtForge Online ($0/Month Cloud Stack)

## 1. Database — Supabase / Neon / Render Postgres
1. Copy your standard PostgreSQL connection string (`postgresql://...` or `postgres://...`).
2. Set it as `DATABASE_URL` in your backend host — `database.py` automatically normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://` (using `psycopg[binary]` in `backend/requirements.txt`) and auto-creates all tables on first boot.

## 2. Object Storage — Cloudflare R2 (10 GB Free, $0 Egress)
1. In Cloudflare Dashboard → **R2** → Create bucket `courtforge-vault`.
2. Create an R2 API Token (Object Read & Write) for `courtforge-vault`.
3. Set these backend environment variables (`boto3` is already included in `backend/requirements.txt`):
   - `STORAGE_BACKEND=r2`
   - `R2_ENDPOINT_URL=https://<ACCOUNT_ID>.r2.cloudflarestorage.com`
   - `R2_BUCKET_NAME=courtforge-vault`
   - `R2_ACCESS_KEY_ID=<KEY>`
   - `R2_SECRET_ACCESS_KEY=<SECRET>`

## 3. Backend API — Render Free (750 hrs/mo) OR Google Cloud Run (2M req/mo free)
- **Render:** Connect `nowlinc46-droid/courtforge` and select `deploy/render.yaml` (uses `deploy/Dockerfile.backend`).
- **Required Production Env Vars on Backend:**
  - `COURTFORGE_ENV=production` *(automatically enforces per-user JWT auth + private vault isolation)*
  - `JWT_SECRET_KEY=<32+ random characters>` *(Render auto-generates this via `render.yaml`)*
  - `DATABASE_URL=<your Postgres URI>`
  - `STORAGE_BACKEND=r2` + `R2_*` vars above
  - `CORS_ORIGINS=https://<your-site>.pages.dev` *(add custom domain comma-separated if used)*
  - Optional: `SUPABASE_JWT_SECRET=<your Supabase JWT secret>` if using Supabase Auth JWTs directly
  - Optional: `COURTLISTENER_API_TOKEN=<free token>` for live Law Library search

## 4. Frontend — Cloudflare Pages (Connected to GitHub)
1. In Cloudflare Pages → Connect `nowlinc46-droid/courtforge` (`main` branch):
   - **Root directory:** `frontend`
   - **Build command:** `npm ci && npm run build`
   - **Build output directory:** `dist`
2. Connect Frontend → Backend API (pick **either** option):
   - **Option A (Recommended — Zero CORS):** Set **`BACKEND_API_URL=https://<your-backend-url>`** in Cloudflare Pages → **Settings → Environment Variables**. The bundled Pages Function (`frontend/functions/api/[[path]].ts`) automatically proxies all `/api/*` requests to your FastAPI server.
   - **Option B (Direct API):** Set **`VITE_API_BASE=https://<your-backend-url>`** as a Cloudflare Pages build variable and add your `.pages.dev` URL to backend `CORS_ORIGINS`.
