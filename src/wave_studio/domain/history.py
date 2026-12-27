from dataclasses import replace
from .assets import HISTORY_MASK_BYTES,merge_assets,object_asset_hashes,reference_asset_hashes


def with_current_references(target,current):
    """Undo geometry while retaining references held since that history entry."""
    used=object_asset_hashes(target.objects)|reference_asset_hashes(current.references)
    assets=merge_assets(tuple(a for a in target.assets if a.digest in used),
                        tuple(a for a in current.assets if a.digest in used))
    return replace(target,references=current.references,assets=assets)


def change_kind(before,after):
    def physical(settings):return replace(settings,quality='Custom',buffer_limit_mib=512,max_axis_cells=4096)
    if (physical(before.settings),before.objects,before.reference_length)!=(physical(after.settings),after.objects,after.reference_length):return 'physical'
    if before.detectors!=after.detectors:return 'measurement'
    return 'display'


class History:
    def __init__(self):self.undo_stack=[];self.redo_stack=[]

    @property
    def mask_bytes(self):
        # Count actual distinct backing allocations, not references or repeated hashes.
        buffers={id(a.packed):a.packed for pair in self.undo_stack+self.redo_stack
                 for project in pair for a in project.assets}
        return sum(len(buffer) for buffer in buffers.values())

    def push(self,before,after):
        if before==after:return
        self.undo_stack.append((before,after));self.redo_stack.clear()
        while len(self.undo_stack)>100 or self.mask_bytes>HISTORY_MASK_BYTES:
            self.undo_stack.pop(0)

    def undo(self):
        if not self.undo_stack:return None
        pair=self.undo_stack.pop();self.redo_stack.append(pair);return pair[0]

    def redo(self):
        if not self.redo_stack:return None
        pair=self.redo_stack.pop();self.undo_stack.append(pair);return pair[1]
