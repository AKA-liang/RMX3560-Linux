#!/usr/bin/env python3
"""Recover netfilter files lost to Windows case-insensitive extraction.

Linux happily has both xt_DSCP.c and xt_dscp.c. Windows has only one path.
Only the two uppercase modules enabled by the RMX3560 .config are recovered;
the unused uppercase variants are intentionally left disabled by the config.
"""

from __future__ import annotations

import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "sources" / "realme-AndroidU-kernel-source-master.tar.gz"
KERNEL = ROOT / "sources" / "realme-kernel-full"
PREFIX = "realme_gt-neo3-AndroidU-kernel-source-master/"


def main() -> None:
    copies = {
        "net/netfilter/xt_DSCP.c": "net/netfilter/xt_DSCP_upper.c",
        "net/netfilter/xt_TCPMSS.c": "net/netfilter/xt_TCPMSS_upper.c",
        "include/uapi/linux/netfilter/xt_DSCP.h": "include/uapi/linux/netfilter/xt_DSCP_upper.h",
        "include/uapi/linux/netfilter/xt_TCPMSS.h": "include/uapi/linux/netfilter/xt_TCPMSS_upper.h",
    }
    replacements = {
        b"<linux/netfilter/xt_DSCP.h>": b"<linux/netfilter/xt_DSCP_upper.h>",
        b"<linux/netfilter/xt_TCPMSS.h>": b"<linux/netfilter/xt_TCPMSS_upper.h>",
    }
    with tarfile.open(ARCHIVE, "r:gz") as tar:
        for source, dest in copies.items():
            data = tar.extractfile(PREFIX + source).read()
            if source.endswith(".c"):
                for old, new in replacements.items():
                    data = data.replace(old, new)
            out = KERNEL / dest
            out.write_bytes(data)
            print(f"{len(data):6d} {dest}")

    makefile = KERNEL / "net/netfilter/Makefile"
    text = makefile.read_text(encoding="utf-8")
    replacements_mk = {
        "obj-$(CONFIG_NETFILTER_XT_TARGET_DSCP) += xt_DSCP.o": "obj-$(CONFIG_NETFILTER_XT_TARGET_DSCP) += xt_DSCP_upper.o",
        "obj-$(CONFIG_NETFILTER_XT_TARGET_TCPMSS) += xt_TCPMSS.o": "obj-$(CONFIG_NETFILTER_XT_TARGET_TCPMSS) += xt_TCPMSS_upper.o",
    }
    for old, new in replacements_mk.items():
        if old not in text:
            raise SystemExit(f"expected Makefile line not found: {old}")
        text = text.replace(old, new, 1)
    makefile.write_text(text, encoding="utf-8", newline="\n")
    print("updated net/netfilter/Makefile for two recovered uppercase variants")


if __name__ == "__main__":
    main()
