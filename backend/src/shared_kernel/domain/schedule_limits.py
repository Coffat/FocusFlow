"""Scheduling limits shared by every engine that places or validates study sessions."""

# BUSR-04: the last session of a day may run at most this far past its free slot.
SOFT_OVERFLOW_MAX_MINUTES: int = 30
