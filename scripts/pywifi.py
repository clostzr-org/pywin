#!/usr/bin/env python3
"""PyWiFiBalancer: Windows multi-Wi-Fi network diagnostics."""

import http.client
import importlib.util
import json
import math
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

from pathlib import Path

REQUIREMENTS = [
    # ("module", "pip-package"),
]

SPEED_URL = "https://speed.cloudflare.com/__down?bytes={size}"
SPEED_SIZE = 3_000_000
USER_AGENT = "pywifi"


def ensure():
    missing = [
        package
        for module, package in REQUIREMENTS
        if importlib.util.find_spec(module) is None
    ]

    if not missing:
        return

    print("Installing dependencies:", ", ".join(missing), flush=True)

    subprocess.check_call([
        sys.executable,
        "-m",
        "pip",
        "install",
        *missing,
    ])

    importlib.invalidate_caches()


def powershell(command):
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def get_ssids():
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            errors="replace",
        )
    except OSError:
        return {}

    if result.returncode != 0:
        return {}

    ssids = {}
    name = None

    for line in result.stdout.splitlines():
        if ":" not in line:
            continue

        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()

        if key == "Name":
            name = value
        elif key == "SSID" and name:
            ssids[name] = value

    return ssids


def get_adapters():
    command = """
    Get-NetAdapter -Physical |
    Where-Object {
        $_.Status -eq 'Up' -and
        ($_.NdisPhysicalMedium -eq 9 -or
         $_.InterfaceDescription -match 'Wi-Fi|Wireless|802.11')
    } |
    ForEach-Object {
        $adapter = $_
        $ip = Get-NetIPAddress `
            -InterfaceIndex $adapter.ifIndex `
            -AddressFamily IPv4 `
            -ErrorAction SilentlyContinue |
            Where-Object {
                $_.IPAddress -notlike '169.254.*'
            } |
            Select-Object -First 1

        [PSCustomObject]@{
            Name = $adapter.Name
            Index = $adapter.ifIndex
            IP = $ip.IPAddress
            Description = $adapter.InterfaceDescription
        }
    } | ConvertTo-Json -Compress
    """

    output = powershell(command)

    if not output:
        return []

    data = json.loads(output)
    adapters = data if isinstance(data, list) else [data]

    ssids = get_ssids()

    for adapter in adapters:
        adapter["SSID"] = ssids.get(adapter["Name"], "")

    return adapters


def tcp_latency(source_ip, host="1.1.1.1", port=443, attempts=3):
    samples = []

    for _ in range(attempts):
        start = time.monotonic()

        try:
            with socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM
            ) as sock:

                sock.settimeout(5)
                sock.bind((source_ip, 0))
                sock.connect((host, port))

        except OSError:
            return None

        samples.append((time.monotonic() - start) * 1000)

    return sum(samples) / len(samples)


def test_connection(source_ip):
    try:
        with socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        ) as sock:

            sock.settimeout(5)
            sock.bind((source_ip, 0))
            sock.connect(("1.1.1.1", 443))

            return True

    except OSError:
        return False


def connect(url, source_ip, timeout=20):
    parsed = urllib.parse.urlsplit(url)

    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(
            parsed.hostname,
            parsed.port or 443,
            timeout=timeout,
            source_address=(source_ip, 0),
        )
    else:
        conn = http.client.HTTPConnection(
            parsed.hostname,
            parsed.port or 80,
            timeout=timeout,
            source_address=(source_ip, 0),
        )

    target = parsed.path or "/"

    if parsed.query:
        target += "?" + parsed.query

    return conn, target


def open_url(url, source_ip, method="GET", headers=None, hops=5):
    headers = headers or {}

    while True:
        conn, target = connect(url, source_ip)

        try:
            conn.request(method, target, headers=headers)
            response = conn.getresponse()
        except Exception:
            conn.close()
            raise

        location = response.getheader("Location")

        if (
            response.status in (301, 302, 303, 307, 308)
            and location
            and hops
        ):
            response.read()
            conn.close()
            url = urllib.parse.urljoin(url, location)
            hops -= 1
            continue

        return conn, response


def measure_download(source_ip, url, timeout=20):
    conn, response = open_url(
        url,
        source_ip,
        headers={"User-Agent": USER_AGENT},
    )

    try:
        if response.status >= 400:
            raise OSError(f"HTTP {response.status}")

        start = time.monotonic()
        total = 0

        while True:
            chunk = response.read(65536)

            if not chunk:
                break

            total += len(chunk)

        elapsed = time.monotonic() - start
    finally:
        conn.close()

    return total / elapsed if elapsed else 0.0


def measure_throughput(adapter, size=SPEED_SIZE):
    ip = adapter["IP"]

    if not ip:
        return None

    url = SPEED_URL.format(size=size)

    try:
        return measure_download(ip, url)
    except (OSError, http.client.HTTPException, ValueError) as error:
        print(f"  {adapter['Name']}: throughput test failed: {error}")
        return None


def rate(bps):
    if bps is None:
        return "n/a"

    return f"{bps * 8 / 1_000_000:.1f} Mbps"


def speed_test(adapters):
    print("\nMeasuring latency and throughput...\n")

    results = []

    for adapter in adapters:
        if not adapter["IP"]:
            print(f"{adapter['Name']}: no IPv4 address, skipped")
            continue

        print(f"{adapter['Name']}: testing...", flush=True)

        results.append({
            "adapter": adapter,
            "latency": tcp_latency(adapter["IP"]),
            "bps": measure_throughput(adapter),
        })

    if not results:
        print("Nothing to test.")
        return None

    print(f"\n{'Adapter':<20} {'Latency':>10} {'Throughput':>14}")
    print("-" * 46)

    for item in results:
        latency = (
            f"{item['latency']:.1f} ms"
            if item["latency"] is not None
            else "n/a"
        )

        print(
            f"{item['adapter']['Name']:<20} "
            f"{latency:>10} {rate(item['bps']):>14}"
        )

    best = max(
        results,
        key=lambda item: (
            item["bps"] or -1,
            -(item["latency"] or 1e9),
        ),
    )

    print(f"\nBest adapter: {best['adapter']['Name']}")

    return best["adapter"]


def parallel_test(adapters):
    usable = [a for a in adapters if a["IP"]]

    if not usable:
        print("No adapter has an IPv4 address.")
        return

    print("\nSequential throughput...")

    sequential = {}

    for adapter in usable:
        sequential[adapter["Name"]] = measure_throughput(adapter)
        print(
            f"  {adapter['Name']}: "
            f"{rate(sequential[adapter['Name']])}"
        )

    print("\nParallel throughput (all adapters at once)...")

    parallel = {}
    lock = threading.Lock()

    def worker(adapter):
        bps = measure_throughput(adapter)

        with lock:
            parallel[adapter["Name"]] = bps

    threads = [
        threading.Thread(target=worker, args=(a,), daemon=True)
        for a in usable
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    for adapter in usable:
        print(f"  {adapter['Name']}: {rate(parallel.get(adapter['Name']))}")

    seq = sum(b for b in sequential.values() if b)
    par = sum(b for b in parallel.values() if b)
    best = max(
        (b for b in sequential.values() if b),
        default=None,
    )

    print(f"\nSum of sequential: {rate(seq)}")
    print(f"Combined parallel: {rate(par)}")

    if best:
        print(f"Best single link : {rate(best)}")

    print(
        "\nNote: adapters on the same access point share airtime, "
        "so parallel may not beat the best single link."
    )


def prefer_fastest(adapters):
    print()

    for number, adapter in enumerate(adapters, 1):
        print(
            f"  {number}. {adapter['Name']}  "
            f"({adapter.get('SSID') or 'n/a'}, "
            f"{adapter['IP'] or 'no IPv4'})"
        )

    try:
        answer = input(
            "\nPick adapter number, or press Enter for automatic: "
        ).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return

    if answer:
        try:
            best = adapters[int(answer) - 1]
        except (ValueError, IndexError):
            print("Invalid choice.")
            return
    else:
        best = speed_test(adapters)

    if not best:
        return

    print(f"\nPreferred adapter: {best['Name']}")
    print(
        "This changes IPv4 interface metrics and needs "
        "Administrator rights."
    )

    try:
        answer = input("Apply? type yes: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return

    if answer.strip().lower() != "yes":
        print("Cancelled.")
        return

    for adapter in adapters:
        metric = 10 if adapter["Index"] == best["Index"] else 100

        try:
            powershell(
                "Set-NetIPInterface "
                f"-InterfaceIndex {adapter['Index']} "
                "-AddressFamily IPv4 "
                f"-InterfaceMetric {metric}"
            )
            print(f"{adapter['Name']}: metric {metric}")
        except subprocess.CalledProcessError:
            print(f"{adapter['Name']}: failed (run as Administrator?)")

    print(
        "\nTo restore automatic metrics: "
        "Set-NetIPInterface -InterfaceIndex <index> "
        "-AddressFamily IPv4 -AutomaticMetric enabled"
    )


def probe(url, source_ip):
    conn, response = open_url(
        url,
        source_ip,
        method="HEAD",
        headers={"User-Agent": USER_AGENT},
    )

    try:
        length = response.getheader("Content-Length")
        ranges = response.getheader("Accept-Ranges")
        status = response.status
    finally:
        response.read()
        conn.close()

    if status < 400 and length and length.isdigit():
        return int(length), ranges

    conn, response = open_url(
        url,
        source_ip,
        headers={"User-Agent": USER_AGENT, "Range": "bytes=0-0"},
    )

    try:
        ranges = response.getheader("Accept-Ranges") or ranges
        content_range = response.getheader("Content-Range")
        response.read()
    finally:
        conn.close()

    if content_range and "/" in content_range:
        size = content_range.rsplit("/", 1)[1]

        if size.isdigit():
            return int(size), "bytes"

    return None, ranges


def fetch_range(url, source_ip, start, end, target, full_length):
    conn, response = open_url(
        url,
        source_ip,
        headers={
            "User-Agent": USER_AGENT,
            "Range": f"bytes={start}-{end}",
        },
    )

    written = 0
    began = time.monotonic()

    try:
        if response.status == 200 and (
            start != 0 or end != full_length - 1
        ):
            raise OSError("server ignored the Range request")

        if response.status not in (200, 206):
            raise OSError(f"HTTP {response.status}")

        with open(target, "r+b") as handle:
            handle.seek(start)

            while written < end - start + 1:
                chunk = response.read(65536)

                if not chunk:
                    break

                remaining = end - start + 1 - written
                chunk = chunk[:remaining]

                handle.write(chunk)
                written += len(chunk)
    finally:
        conn.close()

    return written, time.monotonic() - began


def download_to_file(url, source_ip, target):
    conn, response = open_url(
        url,
        source_ip,
        headers={"User-Agent": USER_AGENT},
    )

    try:
        if response.status >= 400:
            raise OSError(f"HTTP {response.status}")

        total = 0

        with open(target, "wb") as handle:
            while True:
                chunk = response.read(65536)

                if not chunk:
                    break

                handle.write(chunk)
                total += len(chunk)
    finally:
        conn.close()

    print(f"Downloaded {total} bytes to {target}")


def multi_download(adapters):
    usable = [a for a in adapters if a["IP"]]

    if not usable:
        print("No adapter has an IPv4 address.")
        return

    try:
        url = input("\nURL to download: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return

    if not url:
        return

    name = Path(urllib.parse.urlsplit(url).path).name or "download.bin"

    try:
        answer = input(f"Save as [{name}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return

    target = answer or name

    try:
        length, ranges = probe(url, usable[0]["IP"])
    except (OSError, http.client.HTTPException, ValueError) as error:
        print(f"Could not open URL: {error}")
        return

    print(
        f"Size: {length if length else 'unknown'}, "
        f"ranges: {ranges or 'unknown'}"
    )

    if not length or not ranges or "bytes" not in ranges.lower():
        print(
            "Server does not advertise range support; "
            "downloading with one connection."
        )

        try:
            download_to_file(url, usable[0]["IP"], target)
        except (OSError, http.client.HTTPException, ValueError) as error:
            print(f"Download failed: {error}")

        return

    workers = min(8, max(2, len(usable) * 2))
    chunk = math.ceil(length / workers)

    with open(target, "wb") as handle:
        handle.truncate(length)

    done = []
    errors = []
    lock = threading.Lock()

    def worker(adapter, start, end):
        try:
            written, elapsed = fetch_range(
                url,
                adapter["IP"],
                start,
                end,
                target,
                length,
            )
            bps = written / elapsed if elapsed else 0

            with lock:
                done.append(written)
                print(
                    f"  {adapter['Name']} "
                    f"[{start}-{end}]: "
                    f"{written} bytes, {rate(bps)}"
                )
        except Exception as error:
            with lock:
                errors.append(str(error))
                print(
                    f"  {adapter['Name']} "
                    f"[{start}-{end}]: failed: {error}"
                )

    threads = []
    began = time.monotonic()

    for index in range(workers):
        start = index * chunk

        if start >= length:
            break

        end = min(length - 1, start + chunk - 1)
        adapter = usable[index % len(usable)]

        thread = threading.Thread(
            target=worker,
            args=(adapter, start, end),
            daemon=True,
        )
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    elapsed = time.monotonic() - began
    total = sum(done)

    if elapsed:
        print(
            f"\nDownloaded {total}/{length} bytes in "
            f"{elapsed:.1f}s ({rate(total / elapsed)})"
        )

    if errors:
        print(f"{len(errors)} chunk(s) failed; file may be incomplete.")
    else:
        print(f"Saved to {target}")


def diagnostics():
    print("\n=== PyWiFiBalancer ===\n")

    try:
        adapters = get_adapters()
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f"Unable to detect adapters: {error}")
        return []

    if not adapters:
        print("No active Wi-Fi adapters detected.")
        return []

    for adapter in adapters:
        print(f"Adapter : {adapter['Name']}")
        print(f"SSID    : {adapter.get('SSID') or 'n/a'}")
        print(f"IP      : {adapter['IP']}")
        print(f"Index   : {adapter['Index']}")

        if adapter["IP"]:
            online = test_connection(adapter["IP"])
            print(f"TCP Test: {'Connected' if online else 'Failed'}")
        else:
            print("TCP Test: No IPv4 address")

        print()

    print("Diagnostics complete.")

    return adapters


def main():
    try:
        ensure()
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Unable to install dependencies: {error}", file=sys.stderr)
        return

    while True:
        try:
            adapters = diagnostics()
        except KeyboardInterrupt:
            print("\nInterrupted.")
            break

        if not adapters:
            try:
                input("\nPress Enter to exit...")
            except (EOFError, KeyboardInterrupt):
                print()

            break

        print("  [s] speed/latency test and best adapter")
        print("  [p] parallel throughput test")
        print("  [m] prefer fastest adapter (set metrics)")
        print("  [d] multi-adapter download")
        print("  [Enter] rescan")
        print("  [q] quit")

        try:
            choice = input("\nChoice: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if choice.startswith("q"):
            break

        if not choice:
            continue

        try:
            if choice.startswith("s"):
                speed_test(adapters)
            elif choice.startswith("p"):
                parallel_test(adapters)
            elif choice.startswith("m"):
                prefer_fastest(adapters)
            elif choice.startswith("d"):
                multi_download(adapters)
            else:
                print("Unknown choice.")
        except KeyboardInterrupt:
            print("\nInterrupted.")
        except (OSError, http.client.HTTPException, ValueError) as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    main()
