# One per attempt. patroller_perception -> patrol executor (API-CONTRACTS §4, R-4)
string patrol_session_id
string slot_id
uint8 attempt
string state             # occupied | vacant | unknown
float32 confidence
string reason
string decided_by        # vlm | edge
string prompt_version    # "" unless decided_by = vlm
time captured_at
