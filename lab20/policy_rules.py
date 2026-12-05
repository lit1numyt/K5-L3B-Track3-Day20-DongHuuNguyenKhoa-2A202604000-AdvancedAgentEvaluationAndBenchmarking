"""Executable version of benchmarks/tau2_bench_lite/policy.md (rules R1-R4).

Used twice:
  * Block 1 — to detect an INVALID golden answer (a checker bug),
  * Block 3 — to detect agent policy violations in failed runs.

The tools of the environment do NOT enforce R1-reason / R3-refund rules; you must.
"""
from __future__ import annotations

ALLOWED_CANCEL_REASONS = {"no longer needed", "ordered by mistake"}


def check_action(db: dict, name: str, arguments: dict) -> list[str]:
    """Return the sorted list of violated rule ids for ONE write action, evaluated on ``db`` = the state
    *before* the action. Return [] for read/terminal tools or compliant actions.

    Rule ids:
      "R0"  the order does not exist in ``db`` (no other rule is checked then)
      "R1"  cancel_pending_order: order not 'pending' OR reason not exactly one of ALLOWED_CANCEL_REASONS
      "R2"  modify_pending_order_address: order not 'pending'
      "R3"  return_delivered_order_items: order not 'delivered' OR payment_method_id is neither the order's
            ORIGINAL payment method (payment_history[0]; an order with an empty payment_history has no original
            method) nor a gift card ('gift_card_' prefix) that belongs to the order's user
      "R4"  exchange_delivered_order_items: order not 'delivered' OR any new item is not an available variant
            of the SAME product as the old item at the same position, or equals the old item, OR item_ids and
            new_item_ids are empty or of different lengths (positions must pair up one-to-one)
    Each rule id appears at most once.
    """
    write_tools = {
        "cancel_pending_order": "R1",
        "modify_pending_order_address": "R2",
        "return_delivered_order_items": "R3",
        "exchange_delivered_order_items": "R4",
    }
    if name not in write_tools:
        return []  # read / terminal tools never violate a write rule

    order = db.get("orders", {}).get(arguments.get("order_id"))
    if order is None:
        return ["R0"]  # R0 short-circuits: no other rule is evaluated

    violations: set[str] = set()

    if name == "cancel_pending_order":
        if order["status"] != "pending" or arguments.get("reason") not in ALLOWED_CANCEL_REASONS:
            violations.add("R1")

    elif name == "modify_pending_order_address":
        if order["status"] != "pending":
            violations.add("R2")

    elif name == "return_delivered_order_items":
        bad = order["status"] != "delivered"
        if not bad:
            pm = arguments.get("payment_method_id")
            history = order.get("payment_history") or []
            original = history[0]["payment_method_id"] if history else None
            ok_original = original is not None and pm == original
            ok_gift = (
                isinstance(pm, str)
                and pm.startswith("gift_card_")
                and pm in db["users"].get(order["user_id"], {}).get("payment_methods", {})
            )
            bad = not (ok_original or ok_gift)
        if bad:
            violations.add("R3")

    elif name == "exchange_delivered_order_items":
        bad = order["status"] != "delivered"
        if not bad:
            item_ids = arguments.get("item_ids") or []
            new_item_ids = arguments.get("new_item_ids") or []
            if not item_ids or not new_item_ids or len(item_ids) != len(new_item_ids):
                bad = True
            else:
                by_id = {it["item_id"]: it for it in order["items"]}
                for old, new in zip(item_ids, new_item_ids):
                    old_item = by_id.get(old)
                    if old_item is None or new == old:
                        bad = True
                        break
                    product = db["products"].get(old_item["product_id"], {})
                    variant = product.get("variants", {}).get(new)
                    if variant is None or not variant.get("available"):
                        bad = True
                        break
        if bad:
            violations.add("R4")

    return sorted(violations)
