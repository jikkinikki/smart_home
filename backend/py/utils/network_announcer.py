"""Announces the backend on the local network with mDNS (also called Zeroconf or Bonjour), so devices on the same
wifi, like an ESP32 microphone, find it without knowing the PC's IP address.

What's announced:
- the service _smarthome._tcp, with the backend's IP address, port and TXT records (e.g. voice_path)
- the host name smart-home-backend.local

On an ESP32 (ESPmDNS): MDNS.queryService("smarthome", "tcp") gives MDNS.address(0), MDNS.port(0) and
MDNS.txt(0, "voice_path"). Or MDNS.queryHost("smart-home-backend") gives the address alone.

The address is checked every ADDRESS_CHECK_SECONDS, and the announcement updated when the PC gets a new one.
"""
import asyncio
import socket

from zeroconf import ServiceInfo
from zeroconf.asyncio import AsyncZeroconf

SERVICE_TYPE = "_smarthome._tcp.local."
SERVICE_NAME = f"Smart home.{SERVICE_TYPE}"
# Not the PC's own name: Windows answers for that one itself, also with addresses of e.g. WSL or VPN adapters
HOST_NAME = "smart-home-backend.local."
ADDRESS_CHECK_SECONDS = 60


def find_network_address() -> str | None:
    """The PC's address on the local network: the one its traffic to the internet leaves from, which skips
    adapters like WSL and Hyper-V. None without a network."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        try:
            # Sends nothing, only picks the network adapter
            udp.connect(("8.8.8.8", 80))
            return udp.getsockname()[0]
        except OSError:
            return None


class NetworkAnnouncer:
    def __init__(self, port: int, txt_records: dict[str, str]):
        self.port = port
        self.txt_records = txt_records

        self._zeroconf: AsyncZeroconf | None = None
        self._service: ServiceInfo | None = None
        self._address: str | None = None
        self._address_checker: asyncio.Task | None = None

    async def start(self) -> None:
        self._zeroconf = AsyncZeroconf()
        self._address_checker = asyncio.create_task(self._keep_address_current())

    async def stop(self) -> None:
        if self._address_checker:
            self._address_checker.cancel()

        if self._zeroconf:
            await self._withdraw()
            await self._zeroconf.async_close()

    async def _keep_address_current(self) -> None:
        while True:
            address = await asyncio.to_thread(find_network_address)

            if address != self._address or self._service is None:
                await self._announce(address)

            await asyncio.sleep(ADDRESS_CHECK_SECONDS)

    async def _announce(self, address: str | None) -> None:
        await self._withdraw()
        self._address = address

        if address is None:
            print("Not announced on the network: no network address found, trying again in a minute")
            return

        service = ServiceInfo(
            SERVICE_TYPE,
            SERVICE_NAME,
            addresses=[socket.inet_aton(address)],
            port=self.port,
            properties=self.txt_records,
            server=HOST_NAME,
        )

        try:
            # A name already taken on the network, e.g. by a second backend, gets a number added
            await self._zeroconf.async_register_service(service, allow_name_change=True)
        except Exception as exc:
            print(f"Couldn't announce the backend on the network: {exc.__class__.__name__}: {exc}")
            return

        self._service = service
        print(f"Announced on the network as {HOST_NAME} ({address}:{self.port})")

    async def _withdraw(self) -> None:
        if self._service is None:
            return

        try:
            await self._zeroconf.async_unregister_service(self._service)
        except Exception as exc:
            print(f"Couldn't withdraw the network announcement: {exc.__class__.__name__}: {exc}")

        self._service = None
