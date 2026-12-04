"""Tests for WebSocket real-time messaging, persistence, read receipts, and notifications."""
import pytest
from channels.testing import WebsocketCommunicator

from apps.accounts.services import issue_tokens_for_user
from config.asgi import application


@pytest.mark.django_db(transaction=True)
@pytest.mark.asyncio
async def test_websocket_messaging_auth_persistence_and_notifications(
    auth_client, customer_user, craftsman_user, customer2_user
):
    from asgiref.sync import sync_to_async

    def setup_conversation():
        c_client = auth_client(customer_user)
        resp = c_client.post(
            "/api/v1/conversations",
            {"recipient_id": str(craftsman_user.id), "title": "استفسار عن السخان"},
            format="json",
        )
        assert resp.status_code == 201
        return resp.json()["id"]

    conv_id = await sync_to_async(setup_conversation)()
    cust_token = (await sync_to_async(issue_tokens_for_user)(customer_user))["access"]
    craft_token = (await sync_to_async(issue_tokens_for_user)(craftsman_user))["access"]
    outsider_token = (await sync_to_async(issue_tokens_for_user)(customer2_user))["access"]

    # Unauthorized / unauthenticated WebSocket rejected
    anon_comm = WebsocketCommunicator(application, f"/ws/conversations/{conv_id}/")
    connected, _ = await anon_comm.connect()
    assert connected is False
    await anon_comm.disconnect()

    outsider_comm = WebsocketCommunicator(application, f"/ws/conversations/{conv_id}/?token={outsider_token}")
    connected, _ = await outsider_comm.connect()
    assert connected is False
    await outsider_comm.disconnect()

    # Authorized participants connect and exchange real-time messages
    comm1 = WebsocketCommunicator(application, f"/ws/conversations/{conv_id}/?token={cust_token}")
    comm2 = WebsocketCommunicator(application, f"/ws/conversations/{conv_id}/?token={craft_token}")
    notif_comm2 = WebsocketCommunicator(application, f"/ws/notifications/?token={craft_token}")

    ok1, _ = await comm1.connect()
    ok2, _ = await comm2.connect()
    ok_n, _ = await notif_comm2.connect()
    assert ok1 and ok2 and ok_n

    await comm1.send_json_to({"action": "send_message", "body": "السلام عليكم يا اسطى"})
    ev1 = await comm1.receive_json_from()
    ev2 = await comm2.receive_json_from()
    assert ev1["type"] == "message"
    assert ev2["message"]["body"] == "السلام عليكم يا اسطى"

    # Craftsman receives WebSocket notification too
    notif_ev = await notif_comm2.receive_json_from()
    assert notif_ev["event_type"] == "new_message"

    # Craftsman marks message read via WebSocket -> read receipt broadcast
    await comm2.send_json_to({"action": "mark_read", "message_id": ev2["message"]["id"]})
    rr = await comm1.receive_json_from()
    assert rr["type"] == "read_receipt"
    assert rr["user_id"] == str(craftsman_user.id)

    await comm1.disconnect()
    await comm2.disconnect()
    await notif_comm2.disconnect()

    # Verify REST history & unread notifications persisted in database
    def verify_db_state():
        c_client = auth_client(customer_user)
        history = c_client.get(f"/api/v1/conversations/{conv_id}/messages")
        assert history.status_code == 200
        assert history.json()["count"] == 1
        assert history.json()["results"][0]["body"] == "السلام عليكم يا اسطى"

        craft_client = auth_client(craftsman_user)
        unread = craft_client.get("/api/v1/notifications/unread-count")
        assert unread.status_code == 200
        assert unread.json()["unread_count"] >= 1
        assert craft_client.post("/api/v1/notifications/read-all").status_code == 200
        assert craft_client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 0

    await sync_to_async(verify_db_state)()
