# Back end

REST API (Node.js or Django/Flask), PostgreSQL, role-based access control (Admin, Sub-Admin, company, craftsman, customer),
WebSocket chat and notifications.

**Owners:** محمد بدوي احمد الرفاعي، مروان احمد حامد

It calls the AI service over HTTP — contract in [`../ai-service/docs/API.md`](../ai-service/docs/API.md)
(set `AI_SERVICE_URL`, default `http://localhost:8000`).

Back-end responsibilities for sensitive data: encrypt stored national-ID images, restrict access to the Admin and the trade's
Sub-Admin, delete images after the retention period.

_Setup and run instructions go here._
