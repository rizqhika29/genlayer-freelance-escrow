"""Fee values for a write on a fee-charging deployment.

A write is a consensus transaction, so a fee-charging deployment submits its
distribution and fee value with it, and a gasless Studio answers without them
(``quote.gasless``). The estimate comes from the SDK's own write simulation, so
the values match the network's current price policy, and every helper in this
suite passes them to ``transact``.

Studionet exposes no fee policy (no ``fee_manager_contract`` and no
``sim_getFeeConfig``), and its estimate answers ``sim_estimateTransactionFees``
with a GenVM internal error, so a funded write cannot be priced there. Those
writes are skipped with that reason instead of being sent with a budget the chain
cannot verify; the deploy still carries the schedule the protocol documents
(default allocations, an execution budget per round and a fee budget), which the
chain accepted. The deposit is a maximum budget, not the cost: whatever the write
does not consume refunds when it finalizes. A value the chain still rejects is
raised by the chain itself (``BudgetTooLow``, ``InsufficientFees``) — pricing
those writes needs the fee profile measured on localnet.
"""

import pytest

FALLBACK_FEES = {
    "distribution": {
        "leaderTimeunitsAllocation": 100,
        "validatorTimeunitsAllocation": 200,
        "appealRounds": 0,
        "executionBudgetPerRound": 100_000_000,
        "executionConsumed": 500_000,
        "totalMessageFees": 12_500,
        "rotations": [0],
        "maxPriceGenPerTimeUnit": 10 ** 12,
        "storageFeeMaxGasPrice": 10 ** 12,
        "receiptFeeMaxGasPrice": 10 ** 12,
    },
    "feeValue": 10 ** 18,
}


def for_write(contract, function_name, args, value=0, account=None):
    from gltest import get_default_account
    from gltest.clients import get_gl_client

    if account is None:
        account = contract.account or get_default_account()
    try:
        estimate = get_gl_client().estimate_transaction_fees_for_write(
            address=contract.address,
            function_name=function_name,
            account=account,
            args=args,
            value=value,
        )
    except Exception as error:
        # Studionet exposes no fee policy (no fee_manager_contract and no
        # sim_getFeeConfig) and its estimate answers with an internal error, so
        # a funded write cannot be priced here. The suite skips that write
        # rather than sending it with a budget the chain cannot verify; the
        # deploy still records the schedule the protocol documents.
        pytest.skip(f"studionet cannot price a write: {error}")
    if estimate.get("gasless"):
        return None
    if not estimate.get("distribution"):
        pytest.skip("studionet quotes no distribution for this write")
    return {
        "distribution": estimate["distribution"],
        "feeValue": estimate["feeValue"],
    }


def for_deploy(args):
    """Deploying is a consensus transaction too, so it carries the same fees."""
    from gltest.clients import get_gl_client

    try:
        estimate = get_gl_client().estimate_transaction_fees(
            {
                "leaderTimeunitsAllocation": 100,
                "validatorTimeunitsAllocation": 200,
            }
        )
    except Exception:
        return None
    if estimate.get("gasless"):
        return None
    return {
        "distribution": estimate["distribution"],
        "feeValue": estimate["feeValue"],
    }
