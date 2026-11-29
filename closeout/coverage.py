from dataclasses import dataclass

from issue.tickets import FixedTicket
from projection.receipts import OperationReceipt


@dataclass(frozen=True)
class CloseoutCoverage:
    received: tuple[str, ...]
    missing: tuple[str, ...]
    conflicts: tuple[str, ...]
    receipts_by_slot: dict[str, OperationReceipt]

    @property
    def complete(self):
        return not self.missing and not self.conflicts


def required_slots(tickets: dict[str, FixedTicket]):
    return tuple(f'{side}:{action}' for side in sorted(tickets) for action in ('light', 'off'))


def assess_coverage(tickets, receipts):
    required = required_slots(tickets)
    by_slot = {}
    conflicts = []
    for receipt in receipts:
        slot = f'{receipt.side}:{receipt.action}'
        if slot not in required:
            conflicts.append(f'{slot} 无对应位置')
        elif slot in by_slot and by_slot[slot] != receipt:
            conflicts.append(f'{slot} 有不同原执')
        else:
            by_slot[slot] = receipt
    for side in sorted(tickets):
        light = by_slot.get(f'{side}:light')
        off = by_slot.get(f'{side}:off')
        if light is not None and light.light_sequence != light.sequence:
            conflicts.append(f'{side} 台亮幕原执的起点不符')
        if off is not None and off.light_sequence >= off.sequence:
            conflicts.append(f'{side} 台熄幕原执的序号不符')
        if light is not None and off is not None and off.light_sequence != light.sequence:
            conflicts.append(f'{side} 台亮幕与熄幕原执不相接')
    return CloseoutCoverage(tuple(slot for slot in required if slot in by_slot),
                            tuple(slot for slot in required if slot not in by_slot),
                            tuple(conflicts), by_slot)
