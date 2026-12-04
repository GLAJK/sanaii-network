# Authorization & RBAC Policy

Every authenticated endpoint validates:
1. **Valid JWT + Account Status** (`ActiveUserJWTAuthentication` + `IsActiveNonSuspended`): suspended or inactive users are rejected with `401` even if holding an unexpired access token.
2. **Role Permission** (`Customer`, `Craftsman`, `Company`, `Main Admin`, `Sub-Admin`).
3. **Object Ownership & State Machine** (enforced in the service layer and views).
4. **Trade Scope** (`SubAdminScope`) for Sub-Admins.

## Role Capability Matrix

| Resource / Action | Customer | Craftsman | Company | Sub-Admin (1 trade) | Main Admin |
|---|---|---|---|---|---|
| Public registration | Yes | Yes | Yes | Never (403) | Never (403) |
| Manage own profile | Own only | Own only | Own only | No | Admin APIs |
| Manage portfolio / skills / certs | No | Own only | No | No | No |
| Create customer job | Own | No | Workforce job | No | No |
| View job | Own | Open/Matching or quoted | Own | Trade-scoped | All |
| Run AI job / team match | Own job | No | Own company job | No | Company match |
| Submit / withdraw quote | No | Eligible open jobs | No | No | No |
| Accept / reject quote | Own job | No | Own job | No | No |
| Confirm / reschedule / complete booking | Participant | Participant | Participant | No | No |
| Submit review | Completed booking client | No | Completed booking client | No | No |
| Submit craftsman verification | No | Own only | No | No | No |
| Submit company verification | No | No | Own only | No | No |
| View decrypted National-ID image | No | No | No | Assigned trade only | All trades |
| Approve/reject craftsman app | No | No | No | Assigned trade only | All trades |
| Approve/reject company verification | No | No | No | No | Yes |
| Moderate reviews / resolve reports | No | No | No | Assigned trade only | All trades |
| Manage categories / Sub-Admins / users | No | No | No | No | Yes |
| View audit logs | No | No | No | Assigned trade only | All |
