// Cloudflare Worker that forwards forecast requests to Open-Meteo.
// Open-Meteo counts its free limit per IP address, and hosts like Render share theirs between many
// customers. It counts requests from Workers per Cloudflare account instead.
// Set PROXY_TOKEN as a secret here, and the same value as OPEN_METEO_PROXY_TOKEN on the API.

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!env.PROXY_TOKEN || request.headers.get("X-Proxy-Token") !== env.PROXY_TOKEN) {
      return new Response("Forbidden", { status: 403 });
    }
    if (request.method !== "GET" || url.pathname !== "/v1/forecast") {
      return new Response("Not found", { status: 404 });
    }
    return fetch(`https://api.open-meteo.com/v1/forecast${url.search}`);
  },
};
