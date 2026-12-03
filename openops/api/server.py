import os


def serve(service, host=None, port=None):
    """Run the authenticated ASGI API. Configure OIDC before exposing it."""
    import uvicorn
    from openops.api.app import create_app

    app = create_app(service=service)
    uvicorn.run(
        app,
        host=host or os.getenv("OPENOPS_HOST", "127.0.0.1"),
        port=int(port or os.getenv("OPENOPS_PORT", "8080")),
        proxy_headers=False,
        server_header=False,
    )
