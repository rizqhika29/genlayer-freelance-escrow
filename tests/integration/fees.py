"""Fee values for a write on a fee-charging deployment.

A write is a consensus transaction, so a fee-charging deployment submits its
distribution and fee value with it, and a gasless Studio answers without them
(``quote.gasless``). The estimate comes from the SDK's own write simulation, so
the values match the network's current price policy, and every helper in this
suite passes them to ``transact``.
"""


def for_write(contract, function_name, args, value=0):
    from gltest.clients import get_gl_client

    try:
        estimate = get_gl_client().estimate_transaction_fees_for_write(
            address=contract.address,
            function_name=function_name,
            args=args,
            value=value,
        )
    except Exception:
        return None
    if estimate.get("gasless"):
        return None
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
