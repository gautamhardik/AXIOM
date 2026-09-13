import sys
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from backend.api.routes import chat, dashboard

app = FastAPI(title="E-Commerce Analytics API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_security_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-content-type-options", b"nosniff"))
                headers.append((b"x-frame-options", b"DENY"))
                headers.append((b"x-xss-protection", b"1; mode=block"))
                headers.append((b"referrer-policy", b"strict-origin-when-cross-origin"))
                headers.append((b"content-security-policy", b"default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://unpkg.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self' ws: wss:;"))
                message["headers"] = headers
            await send(message)

        return await self.app(scope, receive, send_with_security_headers)

import time
from collections import defaultdict

class RateLimitingMiddleware:
    """
    In-memory sliding window rate limiter to protect backend AI endpoints from burst spam.
    Allows 60 requests/minute per client IP on /api/ endpoints.
    """
    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        self.app = app
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.history = defaultdict(list)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "").startswith("/api/"):
            client_ip = (scope.get("client") or ("unknown", 0))[0]
            now = time.time()
            window_start = now - self.window_seconds
            
            # Filter timestamps
            self.history[client_ip] = [t for t in self.history[client_ip] if t > window_start]
            if len(self.history[client_ip]) >= self.max_requests:
                async def send_429(message):
                    pass
                response_headers = [
                    (b"content-type", b"application/json"),
                    (b"retry-after", b"60")
                ]
                await send({
                    "type": "http.response.start",
                    "status": 429,
                    "headers": response_headers
                })
                await send({
                    "type": "http.response.body",
                    "body": b'{"status": "ERROR", "message": "Too many requests. Rate limit: 60 requests/minute."}',
                    "more_body": False
                })
                return

            self.history[client_ip].append(now)

        return await self.app(scope, receive, send)

app.add_middleware(RateLimitingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "ecommerce-analytics-api"}

# Serve frontend
frontend_dir = os.path.join(os.path.dirname(__file__), '..', 'frontend')
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
