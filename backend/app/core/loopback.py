from urllib.parse import urlsplit


def loopback_url(value: str) -> str:
    """Keep local inference traffic on a numeric loopback address."""
    url = urlsplit(value)
    if (url.scheme != 'http' or url.hostname not in {'127.0.0.1', '::1'} or not url.port
            or url.username is not None or url.password is not None or url.query or url.fragment
            or url.path not in ('', '/')):
        raise ValueError('本地模型服务须使用带端口的 HTTP 回环地址。')
    return value.rstrip('/')
