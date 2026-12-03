# Deploying CourtForge Online ($0/Month Cloud Stack)

## 1. Database — Supabase Postgres (Free Tier: 500 MB)
1. Create a free project at https://supabase.com/
2. Copy the PostgreSQL connection string (`Transaction` or `Session` pooler) and replace `postgresql://` with `postgresql+psycopg://` (add `psycopg[binary]` to `backend/requirements.txt`).
3. Set it as `DATABASE_URL` in your backend host. Tables auto-create on startup.

## 2. Object Storage — Cloudflare R2 (Free Tier: 10 GB, $0 Egress)
1. In Cloudflare Dashboard → **R2** → Create bucket `courtforge-vault`.
2. Create an R2 API Token (Object Read & Write) for `courtforge-vault`.
3. Set backend env vars:
   - `STORAGE_BACKEND=r2`
   - `R2_ENDPOINT_URL=https://<ACCOUNT_ID>.r2.cloudflarestorage.com`
   - `R2_BUCKET_NAME=courtforge-vault`
   - `R2_ACCESS_KEY_ID=<KEY>`
   - `R2_SECRET_ACCESS_KEY=<SECRET>`
4. Add `boto3` to `backend/requirements.txt` before deploying with R2 enabled.

## 3. Backend API — Google Cloud Run (2M req/mo free) OR Render Free (750 hrs/mo)
- **Render:** Connect this repo and select `deploy/render.yaml`.
- **Google Cloud Run:**
  ```bash
  gcloud run deploy courtforge-api \
    --source . \
    --dockerfile deploy/Dockerfile.backend \
    --region us-central1 \
    --allow-unauthenticated
  ```
- Optional: Add a free `COURTLISTENER_API_TOKEN` from https://www.courtlistener.com/profile/tokens/ so the Law Library returns live opinion search results directly inside the drawer.

## 4. Frontend — Cloudflare Pages (Unlimited Static Bandwidth, Commercial Allowed)
1. Build command: `cd frontend && npm ci && npm run build`
2. Output directory: `frontend/dist`
3. Add a Cloudflare Pages Function or `_redirects` rule proxying `/api/*` to your Cloud Run / Render backend URL (e.g. `/api/* https://your-backend.onrender.com/api/:splat 200`), then add your Pages domain to `CORS_ORIGINS`.
