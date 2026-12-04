"""Per-method integration tests for every public method, on studionet with the
wallet network.

The flow suites cover the happy path and the guards; this file touches each
remaining method once on the real network, including the GEN transfer in
``withdraw()`` that direct mode cannot simulate.
"""

import json

import pytest

from gltest import get_contract_factory, get_validator_factory
from gltest.assertions import tx_execution_succeeded

from tests.integration import fees

CONTRACT = "FreelanceEscrow"
GEN = 10 ** 18

URL = "https://example.com/"
PAGE = "<html><body><h1>Example Domain</h1></body></html>"

T0 = "2030-01-01T00:00:00Z"
T0_UNIX = 1_893_456_000
DEADLINE = T0_UNIX + 7 * 24 * 3600

JOB_TITLE = "Landing page"
JOB_SPEC = "Build a landing page."
CRITERION = "The page shows the text Example Domain"

APPROVE = json.dumps(
    {
        "criteria": [{"id": 1, "met": True, "evidence": "Example Domain"}],
        "score": 90,
        "reason": "The page shows the text.",
    }
)
REJECT = json.dumps(
    {
        "criteria": [{"id": 1, "met": False, "evidence": "not shown"}],
        "score": 10,
        "reason": "The page does not show it.",
    }
)


def _context(answer):
    factory = get_validator_factory()
    validators = factory.batch_create_mock_validators(
        count=5,
        mock_llm_response={"nondet_exec_prompt": {"impartial adjudicator": answer}},
        mock_web_response={
            "nondet_web_request": {URL: {"method": "GET", "status": 200, "body": PAGE}}
        },
    )
    return {
        "validators": [v.to_dict() for v in validators],
        "genvm_datetime": T0,
    }


@pytest.fixture(scope="module")
def ctx():
    return _context(APPROVE)


@pytest.fixture(scope="module")
def reject_ctx():
    return _context(REJECT)


def write(contract, method, args=None, value=0, ctx=None):
    """One write, with the fee distribution and the pinned datetime."""
    function = getattr(contract, method)
    call = function(args=args) if args is not None else function()
    return call.transact(
        value=value,
        fees=fees.for_write(contract, method, args, value),
        transaction_context=ctx,
    )


def deploy(ctx, freelancer):
    args = [JOB_TITLE, JOB_SPEC, freelancer.address]
    return get_contract_factory(CONTRACT).deploy(
        args=args,
        fees=fees.for_deploy(args),
        transaction_context=ctx,
    )


def add_and_fund(ctx, contract):
    tx = write(contract, "add_milestone", ["Hero", CRITERION, GEN, DEADLINE], ctx=ctx)
    assert tx_execution_succeeded(tx)

    tx = write(contract, "fund_milestone", [0], value=GEN, ctx=ctx)
    assert tx_execution_succeeded(tx)


def same_address(value, expected):
    """Compare a returned address with the hex form the account prints.

    A returned ``Address`` renders as ``addr#<hex>``, while the account renders
    as ``0x<hex>``, so only the hex digits are compared.
    """
    text = str(value).strip().lower()
    if "#" in text:
        text = text.split("#", 1)[1]
    if text.startswith("0x"):
        text = text[2:]
    other = str(expected).strip().lower()
    if other.startswith("0x"):
        other = other[2:]
    return text == other


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

def test_every_view_answers(ctx, default_account, accounts):
    contract = deploy(ctx, accounts[1])

    assert same_address(contract.get_client().call(transaction_context=ctx), default_account.address)
    assert same_address(contract.get_freelancer().call(transaction_context=ctx), accounts[1].address)
    assert contract.get_job_title().call(transaction_context=ctx) == JOB_TITLE
    assert contract.get_job_spec().call(transaction_context=ctx) == JOB_SPEC
    assert contract.get_milestone_count().call(transaction_context=ctx) == 0
    assert contract.get_funded_total().call(transaction_context=ctx) == 0
    assert contract.get_released_total().call(transaction_context=ctx) == 0
    assert contract.get_withdrawn_total().call(transaction_context=ctx) == 0
    assert contract.get_balance().call(transaction_context=ctx) == 0
    assert contract.get_my_owed().call(transaction_context=ctx) == 0
    assert contract.get_owed(args=[accounts[1].address]).call(transaction_context=ctx) == 0
    assert contract.get_now().call(transaction_context=ctx) > 0


def test_milestone_views(ctx, default_account, accounts):
    contract = deploy(ctx, accounts[1])
    add_and_fund(ctx, contract)

    assert contract.get_milestone_title(args=[0]).call(transaction_context=ctx) == "Hero"
    assert contract.get_milestone_criteria(args=[0]).call(transaction_context=ctx) == CRITERION
    assert contract.get_milestone_amount(args=[0]).call(transaction_context=ctx) == GEN
    assert contract.get_milestone_state(args=[0]).call(transaction_context=ctx) == "funded"
    assert contract.get_milestone_attempts(args=[0]).call(transaction_context=ctx) == 0
    assert contract.get_milestone_attempts_left(args=[0]).call(transaction_context=ctx) == 3
    assert contract.get_milestone_delivery_deadline(args=[0]).call(transaction_context=ctx) == DEADLINE
    assert contract.get_recovery_opens_at(args=[0]).call(transaction_context=ctx) > DEADLINE
    assert contract.get_pending_deadline(args=[0]).call(transaction_context=ctx) == 0
    assert contract.get_milestone_checks(args=[0]).call(transaction_context=ctx) == ""
    assert contract.get_milestone_deliverable_url(args=[0]).call(transaction_context=ctx) == ""
    assert contract.get_milestone_note(args=[0]).call(transaction_context=ctx) == ""


# ---------------------------------------------------------------------------
# Writes that the flow suite does not reach
# ---------------------------------------------------------------------------

def test_extend_deadline(ctx, default_account, accounts):
    contract = deploy(ctx, accounts[1])
    add_and_fund(ctx, contract)

    tx = write(contract, "extend_deadline", [0, DEADLINE + 86400], ctx=ctx)
    assert tx_execution_succeeded(tx)
    assert contract.get_milestone_delivery_deadline(args=[0]).call(
        transaction_context=ctx
    ) == DEADLINE + 86400


def test_extension_flow(ctx, default_account, accounts):
    """request → decline, then request → approve, with the window following."""
    freelancer = accounts[1]
    contract = deploy(ctx, freelancer)
    add_and_fund(ctx, contract)

    window = contract.get_recovery_opens_at(args=[0]).call(transaction_context=ctx)
    later = window + 7 * 24 * 3600

    tx = write(contract, "request_extension", [0, later], ctx=ctx)
    assert tx_execution_succeeded(tx)
    assert contract.get_pending_deadline(args=[0]).call(transaction_context=ctx) == later

    tx = write(contract.connect(freelancer), "decline_extension", [0], ctx=ctx)
    assert tx_execution_succeeded(tx)
    assert contract.get_pending_deadline(args=[0]).call(transaction_context=ctx) == 0
    assert contract.get_milestone_delivery_deadline(args=[0]).call(
        transaction_context=ctx
    ) == DEADLINE

    tx = write(contract, "request_extension", [0, later], ctx=ctx)
    assert tx_execution_succeeded(tx)
    tx = write(contract.connect(freelancer), "approve_extension", [0], ctx=ctx)
    assert tx_execution_succeeded(tx)

    assert contract.get_milestone_delivery_deadline(args=[0]).call(
        transaction_context=ctx
    ) == later
    assert contract.get_recovery_opens_at(args=[0]).call(
        transaction_context=ctx
    ) == later + 14 * 24 * 3600


def test_three_rejections_then_refund(ctx, reject_ctx, default_account, accounts):
    freelancer = accounts[1]
    contract = deploy(reject_ctx, freelancer)
    add_and_fund(reject_ctx, contract)

    freelancer_contract = contract.connect(freelancer)
    for _ in range(3):
        tx = write(freelancer_contract, "submit_deliverable", [0, URL, "done"], ctx=reject_ctx)
        assert tx_execution_succeeded(tx)
        tx = write(contract, "judge_milestone", [0], ctx=reject_ctx)
        assert tx_execution_succeeded(tx)

    assert contract.get_milestone_state(args=[0]).call(transaction_context=reject_ctx) == "failed"
    assert contract.get_milestone_attempts(args=[0]).call(transaction_context=reject_ctx) == 3

    tx = write(contract, "refund_milestone", [0], ctx=reject_ctx)
    assert tx_execution_succeeded(tx)

    assert contract.get_milestone_state(args=[0]).call(transaction_context=reject_ctx) == "refunded"
    assert contract.get_owed(args=[default_account.address]).call(
        transaction_context=reject_ctx
    ) == GEN


def test_withdraw_moves_the_gen(ctx, default_account, accounts):
    """The one hop direct mode cannot check: a real GEN transfer."""
    freelancer = accounts[1]
    contract = deploy(ctx, freelancer)
    add_and_fund(ctx, contract)

    tx = write(contract.connect(freelancer), "submit_deliverable", [0, URL, "done"], ctx=ctx)
    assert tx_execution_succeeded(tx)

    tx = write(contract, "judge_milestone", [0], ctx=ctx)
    assert tx_execution_succeeded(tx)
    assert contract.get_owed(args=[freelancer.address]).call(transaction_context=ctx) == GEN

    tx = write(contract.connect(freelancer), "withdraw", ctx=ctx)
    assert tx_execution_succeeded(tx)

    assert contract.get_owed(args=[freelancer.address]).call(transaction_context=ctx) == 0
    assert contract.get_withdrawn_total().call(transaction_context=ctx) == GEN
