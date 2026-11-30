"""Sink SMTP per sviluppo e test end-to-end.

Accetta qualsiasi connessione SMTP in chiaro, non fa autenticazione né TLS e
salva ogni messaggio come file `.eml` nella cartella indicata. Serve a vedere
cosa il backend invierebbe davvero (mittente, Reply-To, allegati) senza spedire
nulla a nessuno.

Uso:
    python backend/scripts/dev_smtp_sink.py --port 1025 --out .e2e-mail

Nel backend puntare MAIL_HOST=127.0.0.1, MAIL_PORT=1025, MAIL_FROM=...
"""

from __future__ import annotations

import argparse
import socketserver
import sys
import time
from pathlib import Path


class SmtpSinkHandler(socketserver.StreamRequestHandler):
    out_dir = Path(".e2e-mail")

    def _reply(self, line: str) -> None:
        self.wfile.write(f"{line}\r\n".encode())

    def handle(self) -> None:  # noqa: C901 - protocollo lineare
        self._reply("220 applyme-smtp-sink ready")
        message: list[bytes] = []
        rcpts: list[str] = []
        while True:
            raw = self.rfile.readline()
            if not raw:
                break
            command = raw.decode("utf-8", "replace").strip()
            verb = command.split(" ", 1)[0].upper()

            if verb in {"EHLO", "HELO"}:
                self.wfile.write(b"250-applyme-smtp-sink\r\n250-SIZE 10485760\r\n250 OK\r\n")
            elif verb == "MAIL":
                rcpts.clear()
                self._reply("250 OK")
            elif verb == "RCPT":
                rcpts.append(command.split(":", 1)[-1].strip().strip("<>"))
                self._reply("250 OK")
            elif verb == "DATA":
                self._reply("354 End data with <CR><LF>.<CR><LF>")
                message.clear()
                while True:
                    chunk = self.rfile.readline()
                    if not chunk or chunk in {b".\r\n", b".\n"}:
                        break
                    message.append(chunk)
                self._store(rcpts, b"".join(message))
                self._reply("250 OK: message accepted")
            elif verb == "RSET":
                self._reply("250 OK")
            elif verb == "NOOP":
                self._reply("250 OK")
            elif verb == "QUIT":
                self._reply("221 Bye")
                break
            else:
                self._reply("250 OK")

    def _store(self, rcpts: list[str], payload: bytes) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = self.out_dir / f"{stamp}-{int(time.time() * 1000) % 1000:03d}.eml"
        header = f"X-Sink-Recipients: {', '.join(rcpts)}\r\n".encode()
        target.write_bytes(header + payload)
        who = ", ".join(rcpts) or "(nessun destinatario)"
        print(f"[smtp-sink] salvata {target.name} per {who}")


class ThreadedServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sink SMTP locale che salva le email su disco.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--out", default=".e2e-mail", help="cartella dei file .eml")
    args = parser.parse_args(argv)

    SmtpSinkHandler.out_dir = Path(args.out)
    with ThreadedServer((args.host, args.port), SmtpSinkHandler) as server:
        print(f"[smtp-sink] in ascolto su {args.host}:{args.port}, salvo in {args.out}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[smtp-sink] fermato")
    return 0


if __name__ == "__main__":
    sys.exit(main())
