# Published latched on every change (API-CONTRACTS §4, R-6; DATA-SCHEMA §3.6)
string patrol_session_id
string route_id
string status            # in_progress | completed | stopped | aborted
string current_slot_id   # "" when there is none
uint16 done
uint16 total
string end_reason        # "" | operator_stop | lost_position | internal_error
