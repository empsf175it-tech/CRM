import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer


class TeamChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.room_id = str(self.scope["url_route"]["kwargs"]["room_id"])
        allowed = await self._verify_room_access(user, self.room_id)
        if not allowed:
            await self.close(code=4003)
            return

        self.group_name = f"chat_{self.room_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        user = self.scope["user"]
        data = json.loads(text_data or "{}")
        content = (data.get("content") or "").strip()
        if not content:
            return

        msg_payload = await self._save_message(user, self.room_id, content)
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "chat_message", "payload": msg_payload},
        )

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({"type": "message", "data": event["payload"]}))

    @database_sync_to_async
    def _verify_room_access(self, user, room_id):
        from apps.communications.models import ChatRoom

        return ChatRoom.objects.filter(id=room_id, company=user.company).exists()

    @database_sync_to_async
    def _save_message(self, user, room_id, content):
        from apps.communications.models import ChatMessage, ChatRoom

        room = ChatRoom.objects.get(id=room_id, company=user.company)
        msg = ChatMessage.objects.create(
            company=user.company,
            branch=user.branch,
            created_by=user,
            updated_by=user,
            room=room,
            sender=user,
            content=content,
        )
        return {
            "id": str(msg.id),
            "room": str(room.id),
            "sender_id": str(user.id),
            "sender_name": user.full_name,
            "content": msg.content,
            "created_at": msg.created_at.isoformat(),
        }
