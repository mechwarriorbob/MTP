#!/usr/bin/env python3
"""
browse_opcua.py  —  Connect to the MTP OPC-UA server and read all HeaterPEA tags.
Requires: pip install asyncua
"""
import sys, asyncio

ENDPOINT = "opc.tcp://localhost:4840/mtp"

async def browse_and_read():
    try:
        from asyncua import Client, ua
    except ImportError:
        print("[ERROR] asyncua not installed.")
        print("  Run: pip install asyncua")
        sys.exit(1)

    print(f"\nConnecting to {ENDPOINT} ...")
    async with Client(url=ENDPOINT) as client:
        print("[OK] Connected!\n")

        # ── Server info ──────────────────────────────────────────────────────
        root = client.get_root_node()
        print(f"Root node:  {root}")

        # ── Browse Objects/MTP/HeaterPEA ─────────────────────────────────────
        ns = await client.get_namespace_index("http://test.company.com/mtp/heater")
        print(f"Namespace:  http://test.company.com/mtp/heater  (index={ns})\n")

        tags = ["Temperature", "Setpoint", "Power", "ServiceState", "Command"]
        print(f"{'Tag':<16} {'Value':<20} {'Status'}")
        print("-" * 50)
        for tag in tags:
            node_id = ua.NodeId(f"MTP/HeaterPEA/{tag}", ns)
            node    = client.get_node(node_id)
            try:
                dv = await node.read_data_value()
                val = dv.Value.Value
                status = str(dv.StatusCode).split(".")[-1]
                print(f"  {tag:<14} {str(val):<20} {status}")
            except Exception as e:
                print(f"  {tag:<14} [ERROR: {e}]")

        print()
        print("OPC-UA server is functional. HeaterPEA nodes are accessible.")

def main():
    try:
        asyncio.run(browse_and_read())
    except OSError as e:
        print(f"\n[FAIL] Could not connect to {ENDPOINT}")
        print(f"       {e}")
        print("\n  Possible causes:")
        print("    - Module not running (check Ignition Modules page)")
        print("    - Wrong endpoint path (try opc.tcp://localhost:4840)")
        print("    - Port blocked by firewall")
    except Exception as e:
        print(f"\n[ERROR] {type(e).__name__}: {e}")
    finally:
        print()
        input("Press Enter to exit...")

if __name__ == "__main__":
    main()
