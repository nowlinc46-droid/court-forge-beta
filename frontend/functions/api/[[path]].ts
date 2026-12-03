/**
 * Cloudflare Pages Function: proxies /api/* to your Python FastAPI backend (Render / Cloud Run / Railway).
 * Set BACKEND_API_URL in Cloudflare Pages -> Settings -> Environment Variables (e.g. https://courtforge-online-api.onrender.com).
 */
interface PagesEnv {
  BACKEND_API_URL?: string;
}

interface PagesContext {
  request: Request;
  env: PagesEnv;
  params: { path?: string | string[] };
}

export const onRequest = async (context: PagesContext): Promise<Response> => {
  const backendBase = (context.env.BACKEND_API_URL || '').replace(/\/$/, '');
  if (!backendBase) {
    return new Response(
      JSON.stringify({
        detail:
          'BACKEND_API_URL is not configured in Cloudflare Pages Environment Variables. Set BACKEND_API_URL to your FastAPI backend URL.',
      }),
      { status: 503, headers: { 'Content-Type': 'application/json' } },
    );
  }

  const incomingUrl = new URL(context.request.url);
  const rawPath = context.params.path;
  const pathSuffix = Array.isArray(rawPath) ? rawPath.join('/') : rawPath || '';
  const targetUrl = `${backendBase}/api/${pathSuffix}${incomingUrl.search}`;

  const headers = new Headers(context.request.headers);
  headers.delete('host');

  const init: RequestInit = {
    method: context.request.method,
    headers,
    redirect: 'manual',
  };
  if (context.request.method !== 'GET' && context.request.method !== 'HEAD') {
    init.body = context.request.body;
  }

  const upstream = await fetch(targetUrl, init);
  const respHeaders = new Headers(upstream.headers);
  respHeaders.delete('content-encoding');
  return new Response(upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: respHeaders,
  });
};
