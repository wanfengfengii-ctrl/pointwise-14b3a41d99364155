from dataclasses import dataclass

from proof.measurement import capture_measurements, measurement_identity
from proof.selection import ProofSelection, get_selection
from proof.preview import get_preview
from theatre import DeskError, text


@dataclass(frozen=True)
class IssueReview:
    show_id: str
    selection: ProofSelection


def review_for_issue(db, show_id, proof_id, seen_pair=None):
    show_id = text(show_id, '场号')
    preview = get_preview(db, proof_id)
    if preview.snapshot.show_id != show_id:
        raise DeskError(409, '校样不属于本场')
    selection = get_selection(db, proof_id)
    if selection is None:
        raise DeskError(409, '请先选定校样上的档对')
    if seen_pair is not None and seen_pair != (selection.pair.a.gear, selection.pair.b.gear):
        raise DeskError(409, '所见选定项已改变，请重新核对')
    current = capture_measurements(db, show_id)
    if measurement_identity(preview.snapshot) != measurement_identity(current):
        raise DeskError(409, '排练出处已更正，请重新校样')
    return IssueReview(show_id, selection)
