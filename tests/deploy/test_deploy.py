"""Deploy FreelanceEscrow with the configured wallet and record the evidence.

Run by CI with the ``studionet_wallet`` network, so the deployer is the wallet
in the ACCOUNT_PRIVATE_KEY_1 secret and the address belongs to it. The JSON and
markdown files land in ``deployments/`` and are committed back to the repo, so
the portal submission can point at a real deployment instead of a claim.

The freelancer is a fixed placeholder account: a real job would come from the
client and freelancer agreeing on their own addresses.
"""

import hashlib
import json
import pathlib
import re
from datetime import datetime, timezone

from gltest import get_contract_factory
from gltest.assertions import tx_execution_succeeded
from gltest.utils import extract_contract_address

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "freelance_escrow.py"
OUT = ROOT / "deployments"
NAME = "freelance-escrow"

FREELANCER = "0x" + "22" * 20
JOB_TITLE = "Product landing page"
JOB_SPEC = "Build a simple landing page with a hero section and a contact form."


def _receipt_json(receipt):
    try:
        return json.loads(json.dumps(receipt, default=str))
    except (TypeError, ValueError):
        return {"repr": str(receipt)}


def _trace_rejected_deploy(error):
    """Print the GenVM trace of a deploy that reverted, then re-raise.

    The SDK reports only that the transaction reverted, so the trace is what
    names the reason (result code, genvm log and stderr).
    """
    match = re.search(r"0x[0-9a-fA-F]{64}", str(error))
    if match is None:
        return
    try:
        from gltest.clients import get_gl_client

        transaction = get_gl_client().get_transaction(
            transaction_hash=match.group(0)
        )
        print("reverted transaction:", json.dumps(transaction, default=str))
    except Exception as trace_error:
        print("reverted transaction lookup failed:", trace_error)


PROBE = (
    "from genlayer import *\n\n"
    "class Probe(gl.Contract):\n"
    "    value: u256\n\n"
    "    def __init__(self, value: u256):\n"
    "        self.value = value\n\n"
    "    @gl.public.view\n"
    "    def get_value(self) -> u256:\n"
    "        return self.value\n"
)


def _fee_preset():
    """Ask the SDK for the fee distribution of this deploy.

    Studio charges a fee for a deploy since the update: a submission without a
    distribution is rejected as FeesDistributionMissing, so it carries one. The
    SDK derives the fee value from the network's own fee configuration.
    """
    from gltest.clients import get_gl_client

    client = get_gl_client()
    for name in ("estimate_transaction_fees", "estimate_deploy_fees"):
        estimate_fees = getattr(client, name, None)
        if estimate_fees is None:
            continue
        try:
            return estimate_fees(
                {
                    "leaderTimeunitsAllocation": 100,
                    "validatorTimeunitsAllocation": 200,
                }
            )
        except Exception as error:
            print("fee estimate failed:", error)
    print("the SDK exposes no fee estimate, deploying without a distribution")
    return None


def test_a_minimal_contract_deploys(default_account):
    """Tells a deploy problem in this contract apart from the network."""
    from gltest.contracts.contract_factory import ContractFactory

    factory = ContractFactory(contract_name="Probe", contract_code=PROBE)
    receipt = factory.deploy_contract_tx(args=[5], fees=_fee_preset())
    assert tx_execution_succeeded(receipt)
    assert extract_contract_address(receipt)


def test_deploy_and_record(default_account):
    source = CONTRACT.read_bytes()
    digest = hashlib.sha256(source).hexdigest()

    try:
        receipt = get_contract_factory("FreelanceEscrow").deploy_contract_tx(
            args=[JOB_TITLE, JOB_SPEC, FREELANCER],
            fees=_fee_preset(),
        )
    except Exception as error:
        _trace_rejected_deploy(error)
        raise
    assert tx_execution_succeeded(receipt)

    address = extract_contract_address(receipt)
    assert address

    record = {
        "contract": "FreelanceEscrow",
        "source": "contracts/freelance_escrow.py",
        "source_sha256": digest,
        "network": "studionet",
        "chain_id": 61999,
        "rpc": "https://studio.genlayer.com/api",
        "address": address,
        "deployer": default_account.address,
        "deployed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "constructor_args": {
            "job_title": JOB_TITLE,
            "job_spec": JOB_SPEC,
            "freelancer": FREELANCER,
        },
        "deploy_receipt": _receipt_json(receipt),
    }

    OUT.mkdir(exist_ok=True)
    (OUT / (NAME + ".studionet.json")).write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    (OUT / (NAME + ".studionet.md")).write_text(
        "# FreelanceEscrow — studionet deployment\n\n"
        "| | |\n|---|---|\n"
        "| Contract | `FreelanceEscrow` |\n"
        "| Address | `" + address + "` |\n"
        "| Network | studionet (chain id 61999) |\n"
        "| Deployer | `" + default_account.address + "` |\n"
        "| Deployed at | " + record["deployed_at"] + " |\n"
        "| Source | `contracts/freelance_escrow.py` |\n"
        "| Source sha256 | `" + digest + "` |\n"
    )
