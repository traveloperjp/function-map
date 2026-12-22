type Handler = (request: Request) => Promise<Response>;

export function withAuth(handler: Handler): Handler {
  return async (request) => {
    if (!isSignedIn(request)) return new Response(null, { status: 401 });
    return handler(request);
  };
}

const isSignedIn = (request: Request) => request.headers.has("authorization");
