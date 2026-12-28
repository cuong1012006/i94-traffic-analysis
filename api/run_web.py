import argparse
import ipaddress
import socket


def lan_addresses() -> list[str]:
    try:
        records = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
    except socket.gaierror:
        return []

    addresses = {ipaddress.IPv4Address(item[4][0]) for item in records}
    return [
        str(address)
        for address in sorted(addresses)
        if address.is_private and not (address.is_loopback or address.is_link_local or address.is_unspecified)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy web phân tích lưu lượng I-94.")
    parser.add_argument("--lan", action="store_true", help="Cho phép máy khác trong cùng mạng mở web.")
    parser.add_argument("--port", type=int, default=8000, help="Cổng HTTP. Mặc định là 8000.")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Cổng HTTP phải từ 1 đến 65535.")

    import uvicorn

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    print(f"Mở trên máy chủ tại http://127.0.0.1:{args.port}/", flush=True)
    if args.lan:
        for address in lan_addresses():
            print(f"Địa chỉ mạng nội bộ http://{address}:{args.port}/", flush=True)
    uvicorn.run("api.app:app", host=host, port=args.port)


if __name__ == "__main__":
    main()
