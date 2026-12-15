# Final result, exactly one per (patrol_session_id, slot_id) (API-CONTRACTS §4, R-5; DATA-SCHEMA §3.7)
string patrol_session_id
string slot_id
string state             # occupied | vacant | unknown
float32 confidence       # 0.0-1.0, always 0 when decided_by = rule
string reason
string decided_by        # vlm | edge | rule
uint8 attempt            # the attempt that decided = number of attempts made
string pipeline          # B0 | E1 | E2 | E3
string prompt_version    # "" unless decided_by = vlm
time captured_at
