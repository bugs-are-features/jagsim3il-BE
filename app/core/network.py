from starlette.requests import Request


def get_client_ip(request: Request) -> str:
    if request.client is None:
        return ""
    return request.client.host
