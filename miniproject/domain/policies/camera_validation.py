import ipaddress


def validate_camera_name(name: str) -> None:
    if not isinstance(name, str) or not (1 <= len(name) <= 20 and name.isalnum()):
        raise ValueError("이름은 글자와 숫자만 1~20자입니다.")


def validate_camera(name: str, address: str) -> str:
    """Apply the legacy name, private IPv4, optional port and path rules."""
    validate_camera_name(name)
    address = address.removeprefix("http://").rstrip("/")
    host, _, port = address.partition("/")[0].partition(":")
    try:
        private = ipaddress.ip_address(host).is_private
        if private and (not port or (port.isdigit() and int(port) <= 65535)):
            return address
    except ValueError:
        pass
    raise ValueError("192.168.0.23 같은 내부(사설) IP 만 등록합니다.")
