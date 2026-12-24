import socket

HOST = "termbin.com"
PORT = 9999
TIMEOUT = 15


class TermbinError(Exception):
    pass


def upload(text: str, host: str = HOST, port: int = PORT, timeout: float = TIMEOUT) -> str:
    """Send text to termbin and return the link it answers with."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(text.encode("utf-8"))
            sock.shutdown(socket.SHUT_WR)
            answer = b""
            while chunk := sock.recv(1024):
                answer += chunk
    except OSError as error:
        raise TermbinError(f"termbin.com is not reachable ({error})") from error

    # termbin ends its answer with a newline and a zero byte
    link = answer.decode("utf-8", "replace").strip("\x00\r\n ")
    if not link.startswith("http"):
        raise TermbinError(link or "termbin.com returned an empty answer")
    return link
