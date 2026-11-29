#!/usr/bin/env python3
"""Exit 0 ONLY if a hostname does NOT resolve. Exit 1 if it resolves, or if the answer cannot be trusted.

    python3 tools/dns_absent.py tnt-test-provision-001.proxy.relayshield.net

Used before releasing an Elastic IP: a released address can be handed to another AWS customer, so a DNS record that
still points at it would send your hostname to someone else's server. A block that must not release an address while
the name still resolves gates on this command with &&, so the gate lives in the command and not in prose beside it.
Only a definite "name not found" counts as absent; any other failure (no network, timeout) exits 1.
"""
import socket
import sys


def absent(host):
    try:
        socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        return e.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME))
    except OSError:
        return False
    return False


def main(argv):
    if len(argv) != 2:
        print("usage: dns_absent.py <hostname>")
        return 1
    if absent(argv[1]):
        print(f"dns: {argv[1]} does not resolve, so no record points at an address about to be released")
        return 0
    print(f"STOP: {argv[1]} resolves (or could not be checked); do not release its address until that is understood")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
