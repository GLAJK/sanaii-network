# Database Schema & Entity Relationship Diagram

All domain tables inherit `TimeStampedUUIDModel` (`id` UUID primary key, `created_at`, `updated_at`) and run on PostgreSQL.

## Mermaid ERD

```mermaid
erDiagram
    User ||--o| CustomerProfile : has
    User ||--o| CraftsmanProfile : has
    User ||--o| CompanyProfile : has
    User ||--o| AdminProfile : has
    User ||--o| SubAdminScope : scoped_to
    Category ||--o{ SubAdminScope : governs
    Category ||--o{ Subcategory : contains

    CraftsmanProfile }o--o| Category : specializes_in
    CraftsmanProfile }o--o| Subcategory : specializes_in
    CraftsmanProfile ||--o{ CraftsmanServiceArea : serves
    CraftsmanProfile ||--o{ CraftsmanSkill : has
    CraftsmanProfile ||--o{ Certificate : holds
    CraftsmanProfile ||--o{ PortfolioItem : showcases
    PortfolioItem ||--o{ PortfolioImage : contains

    User ||--o{ Job : owns
    Category ||--o{ Job : categorizes
    Subcategory ||--o{ Job : subcategorizes
    Job ||--o{ JobImage : has
    Job ||--o{ Quote : receives
    CraftsmanProfile ||--o{ Quote : submits

    Job ||--o{ Booking : schedules
    Quote |o--o| Booking : converts_to
    CraftsmanProfile ||--o{ Booking : assigned_to
    Booking ||--o| Review : reviewed_by

    Job ||--o{ Conversation : discusses
    Booking ||--o{ Conversation : discusses
    Conversation ||--o{ ConversationParticipant : includes
    Conversation ||--o{ Message : contains
    Message ||--o{ MessageReadStatus : read_by

    User ||--o{ Notification : receives
    User ||--o{ AbuseReport : files
    Category ||--o{ AbuseReport : scopes

    CraftsmanProfile ||--o{ CraftsmanApplication : submits
    CraftsmanApplication ||--o{ ApplicationDocument : attaches
    CompanyProfile ||--o{ CompanyVerification : submits
    CompanyVerification ||--o{ CompanyVerificationDocument : attaches
    User ||--o{ AuditLog : performs
```

## Key Constraints & Indexes

- `quotations_quote`: Partial unique constraint `uniq_active_quote_per_craftsman_job` on `(job, craftsman)` where `status IN ('pending', 'accepted')`.
- `verification_craftsman_application`: Partial unique constraint `uniq_active_national_id_hmac` on `(national_id_hmac)` where `status IN ('submitted', 'under_review', 'needs_more_documents', 'approved')`.
- `reviews_review`: One-to-one unique constraint on `booking_id` ensuring at most one review per completed booking.
- `messaging_conversation_participant`: Unique constraint `(conversation, user)`.
- `messaging_message_read_status`: Unique constraint `(message, user)`.
- `categories_category` / `categories_subcategory`: Protected (`on_delete=models.PROTECT`) from deletion when referenced by jobs, craftsmen, or applications so historical records remain intact when deactivated.
