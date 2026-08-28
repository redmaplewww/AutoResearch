import type { NextRequest } from "next/server";
import { Agent } from "undici";

const backendUrl = process.env.AUTORESEARCH_API_URL ?? "http://127.0.0.1:8010";
const backendDispatcher = new Agent({
  headersTimeout: 750_000,
  bodyTimeout: 750_000,
  connectTimeout: 10_000,
});

export const runtime = "nodejs";

type RouteContext = { params: Promise<{ path: string[] }> };

async function forward(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  const target = `${backendUrl.replace(/\/$/, "")}/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`;
  const headers = new Headers();
  for (const name of ["accept", "content-type", "idempotency-key"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  try {
    const response = await fetch(target, {
      method: request.method,
      headers,
      body: request.method === "GET" || request.method === "HEAD" ? undefined : request.body,
      cache: "no-store",
      dispatcher: backendDispatcher,
      // Streaming the incoming request body is required by Node's fetch implementation.
      duplex: "half",
    } as RequestInit & { dispatcher: Agent; duplex: "half" });
    const responseHeaders = new Headers();
    for (const name of ["cache-control", "content-type", "etag"]) {
      const value = response.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers: responseHeaders,
    });
  } catch {
    return Response.json(
      {
        code: "backend_unavailable",
        message: "研究服务连接中断，任务可能仍在后台运行。",
        retryable: true,
        resolution: "刷新项目数据确认任务终态后再决定是否重试。",
      },
      { status: 502 },
    );
  }
}

export const GET = forward;
export const POST = forward;
export const PATCH = forward;
export const PUT = forward;
export const DELETE = forward;
