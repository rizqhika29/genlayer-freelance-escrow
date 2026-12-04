"""Print the wallet address and its GEN balance, for the CI deploy log.

A deploy is a consensus transaction, so it needs gas (and, on a fee-charging
network, a fee envelope) from the account in ``ACCOUNT_PRIVATE_KEY_1``. When that
account runs dry, every deploy reverts without saying why, so the job prints the
balance first and the log answers the question directly.

The balance is read with a plain ``eth_getBalance`` call, so this script does not
depend on the SDK version that the repository pins.
"""

import json
import os
import urllib.request

from eth_account import Account

RPC = "https://studio.genlayer.com/api"


def main():
    key = os.environ["KEY"].strip()
    if not key.startswith("0x"):
        key = "0x" + key
    address = Account.from_key(key).address
    print("wallet:", address)

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_getBalance",
        "params": [address, "latest"],
    }
    request = urllib.request.Request(
        RPC,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)

    if "result" not in result:
        print("balance: the node answered", json.dumps(result))
        return
    wei = int(result["result"], 16)
    print("balance wei:", wei)
    print("balance GEN:", wei // 10**18, "and", wei % 10**18, "wei")


if __name__ == "__main__":
    main()
