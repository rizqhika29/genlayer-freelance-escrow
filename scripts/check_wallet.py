"""Print the wallet address and its GEN balance, for the CI deploy log.

A deploy is a consensus transaction, so it needs gas (and, on a fee-charging
network, a fee envelope) from the account in ``ACCOUNT_PRIVATE_KEY_1``. When that
account runs dry, every deploy reverts without saying why, so the job prints the
balance first and the log answers the question directly.
"""

import os

from genlayer_py import create_account, create_client
from genlayer_py.chains import studionet


def main():
    account = create_account(private_key=os.environ["KEY"])
    client = create_client(chain=studionet, account=account)
    print("wallet:", account.address)

    for name in ("get_balance", "get_account_balance", "balance"):
        call = getattr(client, name, None)
        if call is None:
            continue
        for kwargs in ({"address": account.address}, {"account": account.address}, {}):
            try:
                print("balance:", call(**kwargs))
                return
            except TypeError:
                continue
        print(name, "exists but its signature is unknown")
        return

    print("balance: the client exposes no balance helper")


if __name__ == "__main__":
    main()
