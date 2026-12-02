"""Test data shared across flows."""

# Audit log actor names
USER_ACTOR = "Admin"  # the logged-in user
SCAN_ENGINE_ACTOR = "Scan Engine"  # auto-remediation trigger: Open -> Remediation In Progress
REMEDIATION_ENGINE_ACTOR = "Remediation Engine"  # Remediation In Progress -> Awaiting User Verification

# Assignees (as shown in the "Assign alert" dropdown)
SECURITY_ANALYST = "Security Analyst"
