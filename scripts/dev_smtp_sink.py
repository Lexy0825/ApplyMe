"""Local SMTP sink for development and end-to-end tests.

Accepts messages on 127.0.0.1, writes each one to ``<out>/<timestamp>.eml`` and
prints a one-line JSON summary (recipient, subject, attachment names and sizes).
Nothing leaves the machine: there is no relay and no outbound connection.

Usage::

    python scripts/dev_smtp_sink.py --port 1025 --out .runtime/emails

Then start the backend with::

    SMTP_HOST=127.0.0.1 SMTP_PORT=1025 SMTP_SECURITY=none MAIL_FROM=me@example.com
"""

from __future__ import annotations

import argparse
import asyncio
import email
import json
import time
from email.message import Message
from pathlib import Path


def summarise(raw: bytes, mail_from: str, recipients: list[str], out: Path) -> dict:
    message: Message = email.message_from_bytes(raw)
    attachments = []
    for part in message.walk():
        filename = part.get_filename()
        if not filename:
            continue
        payload = part.get_payload(decode=True) or b""
        attachments.append({"filename": filename, "bytes": len(payload)})
    record = {
        "event": "email_received",
        "from": mail_from,
        "to": recipients,
        "subject": message.get("Subject"),
        "attachments": attachments,
    }
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{stamp}-{len(list(out.glob('*.eml')))}.eml").write_bytes(raw)
    print(json.dumps(record), flush=True)
    return record


async def handle(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter, out: Path
) -> None:
    def send(line: str) -> None:
        writer.write((line + "\r\n").encode())

    send("220 applyme-smtp-sink ESMTP")
    await writer.drain()
    mail_from = ""
    recipients: list[str] = []
    buffer: list[bytes] = []
    in_data = False

    while True:
        line = await reader.readline()
        if not line:
            break
        if in_data:
            if line.strip() == b".":
                in_data = False
                summarise(b"".join(buffer), mail_from, recipients, out)
                buffer, recipients = [], []
                send("250 2.0.0 Message accepted")
            else:
                buffer.append(line)
            await writer.drain()
            continue

        text = line.decode("utf-8", "replace").rstrip("\r\n")
        command = text.upper()
        if command.startswith(("EHLO", "HELO")):
            send("250-applyme-smtp-sink")
            send("250-8BITMIME")
            send("250 SIZE 10485760")
        elif command.startswith("MAIL FROM:"):
            mail_from = text[10:].strip(" <>")
            send("250 2.1.0 OK")
        elif command.startswith("RCPT TO:"):
            recipients.append(text[8:].strip(" <>"))
            send("250 2.1.5 OK")
        elif command == "DATA":
            in_data = True
            send("354 End data with <CR><LF>.<CR><LF>")
        elif command == "RSET":
            buffer, recipients = [], []
            send("250 2.0.0 OK")
        elif command == "NOOP":
            send("250 2.0.0 OK")
        elif command == "QUIT":
            send("221 2.0.0 Bye")
            await writer.drain()
            break
        else:
            send("250 2.0.0 OK")
        await writer.drain()

    writer.close()


async def main(port: int, out: Path) -> None:
    server = await asyncio.start_server(
        lambda r, w: handle(r, w, out), "127.0.0.1", port
    )
    print(json.dumps({"event": "smtp_sink_ready", "port": port, "out": str(out)}), flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--out", type=Path, default=Path(".runtime/emails"))
    args = parser.parse_args()
    try:
        asyncio.run(main(args.port, args.out))
    except KeyboardInterrupt:
        pass
